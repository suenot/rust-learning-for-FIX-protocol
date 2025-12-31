# Глава 42: Iceberg Orders

## Цель главы
Реализовать стратегию Iceberg Orders - метод скрытия крупных ордеров через показ только небольшой видимой части, научиться управлять visibility, автоматически пополнять видимую часть и минимизировать информационный leakage.

## Темы для освещения

### 42.1 Принципы Iceberg Orders
- Скрытие истинного размера ордера
- Visible quantity vs Hidden quantity
- Автоматическое пополнение видимой части
- Минимизация market impact
- Защита от front-running

### 42.2 Параметры Iceberg
- Total quantity - полный размер ордера
- Display quantity - видимая часть
- Refresh strategy - когда пополнять
- Price strategy - изменение цены при пополнении
- Randomization для unpredictability

### 42.3 Стратегии пополнения
- Immediate refresh - сразу после fill
- Delayed refresh - с задержкой
- Partial refresh - не полное пополнение
- Random sizing - случайные размеры
- Adaptive refresh на основе market activity

### 42.4 Риски и ограничения
- Обнаружение iceberg patterns
- Queue position loss при refresh
- Regulatory requirements
- Exchange-specific rules
- Cost-benefit analysis

## Практические задания

1. Реализовать базовую Iceberg стратегию
2. Добавить различные refresh strategies
3. Реализовать randomization механизмы
4. Создать adaptive refresh logic
5. Добавить мониторинг и анализ эффективности

## Код для главы

