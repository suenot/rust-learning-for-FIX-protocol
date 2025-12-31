# Глава 37: Интерфейс торговой стратегии

## Цель главы
Разработать универсальный интерфейс для торговых стратегий, создать абстракции для взаимодействия с рынком, реализовать систему управления позициями и рисками.

## Темы для освещения

### 37.1 Архитектура торговой стратегии
- Разделение бизнес-логики и инфраструктуры
- Event-driven подход
- State management
- Lifecycle стратегии (initialize, run, shutdown)
- Hot reload стратегий

### 37.2 Market Data интерфейс
- Подписка на данные
- Обработка тиков и Order Book
- Кэширование данных
- Historical data access
- Индикаторы и технический анализ

### 37.3 Execution интерфейс
- Отправка ордеров
- Мониторинг исполнения
- Управление активными ордерами
- Обработка fills и rejections
- Position tracking

### 37.4 Risk Management
- Position sizing
- Stop loss / Take profit
- Maximum exposure limits
- Drawdown protection
- Daily loss limits

## Практические задания

1. Разработать trait Strategy с базовыми методами
2. Реализовать MarketDataFeed интерфейс
3. Создать ExecutionManager для отправки ордеров
4. Реализовать PositionManager
5. Добавить RiskManager с базовыми проверками

## Код для главы

