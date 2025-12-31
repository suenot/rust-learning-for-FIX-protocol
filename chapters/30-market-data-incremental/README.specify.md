# Глава 30: MarketDataIncrementalRefresh

## Цель главы
Изучить механизм инкрементальных обновлений рыночных данных через сообщения MarketDataIncrementalRefresh (MsgType=X), научиться применять изменения к существующему Order Book и поддерживать его актуальность.

## Темы для освещения

### 30.1 Структура MarketDataIncrementalRefresh
- MsgType=X - идентификатор сообщения
- MDReqID (262) - ссылка на подписку
- NoMDEntries (268) - количество обновлений
- Отличия от Full Refresh

### 30.2 Типы обновлений MDUpdateAction
- MDUpdateAction (279): 0=New, 1=Change, 2=Delete
- New - добавление нового уровня
- Change - изменение существующего уровня
- Delete - удаление уровня
- Overlay - полная замена (некоторые реализации)

### 30.3 Идентификация записей для обновления
- MDEntryID (278) - уникальный идентификатор
- Комбинация Symbol + MDEntryType + Price
- MDEntryPositionNo (290) - позиция в стакане
- Стратегии поиска записей для обновления

### 30.4 Применение инкрементов к Order Book
- Валидация последовательности обновлений
- Обработка конфликтов и ошибок
- Механизм восстановления при рассинхронизации
- Запрос нового снапшота при необходимости

## Практические задания

1. Реализовать структуру MarketDataIncrementalRefresh
2. Создать обработчик различных типов MDUpdateAction
3. Реализовать применение инкрементов к Order Book
4. Добавить валидацию последовательности обновлений
5. Реализовать механизм обнаружения рассинхронизации

## Код для главы

