# Глава 61: Paper Trading режим

## Цель главы
Научиться реализовывать paper trading (симуляционный торговый) режим для тестирования торговых стратегий в условиях, максимально приближенных к реальным, но без использования настоящих денег. Освоить техники эмуляции FIX протокола, интеграции с живыми market data и реалистичного моделирования исполнения.

## Темы для освещения

### 61.1 Концепции paper trading
- Paper trading vs backtesting vs live trading
- Использование реальных market data
- Симуляция order execution
- Risk-free testing среда

### 61.2 Архитектура paper trading системы
- Unified interface для paper/live trading
- Virtual portfolio management
- Simulated FIX gateway
- Real-time market data integration

### 61.3 Реалистичное моделирование исполнения
- Market microstructure simulation
- Order book modeling
- Slippage estimation
- Latency modeling
- Partial fills и rejections

### 61.4 Integration с реальными market data feeds
- Live market data subscription
- FIX MarketDataRequest
- Streaming quotes и trades
- Order book updates

### 61.5 Переключение между режимами
- Strategy mode abstraction (paper/live)
- Configuration management
- Seamless mode switching
- Testing workflow

### 61.6 Мониторинг и анализ
- Real-time performance tracking
- Paper vs live comparison
- Strategy validation
- Risk monitoring

## Практические задания

1. **Реализовать paper trading engine**
   - Virtual portfolio manager
   - Simulated order matching
   - Real-time market data integration
   - Order lifecycle simulation

2. **Создать unified trading interface**
   - Trait abstraction для trading modes
   - Paper trading implementation
   - Live trading implementation
   - Mode-agnostic strategy code

3. **Реализовать realistic order simulation**
   - Market impact modeling
   - Queue position simulation
   - Slippage calculation
   - Rejection scenarios

4. **Интегрировать с live market data**
   - FIX market data feed
   - WebSocket feeds integration
   - Order book maintenance
   - Tick processing

5. **Создать monitoring dashboard**
   - Real-time PnL tracking
   - Position visualization
   - Order flow analysis
   - Performance metrics

## Код для главы

