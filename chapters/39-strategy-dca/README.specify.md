# Глава 39: DCA (Dollar Cost Averaging)

## Цель главы
Реализовать стратегию Dollar Cost Averaging - систематическое инвестирование фиксированных сумм через равные промежутки времени, научиться автоматизировать накопление позиции и оптимизировать параметры входа.

## Темы для освещения

### 39.1 Принципы DCA
- Регулярные покупки фиксированной суммы
- Снижение влияния волатильности
- Усреднение цены входа
- Long-term инвестиционный подход
- Психологические преимущества

### 39.2 Параметры стратегии
- Investment amount (сумма на покупку)
- Interval (частота покупок: daily, weekly, monthly)
- Target amount (целевой объём накоплений)
- Price conditions (опциональные условия)
- Stop conditions

### 39.3 Расширенные варианты DCA
- Value Averaging - покупка переменных сумм
- Conditional DCA - покупка при определённых условиях
- Rebalancing DCA - с ребалансировкой портфеля
- DCA with dips - увеличение при просадках
- Smart DCA - с учётом индикаторов

### 39.4 Анализ эффективности
- Сравнение с lump sum инвестированием
- Расчёт average entry price
- Влияние на volatility exposure
- Tax implications
- Opportunity cost

## Практические задания

1. Реализовать базовую DCA стратегию с фиксированным интервалом
2. Добавить поддержку различных временных интервалов
3. Реализовать Value Averaging вариант
4. Создать Conditional DCA с ценовыми условиями
5. Провести сравнительный анализ с lump sum

## Код для главы