```rust
use std::collections::{BTreeMap, HashMap};
use chrono::{DateTime, Utc};

// Действие обновления
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MDUpdateAction {
    New = 0,
    Change = 1,
    Delete = 2,
}

// Тип MD записи
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum MDEntryType {
    Bid = 0,
    Offer = 1,
    Trade = 2,
}

// Инкрементальное обновление MD
#[derive(Debug, Clone)]
pub struct MDIncrement {
    pub update_action: MDUpdateAction,
    pub entry_type: MDEntryType,
    pub price: f64,
    pub size: f64,
    pub entry_id: Option<String>,
    pub position_no: Option<u32>,
}

impl MDIncrement {
    pub fn new(
        update_action: MDUpdateAction,
        entry_type: MDEntryType,
        price: f64,
        size: f64,
    ) -> Self {
        Self {
            update_action,
            entry_type,
            price,
            size,
            entry_id: None,
            position_no: None,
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
}

// Сообщение инкрементального обновления
#[derive(Debug, Clone)]
pub struct MarketDataIncrementalRefresh {
    pub md_req_id: Option<String>,
    pub increments: Vec<MDIncrement>,
    pub received_at: DateTime<Utc>,
}

impl MarketDataIncrementalRefresh {
    pub fn new(increments: Vec<MDIncrement>) -> Self {
        Self {
            md_req_id: None,
            increments,
            received_at: Utc::now(),
        }
    }

    pub fn with_req_id(mut self, req_id: String) -> Self {
        self.md_req_id = Some(req_id);
        self
    }
}

// Wrapper для f64 в BTreeMap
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

// Order Book с поддержкой инкрементальных обновлений
#[derive(Debug)]
pub struct IncrementalOrderBook {
    pub symbol: String,
    pub bids: BTreeMap<OrderedFloat, f64>,
    pub asks: BTreeMap<OrderedFloat, f64>,
    pub entry_ids: HashMap<String, (MDEntryType, f64)>,  // id -> (type, price)
    pub last_update: DateTime<Utc>,
    pub update_count: u64,
}

#[derive(Debug)]
pub enum UpdateError {
    InvalidPrice(f64),
    InvalidSize(f64),
    EntryNotFound(String),
    PriceNotFound(f64),
}

impl IncrementalOrderBook {
    pub fn new(symbol: String) -> Self {
        Self {
            symbol,
            bids: BTreeMap::new(),
            asks: BTreeMap::new(),
            entry_ids: HashMap::new(),
            last_update: Utc::now(),
            update_count: 0,
        }
    }

    pub fn apply_increment(&mut self, increment: MDIncrement) -> Result<(), UpdateError> {
        if increment.price <= 0.0 {
            return Err(UpdateError::InvalidPrice(increment.price));
        }

        match increment.update_action {
            MDUpdateAction::New => self.handle_new(increment),
            MDUpdateAction::Change => self.handle_change(increment),
            MDUpdateAction::Delete => self.handle_delete(increment),
        }
    }

    pub fn apply_increments(&mut self, refresh: MarketDataIncrementalRefresh) -> Result<(), UpdateError> {
        for increment in refresh.increments {
            self.apply_increment(increment)?;
        }
        self.last_update = refresh.received_at;
        Ok(())
    }

    fn handle_new(&mut self, increment: MDIncrement) -> Result<(), UpdateError> {
        let price = OrderedFloat::new(increment.price);

        match increment.entry_type {
            MDEntryType::Bid => {
                self.bids.insert(price, increment.size);
            }
            MDEntryType::Offer => {
                self.asks.insert(price, increment.size);
            }
            MDEntryType::Trade => {
                // Trades обычно не добавляются в Order Book
            }
        }

        if let Some(entry_id) = increment.entry_id {
            self.entry_ids.insert(entry_id, (increment.entry_type, increment.price));
        }

        self.update_count += 1;
        Ok(())
    }

    fn handle_change(&mut self, increment: MDIncrement) -> Result<(), UpdateError> {
        // Если есть entry_id, используем его для поиска
        if let Some(entry_id) = &increment.entry_id {
            if let Some((entry_type, old_price)) = self.entry_ids.get(entry_id) {
                // Удаляем старую запись
                let old_price_key = OrderedFloat::new(*old_price);
                match entry_type {
                    MDEntryType::Bid => self.bids.remove(&old_price_key),
                    MDEntryType::Offer => self.asks.remove(&old_price_key),
                    MDEntryType::Trade => None,
                };

                // Добавляем новую
                let new_price_key = OrderedFloat::new(increment.price);
                match increment.entry_type {
                    MDEntryType::Bid => {
                        self.bids.insert(new_price_key, increment.size);
                    }
                    MDEntryType::Offer => {
                        self.asks.insert(new_price_key, increment.size);
                    }
                    MDEntryType::Trade => {}
                }

                // Обновляем mapping
                self.entry_ids.insert(entry_id.clone(), (increment.entry_type, increment.price));
                self.update_count += 1;
                return Ok(());
            } else {
                return Err(UpdateError::EntryNotFound(entry_id.clone()));
            }
        }

        // Иначе используем цену
        let price = OrderedFloat::new(increment.price);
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

        if updated {
            self.update_count += 1;
            Ok(())
        } else {
            Err(UpdateError::PriceNotFound(increment.price))
        }
    }

    fn handle_delete(&mut self, increment: MDIncrement) -> Result<(), UpdateError> {
        // Если есть entry_id, используем его
        if let Some(entry_id) = &increment.entry_id {
            if let Some((entry_type, price)) = self.entry_ids.remove(entry_id) {
                let price_key = OrderedFloat::new(price);
                match entry_type {
                    MDEntryType::Bid => self.bids.remove(&price_key),
                    MDEntryType::Offer => self.asks.remove(&price_key),
                    MDEntryType::Trade => None,
                };
                self.update_count += 1;
                return Ok(());
            } else {
                return Err(UpdateError::EntryNotFound(entry_id.clone()));
            }
        }

        // Иначе используем цену
        let price = OrderedFloat::new(increment.price);
        let deleted = match increment.entry_type {
            MDEntryType::Bid => self.bids.remove(&price).is_some(),
            MDEntryType::Offer => self.asks.remove(&price).is_some(),
            MDEntryType::Trade => false,
        };

        if deleted {
            self.update_count += 1;
            Ok(())
        } else {
            Err(UpdateError::PriceNotFound(increment.price))
        }
    }

    pub fn get_best_bid(&self) -> Option<(f64, f64)> {
        self.bids.iter()
            .next_back()
            .map(|(price, size)| (price.value(), *size))
    }

    pub fn get_best_ask(&self) -> Option<(f64, f64)> {
        self.asks.iter()
            .next()
            .map(|(price, size)| (price.value(), *size))
    }

    pub fn validate_book(&self) -> Result<(), String> {
        // Проверяем, что bid < ask
        if let (Some((bid, _)), Some((ask, _))) = (self.get_best_bid(), self.get_best_ask()) {
            if bid >= ask {
                return Err(format!("Invalid book: bid {} >= ask {}", bid, ask));
            }
        }

        // Проверяем отрицательные размеры
        for (_, size) in self.bids.iter().chain(self.asks.iter()) {
            if *size < 0.0 {
                return Err(format!("Negative size: {}", size));
            }
        }

        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_apply_new_increment() {
        let mut book = IncrementalOrderBook::new("BTCUSD".to_string());

        let increment = MDIncrement::new(MDUpdateAction::New, MDEntryType::Bid, 100.0, 10.0);
        book.apply_increment(increment).unwrap();

        assert_eq!(book.bids.len(), 1);
        let (price, size) = book.get_best_bid().unwrap();
        assert_eq!(price, 100.0);
        assert_eq!(size, 10.0);
    }

    #[test]
    fn test_apply_change_increment() {
        let mut book = IncrementalOrderBook::new("BTCUSD".to_string());

        // Добавляем уровень
        let new_inc = MDIncrement::new(MDUpdateAction::New, MDEntryType::Bid, 100.0, 10.0);
        book.apply_increment(new_inc).unwrap();

        // Изменяем размер
        let change_inc = MDIncrement::new(MDUpdateAction::Change, MDEntryType::Bid, 100.0, 15.0);
        book.apply_increment(change_inc).unwrap();

        let (_, size) = book.get_best_bid().unwrap();
        assert_eq!(size, 15.0);
    }

    #[test]
    fn test_apply_delete_increment() {
        let mut book = IncrementalOrderBook::new("BTCUSD".to_string());

        // Добавляем уровень
        let new_inc = MDIncrement::new(MDUpdateAction::New, MDEntryType::Bid, 100.0, 10.0);
        book.apply_increment(new_inc).unwrap();

        // Удаляем
        let delete_inc = MDIncrement::new(MDUpdateAction::Delete, MDEntryType::Bid, 100.0, 0.0);
        book.apply_increment(delete_inc).unwrap();

        assert_eq!(book.bids.len(), 0);
    }

    #[test]
    fn test_increment_with_entry_id() {
        let mut book = IncrementalOrderBook::new("BTCUSD".to_string());

        // Добавляем с ID
        let new_inc = MDIncrement::new(MDUpdateAction::New, MDEntryType::Bid, 100.0, 10.0)
            .with_id("entry-1".to_string());
        book.apply_increment(new_inc).unwrap();

        // Изменяем цену через ID
        let change_inc = MDIncrement::new(MDUpdateAction::Change, MDEntryType::Bid, 101.0, 15.0)
            .with_id("entry-1".to_string());
        book.apply_increment(change_inc).unwrap();

        // Старой цены больше нет
        assert!(!book.bids.contains_key(&OrderedFloat::new(100.0)));
        // Новая цена есть
        assert!(book.bids.contains_key(&OrderedFloat::new(101.0)));
    }

    #[test]
    fn test_validate_book() {
        let mut book = IncrementalOrderBook::new("BTCUSD".to_string());

        book.apply_increment(MDIncrement::new(MDUpdateAction::New, MDEntryType::Bid, 100.0, 10.0)).unwrap();
        book.apply_increment(MDIncrement::new(MDUpdateAction::New, MDEntryType::Offer, 101.0, 5.0)).unwrap();

        assert!(book.validate_book().is_ok());

        // Создаем невалидную книгу
        book.apply_increment(MDIncrement::new(MDUpdateAction::New, MDEntryType::Bid, 102.0, 10.0)).unwrap();
        assert!(book.validate_book().is_err());
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Обрабатывать инкрементальные обновления Market Data
- Применять различные типы MDUpdateAction к Order Book
- Использовать entry IDs для точной идентификации обновлений
- Валидировать состояние Order Book после обновлений
- Обрабатывать ошибки и конфликты при применении инкрементов

Практические навыки:
- Работа с изменяемым состоянием в Rust
- Использование HashMap для индексации записей по ID
- Обработка ошибок через Result types
- Реализация различных стратегий поиска и обновления данных
- Написание тестов для проверки сложной логики обновлений
