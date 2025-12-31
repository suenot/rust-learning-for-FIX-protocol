# Глава 60: Backtesting Framework

## Цель главы
Научиться разрабатывать полнофункциональный backtesting framework для тестирования торговых стратегий с использованием исторических данных, эмуляции FIX протокола и реалистичного моделирования рыночных условий.

## Темы для освещения

### 60.1 Основы backtesting
- Forward testing vs backtesting
- In-sample vs out-of-sample testing
- Walk-forward analysis
- Common backtesting pitfalls (look-ahead bias, survivorship bias)

### 60.2 Архитектура backtesting framework
- Event-driven architecture
- Market data replay mechanism
- Order matching engine simulation
- Fill simulation и slippage modeling

### 60.3 Эмуляция FIX протокола
- Simulated FIX engine для backtesting
- Order lifecycle simulation
- ExecutionReport generation
- Market data feed simulation

### 60.4 Моделирование рыночных условий
- Realistic fill modeling
- Slippage и market impact
- Partial fills
- Order queue position simulation
- Latency simulation

### 60.5 Performance analysis
- PnL calculation
- Sharpe ratio, Sortino ratio
- Maximum drawdown
- Win rate, profit factor
- Trade distribution analysis

### 60.6 Optimization и validation
- Parameter optimization
- Monte Carlo simulation
- Cross-validation
- Overfitting detection
- Strategy robustness testing

## Практические задания

1. **Реализовать event-driven backtesting engine**
   - Market data event queue
   - Order event handling
   - Time management и event synchronization
   - State management

2. **Создать симулятор FIX engine**
   - Simulated NewOrderSingle handling
   - ExecutionReport generation
   - OrderCancelRequest processing
   - Session simulation

3. **Реализовать order matching engine**
   - Limit order matching
   - Market order execution
   - Slippage modeling
   - Partial fill simulation

4. **Разработать performance analyzer**
   - Trade tracking
   - PnL calculation
   - Risk metrics computation
   - Report generation

5. **Создать optimization framework**
   - Grid search
   - Genetic algorithms
   - Walk-forward optimization
   - Results validation

## Код для главы

