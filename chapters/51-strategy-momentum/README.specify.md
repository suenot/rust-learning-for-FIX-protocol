# Глава 51: Momentum стратегия

## Цель главы
Освоить momentum trading стратегию для криптовалютных рынков. Научиться выявлять тренды, генерировать сигналы на основе ценового импульса и торговать в направлении силы рынка.

## Темы для освещения

### 51.1 Основы momentum trading
- Что такое price momentum
- Trend-following vs Mean-reversion
- Winners continue winning (momentum effect)
- Timeframes: short-term (minutes), medium-term (hours), long-term (days)
- Momentum в крипто vs традиционных рынках
- Volume как подтверждение momentum

### 51.2 Индикаторы momentum
- Rate of Change (ROC)
- Relative Strength Index (RSI)
- Moving Average Convergence Divergence (MACD)
- Average Directional Index (ADX)
- Volume-weighted indicators
- Комбинирование индикаторов

### 51.3 Генерация сигналов
- Entry signals: strong momentum breakout
- Confirmation: volume spike, multiple indicators align
- Exit signals: momentum weakening, reversal patterns
- Stop-loss: trailing stops, ATR-based
- Position sizing based on momentum strength
- False breakout filtering

### 51.4 Trend identification
- Moving averages (SMA, EMA)
- Higher highs and higher lows (uptrend)
- Lower highs and lower lows (downtrend)
- Support and resistance levels
- Trendline breaks
- Market structure analysis

### 51.5 Управление позицией
- Pyramiding: adding to winners
- Scaling out at resistance levels
- Trailing stop-loss
- Profit targets vs trend-following exits
- Re-entry после pullbacks
- Avoiding overtrading

### 51.6 Риски momentum trading
- Whipsaws в sideways markets
- Late entries в exhausted trends
- Slippage на быстрых движениях
- Gap risk (в крипто меньше, но есть)
- Overleveraging
- FOMO-driven mistakes

## Практические задания

1. **Momentum indicator calculator**
   - Реализовать ROC = (price_now - price_n_periods_ago) / price_n_periods_ago
   - Реализовать RSI (14-period)
   - Реализовать MACD (12, 26, 9)
   - Вычислять на исторических данных
   - Визуализация индикаторов

2. **Trend detector**
   - Вычислять EMA(20) и EMA(50)
   - Определять trend: uptrend если EMA(20) > EMA(50)
   - Подтверждение: price выше обеих EMA
   - Strength: расстояние между EMAs
   - Логировать все trend changes

3. **Momentum signal generator**
   - Entry signal:
     - ROC > threshold (например, 2%)
     - RSI > 50 (но не overbought > 70)
     - Price crosses above EMA(20)
     - Volume > average volume
   - Exit signal:
     - ROC turns negative
     - RSI < 50
     - Price crosses below EMA(20)
   - Stop-loss: 2 * ATR ниже entry

4. **Breakout detector**
   - Определять resistance levels (recent highs)
   - Breakout когда price > resistance с volume
   - Confirmation: sustained above resistance
   - False breakout filter: wait for N candles
   - Immediate entry или wait for pullback

5. **Trailing stop manager**
   - Установить initial stop на 2% ниже entry
   - При движении вверх: trail stop на новые lows
   - ATR-based trailing: stop = highest_high - 2*ATR
   - Never move stop down
   - Exit when price hits stop

6. **Full momentum trading system**
   - Real-time price и volume monitoring
   - Continuous indicator calculation
   - Automatic entry на momentum signals
   - Position management: pyramiding при продолжении trend
   - Trailing stops
   - Automatic exit на reversal signals
   - Dashboard: active positions, PnL, current momentum
   - Backtesting: win rate, avg win/loss, max DD

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::VecDeque;

/// Индикаторы momentum
#[derive(Debug, Clone)]
pub struct MomentumIndicators {
    pub roc: Decimal,           // Rate of Change
    pub rsi: Decimal,           // Relative Strength Index
    pub macd: Decimal,          // MACD
    pub macd_signal: Decimal,   // MACD Signal line
    pub macd_histogram: Decimal,
    pub ema_fast: Decimal,      // EMA 20
    pub ema_slow: Decimal,      // EMA 50
    pub atr: Decimal,           // Average True Range
}

