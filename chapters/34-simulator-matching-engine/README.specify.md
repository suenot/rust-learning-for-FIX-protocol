# Глава 34: Matching Engine для симулятора

## Цель главы
Реализовать Matching Engine - ядро симулятора, отвечающее за исполнение ордеров, поддержку различных типов ордеров, алгоритмов матчинга и генерацию execution reports.

## Темы для освещения

### 34.1 Принципы работы Matching Engine
- Price-Time Priority (FIFO)
- Pro-Rata allocation
- Order Book maintenance
- Детерминированность исполнения
- Обработка различных типов ордеров

### 34.2 Типы ордеров
- Market Orders - исполнение по лучшей цене
- Limit Orders - исполнение по указанной цене или лучше
- Stop Orders - активация при достижении цены
- IOC (Immediate or Cancel)
- FOK (Fill or Kill)
- GTC (Good Till Cancel)

### 34.3 Логика матчинга
- Проверка возможности исполнения
- Поиск контрагентов в Order Book
- Расчёт цены исполнения
- Частичное исполнение
- Генерация fills

### 34.4 Execution Reports
- Подтверждение получения ордера (New)
- Частичное исполнение (PartialFill)
- Полное исполнение (Fill)
- Отмена (Cancelled)
- Отклонение (Rejected)

## Практические задания

1. Реализовать базовый Matching Engine с Price-Time Priority
2. Добавить поддержку Market и Limit ордеров
3. Реализовать частичное исполнение
4. Создать генератор Execution Reports
5. Добавить поддержку Stop Orders

## Код для главы