```rust
use chrono::{DateTime, Utc, Duration};
use rand::Rng;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum RefreshStrategy {
    Immediate,      // Сразу после fill
    Delayed,        // С фиксированной задержкой
    Random,         // Случайная задержка
    Adaptive,       // На основе market activity
}

// Конфигурация Iceberg
#[derive(Debug, Clone)]
pub struct IcebergConfig {
    pub symbol: String,
    pub side: Side,
    pub total_quantity: f64,
    pub display_quantity: f64,
    pub limit_price: f64,
    pub refresh_strategy: RefreshStrategy,
    pub refresh_delay_ms: u64,
    pub randomize_display: bool,
    pub display_variance_pct: f64,  // Variance для randomization
    pub max_slices: usize,          // Максимальное количество refreshes
}

impl IcebergConfig {
    pub fn validate(&self) -> Result<(), String> {
        if self.total_quantity <= 0.0 {
            return Err("Total quantity must be positive".to_string());
        }

        if self.display_quantity <= 0.0 {
            return Err("Display quantity must be positive".to_string());
        }

        if self.display_quantity > self.total_quantity {
            return Err("Display quantity cannot exceed total quantity".to_string());
        }

        if self.limit_price <= 0.0 {
            return Err("Limit price must be positive".to_string());
        }

        Ok(())
    }

    pub fn get_display_quantity(&self) -> f64 {
        if !self.randomize_display {
            return self.display_quantity;
        }

        let mut rng = rand::thread_rng();
        let variance = self.display_quantity * self.display_variance_pct / 100.0;
        let min = self.display_quantity - variance;
        let max = self.display_quantity + variance;

        rng.gen_range(min..=max)
    }
}

// Slice ордера (одна видимая часть)
#[derive(Debug, Clone)]
pub struct IcebergSlice {
    pub slice_id: usize,
    pub order_id: Option<String>,
    pub displayed_quantity: f64,
    pub filled_quantity: f64,
    pub created_at: DateTime<Utc>,
    pub filled_at: Option<DateTime<Utc>>,
    pub is_active: bool,
}

impl IcebergSlice {
    pub fn new(slice_id: usize, displayed_quantity: f64) -> Self {
        Self {
            slice_id,
            order_id: None,
            displayed_quantity,
            filled_quantity: 0.0,
            created_at: Utc::now(),
            filled_at: None,
            is_active: false,
        }
    }

    pub fn remaining_quantity(&self) -> f64 {
        self.displayed_quantity - self.filled_quantity
    }

    pub fn is_filled(&self) -> bool {
        self.filled_quantity >= self.displayed_quantity
    }
}

// Fill информация
#[derive(Debug, Clone)]
pub struct Fill {
    pub timestamp: DateTime<Utc>,
    pub price: f64,
    pub quantity: f64,
}

// Iceberg Strategy
pub struct IcebergStrategy {
    config: IcebergConfig,
    slices: Vec<IcebergSlice>,
    current_slice_id: usize,
    total_filled: f64,
    fills: Vec<Fill>,
    is_active: bool,
    last_refresh_time: Option<DateTime<Utc>>,
}

impl IcebergStrategy {
    pub fn new(config: IcebergConfig) -> Result<Self, String> {
        config.validate()?;

        Ok(Self {
            config,
            slices: Vec::new(),
            current_slice_id: 0,
            total_filled: 0.0,
            fills: Vec::new(),
            is_active: false,
            last_refresh_time: None,
        })
    }

    pub fn start(&mut self) -> Result<IcebergSlice, String> {
        if self.is_active {
            return Err("Iceberg already active".to_string());
        }

        self.is_active = true;

        // Создаём первый slice
        let slice = self.create_new_slice();
        Ok(slice)
    }

    fn create_new_slice(&mut self) -> IcebergSlice {
        let remaining = self.config.total_quantity - self.total_filled;
        let display_qty = self.config.get_display_quantity().min(remaining);

        let mut slice = IcebergSlice::new(self.current_slice_id, display_qty);
        slice.is_active = true;

        self.slices.push(slice.clone());
        self.current_slice_id += 1;
        self.last_refresh_time = Some(Utc::now());

        slice
    }

    // Регистрация отправленного ордера
    pub fn register_order(&mut self, order_id: String) {
        if let Some(slice) = self.slices.last_mut() {
            slice.order_id = Some(order_id);
        }
    }

    // Обработка fill
    pub fn on_fill(&mut self, order_id: &str, price: f64, quantity: f64) -> Option<IcebergSlice> {
        // Находим соответствующий slice
        let slice = self.slices.iter_mut()
            .find(|s| s.order_id.as_deref() == Some(order_id))?;

        slice.filled_quantity += quantity;
        self.total_filled += quantity;

        let fill = Fill {
            timestamp: Utc::now(),
            price,
            quantity,
        };
        self.fills.push(fill);

        // Проверяем, заполнен ли slice
        if slice.is_filled() {
            slice.is_active = false;
            slice.filled_at = Some(Utc::now());

            // Проверяем, нужно ли создавать новый slice
            if self.should_create_new_slice() {
                return Some(self.create_new_slice());
            } else {
                self.is_active = false;
            }
        }

        None
    }

    fn should_create_new_slice(&self) -> bool {
        // Проверяем, не исполнен ли весь ордер
        if self.total_filled >= self.config.total_quantity {
            return false;
        }

        // Проверяем лимит на количество slices
        if self.slices.len() >= self.config.max_slices {
            return false;
        }

        true
    }

    // Проверка, нужно ли делать refresh (для delayed strategies)
    pub fn should_refresh(&self, current_time: DateTime<Utc>) -> bool {
        if !self.is_active {
            return false;
        }

        // Если текущий slice активен, не нужно refresh
        if let Some(current_slice) = self.slices.last() {
            if current_slice.is_active && !current_slice.is_filled() {
                return false;
            }
        }

        match self.config.refresh_strategy {
            RefreshStrategy::Immediate => {
                // Immediate всегда возвращает новый slice в on_fill
                false
            }
            RefreshStrategy::Delayed => {
                if let Some(last_refresh) = self.last_refresh_time {
                    let elapsed = current_time.signed_duration_since(last_refresh);
                    elapsed >= Duration::milliseconds(self.config.refresh_delay_ms as i64)
                } else {
                    true
                }
            }
            RefreshStrategy::Random => {
                if let Some(last_refresh) = self.last_refresh_time {
                    let mut rng = rand::thread_rng();
                    let random_delay = rng.gen_range(
                        self.config.refresh_delay_ms / 2
                        ..=self.config.refresh_delay_ms * 2
                    );
                    let elapsed = current_time.signed_duration_since(last_refresh);
                    elapsed >= Duration::milliseconds(random_delay as i64)
                } else {
                    true
                }
            }
            RefreshStrategy::Adaptive => {
                // В реальности адаптируемся к market activity
                if let Some(last_refresh) = self.last_refresh_time {
                    let elapsed = current_time.signed_duration_since(last_refresh);
                    elapsed >= Duration::milliseconds(self.config.refresh_delay_ms as i64)
                } else {
                    true
                }
            }
        }
    }

    pub fn manual_refresh(&mut self) -> Option<IcebergSlice> {
        if !self.is_active || !self.should_create_new_slice() {
            return None;
        }

        Some(self.create_new_slice())
    }

    // Отмена текущего slice
    pub fn cancel_current_slice(&mut self) -> Option<String> {
        if let Some(slice) = self.slices.last_mut() {
            if slice.is_active {
                slice.is_active = false;
                return slice.order_id.clone();
            }
        }
        None
    }

    pub fn cancel_all(&mut self) {
        self.is_active = false;
        for slice in &mut self.slices {
            slice.is_active = false;
        }
    }

    // Статистика
    pub fn get_stats(&self) -> IcebergStats {
        let fill_rate = if self.config.total_quantity > 0.0 {
            self.total_filled / self.config.total_quantity
        } else {
            0.0
        };

        let avg_fill_price = if !self.fills.is_empty() {
            let total_value: f64 = self.fills.iter()
                .map(|f| f.price * f.quantity)
                .sum();
            let total_qty: f64 = self.fills.iter()
                .map(|f| f.quantity)
                .sum();

            if total_qty > 0.0 {
                total_value / total_qty
            } else {
                0.0
            }
        } else {
            0.0
        };

        let avg_slice_lifetime = if !self.slices.is_empty() {
            let total_lifetime: i64 = self.slices.iter()
                .filter_map(|s| {
                    s.filled_at.map(|filled| {
                        filled.signed_duration_since(s.created_at).num_milliseconds()
                    })
                })
                .sum();

            let completed_slices = self.slices.iter()
                .filter(|s| s.filled_at.is_some())
                .count();

            if completed_slices > 0 {
                total_lifetime as f64 / completed_slices as f64
            } else {
                0.0
            }
        } else {
            0.0
        };

        IcebergStats {
            total_target: self.config.total_quantity,
            total_filled: self.total_filled,
            fill_rate,
            average_fill_price: avg_fill_price,
            num_slices: self.slices.len(),
            num_fills: self.fills.len(),
            average_slice_lifetime_ms: avg_slice_lifetime,
            is_active: self.is_active,
            is_completed: self.total_filled >= self.config.total_quantity,
        }
    }

    pub fn get_current_slice(&self) -> Option<&IcebergSlice> {
        self.slices.last()
    }

    pub fn get_all_slices(&self) -> &[IcebergSlice] {
        &self.slices
    }
}

#[derive(Debug, Clone)]
pub struct IcebergStats {
    pub total_target: f64,
    pub total_filled: f64,
    pub fill_rate: f64,
    pub average_fill_price: f64,
    pub num_slices: usize,
    pub num_fills: usize,
    pub average_slice_lifetime_ms: f64,
    pub is_active: bool,
    pub is_completed: bool,
}

impl IcebergStats {
    pub fn print_summary(&self) {
        println!("\n=== Iceberg Order Summary ===");
        println!("Target: {:.4}", self.total_target);
        println!("Filled: {:.4} ({:.1}%)", self.total_filled, self.fill_rate * 100.0);
        println!("Average Price: ${:.2}", self.average_fill_price);
        println!("Slices Used: {}", self.num_slices);
        println!("Total Fills: {}", self.num_fills);
        println!("Avg Slice Lifetime: {:.0}ms", self.average_slice_lifetime_ms);
        println!("Status: {}", if self.is_completed {
            "Completed"
        } else if self.is_active {
            "Active"
        } else {
            "Cancelled"
        });
    }

    // Метрика эффективности скрытия
    pub fn concealment_efficiency(&self) -> f64 {
        if self.num_slices == 0 {
            return 0.0;
        }

        // Чем больше slices при том же объёме, тем лучше скрытие
        // Простая метрика: fills_per_slice (меньше = лучше)
        self.num_fills as f64 / self.num_slices as f64
    }
}

// Iceberg Detector - попытка обнаружить iceberg orders в market data
pub struct IcebergDetector {
    symbol: String,
    recent_orders: Vec<(DateTime<Utc>, f64, f64)>,  // (time, price, size)
    detection_window_ms: i64,
}

impl IcebergDetector {
    pub fn new(symbol: String, detection_window_ms: i64) -> Self {
        Self {
            symbol,
            recent_orders: Vec::new(),
            detection_window_ms,
        }
    }

    pub fn add_order(&mut self, timestamp: DateTime<Utc>, price: f64, size: f64) {
        // Удаляем старые записи
        let cutoff = timestamp - Duration::milliseconds(self.detection_window_ms);
        self.recent_orders.retain(|(t, _, _)| *t > cutoff);

        self.recent_orders.push((timestamp, price, size));
    }

    // Обнаружение паттерна iceberg
    pub fn detect_iceberg_pattern(&self, price_tolerance: f64, min_occurrences: usize) -> bool {
        if self.recent_orders.len() < min_occurrences {
            return false;
        }

        // Группируем ордера по цене (с tolerance)
        let mut price_groups: Vec<Vec<f64>> = Vec::new();

        for (_, price, size) in &self.recent_orders {
            let mut found_group = false;

            for group in &mut price_groups {
                if let Some(&first_price) = group.first() {
                    if (price - first_price).abs() <= price_tolerance {
                        group.push(*size);
                        found_group = true;
                        break;
                    }
                }
            }

            if !found_group {
                price_groups.push(vec![*size]);
            }
        }

        // Ищем группы с похожими размерами
        for group in price_groups {
            if group.len() >= min_occurrences {
                let avg_size = group.iter().sum::<f64>() / group.len() as f64;
                let variance = group.iter()
                    .map(|&s| (s - avg_size).powi(2))
                    .sum::<f64>() / group.len() as f64;

                // Низкая variance = подозрение на iceberg
                if variance < avg_size * 0.1 {
                    return true;
                }
            }
        }

        false
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_iceberg_config() {
        let config = IcebergConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 10.0,
            display_quantity: 1.0,
            limit_price: 50000.0,
            refresh_strategy: RefreshStrategy::Immediate,
            refresh_delay_ms: 0,
            randomize_display: false,
            display_variance_pct: 0.0,
            max_slices: 20,
        };

        assert!(config.validate().is_ok());
        assert_eq!(config.get_display_quantity(), 1.0);
    }

    #[test]
    fn test_iceberg_execution() {
        let config = IcebergConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 5.0,
            display_quantity: 1.0,
            limit_price: 50000.0,
            refresh_strategy: RefreshStrategy::Immediate,
            refresh_delay_ms: 0,
            randomize_display: false,
            display_variance_pct: 0.0,
            max_slices: 10,
        };

        let mut strategy = IcebergStrategy::new(config).unwrap();

        // Начинаем
        let first_slice = strategy.start().unwrap();
        assert_eq!(first_slice.displayed_quantity, 1.0);

        strategy.register_order("ORD-1".to_string());

        // Первый fill
        let new_slice = strategy.on_fill("ORD-1", 50000.0, 1.0);
        assert!(new_slice.is_some());  // Должен создаться новый slice
        assert_eq!(strategy.total_filled, 1.0);

        let slice2 = new_slice.unwrap();
        assert_eq!(slice2.displayed_quantity, 1.0);
        strategy.register_order("ORD-2".to_string());

        // Продолжаем исполнение
        strategy.on_fill("ORD-2", 50001.0, 1.0);
        assert_eq!(strategy.total_filled, 2.0);

        let stats = strategy.get_stats();
        assert_eq!(stats.num_slices, 3);  // 2 completed + 1 new
        assert_eq!(stats.fill_rate, 0.4);
    }

    #[test]
    fn test_iceberg_completion() {
        let config = IcebergConfig {
            symbol: "BTCUSD".to_string(),
            side: Side::Buy,
            total_quantity: 2.0,
            display_quantity: 1.0,
            limit_price: 50000.0,
            refresh_strategy: RefreshStrategy::Immediate,
            refresh_delay_ms: 0,
            randomize_display: false,
            display_variance_pct: 0.0,
            max_slices: 10,
        };

        let mut strategy = IcebergStrategy::new(config).unwrap();
        strategy.start().unwrap();

        strategy.register_order("ORD-1".to_string());
        strategy.on_fill("ORD-1", 50000.0, 1.0);

        strategy.register_order("ORD-2".to_string());
        let new_slice = strategy.on_fill("ORD-2", 50000.0, 1.0);

        assert!(new_slice.is_none());  // Всё исполнено, новый slice не нужен
        assert!(!strategy.is_active);

        let stats = strategy.get_stats();
        assert!(stats.is_completed);
        assert_eq!(stats.fill_rate, 1.0);
    }

    #[test]
    fn test_iceberg_detector() {
        let mut detector = IcebergDetector::new("BTCUSD".to_string(), 10000);

        let now = Utc::now();

        // Добавляем похожие ордера (подозрение на iceberg)
        for i in 0..5 {
            detector.add_order(
                now + Duration::seconds(i),
                50000.0,
                1.0,
            );
        }

        let is_iceberg = detector.detect_iceberg_pattern(1.0, 3);
        assert!(is_iceberg);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать Iceberg Orders стратегию
- Управлять видимостью крупных ордеров
- Применять различные refresh strategies
- Анализировать эффективность скрытия
- Обнаруживать iceberg patterns в рыночных данных

Практические навыки:
- Реализация сложных order management стратегий
- Работа с randomization для unpredictability
- Мониторинг lifetime и performance метрик
- Pattern recognition в market data
- Балансировка между скрытием и execution quality
