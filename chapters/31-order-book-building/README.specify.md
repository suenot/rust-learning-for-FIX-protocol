# Глава 31: Построение Order Book из снапшотов и инкрементов

## Цель главы
Научиться строить и поддерживать актуальный Order Book, комбинируя полные снапшоты и инкрементальные обновления, обрабатывать ошибки синхронизации и восстанавливать целостность данных.

## Темы для освещения

### 31.1 Жизненный цикл Order Book
- Инициализация через Snapshot
- Непрерывное обновление через Increments
- Обнаружение рассинхронизации
- Запрос нового Snapshot при необходимости
- Graceful shutdown и сохранение состояния

### 31.2 Механизмы синхронизации
- Sequence numbers для отслеживания пропусков
- Detect gaps в последовательности обновлений
- Буферизация обновлений до получения Snapshot
- Временные метки для контроля устаревания данных

### 31.3 Обработка edge cases
- Получение Increment до Snapshot
- Пропущенные сообщения
- Дубликаты обновлений
- Конфликтующие обновления
- Восстановление после network failures

### 31.4 Оптимизация производительности
- Эффективные структуры данных
- Минимизация аллокаций
- Batch processing обновлений
- Параллельная обработка для нескольких инструментов

## Практические задания

1. Реализовать OrderBookManager с полным жизненным циклом
2. Добавить обработку sequence numbers
3. Реализовать буферизацию ранних обновлений
4. Создать механизм автоматического запроса Snapshot
5. Добавить мониторинг здоровья Order Book

## Код для главы