```rust
use std::collections::HashMap;
use async_trait::async_trait;

// Основные типы данных
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

#[derive(Debug, Clone)]
pub struct Tick {
    pub symbol: String,
    pub timestamp: i64,
    pub bid: f64,
    pub ask: f64,
    pub last: Option<f64>,
}

#[derive(Debug, Clone)]
pub struct OrderBook {
    pub symbol: String,
    pub bids: Vec<(f64, f64)>,  // (price, size)
    pub asks: Vec<(f64, f64)>,
    pub timestamp: i64,
}

#[derive(Debug, Clone)]
pub struct Bar {
    pub symbol: String,
    pub timestamp: i64,
    pub open: f64,
    pub high: f64,
    pub low: f64,
    pub close: f64,
    pub volume: f64,
}

#[derive(Debug, Clone)]
pub struct Trade {
    pub symbol: String,
    pub timestamp: i64,
    pub price: f64,
    pub size: f64,
    pub side: Side,
}

// Позиция
#[derive(Debug, Clone)]
pub struct Position {
    pub symbol: String,
    pub side: Side,
    pub quantity: f64,
    pub entry_price: f64,
    pub current_price: f64,
    pub unrealized_pnl: f64,
    pub realized_pnl: f64,
}

impl Position {
    pub fn new(symbol: String, side: Side, quantity: f64, entry_price: f64) -> Self {
        Self {
            symbol,
            side,
            quantity,
            entry_price,
            current_price: entry_price,
            unrealized_pnl: 0.0,
            realized_pnl: 0.0,
        }
    }

    pub fn update_price(&mut self, current_price: f64) {
        self.current_price = current_price;
        self.unrealized_pnl = self.calculate_unrealized_pnl();
    }

    fn calculate_unrealized_pnl(&self) -> f64 {
        match self.side {
            Side::Buy => (self.current_price - self.entry_price) * self.quantity,
            Side::Sell => (self.entry_price - self.current_price) * self.quantity,
        }
    }

    pub fn total_pnl(&self) -> f64 {
        self.realized_pnl + self.unrealized_pnl
    }
}

// Ордер
#[derive(Debug, Clone)]
pub struct Order {
    pub order_id: String,
    pub symbol: String,
    pub side: Side,
    pub price: Option<f64>,  // None for market orders
    pub quantity: f64,
    pub filled_quantity: f64,
    pub status: OrderStatus,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrderStatus {
    Pending,
    New,
    PartiallyFilled,
    Filled,
    Cancelled,
    Rejected,
}

// Сигнал от стратегии
#[derive(Debug, Clone)]
pub enum Signal {
    Buy { symbol: String, quantity: f64, price: Option<f64> },
    Sell { symbol: String, quantity: f64, price: Option<f64> },
    Close { symbol: String },
    DoNothing,
}

// Market Data Feed интерфейс
#[async_trait]
pub trait MarketDataFeed: Send + Sync {
    async fn subscribe(&mut self, symbols: Vec<String>) -> Result<(), String>;
    async fn get_latest_tick(&self, symbol: &str) -> Option<Tick>;
    async fn get_order_book(&self, symbol: &str) -> Option<OrderBook>;
    async fn get_latest_bar(&self, symbol: &str) -> Option<Bar>;
}

// Execution Manager интерфейс
#[async_trait]
pub trait ExecutionManager: Send + Sync {
    async fn submit_order(&mut self, order: Order) -> Result<String, String>;
    async fn cancel_order(&mut self, order_id: &str) -> Result<(), String>;
    async fn get_order_status(&self, order_id: &str) -> Option<OrderStatus>;
    async fn get_active_orders(&self) -> Vec<Order>;
}

// Position Manager
pub struct PositionManager {
    positions: HashMap<String, Position>,
}

impl PositionManager {
    pub fn new() -> Self {
        Self {
            positions: HashMap::new(),
        }
    }

    pub fn open_position(&mut self, symbol: String, side: Side, quantity: f64, price: f64) {
        let position = Position::new(symbol.clone(), side, quantity, price);
        self.positions.insert(symbol, position);
    }

    pub fn close_position(&mut self, symbol: &str) -> Option<Position> {
        self.positions.remove(symbol)
    }

    pub fn update_position_price(&mut self, symbol: &str, price: f64) {
        if let Some(position) = self.positions.get_mut(symbol) {
            position.update_price(price);
        }
    }

    pub fn get_position(&self, symbol: &str) -> Option<&Position> {
        self.positions.get(symbol)
    }

    pub fn has_position(&self, symbol: &str) -> bool {
        self.positions.contains_key(symbol)
    }

    pub fn get_all_positions(&self) -> Vec<&Position> {
        self.positions.values().collect()
    }

    pub fn total_unrealized_pnl(&self) -> f64 {
        self.positions.values()
            .map(|p| p.unrealized_pnl)
            .sum()
    }

    pub fn total_realized_pnl(&self) -> f64 {
        self.positions.values()
            .map(|p| p.realized_pnl)
            .sum()
    }
}

// Risk Manager
pub struct RiskManager {
    max_position_size: f64,
    max_positions: usize,
    max_daily_loss: f64,
    daily_pnl: f64,
}

impl RiskManager {
    pub fn new(max_position_size: f64, max_positions: usize, max_daily_loss: f64) -> Self {
        Self {
            max_position_size,
            max_positions,
            max_daily_loss,
            daily_pnl: 0.0,
        }
    }

    pub fn can_open_position(&self, quantity: f64, current_positions: usize) -> Result<(), String> {
        if quantity > self.max_position_size {
            return Err(format!("Position size {} exceeds max {}", quantity, self.max_position_size));
        }

        if current_positions >= self.max_positions {
            return Err(format!("Max positions {} reached", self.max_positions));
        }

        if self.daily_pnl < -self.max_daily_loss {
            return Err(format!("Daily loss limit {} exceeded", self.max_daily_loss));
        }

        Ok(())
    }

    pub fn update_daily_pnl(&mut self, pnl: f64) {
        self.daily_pnl += pnl;
    }

    pub fn reset_daily(&mut self) {
        self.daily_pnl = 0.0;
    }

    pub fn get_daily_pnl(&self) -> f64 {
        self.daily_pnl
    }
}

// Главный trait для торговой стратегии
#[async_trait]
pub trait Strategy: Send + Sync {
    /// Имя стратегии
    fn name(&self) -> &str;

    /// Инициализация стратегии
    async fn initialize(&mut self) -> Result<(), String> {
        Ok(())
    }

    /// Обработка нового тика
    async fn on_tick(&mut self, tick: &Tick) -> Signal {
        Signal::DoNothing
    }

    /// Обработка обновления Order Book
    async fn on_book_update(&mut self, book: &OrderBook) -> Signal {
        Signal::DoNothing
    }

    /// Обработка нового бара
    async fn on_bar(&mut self, bar: &Bar) -> Signal {
        Signal::DoNothing
    }

    /// Обработка исполнения ордера
    async fn on_order_filled(&mut self, order: &Order) {
        // Default: do nothing
    }

    /// Обработка отклонения ордера
    async fn on_order_rejected(&mut self, order: &Order, reason: &str) {
        // Default: do nothing
    }

    /// Завершение работы стратегии
    async fn shutdown(&mut self) -> Result<(), String> {
        Ok(())
    }
}

// Strategy Context - объединяет все компоненты
pub struct StrategyContext<M, E>
where
    M: MarketDataFeed,
    E: ExecutionManager,
{
    pub market_data: M,
    pub execution: E,
    pub positions: PositionManager,
    pub risk: RiskManager,
}

impl<M, E> StrategyContext<M, E>
where
    M: MarketDataFeed,
    E: ExecutionManager,
{
    pub fn new(market_data: M, execution: E, risk: RiskManager) -> Self {
        Self {
            market_data,
            execution,
            positions: PositionManager::new(),
            risk,
        }
    }

    pub async fn execute_signal(&mut self, signal: Signal) -> Result<(), String> {
        match signal {
            Signal::Buy { symbol, quantity, price } => {
                // Проверка рисков
                let current_positions = self.positions.get_all_positions().len();
                self.risk.can_open_position(quantity, current_positions)?;

                // Отправка ордера
                let order = Order {
                    order_id: format!("ORD-{}", uuid::Uuid::new_v4()),
                    symbol: symbol.clone(),
                    side: Side::Buy,
                    price,
                    quantity,
                    filled_quantity: 0.0,
                    status: OrderStatus::Pending,
                };

                self.execution.submit_order(order).await?;
            }
            Signal::Sell { symbol, quantity, price } => {
                let current_positions = self.positions.get_all_positions().len();
                self.risk.can_open_position(quantity, current_positions)?;

                let order = Order {
                    order_id: format!("ORD-{}", uuid::Uuid::new_v4()),
                    symbol: symbol.clone(),
                    side: Side::Sell,
                    price,
                    quantity,
                    filled_quantity: 0.0,
                    status: OrderStatus::Pending,
                };

                self.execution.submit_order(order).await?;
            }
            Signal::Close { symbol } => {
                if let Some(position) = self.positions.close_position(&symbol) {
                    // Отправляем противоположный ордер для закрытия
                    let opposite_side = match position.side {
                        Side::Buy => Side::Sell,
                        Side::Sell => Side::Buy,
                    };

                    let order = Order {
                        order_id: format!("ORD-{}", uuid::Uuid::new_v4()),
                        symbol: symbol.clone(),
                        side: opposite_side,
                        price: None,  // Market order
                        quantity: position.quantity,
                        filled_quantity: 0.0,
                        status: OrderStatus::Pending,
                    };

                    self.execution.submit_order(order).await?;
                }
            }
            Signal::DoNothing => {}
        }

        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_position_pnl() {
        let mut position = Position::new("BTCUSD".to_string(), Side::Buy, 1.0, 50000.0);

        position.update_price(51000.0);
        assert_eq!(position.unrealized_pnl, 1000.0);

        position.update_price(49000.0);
        assert_eq!(position.unrealized_pnl, -1000.0);
    }

    #[test]
    fn test_position_manager() {
        let mut manager = PositionManager::new();

        manager.open_position("BTCUSD".to_string(), Side::Buy, 1.0, 50000.0);
        assert!(manager.has_position("BTCUSD"));

        manager.update_position_price("BTCUSD", 51000.0);
        assert_eq!(manager.total_unrealized_pnl(), 1000.0);

        let closed = manager.close_position("BTCUSD");
        assert!(closed.is_some());
        assert!(!manager.has_position("BTCUSD"));
    }

    #[test]
    fn test_risk_manager() {
        let manager = RiskManager::new(10.0, 5, 1000.0);

        assert!(manager.can_open_position(5.0, 2).is_ok());
        assert!(manager.can_open_position(15.0, 2).is_err());  // Too large
        assert!(manager.can_open_position(5.0, 5).is_err());   // Too many positions
    }

    #[test]
    fn test_risk_daily_loss() {
        let mut manager = RiskManager::new(10.0, 5, 1000.0);

        manager.update_daily_pnl(-1500.0);
        assert!(manager.can_open_position(5.0, 2).is_err());

        manager.reset_daily();
        assert!(manager.can_open_position(5.0, 2).is_ok());
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Проектировать расширяемые интерфейсы для торговых стратегий
- Разделять бизнес-логику и инфраструктуру
- Управлять позициями и отслеживать P&L
- Реализовать базовый risk management
- Создавать переиспользуемые компоненты

Практические навыки:
- Использование async traits для асинхронных интерфейсов
- Generic programming с trait bounds
- Разработка модульной архитектуры
- Управление состоянием в торговых системах
- Реализация проверок безопасности
