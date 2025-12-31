# Глава 50: Pairs Trading для криптовалют (BTC/ETH корреляция)

## Цель главы
Освоить стратегию pairs trading для криптовалютных пар с высокой корреляцией. Научиться выявлять временные расхождения в ценовых соотношениях и торговать на возврате к среднему значению (mean reversion).

## Темы для освещения

### 50.1 Основы pairs trading
- Что такое pairs trading (парный трейдинг)
- Statistical arbitrage vs pure arbitrage
- Mean reversion hypothesis
- Коинтеграция vs корреляция
- Market neutral strategy
- Типичные пары в крипто: BTC/ETH, ETH/BNB, LINK/UNI

### 50.2 Статистический анализ пар
- Вычисление корреляции (Pearson correlation)
- Тест на коинтеграцию (Engle-Granger, Johansen)
- Hedge ratio определение
- Spread construction
- Z-score расчет
- Rolling statistics (окна 30-90 дней)

### 50.3 Signal generation
- Entry signals: z-score thresholds (> 2 или < -2)
- Exit signals: z-score возвращается к 0
- Stop-loss: z-score расходится еще дальше
- Divergence detection
- Volatility adjustment
- False signal filtering

### 50.4 Исполнение pairs trade
- Одновременная покупка и продажа
- Dollar-neutral vs Beta-neutral
- Динамический hedge ratio
- Rebalancing при drift
- Partial fills handling
- Position sizing

### 50.5 Риски и ограничения
- Correlation breakdown
- Regime change
- Liquidity imbalance
- Execution timing risk
- Transaction costs impact
- Slippage на обеих сторонах

### 50.6 Оптимизация и backtesting
- Parameter optimization (z-score thresholds, lookback period)
- Walk-forward analysis
- Out-of-sample testing
- Sharpe ratio, max drawdown
- Win rate, profit factor
- Sensitivity analysis

## Практические задания

1. **Correlation calculator**
   - Загрузить исторические цены BTC и ETH (90 дней)
   - Вычислить Pearson correlation
   - Rolling 30-day correlation
   - Визуализация корреляции во времени
   - Идентификация стабильных периодов

2. **Cointegration tester**
   - Провести Engle-Granger тест на коинтеграцию
   - Вычислить optimal hedge ratio (через OLS regression)
   - Construct spread = ETH - hedge_ratio * BTC
   - Проверить stationarity spread (ADF test)
   - Визуализация spread

3. **Z-score calculator**
   - Вычислить mean и std deviation spread за N дней
   - Z-score = (current_spread - mean) / std
   - Rolling z-score
   - Thresholds для entry/exit
   - Визуализация z-score с уровнями

4. **Signal generator**
   - Entry signal: z-score > 2 (short spread) или z-score < -2 (long spread)
   - Exit signal: z-score crosses 0
   - Stop-loss: z-score > 3 или < -3
   - Генерация сигналов на исторических данных
   - Backtest signal quality

5. **Pairs trade executor**
   - При entry signal:
     - If z-score > 2: short ETH, long BTC (пропорционально hedge ratio)
     - If z-score < -2: long ETH, short BTC
   - Отправка simultaneous orders через FIX
   - Балансировка позиций
   - Логирование всех trades

6. **Full pairs trading system**
   - Непрерывный мониторинг BTC и ETH цен
   - Real-time z-score вычисление
   - Автоматическое открытие при сигналах
   - Position tracking и rebalancing
   - Автоматическое закрытие при exit/stop
   - Dashboard: active positions, PnL, z-score
   - Backtesting с метриками: Sharpe, max DD, win rate

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::VecDeque;

/// Исторические цены
#[derive(Debug, Clone)]
pub struct PriceHistory {
    pub symbol: String,
    pub prices: VecDeque<Decimal>,
    pub max_length: usize,
}

impl PriceHistory {
    pub fn new(symbol: String, max_length: usize) -> Self {
        Self {
            symbol,
            prices: VecDeque::new(),
            max_length,
        }
    }

    pub fn add_price(&mut self, price: Decimal) {
        self.prices.push_back(price);
        if self.prices.len() > self.max_length {
            self.prices.pop_front();
        }
    }

    pub fn mean(&self) -> Option<Decimal> {
        if self.prices.is_empty() {
            return None;
        }
        Some(self.prices.iter().sum::<Decimal>() / Decimal::from(self.prices.len()))
    }

    pub fn std_dev(&self) -> Option<Decimal> {
        let mean = self.mean()?;
        if self.prices.len() < 2 {
            return None;
        }

        let variance = self.prices.iter()
            .map(|&p| (p - mean).powi(2))
            .sum::<Decimal>() / Decimal::from(self.prices.len() - 1);

        variance.sqrt()
    }
}

