# Глава 52: Mean Reversion стратегия

## Цель главы
Освоить стратегию торговли на возврат к среднему значению (mean reversion) для криптовалютных рынков. Научиться выявлять перекупленность/перепроданность и торговать на коррекциях.

## Темы для освещения

### 52.1 Основы mean reversion
- Концепция возврата к среднему
- Когда работает: ranging markets, низкая волатильность
- Когда не работает: strong trends, breakouts
- Mean reversion vs Momentum (противоположные подходы)
- Statistical properties: stationarity, autocorrelation
- Криптовалюты и mean reversion

### 52.2 Определение "среднего" значения
- Simple Moving Average (SMA)
- Exponential Moving Average (EMA)
- Bollinger Bands середина
- Volume-weighted Average Price (VWAP)
- Fair value models
- Адаптивные средние значения

### 52.3 Индикаторы перекупленности/перепроданности
- Relative Strength Index (RSI)
- Bollinger Bands (price at extremes)
- Stochastic Oscillator
- Williams %R
- Z-score от среднего
- Multiple timeframe confirmation

### 52.4 Генерация сигналов
- Entry: price deviation > N standard deviations
- Entry: RSI в extreme zones (<30 или >70)
- Entry: touch lower/upper Bollinger Band
- Exit: price returns to mean
- Exit: RSI returns to 50
- Stop-loss: continuation of trend

### 52.5 Управление рисками
- Position sizing: меньше в trending markets
- Stop-loss: за пределами статистических уровней
- Maximum holding period
- Avoiding strong trends
- Market regime detection
- Drawdown limits

### 52.6 Адаптация к рынку
- Volatility adjustment
- Trend filter (не торговать против сильного тренда)
- Volume confirmation
- Time of day effects
- Market microstructure
- Dynamic parameter tuning

## Практические задания

1. **Bollinger Bands calculator**
   - Вычислять SMA(20) для middle band
   - Upper band = SMA + 2 * StdDev
   - Lower band = SMA - 2 * StdDev
   - Bandwidth = (Upper - Lower) / Middle
   - %B = (Price - Lower) / (Upper - Lower)

2. **RSI divergence detector**
   - Вычислять RSI(14)
   - Определять overbought (>70) и oversold (<30)
   - Искать bullish divergence: price lower low, RSI higher low
   - Искать bearish divergence: price higher high, RSI lower high
   - Signal quality scoring

3. **Mean reversion signal generator**
   - Entry signal (LONG):
     - Price touches lower Bollinger Band
     - RSI < 30
     - No strong downtrend (price > SMA(50))
   - Entry signal (SHORT):
     - Price touches upper Bollinger Band
     - RSI > 70
     - No strong uptrend (price < SMA(50))
   - Exit: price returns to middle band

4. **Z-score mean reversion**
   - Вычислять z-score = (price - mean) / std_dev
   - Entry: |z-score| > 2
   - Direction: long если z < -2, short если z > 2
   - Exit: z-score returns to 0
   - Stop: z-score > 3 (trend continuation)

5. **Trend filter**
   - Определять market regime:
     - Trending: ADX > 25
     - Ranging: ADX < 25
   - Disable mean reversion в trending markets
   - Or: reduce position size
   - Or: widen entry thresholds

6. **Full mean reversion system**
   - Real-time Bollinger Bands и RSI
   - Trend filter (ADX)
   - Automatic entry на oversold/overbought
   - Position management
   - Automatic exit на return to mean
   - Stop-loss при trend continuation
   - Dashboard: signals, positions, regime
   - Backtesting: особое внимание на false signals в trending periods

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::VecDeque;

/// Bollinger Bands
#[derive(Debug, Clone)]
pub struct BollingerBands {
    pub middle: Decimal,    // SMA
    pub upper: Decimal,     // SMA + N * StdDev
    pub lower: Decimal,     // SMA - N * StdDev
    pub bandwidth: Decimal, // (Upper - Lower) / Middle
    pub percent_b: Decimal, // (Price - Lower) / (Upper - Lower)
}

