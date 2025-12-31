# Глава 43: Sniper Bot

## Цель главы
Реализовать Sniper Bot - агрессивную стратегию для быстрого захвата ликвидности при определённых условиях, научиться обнаруживать торговые возможности, быстро реагировать и минимизировать latency.

## Темы для освещения

### 43.1 Принципы Sniper Bot
- Быстрое обнаружение opportunities
- Агрессивное исполнение
- Минимизация latency
- Risk management для быстрых сделок
- Post-only vs aggressive orders

### 43.2 Типы снайперских сигналов
- Large order detection - крупные ордера
- Price anomalies - аномалии цен
- Liquidity imbalances - дисбаланс ликвидности
- Spread widening - расширение спреда
- News/event triggers

### 43.3 Execution стратегии
- Market orders для speed
- Marketable limit orders
- Order book positioning
- Queue jumping techniques
- Post-trade analysis

### 43.4 Оптимизация производительности
- Low-latency architecture
- Connection optimization
- Pre-calculation готовых ордеров
- Throttling и rate limits
- Error handling при высокой скорости

## Практические задания

1. Реализовать базовый Sniper Bot
2. Добавить обнаружение различных типов opportunities
3. Реализовать low-latency order submission
4. Создать систему risk limits для fast execution
5. Добавить post-trade analytics

## Код для главы