/// Конфигурация pairs trading
#[derive(Debug, Clone)]
pub struct PairsTradingConfig {
    pub asset_a: String,        // BTC
    pub asset_b: String,        // ETH
    pub lookback_period: usize, // Дней для расчета статистики
    pub entry_z_score: Decimal, // Z-score для входа (например, 2.0)
    pub exit_z_score: Decimal,  // Z-score для выхода (например, 0.5)
    pub stop_z_score: Decimal,  // Z-score для stop-loss (например, 3.0)
    pub position_size_usd: Decimal,
    pub fee: Decimal,
}

/// Статистика пары
#[derive(Debug, Clone)]
pub struct PairStatistics {
    pub correlation: Decimal,
    pub hedge_ratio: Decimal,
    pub spread_mean: Decimal,
    pub spread_std: Decimal,
    pub current_spread: Decimal,
    pub z_score: Decimal,
}

/// Позиция pairs trading
#[derive(Debug, Clone)]
pub struct PairsPosition {
    pub asset_a_quantity: Decimal,  // Может быть отрицательным (short)
    pub asset_b_quantity: Decimal,
    pub entry_price_a: Decimal,
    pub entry_price_b: Decimal,
    pub entry_spread: Decimal,
    pub entry_z_score: Decimal,
    pub entry_time: u64,
}

impl PairsPosition {
    /// Вычислить PnL
    pub fn calculate_pnl(&self, current_price_a: Decimal, current_price_b: Decimal) -> Decimal {
        let pnl_a = (current_price_a - self.entry_price_a) * self.asset_a_quantity;
        let pnl_b = (current_price_b - self.entry_price_b) * self.asset_b_quantity;
        pnl_a + pnl_b
    }
}

/// Движок pairs trading
pub struct PairsTradingEngine {
    config: PairsTradingConfig,
    price_history_a: PriceHistory,
    price_history_b: PriceHistory,
    spread_history: VecDeque<Decimal>,
    position: Option<PairsPosition>,
}

impl PairsTradingEngine {
    pub fn new(config: PairsTradingConfig) -> Self {
        Self {
            price_history_a: PriceHistory::new(config.asset_a.clone(), config.lookback_period),
            price_history_b: PriceHistory::new(config.asset_b.clone(), config.lookback_period),
            spread_history: VecDeque::new(),
            config,
            position: None,
        }
    }

    /// Обновление цен
    pub fn update_prices(&mut self, price_a: Decimal, price_b: Decimal) {
        self.price_history_a.add_price(price_a);
        self.price_history_b.add_price(price_b);

        // Обновляем spread history если есть hedge ratio
        if let Some(stats) = self.calculate_statistics() {
            let spread = price_b - stats.hedge_ratio * price_a;
            self.spread_history.push_back(spread);
            if self.spread_history.len() > self.config.lookback_period {
                self.spread_history.pop_front();
            }
        }
    }

    /// Вычисление корреляции
    fn calculate_correlation(&self) -> Option<Decimal> {
        if self.price_history_a.prices.len() < 2 || self.price_history_b.prices.len() < 2 {
            return None;
        }

        let mean_a = self.price_history_a.mean()?;
        let mean_b = self.price_history_b.mean()?;

        let n = self.price_history_a.prices.len().min(self.price_history_b.prices.len());

        let covariance: Decimal = self.price_history_a.prices.iter()
            .zip(self.price_history_b.prices.iter())
            .map(|(&a, &b)| (a - mean_a) * (b - mean_b))
            .sum::<Decimal>() / Decimal::from(n - 1);

        let std_a = self.price_history_a.std_dev()?;
        let std_b = self.price_history_b.std_dev()?;

        Some(covariance / (std_a * std_b))
    }

    /// Вычисление hedge ratio (через простую регрессию)
    fn calculate_hedge_ratio(&self) -> Option<Decimal> {
        if self.price_history_a.prices.len() < 2 || self.price_history_b.prices.len() < 2 {
            return None;
        }

        let mean_a = self.price_history_a.mean()?;
        let mean_b = self.price_history_b.mean()?;

        let n = self.price_history_a.prices.len().min(self.price_history_b.prices.len());

        // Beta = Cov(B, A) / Var(A)
        let covariance: Decimal = self.price_history_a.prices.iter()
            .zip(self.price_history_b.prices.iter())
            .map(|(&a, &b)| (a - mean_a) * (b - mean_b))
            .sum::<Decimal>() / Decimal::from(n - 1);

        let variance_a: Decimal = self.price_history_a.prices.iter()
            .map(|&a| (a - mean_a).powi(2))
            .sum::<Decimal>() / Decimal::from(n - 1);

        Some(covariance / variance_a)
    }