```rust
use std::collections::{BTreeMap, HashMap, VecDeque};
use chrono::{DateTime, Utc, Duration};

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MDEntryType {
    Bid = 0,
    Offer = 1,
    Trade = 2,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MDUpdateAction {
    New = 0,
    Change = 1,
    Delete = 2,
}

#[derive(Debug, Clone)]
pub struct MDIncrement {
    pub update_action: MDUpdateAction,
    pub entry_type: MDEntryType,
    pub price: f64,
    pub size: f64,
    pub sequence_no: Option<u64>,
}

#[derive(Debug, Clone)]
pub struct MarketDataSnapshot {
    pub symbol: String,
    pub entries: Vec<(MDEntryType, f64, f64)>,  // (type, price, size)
    pub sequence_no: Option<u64>,
}

// Состояние Order Book
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum BookState {
    Uninitialized,       // Ждем первого Snapshot
    Initializing,        // Snapshot запрошен, ждем ответа
    Active,              // Получен Snapshot, применяем Increments
    Stale,              // Обнаружена рассинхронизация
    Recovering,          // Запрошен новый Snapshot
}

#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct OrderedFloat(f64);

impl OrderedFloat {
    pub fn new(value: f64) -> Self {
        Self(value)
    }

    pub fn value(&self) -> f64 {
        self.0
    }
}

impl Eq for OrderedFloat {}

impl Ord for OrderedFloat {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        self.partial_cmp(other).unwrap_or(std::cmp::Ordering::Equal)
    }
}

// Менеджер Order Book
pub struct OrderBookManager {
    pub symbol: String,
    pub state: BookState,
    pub bids: BTreeMap<OrderedFloat, f64>,
    pub asks: BTreeMap<OrderedFloat, f64>,
    pub last_sequence: Option<u64>,
    pub last_update: Option<DateTime<Utc>>,
    pub buffered_increments: VecDeque<MDIncrement>,
    pub max_buffer_size: usize,
    pub staleness_threshold: Duration,
}

impl OrderBookManager {
    pub fn new(symbol: String) -> Self {
        Self {
            symbol,
            state: BookState::Uninitialized,
            bids: BTreeMap::new(),
            asks: BTreeMap::new(),
            last_sequence: None,
            last_update: None,
            buffered_increments: VecDeque::new(),
            max_buffer_size: 1000,
            staleness_threshold: Duration::seconds(30),
        }
    }

    // Применяем Snapshot
    pub fn apply_snapshot(&mut self, snapshot: MarketDataSnapshot) -> Result<(), String> {
        if snapshot.symbol != self.symbol {
            return Err(format!("Symbol mismatch: expected {}, got {}",
                self.symbol, snapshot.symbol));
        }

        // Очищаем старые данные
        self.bids.clear();
        self.asks.clear();

        // Заполняем новыми
        for (entry_type, price, size) in snapshot.entries {
            let price_key = OrderedFloat::new(price);
            match entry_type {
                MDEntryType::Bid => {
                    self.bids.insert(price_key, size);
                }
                MDEntryType::Offer => {
                    self.asks.insert(price_key, size);
                }
                MDEntryType::Trade => {}
            }
        }

        self.last_sequence = snapshot.sequence_no;
        self.last_update = Some(Utc::now());
        self.state = BookState::Active;

        // Применяем буферизованные инкременты
        self.apply_buffered_increments()?;

        Ok(())
    }

    // Применяем инкрементальное обновление
    pub fn apply_increment(&mut self, increment: MDIncrement) -> Result<(), String> {
        match self.state {
            BookState::Uninitialized | BookState::Initializing => {
                // Буферизуем до получения Snapshot
                if self.buffered_increments.len() < self.max_buffer_size {
                    self.buffered_increments.push_back(increment);
                    Ok(())
                } else {
                    Err("Buffer overflow: too many increments before snapshot".to_string())
                }
            }
            BookState::Active => {
                // Проверяем sequence number
                if let (Some(inc_seq), Some(last_seq)) = (increment.sequence_no, self.last_sequence) {
                    if inc_seq != last_seq + 1 {
                        // Gap detected
                        self.state = BookState::Stale;
                        return Err(format!("Sequence gap detected: expected {}, got {}",
                            last_seq + 1, inc_seq));
                    }
                }

                self.apply_increment_internal(&increment)?;
                self.last_sequence = increment.sequence_no;
                self.last_update = Some(Utc::now());
                Ok(())
            }
            BookState::Stale | BookState::Recovering => {
                // Игнорируем обновления до восстановления
                Ok(())
            }
        }
    }

    fn apply_increment_internal(&mut self, increment: &MDIncrement) -> Result<(), String> {
        let price = OrderedFloat::new(increment.price);

        match increment.update_action {
            MDUpdateAction::New => {
                match increment.entry_type {
                    MDEntryType::Bid => {
                        self.bids.insert(price, increment.size);
                    }
                    MDEntryType::Offer => {
                        self.asks.insert(price, increment.size);
                    }
                    MDEntryType::Trade => {}
                }
            }
            MDUpdateAction::Change => {
                let updated = match increment.entry_type {
                    MDEntryType::Bid => {
                        if self.bids.contains_key(&price) {
                            self.bids.insert(price, increment.size);
                            true
                        } else {
                            false
                        }
                    }
                    MDEntryType::Offer => {
                        if self.asks.contains_key(&price) {
                            self.asks.insert(price, increment.size);
                            true
                        } else {
                            false
                        }
                    }
                    MDEntryType::Trade => false,
                };

                if !updated {
                    return Err(format!("Cannot change non-existing level at price {}", increment.price));
                }
            }
            MDUpdateAction::Delete => {
                let deleted = match increment.entry_type {
                    MDEntryType::Bid => self.bids.remove(&price).is_some(),
                    MDEntryType::Offer => self.asks.remove(&price).is_some(),
                    MDEntryType::Trade => false,
                };

                if !deleted {
                    return Err(format!("Cannot delete non-existing level at price {}", increment.price));
                }
            }
        }

        Ok(())
    }

    fn apply_buffered_increments(&mut self) -> Result<(), String> {
        let increments: Vec<_> = self.buffered_increments.drain(..).collect();

        for increment in increments {
            // Пытаемся применить, но не фейлим на ошибках для buffered
            let _ = self.apply_increment_internal(&increment);
        }

        Ok(())
    }

    // Проверка на устаревание данных
    pub fn is_stale(&self) -> bool {
        if let Some(last_update) = self.last_update {
            Utc::now() - last_update > self.staleness_threshold
        } else {
            true
        }
    }

    // Запрос на восстановление
    pub fn request_recovery(&mut self) {
        self.state = BookState::Recovering;
        self.buffered_increments.clear();
    }

    // Получение лучших цен
    pub fn get_best_bid(&self) -> Option<(f64, f64)> {
        if self.state != BookState::Active {
            return None;
        }
        self.bids.iter()
            .next_back()
            .map(|(price, size)| (price.value(), *size))
    }

    pub fn get_best_ask(&self) -> Option<(f64, f64)> {
        if self.state != BookState::Active {
            return None;
        }
        self.asks.iter()
            .next()
            .map(|(price, size)| (price.value(), *size))
    }

    pub fn get_spread(&self) -> Option<f64> {
        match (self.get_best_ask(), self.get_best_bid()) {
            (Some((ask, _)), Some((bid, _))) => Some(ask - bid),
            _ => None,
        }
    }

    // Статистика
    pub fn get_stats(&self) -> BookStats {
        BookStats {
            symbol: self.symbol.clone(),
            state: self.state,
            bid_levels: self.bids.len(),
            ask_levels: self.asks.len(),
            last_sequence: self.last_sequence,
            buffered_count: self.buffered_increments.len(),
            is_stale: self.is_stale(),
        }
    }
}

#[derive(Debug)]
pub struct BookStats {
    pub symbol: String,
    pub state: BookState,
    pub bid_levels: usize,
    pub ask_levels: usize,
    pub last_sequence: Option<u64>,
    pub buffered_count: usize,
    pub is_stale: bool,
}

// Менеджер множества Order Books
pub struct MultiBookManager {
    books: HashMap<String, OrderBookManager>,
}

impl MultiBookManager {
    pub fn new() -> Self {
        Self {
            books: HashMap::new(),
        }
    }

    pub fn get_or_create(&mut self, symbol: String) -> &mut OrderBookManager {
        self.books.entry(symbol.clone())
            .or_insert_with(|| OrderBookManager::new(symbol))
    }

    pub fn get(&self, symbol: &str) -> Option<&OrderBookManager> {
        self.books.get(symbol)
    }

    pub fn get_mut(&mut self, symbol: &str) -> Option<&mut OrderBookManager> {
        self.books.get_mut(symbol)
    }

    pub fn check_health(&self) -> Vec<BookStats> {
        self.books.values()
            .map(|book| book.get_stats())
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_snapshot_then_increments() {
        let mut manager = OrderBookManager::new("BTCUSD".to_string());

        // Snapshot
        let snapshot = MarketDataSnapshot {
            symbol: "BTCUSD".to_string(),
            entries: vec![
                (MDEntryType::Bid, 100.0, 10.0),
                (MDEntryType::Offer, 101.0, 5.0),
            ],
            sequence_no: Some(1),
        };
        manager.apply_snapshot(snapshot).unwrap();

        assert_eq!(manager.state, BookState::Active);
        assert_eq!(manager.get_best_bid().unwrap().0, 100.0);

        // Increment
        let increment = MDIncrement {
            update_action: MDUpdateAction::New,
            entry_type: MDEntryType::Bid,
            price: 99.0,
            size: 5.0,
            sequence_no: Some(2),
        };
        manager.apply_increment(increment).unwrap();

        assert_eq!(manager.bids.len(), 2);
    }

    #[test]
    fn test_buffering_before_snapshot() {
        let mut manager = OrderBookManager::new("BTCUSD".to_string());

        // Increment приходит до Snapshot
        let increment = MDIncrement {
            update_action: MDUpdateAction::New,
            entry_type: MDEntryType::Bid,
            price: 100.0,
            size: 10.0,
            sequence_no: Some(2),
        };
        manager.apply_increment(increment).unwrap();

        assert_eq!(manager.state, BookState::Uninitialized);
        assert_eq!(manager.buffered_increments.len(), 1);

        // Snapshot применяет buffered increments
        let snapshot = MarketDataSnapshot {
            symbol: "BTCUSD".to_string(),
            entries: vec![],
            sequence_no: Some(1),
        };
        manager.apply_snapshot(snapshot).unwrap();

        assert_eq!(manager.state, BookState::Active);
        assert_eq!(manager.bids.len(), 1);
    }

    #[test]
    fn test_sequence_gap_detection() {
        let mut manager = OrderBookManager::new("BTCUSD".to_string());

        let snapshot = MarketDataSnapshot {
            symbol: "BTCUSD".to_string(),
            entries: vec![],
            sequence_no: Some(1),
        };
        manager.apply_snapshot(snapshot).unwrap();

        // Пропускаем sequence 2, отправляем 3
        let increment = MDIncrement {
            update_action: MDUpdateAction::New,
            entry_type: MDEntryType::Bid,
            price: 100.0,
            size: 10.0,
            sequence_no: Some(3),
        };

        let result = manager.apply_increment(increment);
        assert!(result.is_err());
        assert_eq!(manager.state, BookState::Stale);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Управлять полным жизненным циклом Order Book
- Обрабатывать снапшоты и инкрементальные обновления
- Обнаруживать и обрабатывать рассинхронизацию
- Буферизовать обновления до получения начального снапшота
- Мониторить здоровье Order Books для множества инструментов

Практические навыки:
- Реализация state machine для управления состоянием
- Использование VecDeque для буферизации
- Обработка edge cases и ошибочных ситуаций
- Разработка системы с автоматическим восстановлением
- Создание мониторинга и статистики для production систем