/// История цен для индикаторов
#[derive(Debug)]
pub struct PriceHistory {
    pub closes: VecDeque<Decimal>,
    pub highs: VecDeque<Decimal>,
    pub lows: VecDeque<Decimal>,
    pub volumes: VecDeque<Decimal>,
    pub max_length: usize,
}

impl PriceHistory {
    pub fn new(max_length: usize) -> Self {
        Self {
            closes: VecDeque::new(),
            highs: VecDeque::new(),
            lows: VecDeque::new(),
            volumes: VecDeque::new(),
            max_length,
        }
    }

    pub fn add_candle(&mut self, close: Decimal, high: Decimal, low: Decimal, volume: Decimal) {
        self.closes.push_back(close);
        self.highs.push_back(high);
        self.lows.push_back(low);
        self.volumes.push_back(volume);

        if self.closes.len() > self.max_length {
            self.closes.pop_front();
            self.highs.pop_front();
            self.lows.pop_front();
            self.volumes.pop_front();
        }
    }
}

/// Конфигурация momentum стратегии
#[derive(Debug, Clone)]
pub struct MomentumConfig {
    pub symbol: String,
    pub roc_period: usize,          // Период для ROC (например, 10)
    pub roc_threshold: Decimal,     // Минимальный ROC для entry (%)
    pub rsi_period: usize,          // Период для RSI (обычно 14)
    pub rsi_overbought: Decimal,    // Уровень overbought (70)
    pub rsi_oversold: Decimal,      // Уровень oversold (30)
    pub ema_fast_period: usize,     // Быстрая EMA (20)
    pub ema_slow_period: usize,     // Медленная EMA (50)
    pub atr_period: usize,          // Период для ATR (14)
    pub atr_stop_multiplier: Decimal, // Множитель ATR для stop-loss
    pub position_size_usd: Decimal,
    pub fee: Decimal,
}

/// Позиция momentum
#[derive(Debug, Clone)]
pub struct MomentumPosition {
    pub entry_price: Decimal,
    pub quantity: Decimal,
    pub entry_time: u64,
    pub stop_loss: Decimal,
    pub highest_price: Decimal,     // Для trailing stop
}

impl MomentumPosition {
    pub fn calculate_pnl(&self, current_price: Decimal, fee: Decimal) -> Decimal {
        let gross_pnl = (current_price - self.entry_price) * self.quantity;
        let fees = (self.entry_price * self.quantity + current_price * self.quantity) * fee / Decimal::from(100);
        gross_pnl - fees
    }

    pub fn update_trailing_stop(&mut self, current_price: Decimal, atr: Decimal, multiplier: Decimal) {
        if current_price > self.highest_price {
            self.highest_price = current_price;
            let new_stop = self.highest_price - atr * multiplier;
            if new_stop > self.stop_loss {
                self.stop_loss = new_stop;
            }
        }
    }
}

/// Движок momentum стратегии
pub struct MomentumEngine {
    config: MomentumConfig,
    price_history: PriceHistory,
    position: Option<MomentumPosition>,
    ema_fast: Option<Decimal>,
    ema_slow: Option<Decimal>,
}

impl MomentumEngine {
    pub fn new(config: MomentumConfig) -> Self {
        let max_length = config.ema_slow_period.max(config.rsi_period).max(config.atr_period) + 100;
        Self {
            config,
            price_history: PriceHistory::new(max_length),
            position: None,
            ema_fast: None,
            ema_slow: None,
        }
    }

    /// Обновление цены
    pub fn update_candle(&mut self, close: Decimal, high: Decimal, low: Decimal, volume: Decimal) {
        self.price_history.add_candle(close, high, low, volume);

        // Обновляем EMAs
        self.update_ema(close);
    }

    /// Обновление EMA
    fn update_ema(&mut self, price: Decimal) {
        let alpha_fast = Decimal::from(2) / Decimal::from(self.config.ema_fast_period + 1);
        let alpha_slow = Decimal::from(2) / Decimal::from(self.config.ema_slow_period + 1);

        self.ema_fast = Some(if let Some(prev) = self.ema_fast {
            alpha_fast * price + (Decimal::ONE - alpha_fast) * prev
        } else {
            price
        });

        self.ema_slow = Some(if let Some(prev) = self.ema_slow {
            alpha_slow * price + (Decimal::ONE - alpha_slow) * prev
        } else {
            price
        });
    }