```rust
use chrono::{DateTime, Utc};
use std::collections::{BTreeMap, HashMap, VecDeque};
use std::sync::Arc;

/// Market data event
#[derive(Debug, Clone)]
pub struct MarketDataEvent {
    pub timestamp: DateTime<Utc>,
    pub symbol: String,
    pub bid: f64,
    pub ask: f64,
    pub bid_size: f64,
    pub ask_size: f64,
    pub last_price: f64,
    pub volume: f64,
}

/// Order event
#[derive(Debug, Clone)]
pub enum OrderEvent {
    NewOrder {
        order_id: String,
        timestamp: DateTime<Utc>,
        symbol: String,
        side: OrderSide,
        order_type: OrderType,
        quantity: f64,
        price: Option<f64>,
    },
    CancelOrder {
        order_id: String,
        timestamp: DateTime<Utc>,
    },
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
}

/// Execution report (simulated FIX ExecutionReport)
#[derive(Debug, Clone)]
pub struct ExecutionReport {
    pub exec_id: String,
    pub order_id: String,
    pub timestamp: DateTime<Utc>,
    pub symbol: String,
    pub side: OrderSide,
    pub exec_type: ExecType,
    pub order_status: OrderStatus,
    pub fill_qty: f64,
    pub fill_price: f64,
    pub leaves_qty: f64,
    pub cum_qty: f64,
    pub avg_price: f64,
}

#[derive(Debug, Clone, PartialEq)]
pub enum ExecType {
    New,
    PartialFill,
    Fill,
    Cancelled,
    Rejected,
}

#[derive(Debug, Clone, PartialEq)]
pub enum OrderStatus {
    New,
    PartiallyFilled,
    Filled,
    Cancelled,
    Rejected,
}

/// Internal order representation
#[derive(Debug, Clone)]
struct Order {
    order_id: String,
    timestamp: DateTime<Utc>,
    symbol: String,
    side: OrderSide,
    order_type: OrderType,
    quantity: f64,
    price: Option<f64>,
    filled_qty: f64,
    avg_fill_price: f64,
    status: OrderStatus,
}

/// Backtesting configuration
#[derive(Debug, Clone)]
pub struct BacktestConfig {
    pub initial_capital: f64,
    pub commission_rate: f64, // Per-share commission
    pub slippage_bps: f64,    // Slippage in basis points
    pub latency_ms: u64,      // Simulated order latency
    pub partial_fill_prob: f64, // Probability of partial fill
}

impl Default for BacktestConfig {
    fn default() -> Self {
        Self {
            initial_capital: 100_000.0,
            commission_rate: 0.01,
            slippage_bps: 5.0,
            latency_ms: 10,
            partial_fill_prob: 0.1,
        }
    }
}

/// Backtesting engine
pub struct BacktestEngine {
    config: BacktestConfig,
    current_time: DateTime<Utc>,

    // Order management
    orders: HashMap<String, Order>,
    pending_orders: VecDeque<(DateTime<Utc>, OrderEvent)>,

    // Market data
    market_data: BTreeMap<DateTime<Utc>, Vec<MarketDataEvent>>,
    current_prices: HashMap<String, (f64, f64)>, // (bid, ask)

    // Portfolio state
    cash: f64,
    positions: HashMap<String, f64>,

    // Performance tracking
    trades: Vec<Trade>,
    equity_curve: Vec<(DateTime<Utc>, f64)>,
}

impl BacktestEngine {
    pub fn new(config: BacktestConfig) -> Self {
        let cash = config.initial_capital;

        Self {
            config,
            current_time: Utc::now(),
            orders: HashMap::new(),
            pending_orders: VecDeque::new(),
            market_data: BTreeMap::new(),
            current_prices: HashMap::new(),
            cash,
            positions: HashMap::new(),
            trades: Vec::new(),
            equity_curve: Vec::new(),
        }
    }

    /// Load historical market data
    pub fn load_market_data(&mut self, data: Vec<MarketDataEvent>) {
        for event in data {
            self.market_data
                .entry(event.timestamp)
                .or_insert_with(Vec::new)
                .push(event);
        }
    }

    /// Submit new order
    pub fn submit_order(
        &mut self,
        symbol: String,
        side: OrderSide,
        order_type: OrderType,
        quantity: f64,
        price: Option<f64>,
    ) -> String {
        let order_id = format!("ORD_{}", uuid::Uuid::new_v4());

        let order_event = OrderEvent::NewOrder {
            order_id: order_id.clone(),
            timestamp: self.current_time,
            symbol,
            side,
            order_type,
            quantity,
            price,
        };

        // Add latency
        let execution_time = self.current_time
            + chrono::Duration::milliseconds(self.config.latency_ms as i64);

        self.pending_orders.push_back((execution_time, order_event));

        order_id
    }

    /// Cancel order
    pub fn cancel_order(&mut self, order_id: String) {
        let cancel_event = OrderEvent::CancelOrder {
            order_id,
            timestamp: self.current_time,
        };

        let execution_time = self.current_time
            + chrono::Duration::milliseconds(self.config.latency_ms as i64);

        self.pending_orders.push_back((execution_time, cancel_event));
    }

    /// Run backtest
    pub fn run(&mut self) -> BacktestResult {
        let start_time = *self.market_data.keys().next().unwrap();
        self.current_time = start_time;

        for (timestamp, events) in self.market_data.clone().iter() {
            self.current_time = *timestamp;

            // Update market data
            for event in events {
                self.current_prices.insert(
                    event.symbol.clone(),
                    (event.bid, event.ask),
                );
            }

            // Process pending orders
            self.process_pending_orders();

            // Record equity
            let equity = self.calculate_equity();
            self.equity_curve.push((self.current_time, equity));
        }

        self.calculate_results()
    }

    fn process_pending_orders(&mut self) -> Vec<ExecutionReport> {
        let mut exec_reports = Vec::new();

        while let Some((exec_time, _)) = self.pending_orders.front() {
            if *exec_time > self.current_time {
                break;
            }

            let (_, order_event) = self.pending_orders.pop_front().unwrap();

            match order_event {
                OrderEvent::NewOrder {
                    order_id,
                    timestamp,
                    symbol,
                    side,
                    order_type,
                    quantity,
                    price,
                } => {
                    let report = self.process_new_order(
                        order_id,
                        timestamp,
                        symbol,
                        side,
                        order_type,
                        quantity,
                        price,
                    );
                    exec_reports.push(report);
                }
                OrderEvent::CancelOrder { order_id, timestamp } => {
                    if let Some(report) = self.process_cancel_order(order_id, timestamp) {
                        exec_reports.push(report);
                    }
                }
            }
        }

        exec_reports
    }

    fn process_new_order(
        &mut self,
        order_id: String,
        timestamp: DateTime<Utc>,
        symbol: String,
        side: OrderSide,
        order_type: OrderType,
        quantity: f64,
        price: Option<f64>,
    ) -> ExecutionReport {
        // Get current market price
        let (bid, ask) = self.current_prices
            .get(&symbol)
            .copied()
            .unwrap_or((0.0, 0.0));

        // Determine fill price with slippage
        let fill_price = match (&order_type, &side) {
            (OrderType::Market, OrderSide::Buy) => {
                ask * (1.0 + self.config.slippage_bps / 10000.0)
            }
            (OrderType::Market, OrderSide::Sell) => {
                bid * (1.0 - self.config.slippage_bps / 10000.0)
            }
            (OrderType::Limit, OrderSide::Buy) => {
                let limit_price = price.unwrap();
                if ask <= limit_price {
                    ask.min(limit_price)
                } else {
                    // Order not filled
                    return self.create_exec_report(
                        order_id,
                        timestamp,
                        symbol,
                        side,
                        ExecType::New,
                        OrderStatus::New,
                        0.0,
                        0.0,
                        quantity,
                        0.0,
                        0.0,
                    );
                }
            }
            (OrderType::Limit, OrderSide::Sell) => {
                let limit_price = price.unwrap();
                if bid >= limit_price {
                    bid.max(limit_price)
                } else {
                    return self.create_exec_report(
                        order_id,
                        timestamp,
                        symbol,
                        side,
                        ExecType::New,
                        OrderStatus::New,
                        0.0,
                        0.0,
                        quantity,
                        0.0,
                        0.0,
                    );
                }
            }
        };

        // Simulate partial fills
        let fill_qty = if rand::random::<f64>() < self.config.partial_fill_prob {
            quantity * (0.5 + rand::random::<f64>() * 0.5)
        } else {
            quantity
        };

        // Check sufficient capital
        let required_capital = fill_qty * fill_price;
        let commission = fill_qty * self.config.commission_rate;

        if side == OrderSide::Buy && self.cash < required_capital + commission {
            return self.create_exec_report(
                order_id,
                timestamp,
                symbol,
                side,
                ExecType::Rejected,
                OrderStatus::Rejected,
                0.0,
                0.0,
                quantity,
                0.0,
                0.0,
            );
        }

        // Execute fill
        let leaves_qty = quantity - fill_qty;
        let exec_type = if leaves_qty > 0.0 {
            ExecType::PartialFill
        } else {
            ExecType::Fill
        };
        let order_status = if leaves_qty > 0.0 {
            OrderStatus::PartiallyFilled
        } else {
            OrderStatus::Filled
        };

        // Update portfolio
        match side {
            OrderSide::Buy => {
                self.cash -= required_capital + commission;
                *self.positions.entry(symbol.clone()).or_insert(0.0) += fill_qty;
            }
            OrderSide::Sell => {
                self.cash += required_capital - commission;
                *self.positions.entry(symbol.clone()).or_insert(0.0) -= fill_qty;
            }
        }

        // Record trade
        self.trades.push(Trade {
            timestamp,
            symbol: symbol.clone(),
            side: side.clone(),
            quantity: fill_qty,
            price: fill_price,
            commission,
        });

        self.create_exec_report(
            order_id,
            timestamp,
            symbol,
            side,
            exec_type,
            order_status,
            fill_qty,
            fill_price,
            leaves_qty,
            fill_qty,
            fill_price,
        )
    }

    fn process_cancel_order(
        &mut self,
        order_id: String,
        timestamp: DateTime<Utc>,
    ) -> Option<ExecutionReport> {
        if let Some(order) = self.orders.get_mut(&order_id) {
            if order.status == OrderStatus::New || order.status == OrderStatus::PartiallyFilled {
                order.status = OrderStatus::Cancelled;

                return Some(ExecutionReport {
                    exec_id: format!("EXEC_{}", uuid::Uuid::new_v4()),
                    order_id: order_id.clone(),
                    timestamp,
                    symbol: order.symbol.clone(),
                    side: order.side.clone(),
                    exec_type: ExecType::Cancelled,
                    order_status: OrderStatus::Cancelled,
                    fill_qty: 0.0,
                    fill_price: 0.0,
                    leaves_qty: 0.0,
                    cum_qty: order.filled_qty,
                    avg_price: order.avg_fill_price,
                });
            }
        }
        None
    }

    fn create_exec_report(
        &mut self,
        order_id: String,
        timestamp: DateTime<Utc>,
        symbol: String,
        side: OrderSide,
        exec_type: ExecType,
        order_status: OrderStatus,
        fill_qty: f64,
        fill_price: f64,
        leaves_qty: f64,
        cum_qty: f64,
        avg_price: f64,
    ) -> ExecutionReport {
        ExecutionReport {
            exec_id: format!("EXEC_{}", uuid::Uuid::new_v4()),
            order_id,
            timestamp,
            symbol,
            side,
            exec_type,
            order_status,
            fill_qty,
            fill_price,
            leaves_qty,
            cum_qty,
            avg_price,
        }
    }

    fn calculate_equity(&self) -> f64 {
        let mut equity = self.cash;

        for (symbol, qty) in &self.positions {
            if let Some((bid, ask)) = self.current_prices.get(symbol) {
                let price = if *qty > 0.0 { *bid } else { *ask };
                equity += qty * price;
            }
        }

        equity
    }

    fn calculate_results(&self) -> BacktestResult {
        let final_equity = self.equity_curve.last().map(|(_, e)| *e).unwrap_or(0.0);
        let total_return = (final_equity - self.config.initial_capital) / self.config.initial_capital;

        // Calculate metrics
        let returns = self.calculate_returns();
        let sharpe_ratio = self.calculate_sharpe_ratio(&returns);
        let max_drawdown = self.calculate_max_drawdown();

        let winning_trades = self.trades.iter().filter(|t| {
            // Simplified: count buys as potential wins
            matches!(t.side, OrderSide::Buy)
        }).count();

        let total_trades = self.trades.len();
        let win_rate = if total_trades > 0 {
            winning_trades as f64 / total_trades as f64
        } else {
            0.0
        };

        BacktestResult {
            initial_capital: self.config.initial_capital,
            final_equity,
            total_return,
            sharpe_ratio,
            max_drawdown,
            total_trades,
            win_rate,
            equity_curve: self.equity_curve.clone(),
            trades: self.trades.clone(),
        }
    }

    fn calculate_returns(&self) -> Vec<f64> {
        self.equity_curve
            .windows(2)
            .map(|w| {
                let (_, e1) = w[0];
                let (_, e2) = w[1];
                (e2 - e1) / e1
            })
            .collect()
    }

    fn calculate_sharpe_ratio(&self, returns: &[f64]) -> f64 {
        if returns.is_empty() {
            return 0.0;
        }

        let mean = returns.iter().sum::<f64>() / returns.len() as f64;
        let variance = returns.iter().map(|r| (r - mean).powi(2)).sum::<f64>() / returns.len() as f64;
        let std_dev = variance.sqrt();

        if std_dev == 0.0 {
            0.0
        } else {
            mean / std_dev * (252.0_f64).sqrt() // Annualized
        }
    }

    fn calculate_max_drawdown(&self) -> f64 {
        let mut max_equity = 0.0;
        let mut max_dd = 0.0;

        for (_, equity) in &self.equity_curve {
            if *equity > max_equity {
                max_equity = *equity;
            }
            let dd = (max_equity - equity) / max_equity;
            if dd > max_dd {
                max_dd = dd;
            }
        }

        max_dd
    }
}

#[derive(Debug, Clone)]
pub struct Trade {
    pub timestamp: DateTime<Utc>,
    pub symbol: String,
    pub side: OrderSide,
    pub quantity: f64,
    pub price: f64,
    pub commission: f64,
}

#[derive(Debug)]
pub struct BacktestResult {
    pub initial_capital: f64,
    pub final_equity: f64,
    pub total_return: f64,
    pub sharpe_ratio: f64,
    pub max_drawdown: f64,
    pub total_trades: usize,
    pub win_rate: f64,
    pub equity_curve: Vec<(DateTime<Utc>, f64)>,
    pub trades: Vec<Trade>,
}

impl BacktestResult {
    pub fn print_summary(&self) {
        println!("=== Backtest Results ===");
        println!("Initial Capital: ${:.2}", self.initial_capital);
        println!("Final Equity: ${:.2}", self.final_equity);
        println!("Total Return: {:.2}%", self.total_return * 100.0);
        println!("Sharpe Ratio: {:.2}", self.sharpe_ratio);
        println!("Max Drawdown: {:.2}%", self.max_drawdown * 100.0);
        println!("Total Trades: {}", self.total_trades);
        println!("Win Rate: {:.2}%", self.win_rate * 100.0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_backtest_simple_strategy() {
        let config = BacktestConfig::default();
        let mut engine = BacktestEngine::new(config);

        // Generate sample market data
        let start = Utc::now();
        let mut data = Vec::new();

        for i in 0..100 {
            data.push(MarketDataEvent {
                timestamp: start + chrono::Duration::minutes(i),
                symbol: "AAPL".to_string(),
                bid: 150.0 + (i as f64 * 0.1),
                ask: 150.1 + (i as f64 * 0.1),
                bid_size: 100.0,
                ask_size: 100.0,
                last_price: 150.05 + (i as f64 * 0.1),
                volume: 1000.0,
            });
        }

        engine.load_market_data(data);

        // Simple strategy: buy and hold
        engine.submit_order(
            "AAPL".to_string(),
            OrderSide::Buy,
            OrderType::Market,
            100.0,
            None,
        );

        let result = engine.run();
        result.print_summary();

        assert!(result.final_equity > 0.0);
        assert!(result.total_trades > 0);
    }
}
```

## Ожидаемый результат

После завершения главы вы сможете:

1. **Разрабатывать backtesting frameworks**
   - Event-driven архитектура
   - Market data replay
   - Order matching simulation
   - Realistic fill modeling

2. **Эмулировать FIX протокол**
   - Simulated FIX engine
   - ExecutionReport generation
   - Order lifecycle tracking
   - Latency simulation

3. **Анализировать performance**
   - PnL tracking
   - Risk metrics (Sharpe, drawdown)
   - Trade statistics
   - Equity curves

4. **Оптимизировать стратегии**
   - Parameter optimization
   - Walk-forward analysis
   - Overfitting detection
   - Robustness testing

Результатом будет полнофункциональный backtesting framework, позволяющий тестировать торговые стратегии на исторических данных с реалистичным моделированием FIX протокола и рыночных условий.
