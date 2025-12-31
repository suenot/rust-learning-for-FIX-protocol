# Глава 44: Trailing Stop стратегия

## Цель главы
Реализовать Trailing Stop стратегию - динамический механизм защиты прибыли и ограничения убытков, научиться автоматически адаптировать stop levels при движении цены, оптимизировать параметры и комбинировать с другими стратегиями.

## Темы для освещения

### 44.1 Принципы Trailing Stop
- Динамическое движение stop level
- Защита прибыли при тренде
- Автоматический exit при развороте
- Fixed distance vs Percentage trailing
- ATR-based trailing

### 44.2 Типы Trailing Stop
- Simple Trailing Stop - фиксированное расстояние
- Percentage Trailing - процент от цены
- ATR Trailing Stop - на основе волатильности
- Chandelier Exit
- Parabolic SAR

### 44.3 Параметры и оптимизация
- Trail distance (фиксированный или %
- Activation price - когда начинать trailing
- Step size - дискретность обновления
- Lock-in profit threshold
- Комбинация с take profit

### 44.4 Интеграция со стратегиями
- Trailing для длинных позиций
- Trailing для коротких позиций
- Multi-leg positions
- Portfolio-level trailing
- Partial position trailing

## Практические задания

1. Реализовать Simple Trailing Stop
2. Добавить Percentage и ATR варианты
3. Реализовать activation logic
4. Создать систему backtest для оптимизации параметров
5. Интегрировать с другими стратегиями

## Код для главы

```rust
use chrono::{DateTime, Utc};
use std::collections::VecDeque;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum TrailingType {
    Fixed,       // Фиксированное расстояние
    Percentage,  // Процент от цены
    ATR,         // На основе ATR
}

// Конфигурация Trailing Stop
#[derive(Debug, Clone)]
pub struct TrailingStopConfig {
    pub symbol: String,
    pub side: Side,
    pub entry_price: f64,
    pub quantity: f64,
    pub trailing_type: TrailingType,
    pub trail_distance: f64,  // Зависит от типа: абсолютное, % или множитель ATR
    pub activation_profit: Option<f64>,  // Прибыль для активации trailing
    pub step_size: Option<f64>,  // Минимальный шаг обновления
}

impl TrailingStopConfig {
    pub fn validate(&self) -> Result<(), String> {
        if self.quantity <= 0.0 {
            return Err("Quantity must be positive".to_string());
        }

        if self.entry_price <= 0.0 {
            return Err("Entry price must be positive".to_string());
        }

        if self.trail_distance <= 0.0 {
            return Err("Trail distance must be positive".to_string());
        }

        Ok(())
    }
}

// ATR Calculator для ATR-based trailing
pub struct ATRCalculator {
    period: usize,
    high_low_close: VecDeque<(f64, f64, f64)>,  // (high, low, close)
}

impl ATRCalculator {
    pub fn new(period: usize) -> Self {
        Self {
            period,
            high_low_close: VecDeque::new(),
        }
    }

    pub fn add_bar(&mut self, high: f64, low: f64, close: f64) {
        self.high_low_close.push_back((high, low, close));

        if self.high_low_close.len() > self.period + 1 {
            self.high_low_close.pop_front();
        }
    }

    pub fn calculate(&self) -> Option<f64> {
        if self.high_low_close.len() < 2 {
            return None;
        }

        let mut true_ranges = Vec::new();

        for i in 1..self.high_low_close.len() {
            let (high, low, _) = self.high_low_close[i];
            let (_, _, prev_close) = self.high_low_close[i - 1];

            let tr = (high - low)
                .max((high - prev_close).abs())
                .max((low - prev_close).abs());

            true_ranges.push(tr);
        }

        if true_ranges.is_empty() {
            return None;
        }

        let atr = true_ranges.iter().sum::<f64>() / true_ranges.len() as f64;
        Some(atr)
    }
}

// Trailing Stop Strategy
pub struct TrailingStopStrategy {
    config: TrailingStopConfig,
    current_stop: f64,
    highest_price: f64,  // Для long positions
    lowest_price: f64,   // Для short positions
    is_activated: bool,
    is_stopped: bool,
    atr_calculator: Option<ATRCalculator>,
    updates: Vec<StopUpdate>,
}

#[derive(Debug, Clone)]
pub struct StopUpdate {
    pub timestamp: DateTime<Utc>,
    pub price: f64,
    pub new_stop: f64,
    pub reason: String,
}

impl TrailingStopStrategy {
    pub fn new(config: TrailingStopConfig) -> Result<Self, String> {
        config.validate()?;

        // Инициализируем начальный stop
        let initial_stop = Self::calculate_initial_stop(&config);

        let atr_calculator = if config.trailing_type == TrailingType::ATR {
            Some(ATRCalculator::new(14))
        } else {
            None
        };

        Ok(Self {
            current_stop: initial_stop,
            highest_price: config.entry_price,
            lowest_price: config.entry_price,
            is_activated: config.activation_profit.is_none(), // Активирован если нет условия
            is_stopped: false,
            atr_calculator,
            config,
            updates: Vec::new(),
        })
    }

    fn calculate_initial_stop(config: &TrailingStopConfig) -> f64 {
        match config.side {
            Side::Buy => {
                // Long position - stop ниже entry
                match config.trailing_type {
                    TrailingType::Fixed => config.entry_price - config.trail_distance,
                    TrailingType::Percentage => {
                        config.entry_price * (1.0 - config.trail_distance / 100.0)
                    }
                    TrailingType::ATR => {
                        // Будет обновлён когда получим ATR
                        config.entry_price * 0.95  // Временный
                    }
                }
            }
            Side::Sell => {
                // Short position - stop выше entry
                match config.trailing_type {
                    TrailingType::Fixed => config.entry_price + config.trail_distance,
                    TrailingType::Percentage => {
                        config.entry_price * (1.0 + config.trail_distance / 100.0)
                    }
                    TrailingType::ATR => {
                        config.entry_price * 1.05  // Временный
                    }
                }
            }
        }
    }

    // Обновление цены
    pub fn update_price(&mut self, current_price: f64) -> Option<String> {
        if self.is_stopped {
            return None;
        }

        // Обновляем highest/lowest
        match self.config.side {
            Side::Buy => {
                if current_price > self.highest_price {
                    self.highest_price = current_price;
                }
            }
            Side::Sell => {
                if current_price < self.lowest_price {
                    self.lowest_price = current_price;
                }
            }
        }

        // Проверяем активацию
        if !self.is_activated {
            if self.should_activate(current_price) {
                self.is_activated = true;
                self.updates.push(StopUpdate {
                    timestamp: Utc::now(),
                    price: current_price,
                    new_stop: self.current_stop,
                    reason: "Trailing activated".to_string(),
                });
            }
        }

        // Если активирован, обновляем stop
        if self.is_activated {
            let new_stop = self.calculate_new_stop(current_price);

            if self.should_update_stop(new_stop) {
                let old_stop = self.current_stop;
                self.current_stop = new_stop;

                self.updates.push(StopUpdate {
                    timestamp: Utc::now(),
                    price: current_price,
                    new_stop,
                    reason: format!("Stop moved from {:.2} to {:.2}", old_stop, new_stop),
                });
            }
        }

        // Проверяем срабатывание stop
        if self.is_stop_hit(current_price) {
            self.is_stopped = true;
            return Some(format!("Stop hit at {:.2}", current_price));
        }

        None
    }

    fn should_activate(&self, current_price: f64) -> bool {
        if let Some(activation_profit) = self.config.activation_profit {
            let profit = match self.config.side {
                Side::Buy => current_price - self.config.entry_price,
                Side::Sell => self.config.entry_price - current_price,
            };

            profit >= activation_profit
        } else {
            true
        }
    }

    fn calculate_new_stop(&self, current_price: f64) -> f64 {
        match self.config.side {
            Side::Buy => {
                // Long - trailing за highest price
                let reference_price = self.highest_price;

                match self.config.trailing_type {
                    TrailingType::Fixed => {
                        reference_price - self.config.trail_distance
                    }
                    TrailingType::Percentage => {
                        reference_price * (1.0 - self.config.trail_distance / 100.0)
                    }
                    TrailingType::ATR => {
                        if let Some(ref calc) = self.atr_calculator {
                            if let Some(atr) = calc.calculate() {
                                reference_price - (atr * self.config.trail_distance)
                            } else {
                                self.current_stop
                            }
                        } else {
                            self.current_stop
                        }
                    }
                }
            }
            Side::Sell => {
                // Short - trailing за lowest price
                let reference_price = self.lowest_price;

                match self.config.trailing_type {
                    TrailingType::Fixed => {
                        reference_price + self.config.trail_distance
                    }
                    TrailingType::Percentage => {
                        reference_price * (1.0 + self.config.trail_distance / 100.0)
                    }
                    TrailingType::ATR => {
                        if let Some(ref calc) = self.atr_calculator {
                            if let Some(atr) = calc.calculate() {
                                reference_price + (atr * self.config.trail_distance)
                            } else {
                                self.current_stop
                            }
                        } else {
                            self.current_stop
                        }
                    }
                }
            }
        }
    }

    fn should_update_stop(&self, new_stop: f64) -> bool {
        match self.config.side {
            Side::Buy => {
                // Stop только движется вверх для long
                if new_stop <= self.current_stop {
                    return false;
                }
            }
            Side::Sell => {
                // Stop только движется вниз для short
                if new_stop >= self.current_stop {
                    return false;
                }
            }
        }

        // Проверяем step size
        if let Some(step_size) = self.config.step_size {
            let diff = (new_stop - self.current_stop).abs();
            if diff < step_size {
                return false;
            }
        }

        true
    }

    fn is_stop_hit(&self, current_price: f64) -> bool {
        match self.config.side {
            Side::Buy => current_price <= self.current_stop,
            Side::Sell => current_price >= self.current_stop,
        }
    }

    // Для ATR-based trailing
    pub fn update_with_bar(&mut self, high: f64, low: f64, close: f64) -> Option<String> {
        if let Some(ref mut calc) = self.atr_calculator {
            calc.add_bar(high, low, close);
        }

        self.update_price(close)
    }

    pub fn get_current_stop(&self) -> f64 {
        self.current_stop
    }

    pub fn is_active(&self) -> bool {
        self.is_activated && !self.is_stopped
    }

    pub fn get_unrealized_pnl(&self, current_price: f64) -> f64 {
        match self.config.side {
            Side::Buy => (current_price - self.config.entry_price) * self.config.quantity,
            Side::Sell => (self.config.entry_price - current_price) * self.config.quantity,
        }
    }

    pub fn get_protected_pnl(&self) -> f64 {
        match self.config.side {
            Side::Buy => (self.current_stop - self.config.entry_price) * self.config.quantity,
            Side::Sell => (self.config.entry_price - self.current_stop) * self.config.quantity,
        }
    }

    pub fn get_stats(&self, current_price: f64) -> TrailingStats {
        TrailingStats {
            entry_price: self.config.entry_price,
            current_price,
            current_stop: self.current_stop,
            highest_price: self.highest_price,
            lowest_price: self.lowest_price,
            is_activated: self.is_activated,
            is_stopped: self.is_stopped,
            unrealized_pnl: self.get_unrealized_pnl(current_price),
            protected_pnl: self.get_protected_pnl(),
            num_updates: self.updates.len(),
        }
    }

    pub fn get_updates(&self) -> &[StopUpdate] {
        &self.updates
    }
}

#[derive(Debug, Clone)]
pub struct TrailingStats {
    pub entry_price: f64,
    pub current_price: f64,
    pub current_stop: f64,
    pub highest_price: f64,
    pub lowest_price: f64,
    pub is_activated: bool,
    pub is_stopped: bool,
    pub unrealized_pnl: f64,
    pub protected_pnl: f64,
    pub num_updates: usize,
}

impl TrailingStats {
    pub fn print_summary(&self) {
        println!("\n=== Trailing Stop Summary ===");
        println!("Entry: ${:.2}", self.entry_price);
        println!("Current: ${:.2}", self.current_price);
        println!("Stop: ${:.2}", self.current_stop);
        println!("Highest: ${:.2}", self.highest_price);
        println!("Unrealized P&L: ${:.2}", self.unrealized_pnl);
        println!("Protected P&L: ${:.2}", self.protected_pnl);
        println!("Status: {}", if self.is_stopped {
            "Stopped Out"
        } else if self.is_activated {
            "Active"
        } else {
            "Waiting for Activation"
        });
        println!("Stop Updates: {}", self.num_updates);
    }
}

// Trailing Stop Optimizer
pub struct TrailingOptimizer {
    price_history: Vec<f64>,
}

impl TrailingOptimizer {
    pub fn new(price_history: Vec<f64>) -> Self {
        Self { price_history }
    }

    // Backtest для различных параметров
    pub fn optimize_parameters(
        &self,
        entry_price: f64,
        side: Side,
        quantity: f64,
        distance_range: std::ops::Range<f64>,
        steps: usize,
    ) -> Option<(f64, f64)> {  // (best_distance, best_pnl)
        let mut best_distance = 0.0;
        let mut best_pnl = f64::NEG_INFINITY;

        for i in 0..steps {
            let distance = distance_range.start
                + (distance_range.end - distance_range.start) * i as f64 / steps as f64;

            let pnl = self.backtest_distance(entry_price, side, quantity, distance);

            if pnl > best_pnl {
                best_pnl = pnl;
                best_distance = distance;
            }
        }

        Some((best_distance, best_pnl))
    }

    fn backtest_distance(&self, entry_price: f64, side: Side, quantity: f64, distance: f64) -> f64 {
        let config = TrailingStopConfig {
            symbol: "TEST".to_string(),
            side,
            entry_price,
            quantity,
            trailing_type: TrailingType::Percentage,
            trail_distance: distance,
            activation_profit: None,
            step_size: None,
        };

        let mut strategy = TrailingStopStrategy::new(config).unwrap();

        for &price in &self.price_history {
            if let Some(_stop_message) = strategy.update_price(price) {
                // Stop hit
                return strategy.get_protected_pnl();
            }
        }

        // Не stopped out - используем финальную цену
        let final_price = self.price_history.last().unwrap_or(&entry_price);
        strategy.get_unrealized_pnl(*final_price)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_simple_trailing_long() {
        let config = TrailingStopConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            entry_price: 100.0,
            quantity: 1.0,
            trailing_type: TrailingType::Fixed,
            trail_distance: 5.0,
            activation_profit: None,
            step_size: None,
        };

        let mut strategy = TrailingStopStrategy::new(config).unwrap();

        // Начальный stop на 95.0
        assert_eq!(strategy.get_current_stop(), 95.0);

        // Цена растёт до 110
        strategy.update_price(110.0);
        // Stop должен подняться до 105.0
        assert_eq!(strategy.get_current_stop(), 105.0);

        // Цена падает до 106
        strategy.update_price(106.0);
        // Stop не должен измениться (не движется вниз)
        assert_eq!(strategy.get_current_stop(), 105.0);

        // Цена падает до 104
        let result = strategy.update_price(104.0);
        // Stop hit!
        assert!(result.is_some());
        assert!(strategy.is_stopped);
    }

    #[test]
    fn test_percentage_trailing() {
        let config = TrailingStopConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            entry_price: 100.0,
            quantity: 1.0,
            trailing_type: TrailingType::Percentage,
            trail_distance: 5.0,  // 5%
            activation_profit: None,
            step_size: None,
        };

        let mut strategy = TrailingStopStrategy::new(config).unwrap();

        // Начальный stop на 95.0 (100 * 0.95)
        assert_eq!(strategy.get_current_stop(), 95.0);

        // Цена растёт до 120
        strategy.update_price(120.0);
        // Stop должен быть 114.0 (120 * 0.95)
        assert_eq!(strategy.get_current_stop(), 114.0);
    }

    #[test]
    fn test_activation_profit() {
        let config = TrailingStopConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            entry_price: 100.0,
            quantity: 1.0,
            trailing_type: TrailingType::Fixed,
            trail_distance: 5.0,
            activation_profit: Some(10.0),  // Активируется при +10
            step_size: None,
        };

        let mut strategy = TrailingStopStrategy::new(config).unwrap();

        assert!(!strategy.is_activated);

        // Цена растёт до 105 (прибыль = 5)
        strategy.update_price(105.0);
        assert!(!strategy.is_activated);  // Ещё не активирован

        // Цена растёт до 111 (прибыль = 11)
        strategy.update_price(111.0);
        assert!(strategy.is_activated);  // Теперь активирован
    }

    #[test]
    fn test_atr_calculator() {
        let mut calc = ATRCalculator::new(3);

        calc.add_bar(102.0, 98.0, 100.0);
        calc.add_bar(103.0, 99.0, 101.0);
        calc.add_bar(104.0, 100.0, 102.0);

        let atr = calc.calculate();
        assert!(atr.is_some());
        assert!(atr.unwrap() > 0.0);
    }

    #[test]
    fn test_trailing_optimizer() {
        let prices = vec![100.0, 105.0, 110.0, 115.0, 120.0, 115.0, 110.0, 105.0];
        let optimizer = TrailingOptimizer::new(prices);

        let (best_distance, best_pnl) = optimizer.optimize_parameters(
            100.0,
            Side::Buy,
            1.0,
            1.0..10.0,
            10,
        ).unwrap();

        assert!(best_distance > 0.0);
        println!("Best distance: {}%, PnL: {}", best_distance, best_pnl);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать различные типы Trailing Stop
- Защищать прибыль при трендовых движениях
- Оптимизировать параметры через backtesting
- Интегрировать trailing stops с торговыми стратегиями
- Рассчитывать защищённую прибыль (protected P&L)

Практические навыки:
- Динамическое управление stop orders
- Расчёт ATR и других индикаторов волатильности
- Optimization через parameter scanning
- Risk management для открытых позиций
- Создание adaptive защитных механизмов
