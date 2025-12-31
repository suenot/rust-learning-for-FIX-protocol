# Глава 29: MarketDataSnapshotFullRefresh

## Цель главы
Научиться обрабатывать полные снимки рыночных данных через сообщения MarketDataSnapshotFullRefresh (MsgType=W), разбирать структуру MDEntries и использовать их для построения состояния рынка.

## Темы для освещения

### 29.1 Структура MarketDataSnapshotFullRefresh
- MsgType=W - идентификатор сообщения
- MDReqID (262) - ссылка на запрос
- Symbol (55) - инструмент
- NoMDEntries (268) - количество записей в снапшоте

### 29.2 Структура MDEntry
- MDEntryType (269): 0=Bid, 1=Offer, 2=Trade
- MDEntryPx (270) - цена
- MDEntrySize (271) - объём
- MDEntryDate (272) и MDEntryTime (273) - временные метки
- MDEntryID (278) - уникальный идентификатор записи
- MDEntryPositionNo (290) - позиция в стакане

### 29.3 Обработка групп повторений
- Парсинг repeating groups в FIX сообщениях
- Десериализация массива MDEntries
- Валидация количества записей
- Обработка опциональных полей

### 29.4 Хранение и индексация данных
- Структуры данных для хранения снапшота
- Индексация по уровням цен
- Сортировка bid/ask сторон
- Эффективное обновление состояния

## Практические задания

1. Реализовать структуру MarketDataSnapshot с полным набором полей
2. Создать парсер для десериализации MDEntries из FIX сообщения
3. Реализовать валидацию полученных данных
4. Создать структуру для хранения снапшота в памяти
5. Реализовать методы доступа к данным по ценовым уровням

## Код для главы

