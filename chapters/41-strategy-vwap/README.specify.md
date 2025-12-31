# Глава 41: VWAP алгоритм

## Цель главы
Реализовать VWAP (Volume-Weighted Average Price) - алгоритм исполнения, который распределяет ордера пропорционально историческим паттернам объёма для минимизации market impact и достижения лучшей цены исполнения.

## Темы для освещения

### 41.1 Принципы VWAP
- Volume-weighted распределение ордеров
- Следование historical volume patterns
- Минимизация market impact через liquidity alignment
- Benchmark для execution quality
- Применение в institutional trading

### 41.2 Volume Profile
- Historical intraday volume patterns
- Volume distribution по времени суток
- Типичные паттерны (U-shaped, J-shaped)
- Seasonal adjustments
- Holiday и event effects

### 41.3 Параметры VWAP
- Total quantity для исполнения
- Time window
- Historical lookback period
- Target participation rate
- Aggressiveness level

### 41.4 Execution и мониторинг
- Real-time VWAP tracking
- Deviation от benchmark
- Adaptive order sizing
- Catch-up механизм
- Performance attribution

## Практические задания

1. Реализовать VWAP алгоритм с historical volume profile
2. Создать систему расчёта intraday volume distribution
3. Реализовать real-time VWAP tracking
4. Добавить adaptive sizing при отклонениях
5. Создать performance analysis и reporting

## Код для главы