```rust
use std::collections::{BTreeMap, VecDeque};
use std::cmp::Ordering;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

impl Side {
    pub fn opposite(&self) -> Side {
        match self {
            Side::Buy => Side::Sell,
            Side::Sell => Side::Buy,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrderType {
    Market,
    Limit,
    Stop,
    StopLimit,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum TimeInForce {
    GTC,  // Good Till Cancel
    IOC,  // Immediate or Cancel
    FOK,  // Fill or Kill
    DAY,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrderStatus {
    New,
    PartiallyFilled,
    Filled,
    Cancelled,
    Rejected,
    Pending,  // для Stop orders
}

// Ордер в Matching Engine
#[derive(Debug, Clone)]
pub struct Order {
    pub order_id: String,
    pub symbol: String,
    pub side: Side,
    pub order_type: OrderType,
    pub time_in_force: TimeInForce,
    pub price: Option<f64>,      // None для Market orders
    pub stop_price: Option<f64>, // для Stop orders
    pub quantity: f64,
    pub filled_quantity: f64,
    pub status: OrderStatus,
    pub timestamp: i64,
}

impl Order {
    pub fn new_limit(order_id: String, symbol: String, side: Side, price: f64, quantity: f64) -> Self {
        Self {
            order_id,
            symbol,
            side,
            order_type: OrderType::Limit,
            time_in_force: TimeInForce::GTC,
            price: Some(price),
            stop_price: None,
            quantity,
            filled_quantity: 0.0,
            status: OrderStatus::New,
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    pub fn new_market(order_id: String, symbol: String, side: Side, quantity: f64) -> Self {
        Self {
            order_id,
            symbol,
            side,
            order_type: OrderType::Market,
            time_in_force: TimeInForce::IOC,
            price: None,
            stop_price: None,
            quantity,
            filled_quantity: 0.0,
            status: OrderStatus::New,
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    pub fn remaining_quantity(&self) -> f64 {
        self.quantity - self.filled_quantity
    }

    pub fn is_active(&self) -> bool {
        matches!(self.status, OrderStatus::New | OrderStatus::PartiallyFilled)
    }
}

// Fill (исполнение)
#[derive(Debug, Clone)]
pub struct Fill {
    pub order_id: String,
    pub symbol: String,
    pub side: Side,
    pub fill_price: f64,
    pub fill_quantity: f64,
    pub timestamp: i64,
}

// Execution Report
#[derive(Debug, Clone)]
pub struct ExecutionReport {
    pub order_id: String,
    pub exec_id: String,
    pub order_status: OrderStatus,
    pub side: Side,
    pub symbol: String,
    pub price: Option<f64>,
    pub quantity: f64,
    pub filled_quantity: f64,
    pub avg_price: Option<f64>,
    pub last_fill: Option<Fill>,
    pub reject_reason: Option<String>,
    pub timestamp: i64,
}

// Price Level в Order Book
#[derive(Debug)]
struct PriceLevel {
    price: f64,
    orders: VecDeque<Order>,
    total_quantity: f64,
}

impl PriceLevel {
    fn new(price: f64) -> Self {
        Self {
            price,
            orders: VecDeque::new(),
            total_quantity: 0.0,
        }
    }

    fn add_order(&mut self, order: Order) {
        self.total_quantity += order.remaining_quantity();
        self.orders.push_back(order);
    }

    fn remove_order(&mut self, order_id: &str) -> Option<Order> {
        if let Some(pos) = self.orders.iter().position(|o| o.order_id == order_id) {
            let order = self.orders.remove(pos)?;
            self.total_quantity -= order.remaining_quantity();
            Some(order)
        } else {
            None
        }
    }

    fn is_empty(&self) -> bool {
        self.orders.is_empty()
    }
}

#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
struct OrderedFloat(f64);

impl OrderedFloat {
    fn new(value: f64) -> Self {
        Self(value)
    }

    fn value(&self) -> f64 {
        self.0
    }
}

impl Eq for OrderedFloat {}

impl Ord for OrderedFloat {
    fn cmp(&self, other: &Self) -> Ordering {
        self.partial_cmp(other).unwrap_or(Ordering::Equal)
    }
}

// Matching Engine
pub struct MatchingEngine {
    symbol: String,
    // Bids отсортированы по убыванию цены (лучшие первыми)
    bids: BTreeMap<OrderedFloat, PriceLevel>,
    // Asks отсортированы по возрастанию цены (лучшие первыми)
    asks: BTreeMap<OrderedFloat, PriceLevel>,
    exec_id_counter: u64,
}

impl MatchingEngine {
    pub fn new(symbol: String) -> Self {
        Self {
            symbol,
            bids: BTreeMap::new(),
            asks: BTreeMap::new(),
            exec_id_counter: 0,
        }
    }

    // Главная функция обработки ордера
    pub fn submit_order(&mut self, order: Order) -> Vec<ExecutionReport> {
        let mut reports = Vec::new();

        // Валидация
        if order.symbol != self.symbol {
            return vec![self.create_rejection(order, "Symbol mismatch")];
        }

        match order.order_type {
            OrderType::Market => {
                reports.extend(self.process_market_order(order));
            }
            OrderType::Limit => {
                reports.extend(self.process_limit_order(order));
            }
            _ => {
                reports.push(self.create_rejection(order, "Order type not supported"));
            }
        }

        reports
    }

    fn process_market_order(&mut self, mut order: Order) -> Vec<ExecutionReport> {
        let mut reports = Vec::new();

        // New order ack
        reports.push(self.create_ack(&order));

        // Пытаемся исполнить против противоположной стороны
        let fills = self.match_order(&mut order);

        for fill in fills {
            reports.push(self.create_fill_report(&order, fill));
        }

        // Market orders с IOC не добавляются в книгу
        if order.remaining_quantity() > 0.0 {
            if order.time_in_force == TimeInForce::IOC {
                order.status = OrderStatus::Cancelled;
                reports.push(self.create_cancelled(&order, "IOC unfilled portion"));
            }
        }

        reports
    }

    fn process_limit_order(&mut self, mut order: Order) -> Vec<ExecutionReport> {
        let mut reports = Vec::new();

        // New order ack
        reports.push(self.create_ack(&order));

        // Проверяем FOK
        if order.time_in_force == TimeInForce::FOK {
            let can_fill = self.can_fill_completely(&order);
            if !can_fill {
                order.status = OrderStatus::Cancelled;
                return vec![self.create_cancelled(&order, "FOK cannot be filled completely")];
            }
        }

        // Пытаемся исполнить
        let fills = self.match_order(&mut order);

        for fill in fills {
            reports.push(self.create_fill_report(&order, fill));
        }

        // Добавляем остаток в книгу (если GTC)
        if order.remaining_quantity() > 0.0 && order.time_in_force == TimeInForce::GTC {
            self.add_to_book(order);
        } else if order.remaining_quantity() > 0.0 && order.time_in_force == TimeInForce::IOC {
            order.status = OrderStatus::Cancelled;
            reports.push(self.create_cancelled(&order, "IOC unfilled portion"));
        }

        reports
    }

    fn match_order(&mut self, order: &mut Order) -> Vec<Fill> {
        let mut fills = Vec::new();

        let opposite_book = match order.side {
            Side::Buy => &mut self.asks,
            Side::Sell => &mut self.bids,
        };

        // Итерируем по ценовым уровням
        let mut levels_to_remove = Vec::new();

        for (price_key, level) in opposite_book.iter_mut() {
            // Проверяем, можем ли матчить на этом уровне
            if !self.can_match_at_price(order, level.price) {
                break;
            }

            // Матчим с ордерами на этом уровне
            while let Some(resting_order) = level.orders.front_mut() {
                if order.remaining_quantity() <= 0.0 {
                    break;
                }

                let match_quantity = order.remaining_quantity().min(resting_order.remaining_quantity());
                let match_price = level.price;

                // Создаем fill
                fills.push(Fill {
                    order_id: order.order_id.clone(),
                    symbol: order.symbol.clone(),
                    side: order.side,
                    fill_price: match_price,
                    fill_quantity: match_quantity,
                    timestamp: chrono::Utc::now().timestamp_millis(),
                });

                // Обновляем количества
                order.filled_quantity += match_quantity;
                resting_order.filled_quantity += match_quantity;

                level.total_quantity -= match_quantity;

                // Обновляем статусы
                if resting_order.remaining_quantity() <= 0.0 {
                    resting_order.status = OrderStatus::Filled;
                    level.orders.pop_front();
                } else {
                    resting_order.status = OrderStatus::PartiallyFilled;
                }

                if order.remaining_quantity() <= 0.0 {
                    order.status = OrderStatus::Filled;
                } else {
                    order.status = OrderStatus::PartiallyFilled;
                }
            }

            if level.is_empty() {
                levels_to_remove.push(*price_key);
            }

            if order.remaining_quantity() <= 0.0 {
                break;
            }
        }

        // Удаляем пустые уровни
        for price_key in levels_to_remove {
            opposite_book.remove(&price_key);
        }

        fills
    }

    fn can_match_at_price(&self, order: &Order, resting_price: f64) -> bool {
        match order.side {
            Side::Buy => {
                // Buy может матчить если limit price >= resting ask
                if let Some(limit_price) = order.price {
                    limit_price >= resting_price
                } else {
                    // Market order матчит на любой цене
                    true
                }
            }
            Side::Sell => {
                // Sell может матчить если limit price <= resting bid
                if let Some(limit_price) = order.price {
                    limit_price <= resting_price
                } else {
                    true
                }
            }
        }
    }

    fn can_fill_completely(&self, order: &Order) -> bool {
        let opposite_book = match order.side {
            Side::Buy => &self.asks,
            Side::Sell => &self.bids,
        };

        let mut available_quantity = 0.0;

        for (_, level) in opposite_book.iter() {
            if !self.can_match_at_price(order, level.price) {
                break;
            }
            available_quantity += level.total_quantity;

            if available_quantity >= order.quantity {
                return true;
            }
        }

        false
    }

    fn add_to_book(&mut self, order: Order) {
        let price = order.price.expect("Limit order must have price");
        let price_key = OrderedFloat::new(price);

        let book = match order.side {
            Side::Buy => &mut self.bids,
            Side::Sell => &mut self.asks,
        };

        book.entry(price_key)
            .or_insert_with(|| PriceLevel::new(price))
            .add_order(order);
    }

    pub fn cancel_order(&mut self, order_id: &str, side: Side) -> Option<ExecutionReport> {
        let book = match side {
            Side::Buy => &mut self.bids,
            Side::Sell => &mut self.asks,
        };

        for (_, level) in book.iter_mut() {
            if let Some(mut order) = level.remove_order(order_id) {
                order.status = OrderStatus::Cancelled;
                return Some(self.create_cancelled(&order, "User requested"));
            }
        }

        None
    }

    // Генерация Execution Reports
    fn create_ack(&mut self, order: &Order) -> ExecutionReport {
        ExecutionReport {
            order_id: order.order_id.clone(),
            exec_id: self.next_exec_id(),
            order_status: OrderStatus::New,
            side: order.side,
            symbol: order.symbol.clone(),
            price: order.price,
            quantity: order.quantity,
            filled_quantity: 0.0,
            avg_price: None,
            last_fill: None,
            reject_reason: None,
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    fn create_fill_report(&mut self, order: &Order, fill: Fill) -> ExecutionReport {
        let avg_price = if order.filled_quantity > 0.0 {
            Some(fill.fill_price)  // Упрощенно
        } else {
            None
        };

        ExecutionReport {
            order_id: order.order_id.clone(),
            exec_id: self.next_exec_id(),
            order_status: order.status,
            side: order.side,
            symbol: order.symbol.clone(),
            price: order.price,
            quantity: order.quantity,
            filled_quantity: order.filled_quantity,
            avg_price,
            last_fill: Some(fill),
            reject_reason: None,
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    fn create_cancelled(&mut self, order: &Order, reason: &str) -> ExecutionReport {
        ExecutionReport {
            order_id: order.order_id.clone(),
            exec_id: self.next_exec_id(),
            order_status: OrderStatus::Cancelled,
            side: order.side,
            symbol: order.symbol.clone(),
            price: order.price,
            quantity: order.quantity,
            filled_quantity: order.filled_quantity,
            avg_price: None,
            last_fill: None,
            reject_reason: Some(reason.to_string()),
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    fn create_rejection(&mut self, order: Order, reason: &str) -> ExecutionReport {
        ExecutionReport {
            order_id: order.order_id,
            exec_id: self.next_exec_id(),
            order_status: OrderStatus::Rejected,
            side: order.side,
            symbol: order.symbol,
            price: order.price,
            quantity: order.quantity,
            filled_quantity: 0.0,
            avg_price: None,
            last_fill: None,
            reject_reason: Some(reason.to_string()),
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    fn next_exec_id(&mut self) -> String {
        self.exec_id_counter += 1;
        format!("EXEC-{}", self.exec_id_counter)
    }

    pub fn get_best_bid(&self) -> Option<f64> {
        self.bids.iter().next_back().map(|(k, _)| k.value())
    }

    pub fn get_best_ask(&self) -> Option<f64> {
        self.asks.iter().next().map(|(k, _)| k.value())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_limit_order_matching() {
        let mut engine = MatchingEngine::new("BTCUSD".to_string());

        // Добавляем resting limit sell
        let sell_order = Order::new_limit("SELL-1".to_string(), "BTCUSD".to_string(), Side::Sell, 101.0, 1.0);
        engine.submit_order(sell_order);

        // Aggressive buy должен заматчиться
        let buy_order = Order::new_limit("BUY-1".to_string(), "BTCUSD".to_string(), Side::Buy, 101.0, 1.0);
        let reports = engine.submit_order(buy_order);

        // Ack + Fill
        assert_eq!(reports.len(), 2);
        assert_eq!(reports[1].order_status, OrderStatus::Filled);
        assert_eq!(reports[1].filled_quantity, 1.0);
    }

    #[test]
    fn test_market_order() {
        let mut engine = MatchingEngine::new("BTCUSD".to_string());

        // Resting sell
        let sell_order = Order::new_limit("SELL-1".to_string(), "BTCUSD".to_string(), Side::Sell, 100.0, 1.0);
        engine.submit_order(sell_order);

        // Market buy
        let buy_order = Order::new_market("BUY-1".to_string(), "BTCUSD".to_string(), Side::Buy, 1.0);
        let reports = engine.submit_order(buy_order);

        assert_eq!(reports.len(), 2);
        assert_eq!(reports[1].order_status, OrderStatus::Filled);
        assert_eq!(reports[1].last_fill.as_ref().unwrap().fill_price, 100.0);
    }

    #[test]
    fn test_partial_fill() {
        let mut engine = MatchingEngine::new("BTCUSD".to_string());

        // Resting sell 0.5
        let sell_order = Order::new_limit("SELL-1".to_string(), "BTCUSD".to_string(), Side::Sell, 100.0, 0.5);
        engine.submit_order(sell_order);

        // Buy 1.0 - только 0.5 может исполниться
        let buy_order = Order::new_limit("BUY-1".to_string(), "BTCUSD".to_string(), Side::Buy, 100.0, 1.0);
        let reports = engine.submit_order(buy_order);

        assert_eq!(reports.len(), 2);
        assert_eq!(reports[1].order_status, OrderStatus::PartiallyFilled);
        assert_eq!(reports[1].filled_quantity, 0.5);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать Matching Engine с Price-Time Priority
- Обрабатывать Market и Limit ордера
- Генерировать корректные Execution Reports
- Поддерживать различные Time In Force опции
- Управлять Order Book с эффективными структурами данных

Практические навыки:
- Использование BTreeMap для sorted price levels
- Реализация алгоритмов матчинга
- Работа с мутабельным состоянием
- Генерация уникальных ID
- Написание unit tests для финансовой логики
