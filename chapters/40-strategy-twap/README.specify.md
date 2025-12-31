# Глава 40: TWAP алгоритм

## Цель главы
Реализовать TWAP (Time-Weighted Average Price) - алгоритм исполнения крупных ордеров через равномерное распределение во времени, минимизировать market impact и оптимизировать execution качество.

## Темы для освещения

### 40.1 Принципы TWAP
- Разбиение крупного ордера на части
- Равномерное распределение во времени
- Минимизация market impact
- Execution через fixed time intervals
- Применение для институциональной торговли

### 40.2 Параметры TWAP
- Total quantity - общий объём для исполнения
- Time window - временное окно исполнения
- Number of slices - количество частей
- Order type (Limit vs Market)
- Aggressiveness level

### 40.3 Стратегии размещения
- Passive execution - только limit orders
- Aggressive execution - market orders
- Adaptive - mix of limit and market
- Price improvement opportunities
- Managing unfilled orders

### 40.4 Мониторинг и адаптация
- Tracking execution progress
- Fill rate monitoring
- Slippage measurement
- Adaptive sizing при низкой ликвидности
- Emergency cancellation

## Практические задания

1. Реализовать базовый TWAP алгоритм
2. Добавить различные режимы агрессивности
3. Реализовать tracking прогресса исполнения
4. Создать adaptive sizing механизм
5. Добавить расчёт execution quality метрик

## Код для главы