```rust
use chrono::{DateTime, Utc};
use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;

/// Trading mode abstraction
#[async_trait::async_trait]
pub trait TradingMode: Send + Sync {
    async fn submit_order(&self, order: NewOrder) -> Result<String, String>;
    async fn cancel_order(&self, order_id: &str) -> Result<(), String>;
    async fn get_positions(&self) -> Result<HashMap<String, Position>, String>;
    async fn get_order_status(&self, order_id: &str) -> Result<OrderStatus, String>;
    fn mode_name(&self) -> &str;
}

/// New order request
#[derive(Debug, Clone)]
pub struct NewOrder {
    pub symbol: String,
    pub side: OrderSide,
    pub order_type: OrderType,
    pub quantity: f64,
    pub price: Option<f64>,
    pub time_in_force: TimeInForce,
}

#[derive(Debug, Clone, PartialEq)]
pub enum OrderSide {
    Buy,
    Sell,
}

#[derive(Debug, Clone)]
pub enum OrderType {
    Market,
    Limit,
    Stop,
    StopLimit,
}

#[derive(Debug, Clone)]
pub enum TimeInForce {
    Day,
    GTC,
    IOC,
    FOK,
}

#[derive(Debug, Clone)]
pub struct Position {
    pub symbol: String,
    pub quantity: f64,
    pub avg_price: f64,
    pub market_value: f64,
    pub unrealized_pnl: f64,
}

#[derive(Debug, Clone, PartialEq)]
pub enum OrderStatus {
    New,
    PartiallyFilled,
    Filled,
    Cancelled,
    Rejected,
    PendingCancel,
}

/// Market data snapshot
#[derive(Debug, Clone)]
pub struct MarketSnapshot {
    pub timestamp: DateTime<Utc>,
    pub symbol: String,
    pub bid: f64,
    pub ask: f64,
    pub last: f64,
    pub bid_size: f64,
    pub ask_size: f64,
}

/// Paper trading configuration
#[derive(Debug, Clone)]
pub struct PaperTradingConfig {
    pub initial_capital: f64,
    pub commission_rate: f64,
    pub slippage_bps: f64,
    pub min_latency_ms: u64,
    pub max_latency_ms: u64,
    pub fill_probability: f64,
    pub partial_fill_probability: f64,
}

impl Default for PaperTradingConfig {
    fn default() -> Self {
        Self {
            initial_capital: 100_000.0,
            commission_rate: 0.01,
            slippage_bps: 5.0,
            min_latency_ms: 5,
            max_latency_ms: 50,
            fill_probability: 0.95,
            partial_fill_probability: 0.1,
        }
    }
}

/// Virtual order in paper trading
#[derive(Debug, Clone)]
struct VirtualOrder {
    order_id: String,
    order: NewOrder,
    submitted_at: DateTime<Utc>,
    status: OrderStatus,
    filled_qty: f64,
    avg_fill_price: f64,
    remaining_qty: f64,
}

/// Paper trading mode implementation
pub struct PaperTradingMode {
    config: PaperTradingConfig,
    cash: Arc<RwLock<f64>>,
    positions: Arc<RwLock<HashMap<String, Position>>>,
    orders: Arc<RwLock<HashMap<String, VirtualOrder>>>,
    market_data: Arc<RwLock<HashMap<String, MarketSnapshot>>>,
    execution_callbacks: Arc<RwLock<Vec<Box<dyn Fn(ExecutionReport) + Send + Sync>>>>,
}

impl PaperTradingMode {
    pub fn new(config: PaperTradingConfig) -> Self {
        let cash = config.initial_capital;

        Self {
            config,
            cash: Arc::new(RwLock::new(cash)),
            positions: Arc::new(RwLock::new(HashMap::new())),
            orders: Arc::new(RwLock::new(HashMap::new())),
            market_data: Arc::new(RwLock::new(HashMap::new())),
            execution_callbacks: Arc::new(RwLock::new(Vec::new())),
        }
    }

    /// Update market data (called by market data feed)
    pub async fn update_market_data(&self, snapshot: MarketSnapshot) {
        let mut data = self.market_data.write().await;
        data.insert(snapshot.symbol.clone(), snapshot.clone());

        // Trigger order matching for pending orders
        drop(data);
        self.process_pending_orders().await;
    }

    /// Register execution callback
    pub async fn on_execution<F>(&self, callback: F)
    where
        F: Fn(ExecutionReport) + Send + Sync + 'static,
    {
        let mut callbacks = self.execution_callbacks.write().await;
        callbacks.push(Box::new(callback));
    }

    /// Process pending orders against current market
    async fn process_pending_orders(&self) {
        let orders_snapshot = {
            let orders = self.orders.read().await;
            orders.clone()
        };

        for (order_id, virtual_order) in orders_snapshot {
            if virtual_order.status == OrderStatus::New
                || virtual_order.status == OrderStatus::PartiallyFilled
            {
                self.try_fill_order(&order_id).await.ok();
            }
        }
    }

    /// Attempt to fill an order
    async fn try_fill_order(&self, order_id: &str) -> Result<(), String> {
        let virtual_order = {
            let orders = self.orders.read().await;
            orders.get(order_id).cloned()
        };

        let virtual_order = match virtual_order {
            Some(o) => o,
            None => return Err("Order not found".to_string()),
        };

        // Get current market data
        let market_snapshot = {
            let data = self.market_data.read().await;
            data.get(&virtual_order.order.symbol).cloned()
        };

        let market = match market_snapshot {
            Some(m) => m,
            None => return Ok(()), // No market data yet
        };

        // Simulate latency
        let latency = rand::random::<u64>()
            % (self.config.max_latency_ms - self.config.min_latency_ms)
            + self.config.min_latency_ms;

        tokio::time::sleep(tokio::time::Duration::from_millis(latency)).await;

        // Determine if order should fill
        if rand::random::<f64>() > self.config.fill_probability {
            return Ok(()); // Order doesn't fill this time
        }

        // Calculate fill price with slippage
        let fill_price = self.calculate_fill_price(&virtual_order.order, &market);

        // Check if limit order can be filled
        if let OrderType::Limit = virtual_order.order.order_type {
            let limit_price = virtual_order.order.price.unwrap();
            match virtual_order.order.side {
                OrderSide::Buy if fill_price > limit_price => return Ok(()),
                OrderSide::Sell if fill_price < limit_price => return Ok(()),
                _ => {}
            }
        }

        // Determine fill quantity (partial or full)
        let fill_qty = if rand::random::<f64>() < self.config.partial_fill_probability {
            virtual_order.remaining_qty * (0.3 + rand::random::<f64>() * 0.7)
        } else {
            virtual_order.remaining_qty
        };

        // Check sufficient capital
        if virtual_order.order.side == OrderSide::Buy {
            let required = fill_qty * fill_price;
            let cash = self.cash.read().await;
            if *cash < required {
                self.reject_order(order_id, "Insufficient capital").await?;
                return Ok(());
            }
        }

        // Execute fill
        self.execute_fill(order_id, fill_qty, fill_price).await?;

        Ok(())
    }

    fn calculate_fill_price(&self, order: &NewOrder, market: &MarketSnapshot) -> f64 {
        let slippage_factor = self.config.slippage_bps / 10000.0;

        match (&order.order_type, &order.side) {
            (OrderType::Market, OrderSide::Buy) => market.ask * (1.0 + slippage_factor),
            (OrderType::Market, OrderSide::Sell) => market.bid * (1.0 - slippage_factor),
            (OrderType::Limit, OrderSide::Buy) => {
                market.ask.min(order.price.unwrap()) * (1.0 + slippage_factor * 0.5)
            }
            (OrderType::Limit, OrderSide::Sell) => {
                market.bid.max(order.price.unwrap()) * (1.0 - slippage_factor * 0.5)
            }
            _ => market.last,
        }
    }

    async fn execute_fill(
        &self,
        order_id: &str,
        fill_qty: f64,
        fill_price: f64,
    ) -> Result<(), String> {
        let mut orders = self.orders.write().await;
        let order = orders.get_mut(order_id).ok_or("Order not found")?;

        let commission = fill_qty * self.config.commission_rate;

        // Update cash
        {
            let mut cash = self.cash.write().await;
            match order.order.side {
                OrderSide::Buy => {
                    *cash -= fill_qty * fill_price + commission;
                }
                OrderSide::Sell => {
                    *cash += fill_qty * fill_price - commission;
                }
            }
        }

        // Update position
        {
            let mut positions = self.positions.write().await;
            let position = positions
                .entry(order.order.symbol.clone())
                .or_insert(Position {
                    symbol: order.order.symbol.clone(),
                    quantity: 0.0,
                    avg_price: 0.0,
                    market_value: 0.0,
                    unrealized_pnl: 0.0,
                });

            let old_qty = position.quantity;
            let old_avg = position.avg_price;

            match order.order.side {
                OrderSide::Buy => {
                    position.quantity += fill_qty;
                    position.avg_price =
                        (old_qty * old_avg + fill_qty * fill_price) / position.quantity;
                }
                OrderSide::Sell => {
                    position.quantity -= fill_qty;
                    if position.quantity.abs() < 0.001 {
                        position.avg_price = 0.0;
                    }
                }
            }

            position.market_value = position.quantity * fill_price;
            position.unrealized_pnl = position.quantity * (fill_price - position.avg_price);
        }

        // Update order
        let total_filled = order.filled_qty + fill_qty;
        order.filled_qty = total_filled;
        order.avg_fill_price =
            (order.avg_fill_price * (total_filled - fill_qty) + fill_price * fill_qty)
                / total_filled;
        order.remaining_qty -= fill_qty;

        let new_status = if order.remaining_qty < 0.001 {
            OrderStatus::Filled
        } else {
            OrderStatus::PartiallyFilled
        };
        order.status = new_status.clone();

        // Create execution report
        let exec_report = ExecutionReport {
            order_id: order_id.to_string(),
            symbol: order.order.symbol.clone(),
            side: order.order.side.clone(),
            fill_qty,
            fill_price,
            leaves_qty: order.remaining_qty,
            cum_qty: order.filled_qty,
            avg_price: order.avg_fill_price,
            status: new_status,
            timestamp: Utc::now(),
        };

        // Trigger callbacks
        drop(orders);
        self.notify_execution(exec_report).await;

        Ok(())
    }

    async fn reject_order(&self, order_id: &str, reason: &str) -> Result<(), String> {
        let mut orders = self.orders.write().await;
        let order = orders.get_mut(order_id).ok_or("Order not found")?;
        order.status = OrderStatus::Rejected;

        let exec_report = ExecutionReport {
            order_id: order_id.to_string(),
            symbol: order.order.symbol.clone(),
            side: order.order.side.clone(),
            fill_qty: 0.0,
            fill_price: 0.0,
            leaves_qty: 0.0,
            cum_qty: order.filled_qty,
            avg_price: order.avg_fill_price,
            status: OrderStatus::Rejected,
            timestamp: Utc::now(),
        };

        drop(orders);
        self.notify_execution(exec_report).await;

        Ok(())
    }

    async fn notify_execution(&self, report: ExecutionReport) {
        let callbacks = self.execution_callbacks.read().await;
        for callback in callbacks.iter() {
            callback(report.clone());
        }
    }

    pub async fn get_account_summary(&self) -> AccountSummary {
        let cash = *self.cash.read().await;
        let positions = self.positions.read().await;
        let market_data = self.market_data.read().await;

        let mut total_value = cash;
        let mut unrealized_pnl = 0.0;

        for position in positions.values() {
            if let Some(market) = market_data.get(&position.symbol) {
                let market_price = if position.quantity > 0.0 {
                    market.bid
                } else {
                    market.ask
                };
                let value = position.quantity * market_price;
                total_value += value;
                unrealized_pnl += position.quantity * (market_price - position.avg_price);
            }
        }

        AccountSummary {
            cash,
            total_value,
            unrealized_pnl,
            buying_power: cash,
        }
    }
}

#[async_trait::async_trait]
impl TradingMode for PaperTradingMode {
    async fn submit_order(&self, order: NewOrder) -> Result<String, String> {
        let order_id = format!("PAPER_{}", uuid::Uuid::new_v4());

        let virtual_order = VirtualOrder {
            order_id: order_id.clone(),
            order: order.clone(),
            submitted_at: Utc::now(),
            status: OrderStatus::New,
            filled_qty: 0.0,
            avg_fill_price: 0.0,
            remaining_qty: order.quantity,
        };

        {
            let mut orders = self.orders.write().await;
            orders.insert(order_id.clone(), virtual_order);
        }

        // Try to fill immediately
        self.try_fill_order(&order_id).await.ok();

        Ok(order_id)
    }

    async fn cancel_order(&self, order_id: &str) -> Result<(), String> {
        let mut orders = self.orders.write().await;
        let order = orders.get_mut(order_id).ok_or("Order not found")?;

        if order.status != OrderStatus::New && order.status != OrderStatus::PartiallyFilled {
            return Err("Order cannot be cancelled".to_string());
        }

        order.status = OrderStatus::Cancelled;
        Ok(())
    }

    async fn get_positions(&self) -> Result<HashMap<String, Position>, String> {
        let positions = self.positions.read().await;
        Ok(positions.clone())
    }

    async fn get_order_status(&self, order_id: &str) -> Result<OrderStatus, String> {
        let orders = self.orders.read().await;
        orders
            .get(order_id)
            .map(|o| o.status.clone())
            .ok_or_else(|| "Order not found".to_string())
    }

    fn mode_name(&self) -> &str {
        "Paper Trading"
    }
}

#[derive(Debug, Clone)]
pub struct ExecutionReport {
    pub order_id: String,
    pub symbol: String,
    pub side: OrderSide,
    pub fill_qty: f64,
    pub fill_price: f64,
    pub leaves_qty: f64,
    pub cum_qty: f64,
    pub avg_price: f64,
    pub status: OrderStatus,
    pub timestamp: DateTime<Utc>,
}

#[derive(Debug, Clone)]
pub struct AccountSummary {
    pub cash: f64,
    pub total_value: f64,
    pub unrealized_pnl: f64,
    pub buying_power: f64,
}

/// Strategy that works with any trading mode
pub struct UnifiedStrategy<T: TradingMode> {
    trading_mode: Arc<T>,
    name: String,
}

impl<T: TradingMode> UnifiedStrategy<T> {
    pub fn new(trading_mode: Arc<T>, name: String) -> Self {
        Self {
            trading_mode,
            name,
        }
    }

    pub async fn execute_signal(&self, signal: TradingSignal) -> Result<String, String> {
        println!(
            "[{}] Executing signal in {} mode: {:?}",
            self.name,
            self.trading_mode.mode_name(),
            signal
        );

        let order = NewOrder {
            symbol: signal.symbol,
            side: signal.side,
            order_type: OrderType::Market,
            quantity: signal.quantity,
            price: None,
            time_in_force: TimeInForce::Day,
        };

        self.trading_mode.submit_order(order).await
    }
}

#[derive(Debug)]
pub struct TradingSignal {
    pub symbol: String,
    pub side: OrderSide,
    pub quantity: f64,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_paper_trading() {
        let config = PaperTradingConfig::default();
        let paper_mode = Arc::new(PaperTradingMode::new(config));

        // Update market data
        paper_mode
            .update_market_data(MarketSnapshot {
                timestamp: Utc::now(),
                symbol: "AAPL".to_string(),
                bid: 150.0,
                ask: 150.1,
                last: 150.05,
                bid_size: 100.0,
                ask_size: 100.0,
            })
            .await;

        // Submit order
        let order_id = paper_mode
            .submit_order(NewOrder {
                symbol: "AAPL".to_string(),
                side: OrderSide::Buy,
                order_type: OrderType::Market,
                quantity: 10.0,
                price: None,
                time_in_force: TimeInForce::Day,
            })
            .await
            .unwrap();

        // Wait for fill
        tokio::time::sleep(tokio::time::Duration::from_millis(100)).await;

        let status = paper_mode.get_order_status(&order_id).await.unwrap();
        assert!(
            status == OrderStatus::Filled || status == OrderStatus::PartiallyFilled
        );

        // Check account
        let summary = paper_mode.get_account_summary().await;
        println!("Account: {:?}", summary);
        assert!(summary.total_value > 0.0);
    }
}
```

## Ожидаемый результат

После завершения главы вы сможете:

1. **Реализовать paper trading систему**
   - Virtual portfolio management
   - Realistic order simulation
   - Real-time market data integration
   - Execution callbacks

2. **Создать unified trading interface**
   - Mode-agnostic strategies
   - Easy switching between paper/live
   - Consistent API
   - Configuration management

3. **Интегрировать с live market data**
   - FIX market data feeds
   - Real-time quote processing
   - Order book updates
   - Streaming data handling

4. **Тестировать стратегии безопасно**
   - Risk-free testing environment
   - Performance validation
   - Bug detection
   - Strategy refinement

Результатом будет production-ready paper trading система, позволяющая тестировать торговые стратегии в условиях, максимально приближенных к реальным, с использованием живых market data, но без риска потери капитала.