```rust
use chrono::{DateTime, Utc, Timelike, Duration};
use std::collections::HashMap;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

// Volume Profile - исторические паттерны объёма
#[derive(Debug, Clone)]
pub struct VolumeProfile {
    // Час -> процент от дневного объёма
    hourly_distribution: HashMap<u32, f64>,
    total_daily_volume: f64,
}

impl VolumeProfile {
    pub fn new() -> Self {
        Self {
            hourly_distribution: HashMap::new(),
            total_daily_volume: 0.0,
        }
    }

    // Создать типичный U-shaped профиль (высокие объёмы в начале и конце дня)
    pub fn create_u_shaped() -> Self {
        let mut distribution = HashMap::new();

        // Распределение для типичного trading дня (UTC)
        let profile = vec![
            (0, 2.0), (1, 1.5), (2, 1.0), (3, 0.8), (4, 0.7), (5, 0.6),
            (6, 1.0), (7, 2.0), (8, 4.0), (9, 6.0), (10, 5.0), (11, 4.5),
            (12, 4.0), (13, 4.5), (14, 5.0), (15, 5.5), (16, 6.0), (17, 7.0),
            (18, 6.0), (19, 5.0), (20, 4.0), (21, 3.0), (22, 2.5), (23, 2.0),
        ];

        for (hour, pct) in profile {
            distribution.insert(hour, pct);
        }

        Self {
            hourly_distribution: distribution,
            total_daily_volume: 100.0,  // Нормализовано к 100%
        }
    }

    // Загрузить из исторических данных
    pub fn from_historical_data(hourly_volumes: Vec<(u32, f64)>) -> Self {
        let total: f64 = hourly_volumes.iter().map(|(_, v)| v).sum();

        let mut distribution = HashMap::new();
        for (hour, volume) in hourly_volumes {
            let percentage = if total > 0.0 {
                (volume / total) * 100.0
            } else {
                0.0
            };
            distribution.insert(hour, percentage);
        }

        Self {
            hourly_distribution: distribution,
            total_daily_volume: total,
        }
    }

    // Получить ожидаемый процент объёма для часа
    pub fn get_hour_percentage(&self, hour: u32) -> f64 {
        *self.hourly_distribution.get(&hour).unwrap_or(&0.0)
    }

    // Получить ожидаемый процент объёма до определённого времени
    pub fn get_cumulative_percentage(&self, until_hour: u32) -> f64 {
        (0..=until_hour)
            .map(|h| self.get_hour_percentage(h))
            .sum()
    }
}

// Конфигурация VWAP
#[derive(Debug, Clone)]
pub struct VWAPConfig {
    pub symbol: String,
    pub side: Side,
    pub total_quantity: f64,
    pub start_time: DateTime<Utc>,
    pub end_time: DateTime<Utc>,
    pub volume_profile: VolumeProfile,
    pub target_participation_rate: f64,  // 0.1 = 10% от market volume
    pub max_deviation_bps: f64,  // Максимальное отклонение от VWAP в bps
}

impl VWAPConfig {
    pub fn validate(&self) -> Result<(), String> {
        if self.total_quantity <= 0.0 {
            return Err("Total quantity must be positive".to_string());
        }

        if self.end_time <= self.start_time {
            return Err("End time must be after start time".to_string());
        }

        if self.target_participation_rate <= 0.0 || self.target_participation_rate > 1.0 {
            return Err("Participation rate must be between 0 and 1".to_string());
        }

        Ok(())
    }
}

// Fill информация
#[derive(Debug, Clone)]
pub struct Fill {
    pub timestamp: DateTime<Utc>,
    pub price: f64,
    pub quantity: f64,
}

// VWAP Tracker - отслеживает текущий VWAP рынка
pub struct VWAPTracker {
    trades: Vec<(DateTime<Utc>, f64, f64)>,  // (time, price, volume)
    window_start: DateTime<Utc>,
}

impl VWAPTracker {
    pub fn new(window_start: DateTime<Utc>) -> Self {
        Self {
            trades: Vec::new(),
            window_start,
        }
    }

    pub fn add_trade(&mut self, timestamp: DateTime<Utc>, price: f64, volume: f64) {
        // Добавляем только trades после window_start
        if timestamp >= self.window_start {
            self.trades.push((timestamp, price, volume));
        }
    }

    pub fn calculate_vwap(&self) -> f64 {
        if self.trades.is_empty() {
            return 0.0;
        }

        let total_value: f64 = self.trades.iter()
            .map(|(_, price, volume)| price * volume)
            .sum();

        let total_volume: f64 = self.trades.iter()
            .map(|(_, _, volume)| volume)
            .sum();

        if total_volume > 0.0 {
            total_value / total_volume
        } else {
            0.0
        }
    }

    pub fn get_total_volume(&self) -> f64 {
        self.trades.iter().map(|(_, _, v)| v).sum()
    }
}

// VWAP Strategy
pub struct VWAPStrategy {
    config: VWAPConfig,
    fills: Vec<Fill>,
    market_vwap_tracker: VWAPTracker,
    executed_quantity: f64,
    is_active: bool,
}

impl VWAPStrategy {
    pub fn new(config: VWAPConfig) -> Result<Self, String> {
        config.validate()?;

        Ok(Self {
            market_vwap_tracker: VWAPTracker::new(config.start_time),
            config,
            fills: Vec::new(),
            executed_quantity: 0.0,
            is_active: false,
        })
    }

    pub fn start(&mut self) {
        self.is_active = true;
    }

    // Обновление рыночных данных
    pub fn update_market_trade(&mut self, timestamp: DateTime<Utc>, price: f64, volume: f64) {
        self.market_vwap_tracker.add_trade(timestamp, price, volume);
    }

    // Рассчитать целевое количество для исполнения в текущий момент
    pub fn calculate_target_quantity(&self, current_time: DateTime<Utc>) -> f64 {
        if !self.is_active || current_time < self.config.start_time {
            return 0.0;
        }

        if current_time >= self.config.end_time {
            // Время вышло, нужно исполнить весь остаток
            return self.config.total_quantity - self.executed_quantity;
        }

        let current_hour = current_time.hour();
        let elapsed_pct = self.config.volume_profile.get_cumulative_percentage(current_hour);

        // Целевое количество = total * процент прошедшего времени (по volume profile)
        let target = self.config.total_quantity * (elapsed_pct / 100.0);

        // Нужно исполнить = target - уже исполненное
        (target - self.executed_quantity).max(0.0)
    }

    // Получить размер ордера с учётом participation rate
    pub fn get_order_size(&self, current_time: DateTime<Utc>, recent_market_volume: f64) -> f64 {
        let target = self.calculate_target_quantity(current_time);

        if target <= 0.0 {
            return 0.0;
        }

        // Ограничиваем participation rate
        let max_allowed = recent_market_volume * self.config.target_participation_rate;

        target.min(max_allowed)
    }

    // Проверка отклонения от VWAP
    pub fn check_vwap_deviation(&self) -> f64 {
        let market_vwap = self.market_vwap_tracker.calculate_vwap();
        let execution_vwap = self.calculate_execution_vwap();

        if market_vwap == 0.0 {
            return 0.0;
        }

        let deviation = match self.config.side {
            Side::Buy => (execution_vwap - market_vwap) / market_vwap,
            Side::Sell => (market_vwap - execution_vwap) / market_vwap,
        };

        deviation * 10000.0  // В basis points
    }

    fn calculate_execution_vwap(&self) -> f64 {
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

    // Обработка fill
    pub fn on_fill(&mut self, timestamp: DateTime<Utc>, price: f64, quantity: f64) {
        let fill = Fill {
            timestamp,
            price,
            quantity,
        };

        self.fills.push(fill);
        self.executed_quantity += quantity;

        // Проверяем завершение
        if self.executed_quantity >= self.config.total_quantity {
            self.is_active = false;
        }
    }

    // Adaptive order sizing при отставании
    pub fn get_adaptive_order_size(&self, current_time: DateTime<Utc>, recent_market_volume: f64) -> f64 {
        let base_size = self.get_order_size(current_time, recent_market_volume);
        let shortfall = self.calculate_target_quantity(current_time);

        // Если сильно отстаём, увеличиваем размер
        if shortfall > base_size * 2.0 {
            base_size * 1.5  // Агрессивнее
        } else {
            base_size
        }
    }

    pub fn get_stats(&self) -> VWAPStats {
        let market_vwap = self.market_vwap_tracker.calculate_vwap();
        let execution_vwap = self.calculate_execution_vwap();
        let deviation_bps = self.check_vwap_deviation();

        let fill_rate = if self.config.total_quantity > 0.0 {
            self.executed_quantity / self.config.total_quantity
        } else {
            0.0
        };

        VWAPStats {
            total_target: self.config.total_quantity,
            executed_quantity: self.executed_quantity,
            fill_rate,
            execution_vwap,
            market_vwap,
            deviation_bps,
            num_fills: self.fills.len(),
            is_completed: !self.is_active,
        }
    }

    pub fn cancel(&mut self) {
        self.is_active = false;
    }
}

#[derive(Debug, Clone)]
pub struct VWAPStats {
    pub total_target: f64,
    pub executed_quantity: f64,
    pub fill_rate: f64,
    pub execution_vwap: f64,
    pub market_vwap: f64,
    pub deviation_bps: f64,
    pub num_fills: usize,
    pub is_completed: bool,
}

impl VWAPStats {
    pub fn print_summary(&self) {
        println!("\n=== VWAP Execution Summary ===");
        println!("Target: {:.4}", self.total_target);
        println!("Executed: {:.4} ({:.1}%)", self.executed_quantity, self.fill_rate * 100.0);
        println!("Execution VWAP: ${:.2}", self.execution_vwap);
        println!("Market VWAP: ${:.2}", self.market_vwap);
        println!("Deviation: {:.2} bps", self.deviation_bps);
        println!("Fills: {}", self.num_fills);
        println!("Status: {}", if self.is_completed { "Completed" } else { "In Progress" });
    }

    pub fn is_good_execution(&self, max_deviation_bps: f64) -> bool {
        self.deviation_bps.abs() <= max_deviation_bps
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_volume_profile() {
        let profile = VolumeProfile::create_u_shaped();

        // Утро должно иметь высокий объём
        let morning_pct = profile.get_hour_percentage(9);
        assert!(morning_pct > 5.0);

        // Середина дня - средний
        let midday_pct = profile.get_hour_percentage(12);
        assert!(midday_pct > 3.0 && midday_pct < 6.0);

        // Вечер - высокий
        let evening_pct = profile.get_hour_percentage(17);
        assert!(evening_pct > 5.0);

        // Кумулятивный процент растёт
        let cum_9 = profile.get_cumulative_percentage(9);
        let cum_17 = profile.get_cumulative_percentage(17);
        assert!(cum_17 > cum_9);
    }

    #[test]
    fn test_vwap_tracker() {
        let start = Utc::now();
        let mut tracker = VWAPTracker::new(start);

        tracker.add_trade(start, 100.0, 10.0);
        tracker.add_trade(start + Duration::seconds(1), 110.0, 5.0);

        // VWAP = (100*10 + 110*5) / (10+5) = 1550 / 15 = 103.33
        let vwap = tracker.calculate_vwap();
        assert!((vwap - 103.33).abs() < 0.1);

        assert_eq!(tracker.get_total_volume(), 15.0);
    }

    #[test]
    fn test_vwap_strategy() {
        let profile = VolumeProfile::create_u_shaped();
        let start = Utc::now();
        let end = start + Duration::hours(8);

        let config = VWAPConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 100.0,
            start_time: start,
            end_time: end,
            volume_profile: profile,
            target_participation_rate: 0.1,
            max_deviation_bps: 10.0,
        };

        let mut strategy = VWAPStrategy::new(config).unwrap();
        strategy.start();

        // Симулируем рыночную торговлю
        strategy.update_market_trade(start, 50000.0, 10.0);
        strategy.update_market_trade(start + Duration::seconds(1), 50010.0, 5.0);

        let market_vwap = strategy.market_vwap_tracker.calculate_vwap();
        assert!(market_vwap > 50000.0 && market_vwap < 50010.0);

        // Симулируем исполнение
        strategy.on_fill(start, 50005.0, 10.0);

        let stats = strategy.get_stats();
        assert_eq!(stats.executed_quantity, 10.0);
        assert_eq!(stats.fill_rate, 0.1);
        assert_eq!(stats.execution_vwap, 50005.0);
    }

    #[test]
    fn test_target_quantity_calculation() {
        let mut profile = VolumeProfile::new();
        // Простое равномерное распределение для теста
        for hour in 0..24 {
            profile.hourly_distribution.insert(hour, 100.0 / 24.0);
        }

        let start = Utc::now().date_naive().and_hms_opt(9, 0, 0).unwrap().and_utc();
        let end = start + Duration::hours(8);

        let config = VWAPConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 100.0,
            start_time: start,
            end_time: end,
            volume_profile: profile,
            target_participation_rate: 0.1,
            max_deviation_bps: 10.0,
        };

        let strategy = VWAPStrategy::new(config).unwrap();

        // В момент старта должны стремиться к 0
        let target_at_start = strategy.calculate_target_quantity(start);
        assert!(target_at_start < 10.0);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать VWAP алгоритм исполнения
- Работать с historical volume profiles
- Отслеживать market VWAP в реальном времени
- Измерять execution quality через deviation от benchmark
- Адаптировать order sizing при отклонениях

Практические навыки:
- Работа с временными паттернами в данных
- Расчёт volume-weighted метрик
- Реализация adaptive execution алгоритмов
- Performance attribution analysis
- Institutional-grade execution strategies