/// Mean reversion индикаторы
#[derive(Debug, Clone)]
pub struct MeanReversionIndicators {
    pub bollinger: BollingerBands,
    pub rsi: Decimal,
    pub z_score: Decimal,
    pub adx: Decimal,           // Для trend filter
}

/// Конфигурация mean reversion
#[derive(Debug, Clone)]
pub struct MeanReversionConfig {
    pub symbol: String,
    pub bb_period: usize,           // Период для Bollinger Bands (20)
    pub bb_std_dev: Decimal,        // Количество std dev (2.0)
    pub rsi_period: usize,          // Период RSI (14)
    pub rsi_oversold: Decimal,      // Уровень oversold (30)
    pub rsi_overbought: Decimal,    // Уровень overbought (70)
    pub z_score_threshold: Decimal, // Threshold для z-score (2.0)
    pub adx_period: usize,          // Период ADX (14)
    pub adx_trending: Decimal,      // ADX выше этого = trending (25)
    pub position_size_usd: Decimal,
    pub fee: Decimal,
    pub max_holding_periods: usize, // Максимальное количество периодов удержания
}

/// Позиция mean reversion
#[derive(Debug, Clone)]
pub struct MeanReversionPosition {
    pub side: PositionSide,
    pub entry_price: Decimal,
    pub quantity: Decimal,
    pub entry_time: u64,
    pub entry_rsi: Decimal,
    pub target_price: Decimal,      // Mean (target для exit)
    pub stop_loss: Decimal,
    pub periods_held: usize,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum PositionSide {
    Long,
    Short,
}

impl MeanReversionPosition {
    pub fn calculate_pnl(&self, current_price: Decimal, fee: Decimal) -> Decimal {
        let gross_pnl = match self.side {
            PositionSide::Long => (current_price - self.entry_price) * self.quantity,
            PositionSide::Short => (self.entry_price - current_price) * self.quantity,
        };

        let fees = (self.entry_price * self.quantity + current_price * self.quantity) * fee / Decimal::from(100);
        gross_pnl - fees
    }
}

/// История цен
#[derive(Debug)]
pub struct PriceHistory {
    pub closes: VecDeque<Decimal>,
    pub highs: VecDeque<Decimal>,
    pub lows: VecDeque<Decimal>,
    pub max_length: usize,
}

impl PriceHistory {
    pub fn new(max_length: usize) -> Self {
        Self {
            closes: VecDeque::new(),
            highs: VecDeque::new(),
            lows: VecDeque::new(),
            max_length,
        }
    }

    pub fn add_candle(&mut self, close: Decimal, high: Decimal, low: Decimal) {
        self.closes.push_back(close);
        self.highs.push_back(high);
        self.lows.push_back(low);

        if self.closes.len() > self.max_length {
            self.closes.pop_front();
            self.highs.pop_front();
            self.lows.pop_front();
        }
    }

    pub fn sma(&self, period: usize) -> Option<Decimal> {
        if self.closes.len() < period {
            return None;
        }

        let sum: Decimal = self.closes.iter().rev().take(period).sum();
        Some(sum / Decimal::from(period))
    }

    pub fn std_dev(&self, period: usize) -> Option<Decimal> {
        if self.closes.len() < period {
            return None;
        }

        let mean = self.sma(period)?;
        let variance: Decimal = self.closes.iter().rev().take(period)
            .map(|&p| (p - mean).powi(2))
            .sum::<Decimal>() / Decimal::from(period);

        variance.sqrt()
    }
}

/// Движок mean reversion
pub struct MeanReversionEngine {
    config: MeanReversionConfig,
    price_history: PriceHistory,
    position: Option<MeanReversionPosition>,
}

impl MeanReversionEngine {
    pub fn new(config: MeanReversionConfig) -> Self {
        let max_length = config.bb_period.max(config.rsi_period).max(config.adx_period) + 100;
        Self {
            config,
            price_history: PriceHistory::new(max_length),
            position: None,
        }
    }