```rust
use std::time::{Instant, Duration};
use chrono::{DateTime, Utc};

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

// Тип торговой возможности
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OpportunityType {
    LargeOrder,        // Обнаружен крупный ордер
    PriceAnomaly,      // Аномальная цена
    SpreadWidening,    // Расширение спреда
    LiquidityImbalance,// Дисбаланс ликвидности
    VolumeSpike,       // Всплеск объёма
}

// Торговая возможность
#[derive(Debug, Clone)]
pub struct Opportunity {
    pub opportunity_type: OpportunityType,
    pub symbol: String,
    pub side: Side,
    pub target_price: f64,
    pub max_quantity: f64,
    pub urgency: f64,          // 0.0-1.0, выше = срочнее
    pub detected_at: Instant,
    pub valid_until: Instant,
}

impl Opportunity {
    pub fn is_valid(&self) -> bool {
        Instant::now() < self.valid_until
    }

    pub fn time_remaining(&self) -> Duration {
        self.valid_until.saturating_duration_since(Instant::now())
    }
}

// Конфигурация Sniper Bot
#[derive(Debug, Clone)]
pub struct SniperConfig {
    pub symbol: String,
    pub max_position_size: f64,
    pub max_order_size: f64,
    pub min_profit_bps: f64,           // Минимальная прибыль для срабатывания
    pub opportunity_timeout_ms: u64,   // Timeout для opportunity
    pub max_latency_ms: u64,           // Максимальная допустимая latency
    pub use_market_orders: bool,
    pub enable_large_order_snipe: bool,
    pub enable_spread_snipe: bool,
    pub enable_imbalance_snipe: bool,
}

// Market Data snapshot для быстрого анализа
#[derive(Debug, Clone)]
pub struct MarketSnapshot {
    pub symbol: String,
    pub timestamp: DateTime<Utc>,
    pub best_bid: f64,
    pub best_ask: f64,
    pub bid_size: f64,
    pub ask_size: f64,
    pub last_price: f64,
    pub recent_volume: f64,
}

impl MarketSnapshot {
    pub fn spread(&self) -> f64 {
        self.best_ask - self.best_bid
    }

    pub fn spread_bps(&self) -> f64 {
        let mid = (self.best_ask + self.best_bid) / 2.0;
        if mid == 0.0 {
            0.0
        } else {
            (self.spread() / mid) * 10000.0
        }
    }

    pub fn imbalance(&self) -> f64 {
        let total = self.bid_size + self.ask_size;
        if total == 0.0 {
            0.0
        } else {
            (self.bid_size - self.ask_size) / total
        }
    }
}

// Execution результат
#[derive(Debug, Clone)]
pub struct SniperExecution {
    pub opportunity_type: OpportunityType,
    pub side: Side,
    pub executed_price: f64,
    pub executed_quantity: f64,
    pub latency_ms: u64,
    pub profit_bps: f64,
    pub timestamp: DateTime<Utc>,
}

// Sniper Bot Strategy
pub struct SniperBot {
    config: SniperConfig,
    current_position: f64,
    executions: Vec<SniperExecution>,
    total_profit: f64,
    last_snapshot: Option<MarketSnapshot>,
    baseline_spread_bps: f64,
    baseline_volume: f64,
}

impl SniperBot {
    pub fn new(config: SniperConfig) -> Self {
        Self {
            config,
            current_position: 0.0,
            executions: Vec::new(),
            total_profit: 0.0,
            last_snapshot: None,
            baseline_spread_bps: 10.0,  // Обновляется динамически
            baseline_volume: 100.0,      // Обновляется динамически
        }
    }

    // Обновление market data и калибровка baseline
    pub fn update_market(&mut self, snapshot: MarketSnapshot) {
        // Обновляем baseline метрики (EMA)
        let alpha = 0.1;  // Smoothing factor

        self.baseline_spread_bps = self.baseline_spread_bps * (1.0 - alpha)
            + snapshot.spread_bps() * alpha;

        self.baseline_volume = self.baseline_volume * (1.0 - alpha)
            + snapshot.recent_volume * alpha;

        self.last_snapshot = Some(snapshot);
    }

    // Сканирование возможностей
    pub fn scan_opportunities(&self) -> Vec<Opportunity> {
        let mut opportunities = Vec::new();

        let snapshot = match &self.last_snapshot {
            Some(s) => s,
            None => return opportunities,
        };

        // Large Order Detection
        if self.config.enable_large_order_snipe {
            if let Some(opp) = self.detect_large_order(snapshot) {
                opportunities.push(opp);
            }
        }

        // Spread Widening
        if self.config.enable_spread_snipe {
            if let Some(opp) = self.detect_spread_widening(snapshot) {
                opportunities.push(opp);
            }
        }

        // Liquidity Imbalance
        if self.config.enable_imbalance_snipe {
            if let Some(opp) = self.detect_imbalance(snapshot) {
                opportunities.push(opp);
            }
        }

        opportunities
    }

    fn detect_large_order(&self, snapshot: &MarketSnapshot) -> Option<Opportunity> {
        let large_threshold = self.baseline_volume * 2.0;

        // Если на одной стороне значительно больше ликвидности
        if snapshot.bid_size > large_threshold {
            // Много bid ликвидности -> sell opportunity
            return Some(Opportunity {
                opportunity_type: OpportunityType::LargeOrder,
                symbol: snapshot.symbol.clone(),
                side: Side::Sell,
                target_price: snapshot.best_bid,
                max_quantity: self.config.max_order_size,
                urgency: 0.8,
                detected_at: Instant::now(),
                valid_until: Instant::now() + Duration::from_millis(self.config.opportunity_timeout_ms),
            });
        }

        if snapshot.ask_size > large_threshold {
            return Some(Opportunity {
                opportunity_type: OpportunityType::LargeOrder,
                symbol: snapshot.symbol.clone(),
                side: Side::Buy,
                target_price: snapshot.best_ask,
                max_quantity: self.config.max_order_size,
                urgency: 0.8,
                detected_at: Instant::now(),
                valid_until: Instant::now() + Duration::from_millis(self.config.opportunity_timeout_ms),
            });
        }

        None
    }

    fn detect_spread_widening(&self, snapshot: &MarketSnapshot) -> Option<Opportunity> {
        let current_spread = snapshot.spread_bps();

        // Если спред расширился значительно
        if current_spread > self.baseline_spread_bps * 2.0 {
            // Широкий спред - можем попробовать заработать на нём
            let mid = (snapshot.best_bid + snapshot.best_ask) / 2.0;

            return Some(Opportunity {
                opportunity_type: OpportunityType::SpreadWidening,
                symbol: snapshot.symbol.clone(),
                side: Side::Buy,  // Покупаем ниже mid
                target_price: mid - (snapshot.spread() / 4.0),
                max_quantity: self.config.max_order_size / 2.0,
                urgency: 0.6,
                detected_at: Instant::now(),
                valid_until: Instant::now() + Duration::from_millis(self.config.opportunity_timeout_ms),
            });
        }

        None
    }

    fn detect_imbalance(&self, snapshot: &MarketSnapshot) -> Option<Opportunity> {
        let imbalance = snapshot.imbalance();

        // Сильный imbalance может предсказывать движение цены
        if imbalance > 0.6 {
            // Много bid -> цена может идти вверх -> buy
            return Some(Opportunity {
                opportunity_type: OpportunityType::LiquidityImbalance,
                symbol: snapshot.symbol.clone(),
                side: Side::Buy,
                target_price: snapshot.best_ask,
                max_quantity: self.config.max_order_size,
                urgency: 0.9,  // Высокая срочность
                detected_at: Instant::now(),
                valid_until: Instant::now() + Duration::from_millis(self.config.opportunity_timeout_ms / 2),
            });
        } else if imbalance < -0.6 {
            // Много ask -> цена может идти вниз -> sell
            return Some(Opportunity {
                opportunity_type: OpportunityType::LiquidityImbalance,
                symbol: snapshot.symbol.clone(),
                side: Side::Sell,
                target_price: snapshot.best_bid,
                max_quantity: self.config.max_order_size,
                urgency: 0.9,
                detected_at: Instant::now(),
                valid_until: Instant::now() + Duration::from_millis(self.config.opportunity_timeout_ms / 2),
            });
        }

        None
    }

    // Принятие решения об исполнении
    pub fn should_execute(&self, opportunity: &Opportunity) -> bool {
        if !opportunity.is_valid() {
            return false;
        }

        // Проверяем позицию
        let new_position = match opportunity.side {
            Side::Buy => self.current_position + opportunity.max_quantity,
            Side::Sell => self.current_position - opportunity.max_quantity,
        };

        if new_position.abs() > self.config.max_position_size {
            return false;
        }

        // Проверяем минимальную прибыль (упрощённо)
        let snapshot = match &self.last_snapshot {
            Some(s) => s,
            None => return false,
        };

        let expected_profit_bps = match opportunity.side {
            Side::Buy => {
                // Покупаем по target_price, продаём по best_ask
                let potential_sell = snapshot.best_ask;
                ((potential_sell - opportunity.target_price) / opportunity.target_price) * 10000.0
            }
            Side::Sell => {
                let potential_buy = snapshot.best_bid;
                ((opportunity.target_price - potential_buy) / potential_buy) * 10000.0
            }
        };

        expected_profit_bps >= self.config.min_profit_bps
    }

    // Получить параметры ордера для исполнения
    pub fn get_execution_params(&self, opportunity: &Opportunity) -> (Side, f64, Option<f64>) {
        let quantity = opportunity.max_quantity.min(
            self.config.max_position_size - self.current_position.abs()
        );

        let price = if self.config.use_market_orders {
            None  // Market order
        } else {
            Some(opportunity.target_price)  // Limit order
        };

        (opportunity.side, quantity, price)
    }

    // Регистрация исполнения
    pub fn on_execution(
        &mut self,
        opportunity_type: OpportunityType,
        side: Side,
        price: f64,
        quantity: f64,
        latency_ms: u64,
    ) {
        // Обновляем позицию
        match side {
            Side::Buy => self.current_position += quantity,
            Side::Sell => self.current_position -= quantity,
        }

        // Упрощённый расчёт profit
        let snapshot = self.last_snapshot.as_ref().unwrap();
        let reference_price = (snapshot.best_bid + snapshot.best_ask) / 2.0;
        let profit_bps = match side {
            Side::Buy => ((reference_price - price) / price) * 10000.0,
            Side::Sell => ((price - reference_price) / reference_price) * 10000.0,
        };

        self.total_profit += profit_bps * quantity;

        let execution = SniperExecution {
            opportunity_type,
            side,
            executed_price: price,
            executed_quantity: quantity,
            latency_ms,
            profit_bps,
            timestamp: Utc::now(),
        };

        self.executions.push(execution);
    }

    pub fn get_stats(&self) -> SniperStats {
        let winning_trades = self.executions.iter()
            .filter(|e| e.profit_bps > 0.0)
            .count();

        let avg_latency = if !self.executions.is_empty() {
            self.executions.iter()
                .map(|e| e.latency_ms)
                .sum::<u64>() as f64 / self.executions.len() as f64
        } else {
            0.0
        };

        let avg_profit_per_trade = if !self.executions.is_empty() {
            self.total_profit / self.executions.len() as f64
        } else {
            0.0
        };

        SniperStats {
            total_executions: self.executions.len(),
            winning_trades,
            win_rate: if self.executions.is_empty() {
                0.0
            } else {
                winning_trades as f64 / self.executions.len() as f64
            },
            total_profit_bps: self.total_profit,
            avg_profit_per_trade_bps: avg_profit_per_trade,
            avg_latency_ms: avg_latency,
            current_position: self.current_position,
        }
    }
}

#[derive(Debug, Clone)]
pub struct SniperStats {
    pub total_executions: usize,
    pub winning_trades: usize,
    pub win_rate: f64,
    pub total_profit_bps: f64,
    pub avg_profit_per_trade_bps: f64,
    pub avg_latency_ms: f64,
    pub current_position: f64,
}

impl SniperStats {
    pub fn print_summary(&self) {
        println!("\n=== Sniper Bot Summary ===");
        println!("Total Executions: {}", self.total_executions);
        println!("Winning Trades: {} ({:.1}%)", self.winning_trades, self.win_rate * 100.0);
        println!("Total Profit: {:.2} bps", self.total_profit_bps);
        println!("Avg Profit/Trade: {:.2} bps", self.avg_profit_per_trade_bps);
        println!("Avg Latency: {:.1}ms", self.avg_latency_ms);
        println!("Current Position: {:.4}", self.current_position);
    }
}

// Latency Tracker для мониторинга производительности
pub struct LatencyTracker {
    samples: Vec<u64>,
    max_samples: usize,
}

impl LatencyTracker {
    pub fn new(max_samples: usize) -> Self {
        Self {
            samples: Vec::new(),
            max_samples,
        }
    }

    pub fn record(&mut self, latency_ms: u64) {
        self.samples.push(latency_ms);
        if self.samples.len() > self.max_samples {
            self.samples.remove(0);
        }
    }

    pub fn percentile(&self, p: f64) -> Option<u64> {
        if self.samples.is_empty() {
            return None;
        }

        let mut sorted = self.samples.clone();
        sorted.sort();

        let index = ((sorted.len() as f64 * p) as usize).min(sorted.len() - 1);
        Some(sorted[index])
    }

    pub fn p50(&self) -> Option<u64> {
        self.percentile(0.50)
    }

    pub fn p95(&self) -> Option<u64> {
        self.percentile(0.95)
    }

    pub fn p99(&self) -> Option<u64> {
        self.percentile(0.99)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_market_snapshot() {
        let snapshot = MarketSnapshot {
            symbol: "BTCUSD".to_string(),
            timestamp: Utc::now(),
            best_bid: 50000.0,
            best_ask: 50010.0,
            bid_size: 10.0,
            ask_size: 5.0,
            last_price: 50005.0,
            recent_volume: 100.0,
        };

        assert_eq!(snapshot.spread(), 10.0);
        assert!((snapshot.spread_bps() - 2.0).abs() < 0.1);

        let imbalance = snapshot.imbalance();
        assert!(imbalance > 0.0);  // Больше bid
    }

    #[test]
    fn test_sniper_bot() {
        let config = SniperConfig {
            symbol: "BTCUSD".to_string(),
            max_position_size: 10.0,
            max_order_size: 1.0,
            min_profit_bps: 5.0,
            opportunity_timeout_ms: 1000,
            max_latency_ms: 100,
            use_market_orders: false,
            enable_large_order_snipe: true,
            enable_spread_snipe: true,
            enable_imbalance_snipe: true,
        };

        let mut bot = SniperBot::new(config);

        let snapshot = MarketSnapshot {
            symbol: "BTCUSD".to_string(),
            timestamp: Utc::now(),
            best_bid: 50000.0,
            best_ask: 50010.0,
            bid_size: 200.0,  // Большой bid
            ask_size: 5.0,
            last_price: 50005.0,
            recent_volume: 100.0,
        };

        bot.update_market(snapshot);

        let opportunities = bot.scan_opportunities();
        assert!(!opportunities.is_empty());

        // Проверяем обнаружение large order
        let has_large_order = opportunities.iter()
            .any(|o| o.opportunity_type == OpportunityType::LargeOrder);
        assert!(has_large_order);
    }

    #[test]
    fn test_latency_tracker() {
        let mut tracker = LatencyTracker::new(100);

        for i in 1..=100 {
            tracker.record(i);
        }

        assert_eq!(tracker.p50(), Some(50));
        assert_eq!(tracker.p95(), Some(95));
        assert_eq!(tracker.p99(), Some(99));
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать Sniper Bot для быстрого захвата возможностей
- Обнаруживать различные типы торговых сигналов
- Минимизировать latency в исполнении
- Измерять и оптимизировать производительность
- Управлять рисками при высокочастотной торговле

Практические навыки:
- Low-latency programming в Rust
- Real-time opportunity detection
- Fast decision making алгоритмы
- Latency monitoring и optimization
- High-frequency trading patterns