```rust
use chrono::{DateTime, Utc, Duration};
use std::collections::VecDeque;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum ExecutionMode {
    Passive,     // Только limit orders
    Aggressive,  // Market orders
    Adaptive,    // Mix, адаптируется к ситуации
}

// Конфигурация TWAP
#[derive(Debug, Clone)]
pub struct TWAPConfig {
    pub symbol: String,
    pub side: Side,
    pub total_quantity: f64,
    pub time_window_seconds: i64,
    pub num_slices: usize,
    pub execution_mode: ExecutionMode,
    pub limit_price: Option<f64>,  // Для Passive mode
    pub max_participation_rate: f64,  // Максимальный % от volume
}

impl TWAPConfig {
    pub fn validate(&self) -> Result<(), String> {
        if self.total_quantity <= 0.0 {
            return Err("Total quantity must be positive".to_string());
        }

        if self.num_slices == 0 {
            return Err("Number of slices must be at least 1".to_string());
        }

        if self.time_window_seconds <= 0 {
            return Err("Time window must be positive".to_string());
        }

        if self.max_participation_rate <= 0.0 || self.max_participation_rate > 1.0 {
            return Err("Max participation rate must be between 0 and 1".to_string());
        }

        Ok(())
    }

    pub fn slice_quantity(&self) -> f64 {
        self.total_quantity / self.num_slices as f64
    }

    pub fn interval_duration(&self) -> Duration {
        Duration::seconds(self.time_window_seconds / self.num_slices as i64)
    }
}

// Slice для исполнения
#[derive(Debug, Clone)]
pub struct TWAPSlice {
    pub slice_id: usize,
    pub scheduled_time: DateTime<Utc>,
    pub target_quantity: f64,
    pub filled_quantity: f64,
    pub order_id: Option<String>,
    pub is_completed: bool,
}

impl TWAPSlice {
    pub fn new(slice_id: usize, scheduled_time: DateTime<Utc>, target_quantity: f64) -> Self {
        Self {
            slice_id,
            scheduled_time,
            target_quantity,
            filled_quantity: 0.0,
            order_id: None,
            is_completed: false,
        }
    }

    pub fn remaining_quantity(&self) -> f64 {
        self.target_quantity - self.filled_quantity
    }

    pub fn fill_rate(&self) -> f64 {
        if self.target_quantity == 0.0 {
            0.0
        } else {
            self.filled_quantity / self.target_quantity
        }
    }
}

// Fill информация
#[derive(Debug, Clone)]
pub struct Fill {
    pub timestamp: DateTime<Utc>,
    pub price: f64,
    pub quantity: f64,
}

// TWAP стратегия
pub struct TWAPStrategy {
    config: TWAPConfig,
    slices: Vec<TWAPSlice>,
    fills: Vec<Fill>,
    start_time: Option<DateTime<Utc>>,
    current_slice_index: usize,
    is_active: bool,
    benchmark_price: Option<f64>,  // Для расчёта slippage
}

impl TWAPStrategy {
    pub fn new(config: TWAPConfig) -> Result<Self, String> {
        config.validate()?;

        Ok(Self {
            config,
            slices: Vec::new(),
            fills: Vec::new(),
            start_time: None,
            current_slice_index: 0,
            is_active: false,
            benchmark_price: None,
        })
    }

    pub fn start(&mut self, start_time: DateTime<Utc>, benchmark_price: f64) {
        self.start_time = Some(start_time);
        self.benchmark_price = Some(benchmark_price);
        self.is_active = true;

        // Создаём slices
        self.slices = self.create_slices(start_time);
        self.current_slice_index = 0;
    }

    fn create_slices(&self, start_time: DateTime<Utc>) -> Vec<TWAPSlice> {
        let mut slices = Vec::new();
        let interval = self.config.interval_duration();
        let slice_qty = self.config.slice_quantity();

        for i in 0..self.config.num_slices {
            let scheduled_time = start_time + interval * i as i32;
            slices.push(TWAPSlice::new(i, scheduled_time, slice_qty));
        }

        slices
    }

    // Проверка, нужно ли отправлять новый slice
    pub fn should_execute_slice(&self, current_time: DateTime<Utc>) -> Option<&TWAPSlice> {
        if !self.is_active {
            return None;
        }

        if self.current_slice_index >= self.slices.len() {
            return None;
        }

        let slice = &self.slices[self.current_slice_index];

        if current_time >= slice.scheduled_time && !slice.is_completed {
            Some(slice)
        } else {
            None
        }
    }

    // Получить параметры ордера для текущего slice
    pub fn get_order_params(&self, current_price: f64, current_volume: f64) -> Option<(f64, Option<f64>)> {
        let slice = self.slices.get(self.current_slice_index)?;
        let remaining = slice.remaining_quantity();

        if remaining <= 0.0 {
            return None;
        }

        // Проверяем participation rate
        let max_allowed = current_volume * self.config.max_participation_rate;
        let order_quantity = remaining.min(max_allowed);

        if order_quantity <= 0.0 {
            return None;
        }

        // Определяем цену в зависимости от execution mode
        let order_price = match self.config.execution_mode {
            ExecutionMode::Passive => {
                // Limit order на лучшей цене или заданной limit_price
                self.config.limit_price.or(Some(current_price))
            }
            ExecutionMode::Aggressive => {
                // Market order
                None
            }
            ExecutionMode::Adaptive => {
                // Адаптивно выбираем
                self.adaptive_price(current_price, slice)
            }
        };

        Some((order_quantity, order_price))
    }

    fn adaptive_price(&self, current_price: f64, slice: &TWAPSlice) -> Option<f64> {
        // Если fill rate низкий, становимся агрессивнее
        let fill_rate = slice.fill_rate();

        if fill_rate < 0.3 {
            // Очень агрессивно - market
            None
        } else if fill_rate < 0.7 {
            // Умеренно - limit на текущей цене
            Some(current_price)
        } else {
            // Пассивно - limit на лучшей цене
            match self.config.side {
                Side::Buy => Some(current_price * 0.9995),  // Чуть ниже
                Side::Sell => Some(current_price * 1.0005), // Чуть выше
            }
        }
    }

    // Регистрация отправленного ордера
    pub fn register_order(&mut self, order_id: String) {
        if let Some(slice) = self.slices.get_mut(self.current_slice_index) {
            slice.order_id = Some(order_id);
        }
    }

    // Обработка fill
    pub fn on_fill(&mut self, order_id: &str, price: f64, quantity: f64) {
        // Находим соответствующий slice
        if let Some(slice) = self.slices.iter_mut()
            .find(|s| s.order_id.as_deref() == Some(order_id))
        {
            slice.filled_quantity += quantity;

            let fill = Fill {
                timestamp: Utc::now(),
                price,
                quantity,
            };
            self.fills.push(fill);

            // Если slice полностью заполнен, переходим к следующему
            if slice.filled_quantity >= slice.target_quantity {
                slice.is_completed = true;
                self.current_slice_index += 1;

                // Проверяем, не закончились ли slices
                if self.current_slice_index >= self.slices.len() {
                    self.is_active = false;
                }
            }
        }
    }

    // Обработка частичного fill с timeout
    pub fn on_slice_timeout(&mut self, current_time: DateTime<Utc>) {
        if let Some(slice) = self.slices.get_mut(self.current_slice_index) {
            if current_time > slice.scheduled_time + self.config.interval_duration() {
                // Время вышло, переходим к следующему slice
                slice.is_completed = true;
                self.current_slice_index += 1;

                if self.current_slice_index >= self.slices.len() {
                    self.is_active = false;
                }
            }
        }
    }

    // Статистика исполнения
    pub fn get_stats(&self) -> TWAPStats {
        let total_filled: f64 = self.fills.iter().map(|f| f.quantity).sum();
        let avg_price = self.average_fill_price();
        let slippage = self.calculate_slippage();
        let fill_rate = if self.config.total_quantity > 0.0 {
            total_filled / self.config.total_quantity
        } else {
            0.0
        };

        let completed_slices = self.slices.iter().filter(|s| s.is_completed).count();
        let progress = if self.slices.is_empty() {
            0.0
        } else {
            completed_slices as f64 / self.slices.len() as f64
        };

        TWAPStats {
            total_target: self.config.total_quantity,
            total_filled,
            fill_rate,
            average_price: avg_price,
            slippage_bps: slippage,
            completed_slices,
            total_slices: self.slices.len(),
            progress,
            is_completed: !self.is_active && self.current_slice_index >= self.slices.len(),
        }
    }

    fn average_fill_price(&self) -> f64 {
        if self.fills.is_empty() {
            return 0.0;
        }

        let total_value: f64 = self.fills.iter()
            .map(|f| f.price * f.quantity)
            .sum();
        let total_quantity: f64 = self.fills.iter()
            .map(|f| f.quantity)
            .sum();

        if total_quantity > 0.0 {
            total_value / total_quantity
        } else {
            0.0
        }
    }

    fn calculate_slippage(&self) -> f64 {
        let avg_price = self.average_fill_price();
        let benchmark = match self.benchmark_price {
            Some(p) => p,
            None => return 0.0,
        };

        if benchmark == 0.0 {
            return 0.0;
        }

        let slippage = match self.config.side {
            Side::Buy => (avg_price - benchmark) / benchmark,
            Side::Sell => (benchmark - avg_price) / benchmark,
        };

        slippage * 10000.0  // В basis points
    }

    pub fn cancel(&mut self) {
        self.is_active = false;
    }

    pub fn get_fills(&self) -> &[Fill] {
        &self.fills
    }
}

#[derive(Debug, Clone)]
pub struct TWAPStats {
    pub total_target: f64,
    pub total_filled: f64,
    pub fill_rate: f64,
    pub average_price: f64,
    pub slippage_bps: f64,
    pub completed_slices: usize,
    pub total_slices: usize,
    pub progress: f64,
    pub is_completed: bool,
}

impl TWAPStats {
    pub fn print_summary(&self) {
        println!("\n=== TWAP Execution Summary ===");
        println!("Target: {:.4}", self.total_target);
        println!("Filled: {:.4} ({:.1}%)", self.total_filled, self.fill_rate * 100.0);
        println!("Average Price: ${:.2}", self.average_price);
        println!("Slippage: {:.2} bps", self.slippage_bps);
        println!("Progress: {}/{} slices ({:.1}%)",
            self.completed_slices,
            self.total_slices,
            self.progress * 100.0
        );
        println!("Status: {}", if self.is_completed { "Completed" } else { "In Progress" });
    }
}

// TWAP Scheduler - управляет несколькими TWAP одновременно
pub struct TWAPScheduler {
    strategies: Vec<TWAPStrategy>,
}

impl TWAPScheduler {
    pub fn new() -> Self {
        Self {
            strategies: Vec::new(),
        }
    }

    pub fn add_twap(&mut self, strategy: TWAPStrategy) {
        self.strategies.push(strategy);
    }

    pub fn update(&mut self, current_time: DateTime<Utc>, current_price: f64, current_volume: f64)
        -> Vec<(usize, f64, Option<f64>)>  // (strategy_id, quantity, price)
    {
        let mut orders = Vec::new();

        for (i, strategy) in self.strategies.iter_mut().enumerate() {
            if let Some(_slice) = strategy.should_execute_slice(current_time) {
                if let Some((qty, price)) = strategy.get_order_params(current_price, current_volume) {
                    orders.push((i, qty, price));
                }
            }

            // Проверяем timeout
            strategy.on_slice_timeout(current_time);
        }

        orders
    }

    pub fn get_combined_stats(&self) -> Vec<TWAPStats> {
        self.strategies.iter()
            .map(|s| s.get_stats())
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_twap_config() {
        let config = TWAPConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 10.0,
            time_window_seconds: 3600,
            num_slices: 10,
            execution_mode: ExecutionMode::Passive,
            limit_price: Some(50000.0),
            max_participation_rate: 0.1,
        };

        assert!(config.validate().is_ok());
        assert_eq!(config.slice_quantity(), 1.0);
        assert_eq!(config.interval_duration(), Duration::seconds(360));
    }

    #[test]
    fn test_twap_slices_creation() {
        let config = TWAPConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 10.0,
            time_window_seconds: 600,
            num_slices: 5,
            execution_mode: ExecutionMode::Passive,
            limit_price: None,
            max_participation_rate: 0.1,
        };

        let mut strategy = TWAPStrategy::new(config).unwrap();
        let start = Utc::now();
        strategy.start(start, 50000.0);

        assert_eq!(strategy.slices.len(), 5);
        assert_eq!(strategy.slices[0].target_quantity, 2.0);

        // Проверяем интервалы
        let interval = Duration::seconds(120);
        for i in 1..strategy.slices.len() {
            let expected = start + interval * i as i32;
            assert_eq!(strategy.slices[i].scheduled_time, expected);
        }
    }

    #[test]
    fn test_twap_execution() {
        let config = TWAPConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 10.0,
            time_window_seconds: 600,
            num_slices: 5,
            execution_mode: ExecutionMode::Aggressive,
            limit_price: None,
            max_participation_rate: 0.5,
        };

        let mut strategy = TWAPStrategy::new(config).unwrap();
        let start = Utc::now();
        strategy.start(start, 50000.0);

        // Первый slice
        assert!(strategy.should_execute_slice(start).is_some());

        let (qty, price) = strategy.get_order_params(50000.0, 10.0).unwrap();
        assert_eq!(qty, 2.0);  // slice_quantity
        assert_eq!(price, None);  // Market order

        strategy.register_order("ORD-1".to_string());
        strategy.on_fill("ORD-1", 50100.0, 2.0);

        let stats = strategy.get_stats();
        assert_eq!(stats.total_filled, 2.0);
        assert_eq!(stats.fill_rate, 0.2);
        assert_eq!(stats.completed_slices, 1);
    }

    #[test]
    fn test_slippage_calculation() {
        let config = TWAPConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 1.0,
            time_window_seconds: 60,
            num_slices: 1,
            execution_mode: ExecutionMode::Aggressive,
            limit_price: None,
            max_participation_rate: 1.0,
        };

        let mut strategy = TWAPStrategy::new(config).unwrap();
        strategy.start(Utc::now(), 50000.0);

        strategy.register_order("ORD-1".to_string());
        strategy.on_fill("ORD-1", 50050.0, 1.0);

        let stats = strategy.get_stats();
        // Slippage = (50050 - 50000) / 50000 * 10000 = 10 bps
        assert!((stats.slippage_bps - 10.0).abs() < 0.1);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать TWAP алгоритм исполнения
- Управлять разбиением крупных ордеров на части
- Измерять execution quality (slippage, fill rate)
- Адаптировать агрессивность в зависимости от условий
- Координировать несколько TWAP одновременно

Практические навыки:
- Реализация алгоритмических execution стратегий
- Работа с временными интервалами и scheduling
- Расчёт transaction cost analysis метрик
- Adaptive execution based на market conditions
- Production-grade execution quality monitoring