    pub fn update_candle(&mut self, close: Decimal, high: Decimal, low: Decimal) {
        self.price_history.add_candle(close, high, low);

        // Обновляем periods_held если есть позиция
        if let Some(ref mut position) = self.position {
            position.periods_held += 1;
        }
    }

    /// Вычисление Bollinger Bands
    fn calculate_bollinger_bands(&self) -> Option<BollingerBands> {
        let middle = self.price_history.sma(self.config.bb_period)?;
        let std_dev = self.price_history.std_dev(self.config.bb_period)?;

        let upper = middle + self.config.bb_std_dev * std_dev;
        let lower = middle - self.config.bb_std_dev * std_dev;

        let current_price = *self.price_history.closes.back()?;

        let bandwidth = if middle > Decimal::ZERO {
            (upper - lower) / middle
        } else {
            Decimal::ZERO
        };

        let percent_b = if upper > lower {
            (current_price - lower) / (upper - lower)
        } else {
            Decimal::from_str_exact("0.5").unwrap()
        };

        Some(BollingerBands {
            middle,
            upper,
            lower,
            bandwidth,
            percent_b,
        })
    }

    /// Вычисление RSI
    fn calculate_rsi(&self) -> Option<Decimal> {
        if self.price_history.closes.len() < self.config.rsi_period + 1 {
            return None;
        }

        let mut gains = Decimal::ZERO;
        let mut losses = Decimal::ZERO;

        for i in 1..=self.config.rsi_period {
            let idx = self.price_history.closes.len() - i;
            if idx == 0 {
                break;
            }
            let change = self.price_history.closes[idx] - self.price_history.closes[idx - 1];
            if change > Decimal::ZERO {
                gains += change;
            } else {
                losses += change.abs();
            }
        }

        let avg_gain = gains / Decimal::from(self.config.rsi_period);
        let avg_loss = losses / Decimal::from(self.config.rsi_period);

        if avg_loss == Decimal::ZERO {
            return Some(Decimal::from(100));
        }

        let rs = avg_gain / avg_loss;
        Some(Decimal::from(100) - Decimal::from(100) / (Decimal::ONE + rs))
    }

    /// Вычисление Z-score
    fn calculate_z_score(&self) -> Option<Decimal> {
        let mean = self.price_history.sma(self.config.bb_period)?;
        let std_dev = self.price_history.std_dev(self.config.bb_period)?;
        let current_price = *self.price_history.closes.back()?;

        if std_dev > Decimal::ZERO {
            Some((current_price - mean) / std_dev)
        } else {
            Some(Decimal::ZERO)
        }
    }

    /// Упрощенный ADX (для trend filter)
    fn calculate_adx(&self) -> Decimal {
        // Упрощенная версия - в реальности нужен полный расчет
        // Здесь возвращаем фиксированное значение для примера
        Decimal::from(20)
    }

    /// Вычисление индикаторов
    pub fn calculate_indicators(&self) -> Option<MeanReversionIndicators> {
        Some(MeanReversionIndicators {
            bollinger: self.calculate_bollinger_bands()?,
            rsi: self.calculate_rsi()?,
            z_score: self.calculate_z_score()?,
            adx: self.calculate_adx(),
        })
    }

    /// Проверка: рынок в trending mode?
    fn is_trending(&self, indicators: &MeanReversionIndicators) -> bool {
        indicators.adx >= self.config.adx_trending
    }

    /// Проверка long entry signal
    fn check_long_entry(&self, indicators: &MeanReversionIndicators) -> bool {
        if self.position.is_some() {
            return false;
        }

        // Не торгуем в trending markets
        if self.is_trending(indicators) {
            return false;
        }

        let current_price = match self.price_history.closes.back() {
            Some(&p) => p,
            None => return false,
        };

        // Условия для long:
        // 1. Price at или ниже lower Bollinger Band
        if current_price > indicators.bollinger.lower {
            return false;
        }

        // 2. RSI oversold
        if indicators.rsi >= self.config.rsi_oversold {
            return false;
        }

        // 3. Z-score < -threshold
        if indicators.z_score >= -self.config.z_score_threshold {
            return false;
        }

        true
    }