```rust
use chrono::{DateTime, Utc, Duration};
use std::collections::VecDeque;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum DCAInterval {
    Daily,
    Weekly,
    Monthly,
    Custom(i64),  // секунды
}

impl DCAInterval {
    pub fn to_seconds(&self) -> i64 {
        match self {
            DCAInterval::Daily => 86400,
            DCAInterval::Weekly => 604800,
            DCAInterval::Monthly => 2592000,  // ~30 дней
            DCAInterval::Custom(s) => *s,
        }
    }

    pub fn to_duration(&self) -> Duration {
        Duration::seconds(self.to_seconds())
    }
}

// Конфигурация DCA стратегии
#[derive(Debug, Clone)]
pub struct DCAConfig {
    pub symbol: String,
    pub investment_amount: f64,  // Сумма в quote currency (USD для BTCUSD)
    pub interval: DCAInterval,
    pub target_total_investment: Option<f64>,
    pub max_price: Option<f64>,  // Не покупать выше этой цены
    pub min_price: Option<f64>,  // Не покупать ниже этой цены
}

// Запись о покупке
#[derive(Debug, Clone)]
pub struct DCAEntry {
    pub timestamp: DateTime<Utc>,
    pub price: f64,
    pub quantity: f64,
    pub investment: f64,
}

// Базовая DCA стратегия
pub struct DCAStrategy {
    config: DCAConfig,
    entries: Vec<DCAEntry>,
    total_invested: f64,
    total_quantity: f64,
    next_buy_time: Option<DateTime<Utc>>,
    is_active: bool,
}

impl DCAStrategy {
    pub fn new(config: DCAConfig) -> Self {
        Self {
            config,
            entries: Vec::new(),
            total_invested: 0.0,
            total_quantity: 0.0,
            next_buy_time: None,
            is_active: true,
        }
    }

    pub fn start(&mut self, start_time: DateTime<Utc>) {
        self.next_buy_time = Some(start_time);
        self.is_active = true;
    }

    // Проверка, нужно ли совершать покупку
    pub fn should_buy(&self, current_time: DateTime<Utc>, current_price: f64) -> bool {
        if !self.is_active {
            return false;
        }

        // Проверяем время
        if let Some(next_time) = self.next_buy_time {
            if current_time < next_time {
                return false;
            }
        } else {
            return false;
        }

        // Проверяем target
        if let Some(target) = self.config.target_total_investment {
            if self.total_invested >= target {
                return false;
            }
        }

        // Проверяем ценовые условия
        if let Some(max_price) = self.config.max_price {
            if current_price > max_price {
                return false;
            }
        }

        if let Some(min_price) = self.config.min_price {
            if current_price < min_price {
                return false;
            }
        }

        true
    }

    // Выполнить покупку
    pub fn execute_buy(&mut self, current_time: DateTime<Utc>, price: f64) -> DCAEntry {
        let investment = self.get_investment_amount();
        let quantity = investment / price;

        let entry = DCAEntry {
            timestamp: current_time,
            price,
            quantity,
            investment,
        };

        self.entries.push(entry.clone());
        self.total_invested += investment;
        self.total_quantity += quantity;

        // Устанавливаем следующее время покупки
        if let Some(next_time) = self.next_buy_time {
            self.next_buy_time = Some(next_time + self.config.interval.to_duration());
        }

        // Проверяем, не достигли ли target
        if let Some(target) = self.config.target_total_investment {
            if self.total_invested >= target {
                self.is_active = false;
            }
        }

        entry
    }

    fn get_investment_amount(&self) -> f64 {
        // В базовой версии всегда фиксированная сумма
        self.config.investment_amount
    }

    // Средняя цена входа
    pub fn average_entry_price(&self) -> f64 {
        if self.total_quantity == 0.0 {
            0.0
        } else {
            self.total_invested / self.total_quantity
        }
    }

    // Текущая прибыль/убыток
    pub fn unrealized_pnl(&self, current_price: f64) -> f64 {
        let current_value = self.total_quantity * current_price;
        current_value - self.total_invested
    }

    // Процент прибыли
    pub fn unrealized_pnl_percent(&self, current_price: f64) -> f64 {
        if self.total_invested == 0.0 {
            0.0
        } else {
            (self.unrealized_pnl(current_price) / self.total_invested) * 100.0
        }
    }

    pub fn get_stats(&self, current_price: f64) -> DCAStats {
        DCAStats {
            entries_count: self.entries.len(),
            total_invested: self.total_invested,
            total_quantity: self.total_quantity,
            average_price: self.average_entry_price(),
            current_price,
            unrealized_pnl: self.unrealized_pnl(current_price),
            unrealized_pnl_percent: self.unrealized_pnl_percent(current_price),
            is_active: self.is_active,
        }
    }

    pub fn get_entries(&self) -> &[DCAEntry] {
        &self.entries
    }
}

#[derive(Debug, Clone)]
pub struct DCAStats {
    pub entries_count: usize,
    pub total_invested: f64,
    pub total_quantity: f64,
    pub average_price: f64,
    pub current_price: f64,
    pub unrealized_pnl: f64,
    pub unrealized_pnl_percent: f64,
    pub is_active: bool,
}

// Value Averaging стратегия
pub struct ValueAveragingStrategy {
    config: DCAConfig,
    entries: Vec<DCAEntry>,
    total_invested: f64,
    total_quantity: f64,
    next_check_time: Option<DateTime<Utc>>,
    target_value_growth: f64,  // Целевой рост стоимости за период
    period_count: usize,
}

impl ValueAveragingStrategy {
    pub fn new(config: DCAConfig, target_value_growth: f64) -> Self {
        Self {
            config,
            entries: Vec::new(),
            total_invested: 0.0,
            total_quantity: 0.0,
            next_check_time: None,
            target_value_growth,
            period_count: 0,
        }
    }

    pub fn start(&mut self, start_time: DateTime<Utc>) {
        self.next_check_time = Some(start_time);
    }

    pub fn should_check(&self, current_time: DateTime<Utc>) -> bool {
        if let Some(next_time) = self.next_check_time {
            current_time >= next_time
        } else {
            false
        }
    }

    // Рассчитать необходимую сумму для инвестирования
    pub fn calculate_investment_amount(&self, current_price: f64) -> f64 {
        let target_value = (self.period_count + 1) as f64 * self.target_value_growth;
        let current_value = self.total_quantity * current_price;
        let needed_value = target_value - current_value;

        needed_value.max(0.0)  // Не продаём, только покупаем
    }

    pub fn execute_check(&mut self, current_time: DateTime<Utc>, price: f64) -> Option<DCAEntry> {
        let investment = self.calculate_investment_amount(price);

        if investment > 0.0 {
            let quantity = investment / price;

            let entry = DCAEntry {
                timestamp: current_time,
                price,
                quantity,
                investment,
            };

            self.entries.push(entry.clone());
            self.total_invested += investment;
            self.total_quantity += quantity;
            self.period_count += 1;

            // Следующая проверка
            if let Some(next_time) = self.next_check_time {
                self.next_check_time = Some(next_time + self.config.interval.to_duration());
            }

            Some(entry)
        } else {
            self.period_count += 1;
            if let Some(next_time) = self.next_check_time {
                self.next_check_time = Some(next_time + self.config.interval.to_duration());
            }
            None
        }
    }

    pub fn average_entry_price(&self) -> f64 {
        if self.total_quantity == 0.0 {
            0.0
        } else {
            self.total_invested / self.total_quantity
        }
    }
}

// Conditional DCA - покупка при просадках
pub struct ConditionalDCAStrategy {
    base_strategy: DCAStrategy,
    dip_threshold: f64,  // Процент просадки для дополнительной покупки
    recent_prices: VecDeque<f64>,
    max_recent_prices: usize,
}

impl ConditionalDCAStrategy {
    pub fn new(config: DCAConfig, dip_threshold: f64) -> Self {
        Self {
            base_strategy: DCAStrategy::new(config),
            dip_threshold,
            recent_prices: VecDeque::new(),
            max_recent_prices: 30,
        }
    }

    pub fn start(&mut self, start_time: DateTime<Utc>) {
        self.base_strategy.start(start_time);
    }

    pub fn update_price(&mut self, price: f64) {
        self.recent_prices.push_back(price);
        if self.recent_prices.len() > self.max_recent_prices {
            self.recent_prices.pop_front();
        }
    }

    pub fn is_dip(&self, current_price: f64) -> bool {
        if self.recent_prices.is_empty() {
            return false;
        }

        let max_recent = self.recent_prices.iter()
            .cloned()
            .fold(f64::NEG_INFINITY, f64::max);

        let drop_percent = ((max_recent - current_price) / max_recent) * 100.0;

        drop_percent >= self.dip_threshold
    }

    pub fn should_buy(&self, current_time: DateTime<Utc>, current_price: f64) -> bool {
        // Обычная DCA покупка или dip
        self.base_strategy.should_buy(current_time, current_price) || self.is_dip(current_price)
    }

    pub fn execute_buy(&mut self, current_time: DateTime<Utc>, price: f64) -> DCAEntry {
        self.base_strategy.execute_buy(current_time, price)
    }

    pub fn get_stats(&self, current_price: f64) -> DCAStats {
        self.base_strategy.get_stats(current_price)
    }
}

// DCA Backtester
pub struct DCABacktester {
    historical_prices: Vec<(DateTime<Utc>, f64)>,
}

impl DCABacktester {
    pub fn new(historical_prices: Vec<(DateTime<Utc>, f64)>) -> Self {
        Self { historical_prices }
    }

    pub fn run(&self, mut strategy: DCAStrategy) -> DCAStats {
        if self.historical_prices.is_empty() {
            return strategy.get_stats(0.0);
        }

        strategy.start(self.historical_prices[0].0);

        for (timestamp, price) in &self.historical_prices {
            if strategy.should_buy(*timestamp, *price) {
                strategy.execute_buy(*timestamp, *price);
            }
        }

        let final_price = self.historical_prices.last().unwrap().1;
        strategy.get_stats(final_price)
    }

    // Сравнение DCA vs Lump Sum
    pub fn compare_with_lump_sum(&self, dca_config: DCAConfig) -> ComparisonResult {
        let mut dca_strategy = DCAStrategy::new(dca_config.clone());
        let dca_stats = self.run(dca_strategy);

        // Lump sum: инвестируем всё в начале
        let initial_price = self.historical_prices[0].1;
        let final_price = self.historical_prices.last().unwrap().1;
        let lump_sum_investment = dca_stats.total_invested;
        let lump_sum_quantity = lump_sum_investment / initial_price;
        let lump_sum_value = lump_sum_quantity * final_price;
        let lump_sum_pnl = lump_sum_value - lump_sum_investment;

        ComparisonResult {
            dca_stats,
            lump_sum_investment,
            lump_sum_final_value: lump_sum_value,
            lump_sum_pnl,
            lump_sum_pnl_percent: (lump_sum_pnl / lump_sum_investment) * 100.0,
        }
    }
}

#[derive(Debug, Clone)]
pub struct ComparisonResult {
    pub dca_stats: DCAStats,
    pub lump_sum_investment: f64,
    pub lump_sum_final_value: f64,
    pub lump_sum_pnl: f64,
    pub lump_sum_pnl_percent: f64,
}

impl ComparisonResult {
    pub fn print_summary(&self) {
        println!("\n=== DCA vs Lump Sum Comparison ===");
        println!("\nDCA Strategy:");
        println!("  Entries: {}", self.dca_stats.entries_count);
        println!("  Invested: ${:.2}", self.dca_stats.total_invested);
        println!("  Average Price: ${:.2}", self.dca_stats.average_price);
        println!("  P&L: ${:.2} ({:.2}%)", self.dca_stats.unrealized_pnl, self.dca_stats.unrealized_pnl_percent);

        println!("\nLump Sum:");
        println!("  Invested: ${:.2}", self.lump_sum_investment);
        println!("  P&L: ${:.2} ({:.2}%)", self.lump_sum_pnl, self.lump_sum_pnl_percent);

        let winner = if self.dca_stats.unrealized_pnl > self.lump_sum_pnl {
            "DCA"
        } else {
            "Lump Sum"
        };
        println!("\nWinner: {}", winner);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_dca_basic() {
        let config = DCAConfig {
            symbol: "BTCUSD".to_string(),
            investment_amount: 100.0,
            interval: DCAInterval::Daily,
            target_total_investment: Some(1000.0),
            max_price: None,
            min_price: None,
        };

        let mut strategy = DCAStrategy::new(config);
        let start = Utc::now();
        strategy.start(start);

        // Первая покупка
        assert!(strategy.should_buy(start, 50000.0));
        let entry = strategy.execute_buy(start, 50000.0);
        assert_eq!(entry.investment, 100.0);
        assert_eq!(entry.quantity, 100.0 / 50000.0);

        // Сразу ещё нельзя
        assert!(!strategy.should_buy(start, 50000.0));

        // Через день можно
        let next_day = start + Duration::days(1);
        assert!(strategy.should_buy(next_day, 51000.0));
    }

    #[test]
    fn test_dca_average_price() {
        let config = DCAConfig {
            symbol: "BTCUSD".to_string(),
            investment_amount: 100.0,
            interval: DCAInterval::Daily,
            target_total_investment: None,
            max_price: None,
            min_price: None,
        };

        let mut strategy = DCAStrategy::new(config);
        let start = Utc::now();
        strategy.start(start);

        strategy.execute_buy(start, 100.0);
        strategy.execute_buy(start + Duration::days(1), 200.0);

        // Average = (100 + 200) / 2 = 150
        let avg = strategy.average_entry_price();
        assert_eq!(avg, 150.0);
    }

    #[test]
    fn test_value_averaging() {
        let config = DCAConfig {
            symbol: "BTCUSD".to_string(),
            investment_amount: 100.0,
            interval: DCAInterval::Daily,
            target_total_investment: None,
            max_price: None,
            min_price: None,
        };

        let mut strategy = ValueAveragingStrategy::new(config, 100.0);
        let start = Utc::now();
        strategy.start(start);

        // Первая покупка: нужно достичь стоимости 100
        let investment1 = strategy.calculate_investment_amount(100.0);
        assert_eq!(investment1, 100.0);

        strategy.execute_check(start, 100.0);

        // Вторая: если цена не изменилась, нужно ещё 100
        let investment2 = strategy.calculate_investment_amount(100.0);
        assert_eq!(investment2, 100.0);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать классическую DCA стратегию
- Создать Value Averaging вариант
- Разработать Conditional DCA с дополнительными условиями
- Проводить backtest и сравнение с lump sum
- Анализировать эффективность различных подходов

Практические навыки:
- Работа с временными интервалами в Rust
- Управление состоянием долгосрочных стратегий
- Расчёт финансовых метрик (average cost, P&L)
- Реализация различных вариантов одной стратегии
- Сравнительный анализ торговых подходов
