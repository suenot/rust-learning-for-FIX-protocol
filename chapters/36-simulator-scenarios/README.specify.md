# Глава 36: Тестовые сценарии

## Цель главы
Научиться создавать комплексные тестовые сценарии для проверки торговых стратегий и FIX реализаций, реализовать replay исторических данных, создать автоматизированные тесты производительности и корректности.

## Темы для освещения

### 36.1 Типы тестовых сценариев
- Unit тесты для отдельных компонентов
- Integration тесты взаимодействия
- End-to-end тесты полного цикла
- Performance тесты
- Stress тесты

### 36.2 Replay исторических данных
- Загрузка данных из файлов
- Воспроизведение с временными метками
- Ускоренное воспроизведение
- Детерминированность результатов
- Сравнение с baseline

### 36.3 Сценарии рыночных условий
- Trending Market - сильный тренд
- Ranging Market - боковое движение
- Volatile Market - высокая волатильность
- Low Liquidity - низкая ликвидность
- Flash Crash - резкое падение
- Gap Opening - открытие с гэпом

### 36.4 Метрики и валидация
- P&L (Profit & Loss)
- Sharpe Ratio
- Maximum Drawdown
- Win Rate
- Trade Count
- Execution Quality

## Практические задания

1. Реализовать framework для тестовых сценариев
2. Создать replay engine для исторических данных
3. Реализовать несколько стандартных сценариев
4. Добавить сбор и анализ метрик
5. Создать систему сравнения результатов

## Код для главы