    /// Проверка short entry signal
    fn check_short_entry(&self, indicators: &MeanReversionIndicators) -> bool {
        if self.position.is_some() {
            return false;
        }

        if self.is_trending(indicators) {
            return false;
        }

        let current_price = match self.price_history.closes.back() {
            Some(&p) => p,
            None => return false,
        };

        // Условия для short:
        // 1. Price at или выше upper Bollinger Band
        if current_price < indicators.bollinger.upper {
            return false;
        }

        // 2. RSI overbought
        if indicators.rsi <= self.config.rsi_overbought {
            return false;
        }

        // 3. Z-score > threshold
        if indicators.z_score <= self.config.z_score_threshold {
            return false;
        }

        true
    }

    /// Проверка exit signal
    pub fn check_exit_signal(&self, indicators: &MeanReversionIndicators) -> bool {
        if let Some(ref position) = self.position {
            let current_price = match self.price_history.closes.back() {
                Some(&p) => p,
                None => return false,
            };

            // Exit если price вернулась к mean
            match position.side {
                PositionSide::Long => {
                    if current_price >= indicators.bollinger.middle {
                        return true;
                    }
                }
                PositionSide::Short => {
                    if current_price <= indicators.bollinger.middle {
                        return true;
                    }
                }
            }

            // Exit если RSI вернулся к neutral
            if (indicators.rsi - Decimal::from(50)).abs() < Decimal::from(5) {
                return true;
            }

            // Exit если удерживаем слишком долго
            if position.periods_held >= self.config.max_holding_periods {
                return true;
            }

            // Stop-loss: price движется дальше от mean
            if current_price <= position.stop_loss || current_price >= position.stop_loss {
                match position.side {
                    PositionSide::Long => current_price <= position.stop_loss,
                    PositionSide::Short => current_price >= position.stop_loss,
                }
            } else {
                false
            }
        } else {
            false
        }
    }

    /// Открытие позиции
    pub fn open_position(
        &mut self,
        side: PositionSide,
        indicators: &MeanReversionIndicators,
    ) -> Result<MeanReversionPosition, String> {
        if self.position.is_some() {
            return Err("Position already exists".to_string());
        }

        let entry_price = self.price_history.closes.back()
            .ok_or("No price data")?;

        let quantity = self.config.position_size_usd / entry_price;

        // Stop-loss: за пределами 3 std dev
        let stop_loss = match side {
            PositionSide::Long => indicators.bollinger.middle - Decimal::from(3) * (indicators.bollinger.middle - indicators.bollinger.lower),
            PositionSide::Short => indicators.bollinger.middle + Decimal::from(3) * (indicators.bollinger.upper - indicators.bollinger.middle),
        };

        let position = MeanReversionPosition {
            side,
            entry_price: *entry_price,
            quantity,
            entry_time: std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_secs(),
            entry_rsi: indicators.rsi,
            target_price: indicators.bollinger.middle,
            stop_loss,
            periods_held: 0,
        };

        println!("Opening mean reversion position:");
        println!("  Side: {:?}", position.side);
        println!("  Entry: {}", position.entry_price);
        println!("  Target: {}", position.target_price);
        println!("  Stop: {}", position.stop_loss);
        println!("  RSI: {}", indicators.rsi);
        println!("  Z-score: {}", indicators.z_score);

        self.position = Some(position.clone());
        Ok(position)
    }