```rust
use std::collections::BTreeMap;
use chrono::{DateTime, Utc};

// Тип MD записи
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum MDEntryType {
    Bid = 0,
    Offer = 1,
    Trade = 2,
}

// Отдельная запись Market Data
#[derive(Debug, Clone)]
pub struct MDEntry {
    pub entry_type: MDEntryType,
    pub price: f64,
    pub size: f64,
    pub entry_id: Option<String>,
    pub position_no: Option<u32>,
    pub entry_time: Option<DateTime<Utc>>,
}

impl MDEntry {
    pub fn new(entry_type: MDEntryType, price: f64, size: f64) -> Self {
        Self {
            entry_type,
            price,
            size,
            entry_id: None,
            position_no: None,
            entry_time: None,
        }
    }

    pub fn with_id(mut self, id: String) -> Self {
        self.entry_id = Some(id);
        self
    }

    pub fn with_position(mut self, position: u32) -> Self {
        self.position_no = Some(position);
        self
    }

    pub fn with_time(mut self, time: DateTime<Utc>) -> Self {
        self.entry_time = Some(time);
        self
    }
}

// Полный снапшот рыночных данных
#[derive(Debug, Clone)]
pub struct MarketDataSnapshot {
    pub md_req_id: String,
    pub symbol: String,
    pub entries: Vec<MDEntry>,
    pub received_at: DateTime<Utc>,
}

impl MarketDataSnapshot {
    pub fn new(md_req_id: String, symbol: String, entries: Vec<MDEntry>) -> Self {
        Self {
            md_req_id,
            symbol,
            entries,
            received_at: Utc::now(),
        }
    }

    pub fn get_bids(&self) -> Vec<&MDEntry> {
        self.entries.iter()
            .filter(|e| e.entry_type == MDEntryType::Bid)
            .collect()
    }

    pub fn get_offers(&self) -> Vec<&MDEntry> {
        self.entries.iter()
            .filter(|e| e.entry_type == MDEntryType::Offer)
            .collect()
    }

    pub fn get_trades(&self) -> Vec<&MDEntry> {
        self.entries.iter()
            .filter(|e| e.entry_type == MDEntryType::Trade)
            .collect()
    }

    pub fn validate(&self) -> Result<(), String> {
        if self.symbol.is_empty() {
            return Err("Symbol cannot be empty".to_string());
        }

        if self.entries.is_empty() {
            return Err("Snapshot must contain at least one entry".to_string());
        }

        for entry in &self.entries {
            if entry.price <= 0.0 {
                return Err(format!("Invalid price: {}", entry.price));
            }
            if entry.size < 0.0 {
                return Err(format!("Invalid size: {}", entry.size));
            }
        }

        Ok(())
    }
}

// Структура для хранения и доступа к данным Order Book
#[derive(Debug)]
pub struct OrderBook {
    pub symbol: String,
    pub bids: BTreeMap<OrderedFloat, f64>,  // price -> size
    pub asks: BTreeMap<OrderedFloat, f64>,  // price -> size
    pub last_update: DateTime<Utc>,
}

// Wrapper для f64 чтобы использовать в BTreeMap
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

impl OrderBook {
    pub fn new(symbol: String) -> Self {
        Self {
            symbol,
            bids: BTreeMap::new(),
            asks: BTreeMap::new(),
            last_update: Utc::now(),
        }
    }

    pub fn apply_snapshot(&mut self, snapshot: MarketDataSnapshot) {
        // Очищаем старые данные
        self.bids.clear();
        self.asks.clear();

        // Заполняем новыми данными
        for entry in snapshot.entries {
            match entry.entry_type {
                MDEntryType::Bid => {
                    self.bids.insert(OrderedFloat::new(entry.price), entry.size);
                }
                MDEntryType::Offer => {
                    self.asks.insert(OrderedFloat::new(entry.price), entry.size);
                }
                MDEntryType::Trade => {
                    // Trades обычно не хранятся в Order Book
                }
            }
        }

        self.last_update = snapshot.received_at;
    }

    pub fn get_best_bid(&self) -> Option<(f64, f64)> {
        self.bids.iter()
            .next_back()  // Максимальная цена для bid
            .map(|(price, size)| (price.value(), *size))
    }

    pub fn get_best_ask(&self) -> Option<(f64, f64)> {
        self.asks.iter()
            .next()  // Минимальная цена для ask
            .map(|(price, size)| (price.value(), *size))
    }

    pub fn get_bid_levels(&self, depth: usize) -> Vec<(f64, f64)> {
        self.bids.iter()
            .rev()
            .take(depth)
            .map(|(price, size)| (price.value(), *size))
            .collect()
    }

    pub fn get_ask_levels(&self, depth: usize) -> Vec<(f64, f64)> {
        self.asks.iter()
            .take(depth)
            .map(|(price, size)| (price.value(), *size))
            .collect()
    }

    pub fn get_spread(&self) -> Option<f64> {
        match (self.get_best_ask(), self.get_best_bid()) {
            (Some((ask, _)), Some((bid, _))) => Some(ask - bid),
            _ => None,
        }
    }

    pub fn get_mid_price(&self) -> Option<f64> {
        match (self.get_best_ask(), self.get_best_bid()) {
            (Some((ask, _)), Some((bid, _))) => Some((ask + bid) / 2.0),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_market_data_snapshot() {
        let entries = vec![
            MDEntry::new(MDEntryType::Bid, 100.0, 10.0),
            MDEntry::new(MDEntryType::Offer, 101.0, 5.0),
        ];

        let snapshot = MarketDataSnapshot::new(
            "MD-001".to_string(),
            "BTCUSD".to_string(),
            entries,
        );

        assert_eq!(snapshot.get_bids().len(), 1);
        assert_eq!(snapshot.get_offers().len(), 1);
        assert!(snapshot.validate().is_ok());
    }

    #[test]
    fn test_order_book() {
        let mut book = OrderBook::new("BTCUSD".to_string());

        let entries = vec![
            MDEntry::new(MDEntryType::Bid, 99.0, 5.0),
            MDEntry::new(MDEntryType::Bid, 100.0, 10.0),
            MDEntry::new(MDEntryType::Offer, 101.0, 5.0),
            MDEntry::new(MDEntryType::Offer, 102.0, 8.0),
        ];

        let snapshot = MarketDataSnapshot::new(
            "MD-001".to_string(),
            "BTCUSD".to_string(),
            entries,
        );

        book.apply_snapshot(snapshot);

        // Проверяем best bid/ask
        let (best_bid_price, best_bid_size) = book.get_best_bid().unwrap();
        assert_eq!(best_bid_price, 100.0);
        assert_eq!(best_bid_size, 10.0);

        let (best_ask_price, best_ask_size) = book.get_best_ask().unwrap();
        assert_eq!(best_ask_price, 101.0);
        assert_eq!(best_ask_size, 5.0);

        // Проверяем спред
        let spread = book.get_spread().unwrap();
        assert_eq!(spread, 1.0);

        // Проверяем mid price
        let mid = book.get_mid_price().unwrap();
        assert_eq!(mid, 100.5);
    }

    #[test]
    fn test_order_book_levels() {
        let mut book = OrderBook::new("BTCUSD".to_string());

        let entries = vec![
            MDEntry::new(MDEntryType::Bid, 98.0, 3.0),
            MDEntry::new(MDEntryType::Bid, 99.0, 5.0),
            MDEntry::new(MDEntryType::Bid, 100.0, 10.0),
            MDEntry::new(MDEntryType::Offer, 101.0, 5.0),
            MDEntry::new(MDEntryType::Offer, 102.0, 8.0),
            MDEntry::new(MDEntryType::Offer, 103.0, 12.0),
        ];

        let snapshot = MarketDataSnapshot::new(
            "MD-001".to_string(),
            "BTCUSD".to_string(),
            entries,
        );

        book.apply_snapshot(snapshot);

        let bid_levels = book.get_bid_levels(2);
        assert_eq!(bid_levels.len(), 2);
        assert_eq!(bid_levels[0].0, 100.0);  // Best bid
        assert_eq!(bid_levels[1].0, 99.0);

        let ask_levels = book.get_ask_levels(2);
        assert_eq!(ask_levels.len(), 2);
        assert_eq!(ask_levels[0].0, 101.0);  // Best ask
        assert_eq!(ask_levels[1].0, 102.0);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Парсить и валидировать сообщения MarketDataSnapshotFullRefresh
- Обрабатывать repeating groups в FIX сообщениях
- Эффективно хранить снапшоты в структурах данных
- Строить Order Book из полученных данных
- Рассчитывать базовые метрики рынка (спред, mid price)

Практические навыки:
- Использование BTreeMap для упорядоченного хранения ценовых уровней
- Реализация wrapper типов для работы с floating point в sorted collections
- Разделение бизнес-логики на слои (data model, storage, access)
- Написание комплексных тестов для проверки корректности обработки данных