```rust
use std::collections::HashMap;
use std::fs::File;
use std::io::{BufRead, BufReader};
use chrono::{DateTime, Utc};

// Результат выполнения сценария
#[derive(Debug, Clone)]
pub struct ScenarioResult {
    pub scenario_name: String,
    pub total_pnl: f64,
    pub total_trades: usize,
    pub winning_trades: usize,
    pub losing_trades: usize,
    pub max_drawdown: f64,
    pub sharpe_ratio: Option<f64>,
    pub execution_time_ms: u64,
    pub events_processed: usize,
}

impl ScenarioResult {
    pub fn win_rate(&self) -> f64 {
        if self.total_trades == 0 {
            0.0
        } else {
            self.winning_trades as f64 / self.total_trades as f64
        }
    }

    pub fn average_pnl_per_trade(&self) -> f64 {
        if self.total_trades == 0 {
            0.0
        } else {
            self.total_pnl / self.total_trades as f64
        }
    }
}

// Событие рынка для replay
#[derive(Debug, Clone)]
pub enum MarketEvent {
    Price {
        symbol: String,
        timestamp: i64,
        price: f64,
        volume: f64,
    },
    BookUpdate {
        symbol: String,
        timestamp: i64,
        bid_price: f64,
        bid_size: f64,
        ask_price: f64,
        ask_size: f64,
    },
    Trade {
        symbol: String,
        timestamp: i64,
        price: f64,
        size: f64,
        is_buy: bool,
    },
}

// Базовый trait для тестового сценария
pub trait TestScenario: Send + Sync {
    fn name(&self) -> &str;
    fn description(&self) -> &str;
    fn run(&mut self) -> ScenarioResult;
}

// Trending Market сценарий
pub struct TrendingMarketScenario {
    name: String,
    initial_price: f64,
    trend_percentage: f64,  // 0.1 = 10% рост
    duration_steps: usize,
    volatility: f64,
}

impl TrendingMarketScenario {
    pub fn new(name: String, initial_price: f64, trend_percentage: f64, duration_steps: usize) -> Self {
        Self {
            name,
            initial_price,
            trend_percentage,
            duration_steps,
            volatility: 0.01,
        }
    }

    fn generate_prices(&self) -> Vec<f64> {
        let mut prices = Vec::with_capacity(self.duration_steps);
        let trend_per_step = self.trend_percentage / self.duration_steps as f64;
        let mut rng = rand::thread_rng();

        for i in 0..self.duration_steps {
            let trend_component = self.initial_price * trend_per_step * i as f64;
            let noise: f64 = rand::Rng::gen_range(&mut rng, -self.volatility..self.volatility);
            let price = self.initial_price + trend_component + noise * self.initial_price;
            prices.push(price);
        }

        prices
    }
}

impl TestScenario for TrendingMarketScenario {
    fn name(&self) -> &str {
        &self.name
    }

    fn description(&self) -> &str {
        "Trending market with consistent directional movement"
    }

    fn run(&mut self) -> ScenarioResult {
        let start_time = std::time::Instant::now();
        let _prices = self.generate_prices();

        // В реальности здесь запускаем стратегию
        // и собираем метрики

        ScenarioResult {
            scenario_name: self.name.clone(),
            total_pnl: 0.0,
            total_trades: 0,
            winning_trades: 0,
            losing_trades: 0,
            max_drawdown: 0.0,
            sharpe_ratio: None,
            execution_time_ms: start_time.elapsed().as_millis() as u64,
            events_processed: self.duration_steps,
        }
    }
}

// Ranging Market сценарий
pub struct RangingMarketScenario {
    name: String,
    center_price: f64,
    range_percentage: f64,  // 0.05 = 5% диапазон
    duration_steps: usize,
}

impl RangingMarketScenario {
    pub fn new(name: String, center_price: f64, range_percentage: f64, duration_steps: usize) -> Self {
        Self {
            name,
            center_price,
            range_percentage,
            duration_steps,
        }
    }

    fn generate_prices(&self) -> Vec<f64> {
        let mut prices = Vec::with_capacity(self.duration_steps);
        let mut rng = rand::thread_rng();

        for _ in 0..self.duration_steps {
            let offset: f64 = rand::Rng::gen_range(&mut rng, -self.range_percentage..self.range_percentage);
            let price = self.center_price * (1.0 + offset);
            prices.push(price);
        }

        prices
    }
}

impl TestScenario for RangingMarketScenario {
    fn name(&self) -> &str {
        &self.name
    }

    fn description(&self) -> &str {
        "Ranging market oscillating around mean price"
    }

    fn run(&mut self) -> ScenarioResult {
        let start_time = std::time::Instant::now();
        let _prices = self.generate_prices();

        ScenarioResult {
            scenario_name: self.name.clone(),
            total_pnl: 0.0,
            total_trades: 0,
            winning_trades: 0,
            losing_trades: 0,
            max_drawdown: 0.0,
            sharpe_ratio: None,
            execution_time_ms: start_time.elapsed().as_millis() as u64,
            events_processed: self.duration_steps,
        }
    }
}

// Volatile Market сценарий
pub struct VolatileMarketScenario {
    name: String,
    initial_price: f64,
    volatility: f64,  // 0.05 = 5% волатильность на шаг
    duration_steps: usize,
}

impl VolatileMarketScenario {
    pub fn new(name: String, initial_price: f64, volatility: f64, duration_steps: usize) -> Self {
        Self {
            name,
            initial_price,
            volatility,
            duration_steps,
        }
    }

    fn generate_prices(&self) -> Vec<f64> {
        let mut prices = Vec::with_capacity(self.duration_steps);
        let mut current_price = self.initial_price;
        let mut rng = rand::thread_rng();

        for _ in 0..self.duration_steps {
            let change: f64 = rand::Rng::gen_range(&mut rng, -self.volatility..self.volatility);
            current_price *= 1.0 + change;
            prices.push(current_price);
        }

        prices
    }
}

impl TestScenario for VolatileMarketScenario {
    fn name(&self) -> &str {
        &self.name
    }

    fn description(&self) -> &str {
        "Highly volatile market with large price swings"
    }

    fn run(&mut self) -> ScenarioResult {
        let start_time = std::time::Instant::now();
        let _prices = self.generate_prices();

        ScenarioResult {
            scenario_name: self.name.clone(),
            total_pnl: 0.0,
            total_trades: 0,
            winning_trades: 0,
            losing_trades: 0,
            max_drawdown: 0.0,
            sharpe_ratio: None,
            execution_time_ms: start_time.elapsed().as_millis() as u64,
            events_processed: self.duration_steps,
        }
    }
}

// Replay Engine для исторических данных
pub struct ReplayEngine {
    events: Vec<MarketEvent>,
    current_index: usize,
    speed_multiplier: f64,  // 1.0 = real-time, 10.0 = 10x faster
}

impl ReplayEngine {
    pub fn new(speed_multiplier: f64) -> Self {
        Self {
            events: Vec::new(),
            current_index: 0,
            speed_multiplier,
        }
    }

    pub fn load_from_csv(&mut self, filepath: &str) -> Result<(), String> {
        let file = File::open(filepath)
            .map_err(|e| format!("Failed to open file: {}", e))?;

        let reader = BufReader::new(file);
        self.events.clear();

        for line in reader.lines().skip(1) {  // Skip header
            let line = line.map_err(|e| format!("Failed to read line: {}", e))?;
            let event = self.parse_csv_line(&line)?;
            self.events.push(event);
        }

        Ok(())
    }

    fn parse_csv_line(&self, line: &str) -> Result<MarketEvent, String> {
        let parts: Vec<&str> = line.split(',').collect();
        if parts.len() < 4 {
            return Err("Invalid CSV format".to_string());
        }

        // Пример формата: timestamp,symbol,price,volume
        let timestamp = parts[0].parse::<i64>()
            .map_err(|_| "Invalid timestamp")?;
        let symbol = parts[1].to_string();
        let price = parts[2].parse::<f64>()
            .map_err(|_| "Invalid price")?;
        let volume = parts[3].parse::<f64>()
            .map_err(|_| "Invalid volume")?;

        Ok(MarketEvent::Price {
            symbol,
            timestamp,
            price,
            volume,
        })
    }

    pub fn next_event(&mut self) -> Option<MarketEvent> {
        if self.current_index >= self.events.len() {
            return None;
        }

        let event = self.events[self.current_index].clone();
        self.current_index += 1;
        Some(event)
    }

    pub fn reset(&mut self) {
        self.current_index = 0;
    }

    pub fn progress(&self) -> f64 {
        if self.events.is_empty() {
            0.0
        } else {
            self.current_index as f64 / self.events.len() as f64
        }
    }
}

// Test Suite Runner
pub struct TestSuiteRunner {
    scenarios: Vec<Box<dyn TestScenario>>,
    results: Vec<ScenarioResult>,
}

impl TestSuiteRunner {
    pub fn new() -> Self {
        Self {
            scenarios: Vec::new(),
            results: Vec::new(),
        }
    }

    pub fn add_scenario(&mut self, scenario: Box<dyn TestScenario>) {
        self.scenarios.push(scenario);
    }

    pub fn run_all(&mut self) {
        self.results.clear();

        println!("Running {} test scenarios...", self.scenarios.len());

        for scenario in &mut self.scenarios {
            println!("Running: {}", scenario.name());
            let result = scenario.run();
            println!("  Completed in {}ms", result.execution_time_ms);
            self.results.push(result);
        }

        self.print_summary();
    }

    pub fn print_summary(&self) {
        println!("\n=== Test Suite Summary ===");
        for result in &self.results {
            println!("\nScenario: {}", result.scenario_name);
            println!("  P&L: ${:.2}", result.total_pnl);
            println!("  Trades: {}", result.total_trades);
            println!("  Win Rate: {:.2}%", result.win_rate() * 100.0);
            println!("  Max Drawdown: ${:.2}", result.max_drawdown);
            println!("  Time: {}ms", result.execution_time_ms);
        }
    }

    pub fn get_results(&self) -> &[ScenarioResult] {
        &self.results
    }
}

// Performance Metrics Calculator
pub struct MetricsCalculator {
    pnl_history: Vec<f64>,
    equity_curve: Vec<f64>,
}

impl MetricsCalculator {
    pub fn new() -> Self {
        Self {
            pnl_history: Vec::new(),
            equity_curve: Vec::new(),
        }
    }

    pub fn add_trade(&mut self, pnl: f64) {
        self.pnl_history.push(pnl);

        let current_equity = self.equity_curve.last().unwrap_or(&0.0) + pnl;
        self.equity_curve.push(current_equity);
    }

    pub fn total_pnl(&self) -> f64 {
        self.pnl_history.iter().sum()
    }

    pub fn max_drawdown(&self) -> f64 {
        let mut peak = 0.0;
        let mut max_dd = 0.0;

        for &equity in &self.equity_curve {
            if equity > peak {
                peak = equity;
            }
            let drawdown = peak - equity;
            if drawdown > max_dd {
                max_dd = drawdown;
            }
        }

        max_dd
    }

    pub fn sharpe_ratio(&self, risk_free_rate: f64) -> Option<f64> {
        if self.pnl_history.is_empty() {
            return None;
        }

        let mean = self.pnl_history.iter().sum::<f64>() / self.pnl_history.len() as f64;
        let variance: f64 = self.pnl_history.iter()
            .map(|&x| (x - mean).powi(2))
            .sum::<f64>() / self.pnl_history.len() as f64;

        let std_dev = variance.sqrt();

        if std_dev == 0.0 {
            None
        } else {
            Some((mean - risk_free_rate) / std_dev)
        }
    }

    pub fn win_rate(&self) -> f64 {
        if self.pnl_history.is_empty() {
            return 0.0;
        }

        let winning = self.pnl_history.iter().filter(|&&pnl| pnl > 0.0).count();
        winning as f64 / self.pnl_history.len() as f64
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_trending_scenario() {
        let mut scenario = TrendingMarketScenario::new(
            "Uptrend".to_string(),
            100.0,
            0.1,  // 10% рост
            100,
        );

        let result = scenario.run();
        assert_eq!(result.scenario_name, "Uptrend");
        assert_eq!(result.events_processed, 100);
    }

    #[test]
    fn test_ranging_scenario() {
        let mut scenario = RangingMarketScenario::new(
            "Sideways".to_string(),
            100.0,
            0.05,
            100,
        );

        let result = scenario.run();
        assert_eq!(result.events_processed, 100);
    }

    #[test]
    fn test_metrics_calculator() {
        let mut calc = MetricsCalculator::new();

        calc.add_trade(100.0);
        calc.add_trade(-50.0);
        calc.add_trade(75.0);

        assert_eq!(calc.total_pnl(), 125.0);
        assert_eq!(calc.win_rate(), 2.0 / 3.0);

        let sharpe = calc.sharpe_ratio(0.0);
        assert!(sharpe.is_some());
    }

    #[test]
    fn test_max_drawdown() {
        let mut calc = MetricsCalculator::new();

        calc.add_trade(100.0);  // equity: 100
        calc.add_trade(50.0);   // equity: 150 (new peak)
        calc.add_trade(-100.0); // equity: 50 (drawdown: 100)
        calc.add_trade(25.0);   // equity: 75

        assert_eq!(calc.max_drawdown(), 100.0);
    }

    #[test]
    fn test_replay_engine() {
        let mut engine = ReplayEngine::new(1.0);

        // В реальности загружали бы из файла
        engine.events.push(MarketEvent::Price {
            symbol: "BTCUSD".to_string(),
            timestamp: 1000,
            price: 50000.0,
            volume: 1.0,
        });

        let event = engine.next_event();
        assert!(event.is_some());
        assert_eq!(engine.progress(), 1.0);

        engine.reset();
        assert_eq!(engine.progress(), 0.0);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Создавать различные типы тестовых сценариев
- Проводить replay исторических данных
- Рассчитывать важные финансовые метрики
- Автоматизировать тестирование стратегий
- Сравнивать результаты различных подходов

Практические навыки:
- Реализация trait-based архитектуры для расширяемости
- Работа с файловым вводом/выводом
- Расчёт статистических и финансовых метрик
- Создание test frameworks
- Организация и запуск test suites