    /// Вычисление ROC
    fn calculate_roc(&self) -> Option<Decimal> {
        if self.price_history.closes.len() < self.config.roc_period + 1 {
            return None;
        }

        let current = *self.price_history.closes.back()?;
        let previous = self.price_history.closes.get(self.price_history.closes.len() - self.config.roc_period - 1)?;

        Some((current - previous) / previous * Decimal::from(100))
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

    /// Вычисление ATR
    fn calculate_atr(&self) -> Option<Decimal> {
        if self.price_history.closes.len() < self.config.atr_period + 1 {
            return None;
        }

        let mut trs = Vec::new();
        for i in 1..=self.config.atr_period {
            let idx = self.price_history.closes.len() - i;
            if idx == 0 {
                break;
            }
            let high = self.price_history.highs[idx];
            let low = self.price_history.lows[idx];
            let prev_close = self.price_history.closes[idx - 1];

            let tr = (high - low)
                .max((high - prev_close).abs())
                .max((low - prev_close).abs());
            trs.push(tr);
        }

        Some(trs.iter().sum::<Decimal>() / Decimal::from(trs.len()))
    }

    /// Вычисление всех индикаторов
    pub fn calculate_indicators(&self) -> Option<MomentumIndicators> {
        Some(MomentumIndicators {
            roc: self.calculate_roc()?,
            rsi: self.calculate_rsi()?,
            macd: Decimal::ZERO, // Упрощение
            macd_signal: Decimal::ZERO,
            macd_histogram: Decimal::ZERO,
            ema_fast: self.ema_fast?,
            ema_slow: self.ema_slow?,
            atr: self.calculate_atr()?,
        })
    }

    /// Проверка entry signal
    pub fn check_entry_signal(&self, indicators: &MomentumIndicators) -> bool {
        if self.position.is_some() {
            return false;
        }

        let current_price = match self.price_history.closes.back() {
            Some(&p) => p,
            None => return false,
        };

        // Условия для long entry:
        // 1. Сильный positive ROC
        if indicators.roc < self.config.roc_threshold {
            return false;
        }

        // 2. RSI показывает силу, но не overbought
        if indicators.rsi <= Decimal::from(50) || indicators.rsi >= self.config.rsi_overbought {
            return false;
        }

        // 3. Price выше обеих EMAs (uptrend)
        if current_price <= indicators.ema_fast || current_price <= indicators.ema_slow {
            return false;
        }

        // 4. Fast EMA выше slow EMA (подтверждение uptrend)
        if indicators.ema_fast <= indicators.ema_slow {
            return false;
        }

        true
    }

    /// Проверка exit signal
    pub fn check_exit_signal(&self, indicators: &MomentumIndicators) -> bool {
        if self.position.is_none() {
            return false;
        }

        // Exit conditions:
        // 1. ROC turned negative (momentum lost)
        if indicators.roc < Decimal::ZERO {
            return true;
        }

        // 2. RSI dropped below 50
        if indicators.rsi < Decimal::from(50) {
            return true;
        }

        // 3. Price crossed below fast EMA
        let current_price = match self.price_history.closes.back() {
            Some(&p) => p,
            None => return false,
        };

        if current_price < indicators.ema_fast {
            return true;
        }

        false
    }

    /// Проверка stop-loss
    pub fn check_stop_loss(&self, current_price: Decimal) -> bool {
        if let Some(ref position) = self.position {
            current_price <= position.stop_loss
        } else {
            false
        }
    }

    /// Открытие позиции
    pub fn open_position(&mut self, indicators: &MomentumIndicators) -> Result<MomentumPosition, String> {
        if self.position.is_some() {
            return Err("Position already exists".to_string());
        }

        let entry_price = self.price_history.closes.back()
            .ok_or("No price data")?;

        let quantity = self.config.position_size_usd / entry_price;
        let stop_loss = entry_price - indicators.atr * self.config.atr_stop_multiplier;

        let position = MomentumPosition {
            entry_price: *entry_price,
            quantity,
            entry_time: std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_secs(),
            stop_loss,
            highest_price: *entry_price,
        };

        println!("Opening momentum position:");
        println!("  Entry price: {}", position.entry_price);
        println!("  Quantity: {}", position.quantity);
        println!("  Stop loss: {}", position.stop_loss);
        println!("  ROC: {}%", indicators.roc);
        println!("  RSI: {}", indicators.rsi);

        self.position = Some(position.clone());
        Ok(position)
    }

    /// Закрытие позиции
    pub fn close_position(&mut self, current_price: Decimal, reason: &str) -> Result<MomentumTradeResult, String> {
        let position = self.position.take()
            .ok_or("No position to close")?;

        let pnl = position.calculate_pnl(current_price, self.config.fee);
        let return_pct = (current_price - position.entry_price) / position.entry_price * Decimal::from(100);

        let result = MomentumTradeResult {
            entry_price: position.entry_price,
            exit_price: current_price,
            pnl,
            return_pct,
            reason: reason.to_string(),
        };

        println!("Momentum position closed ({}):", reason);
        println!("  Entry: {}", result.entry_price);
        println!("  Exit: {}", result.exit_price);
        println!("  Return: {}%", result.return_pct);
        println!("  PnL: {}", result.pnl);

        Ok(result)
    }

    /// Обновление trailing stop
    pub fn update_trailing_stop(&mut self, indicators: &MomentumIndicators) {
        if let Some(ref mut position) = self.position {
            let current_price = match self.price_history.closes.back() {
                Some(&p) => p,
                None => return,
            };
            position.update_trailing_stop(current_price, indicators.atr, self.config.atr_stop_multiplier);
        }
    }
}

#[derive(Debug)]
pub struct MomentumTradeResult {
    pub entry_price: Decimal,
    pub exit_price: Decimal,
    pub pnl: Decimal,
    pub return_pct: Decimal,
    pub reason: String,
}

/// Пример использования
pub async fn run_momentum_example() {
    let config = MomentumConfig {
        symbol: "BTC/USDT".to_string(),
        roc_period: 10,
        roc_threshold: Decimal::from(2),
        rsi_period: 14,
        rsi_overbought: Decimal::from(70),
        rsi_oversold: Decimal::from(30),
        ema_fast_period: 20,
        ema_slow_period: 50,
        atr_period: 14,
        atr_stop_multiplier: Decimal::from(2),
        position_size_usd: Decimal::from(10000),
        fee: Decimal::from_str_exact("0.1").unwrap(),
    };

    let mut engine = MomentumEngine::new(config);

    // Симуляция растущего тренда
    let prices = vec![
        50000, 50100, 50200, 50150, 50300, 50400, 50500, 50450, 50600, 50700,
        50800, 50900, 51000, 51100, 51200, 51300, 51400, 51500, 51600, 51700,
    ];

    for (i, &price) in prices.iter().enumerate() {
        let p = Decimal::from(price);
        engine.update_candle(p, p + Decimal::from(50), p - Decimal::from(50), Decimal::from(100));

        if let Some(indicators) = engine.calculate_indicators() {
            println!("\nCandle {}: Price={}, ROC={}%, RSI={}", i, p, indicators.roc, indicators.rsi);

            // Проверяем entry
            if engine.check_entry_signal(&indicators) {
                match engine.open_position(&indicators) {
                    Ok(_) => println!("Position opened!"),
                    Err(e) => println!("Failed to open: {}", e),
                }
            }

            // Если есть позиция
            if engine.position.is_some() {
                // Обновляем trailing stop
                engine.update_trailing_stop(&indicators);

                // Проверяем stop-loss
                if engine.check_stop_loss(p) {
                    match engine.close_position(p, "Stop-loss hit") {
                        Ok(result) => println!("PnL: {}", result.pnl),
                        Err(e) => println!("Failed to close: {}", e),
                    }
                }
                // Проверяем exit signal
                else if engine.check_exit_signal(&indicators) {
                    match engine.close_position(p, "Exit signal") {
                        Ok(result) => println!("PnL: {}", result.pnl),
                        Err(e) => println!("Failed to close: {}", e),
                    }
                }
            }
        }
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать momentum trading:**
   - Price momentum концепция
   - Trend-following принципы
   - Timeframe selection
   - Volume confirmation

2. **Использовать momentum индикаторы:**
   - ROC calculation
   - RSI interpretation
   - MACD signals
   - EMA crossovers

3. **Генерировать торговые сигналы:**
   - Entry conditions
   - Confirmation requirements
   - Exit triggers
   - Stop-loss placement

4. **Управлять позициями:**
   - Initial entry
   - Trailing stops
   - Profit targets
   - Risk management

5. **Избегать распространенных ошибок:**
   - Whipsaw filtering
   - Overbought avoidance
   - FOMO control
   - Proper position sizing

6. **Backtesting и оптимизация:**
   - Historical testing
   - Parameter tuning
   - Performance metrics
   - Strategy refinement