    /// Вычисление статистики пары
    pub fn calculate_statistics(&self) -> Option<PairStatistics> {
        let correlation = self.calculate_correlation()?;
        let hedge_ratio = self.calculate_hedge_ratio()?;

        let latest_price_a = *self.price_history_a.prices.back()?;
        let latest_price_b = *self.price_history_b.prices.back()?;

        let current_spread = latest_price_b - hedge_ratio * latest_price_a;

        // Вычисляем статистику spread
        if self.spread_history.is_empty() {
            return None;
        }

        let spread_mean = self.spread_history.iter().sum::<Decimal>() / Decimal::from(self.spread_history.len());

        let spread_variance = self.spread_history.iter()
            .map(|&s| (s - spread_mean).powi(2))
            .sum::<Decimal>() / Decimal::from(self.spread_history.len() - 1);

        let spread_std = spread_variance.sqrt()?;

        let z_score = if spread_std > Decimal::ZERO {
            (current_spread - spread_mean) / spread_std
        } else {
            Decimal::ZERO
        };

        Some(PairStatistics {
            correlation,
            hedge_ratio,
            spread_mean,
            spread_std,
            current_spread,
            z_score,
        })
    }

    /// Проверка entry signal
    pub fn check_entry_signal(&self, stats: &PairStatistics) -> Option<TradeDirection> {
        if self.position.is_some() {
            return None;
        }

        if stats.z_score >= self.config.entry_z_score {
            // Spread слишком high -> short spread (short B, long A)
            Some(TradeDirection::ShortSpread)
        } else if stats.z_score <= -self.config.entry_z_score {
            // Spread слишком low -> long spread (long B, short A)
            Some(TradeDirection::LongSpread)
        } else {
            None
        }
    }

    /// Проверка exit signal
    pub fn check_exit_signal(&self, stats: &PairStatistics) -> bool {
        if self.position.is_none() {
            return false;
        }

        // Exit когда z-score близок к 0
        stats.z_score.abs() <= self.config.exit_z_score
    }

    /// Проверка stop-loss
    pub fn check_stop_loss(&self, stats: &PairStatistics, position: &PairsPosition) -> bool {
        // Stop если z-score ушел еще дальше
        if position.entry_z_score > Decimal::ZERO {
            // Мы short spread, stop если z_score > stop_threshold
            stats.z_score >= self.config.stop_z_score
        } else {
            // Мы long spread, stop если z_score < -stop_threshold
            stats.z_score <= -self.config.stop_z_score
        }
    }

    /// Открытие позиции
    pub fn open_position(
        &mut self,
        direction: TradeDirection,
        stats: &PairStatistics,
        current_price_a: Decimal,
        current_price_b: Decimal,
    ) -> Result<PairsPosition, String> {
        if self.position.is_some() {
            return Err("Position already exists".to_string());
        }

        // Размер позиции на основе hedge ratio
        let total_value = self.config.position_size_usd;

        let (qty_a, qty_b) = match direction {
            TradeDirection::LongSpread => {
                // Long B, Short A
                let qty_b = total_value / (Decimal::from(2) * current_price_b);
                let qty_a = -stats.hedge_ratio * qty_b;
                (qty_a, qty_b)
            }
            TradeDirection::ShortSpread => {
                // Short B, Long A
                let qty_b = -total_value / (Decimal::from(2) * current_price_b);
                let qty_a = -stats.hedge_ratio * qty_b;
                (qty_a, qty_b)
            }
        };

        let position = PairsPosition {
            asset_a_quantity: qty_a,
            asset_b_quantity: qty_b,
            entry_price_a: current_price_a,
            entry_price_b: current_price_b,
            entry_spread: stats.current_spread,
            entry_z_score: stats.z_score,
            entry_time: std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        };

        println!("Opening pairs position:");
        println!("  Direction: {:?}", direction);
        println!("  {} quantity: {}", self.config.asset_a, position.asset_a_quantity);
        println!("  {} quantity: {}", self.config.asset_b, position.asset_b_quantity);
        println!("  Entry z-score: {}", stats.z_score);

        self.position = Some(position.clone());
        Ok(position)
    }