    /// Закрытие позиции
    pub fn close_position(&mut self, current_price: Decimal, reason: &str) -> Result<MeanReversionTradeResult, String> {
        let position = self.position.take()
            .ok_or("No position to close")?;

        let pnl = position.calculate_pnl(current_price, self.config.fee);

        let result = MeanReversionTradeResult {
            side: position.side,
            entry_price: position.entry_price,
            exit_price: current_price,
            pnl,
            periods_held: position.periods_held,
            reason: reason.to_string(),
        };

        println!("Mean reversion position closed ({}):", reason);
        println!("  Side: {:?}", result.side);
        println!("  Entry: {}", result.entry_price);
        println!("  Exit: {}", result.exit_price);
        println!("  PnL: {}", result.pnl);
        println!("  Periods held: {}", result.periods_held);

        Ok(result)
    }
}

#[derive(Debug)]
pub struct MeanReversionTradeResult {
    pub side: PositionSide,
    pub entry_price: Decimal,
    pub exit_price: Decimal,
    pub pnl: Decimal,
    pub periods_held: usize,
    pub reason: String,
}

/// Пример использования
pub async fn run_mean_reversion_example() {
    let config = MeanReversionConfig {
        symbol: "BTC/USDT".to_string(),
        bb_period: 20,
        bb_std_dev: Decimal::from(2),
        rsi_period: 14,
        rsi_oversold: Decimal::from(30),
        rsi_overbought: Decimal::from(70),
        z_score_threshold: Decimal::from(2),
        adx_period: 14,
        adx_trending: Decimal::from(25),
        position_size_usd: Decimal::from(10000),
        fee: Decimal::from_str_exact("0.1").unwrap(),
        max_holding_periods: 20,
    };

    let mut engine = MeanReversionEngine::new(config);

    // Симуляция ranging market с oversold condition
    let prices = vec![
        50000, 49900, 49800, 49700, 49600, 49500, 49400, 49300, 49200, 49100, // Падение
        49200, 49300, 49400, 49500, 49600, 49700, 49800, 49900, 50000,        // Возврат к mean
    ];

    for (i, &price) in prices.iter().enumerate() {
        let p = Decimal::from(price);
        engine.update_candle(p, p + Decimal::from(50), p - Decimal::from(50));

        if let Some(indicators) = engine.calculate_indicators() {
            println!("\nPeriod {}: Price={}, RSI={:.2}, Z-score={:.2}, %B={:.2}",
                i, p, indicators.rsi, indicators.z_score, indicators.bollinger.percent_b);

            // Проверяем long entry (oversold)
            if engine.check_long_entry(&indicators) {
                match engine.open_position(PositionSide::Long, &indicators) {
                    Ok(_) => println!("Long position opened!"),
                    Err(e) => println!("Failed: {}", e),
                }
            }

            // Проверяем short entry (overbought)
            if engine.check_short_entry(&indicators) {
                match engine.open_position(PositionSide::Short, &indicators) {
                    Ok(_) => println!("Short position opened!"),
                    Err(e) => println!("Failed: {}", e),
                }
            }

            // Проверяем exit
            if engine.check_exit_signal(&indicators) {
                match engine.close_position(p, "Return to mean") {
                    Ok(result) => println!("PnL: {}", result.pnl),
                    Err(e) => println!("Failed to close: {}", e),
                }
            }
        }
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать mean reversion:**
   - Концепция возврата к среднему
   - Когда работает и когда нет
   - Statistical properties
   - Отличие от momentum

2. **Использовать индикаторы:**
   - Bollinger Bands
   - RSI oversold/overbought
   - Z-score
   - Trend filters (ADX)

3. **Генерировать сигналы:**
   - Entry на extremes
   - Exit на return to mean
   - Stop-loss за statistical limits
   - Multiple confirmation

4. **Управлять рисками:**
   - Avoid trending markets
   - Position sizing
   - Maximum holding period
   - Stop-loss discipline

5. **Адаптироваться к рынку:**
   - Regime detection
   - Volatility adjustment
   - Dynamic parameters
   - Performance monitoring

6. **Backtesting и оптимизация:**
   - Historical testing
   - Parameter sensitivity
   - Win rate analysis
   - Drawdown management