    /// Закрытие позиции
    pub fn close_position(
        &mut self,
        current_price_a: Decimal,
        current_price_b: Decimal,
        reason: &str,
    ) -> Result<PairsTradeResult, String> {
        let position = self.position.take()
            .ok_or("No position to close")?;

        let pnl = position.calculate_pnl(current_price_a, current_price_b);

        // Комиссии (открытие + закрытие обеих сторон)
        let total_value = (position.entry_price_a * position.asset_a_quantity.abs()) +
                          (position.entry_price_b * position.asset_b_quantity.abs());
        let fees = total_value * self.config.fee / Decimal::from(100) * Decimal::from(2);

        let net_pnl = pnl - fees;

        let result = PairsTradeResult {
            pnl,
            fees,
            net_pnl,
            reason: reason.to_string(),
        };

        println!("Pairs position closed ({})", reason);
        println!("  PnL: {}", result.pnl);
        println!("  Fees: {}", result.fees);
        println!("  Net PnL: {}", result.net_pnl);

        Ok(result)
    }
}

#[derive(Debug, Clone, Copy)]
pub enum TradeDirection {
    LongSpread,   // Long B, Short A
    ShortSpread,  // Short B, Long A
}

#[derive(Debug)]
pub struct PairsTradeResult {
    pub pnl: Decimal,
    pub fees: Decimal,
    pub net_pnl: Decimal,
    pub reason: String,
}

/// Пример использования
pub async fn run_pairs_trading_example() {
    let config = PairsTradingConfig {
        asset_a: "BTC".to_string(),
        asset_b: "ETH".to_string(),
        lookback_period: 30,
        entry_z_score: Decimal::from(2),
        exit_z_score: Decimal::from_str_exact("0.5").unwrap(),
        stop_z_score: Decimal::from(3),
        position_size_usd: Decimal::from(10000),
        fee: Decimal::from_str_exact("0.1").unwrap(),
    };

    let mut engine = PairsTradingEngine::new(config);

    // Симуляция исторических цен (упрощенно)
    let btc_prices = vec![50000, 50100, 50200, 50150, 50300, 50250, 50400, 50350, 50500];
    let eth_prices = vec![3000, 3010, 3020, 3015, 3030, 3025, 3040, 3035, 3050];

    for (btc, eth) in btc_prices.iter().zip(eth_prices.iter()) {
        engine.update_prices(Decimal::from(*btc), Decimal::from(*eth));
    }

    // Вычисляем статистику
    if let Some(stats) = engine.calculate_statistics() {
        println!("Pair statistics:");
        println!("  Correlation: {}", stats.correlation);
        println!("  Hedge ratio: {}", stats.hedge_ratio);
        println!("  Spread mean: {}", stats.spread_mean);
        println!("  Spread std: {}", stats.spread_std);
        println!("  Current spread: {}", stats.current_spread);
        println!("  Z-score: {}", stats.z_score);

        // Проверяем entry signal
        if let Some(direction) = engine.check_entry_signal(&stats) {
            let current_btc = Decimal::from(50500);
            let current_eth = Decimal::from(3050);

            match engine.open_position(direction, &stats, current_btc, current_eth) {
                Ok(_) => println!("\nPosition opened"),
                Err(e) => println!("Failed to open: {}", e),
            }
        }

        // Симуляция: цены конвергировали
        let new_btc = Decimal::from(50600);
        let new_eth = Decimal::from(3048);
        engine.update_prices(new_btc, new_eth);

        if let Some(new_stats) = engine.calculate_statistics() {
            println!("\nAfter convergence:");
            println!("  Z-score: {}", new_stats.z_score);

            if engine.check_exit_signal(&new_stats) {
                match engine.close_position(new_btc, new_eth, "Mean reversion") {
                    Ok(result) => println!("\nNet PnL: {}", result.net_pnl),
                    Err(e) => println!("Failed to close: {}", e),
                }
            }
        }
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать pairs trading:**
   - Statistical arbitrage концепции
   - Mean reversion hypothesis
   - Correlation vs cointegration
   - Market neutrality

2. **Проводить статистический анализ:**
   - Расчет correlation
   - Определение hedge ratio
   - Construct spread
   - Z-score вычисление

3. **Генерировать торговые сигналы:**
   - Entry thresholds
   - Exit conditions
   - Stop-loss levels
   - False signal filtering

4. **Исполнять pairs trades:**
   - Simultaneous execution
   - Position sizing
   - Rebalancing
   - PnL tracking

5. **Управлять рисками:**
   - Correlation breakdown
   - Stop-loss implementation
   - Position limits
   - Transaction costs

6. **Оптимизировать стратегию:**
   - Parameter tuning
   - Backtesting
   - Performance metrics
   - Walk-forward analysis
