# Глава 57: Портфельный риск и хеджирование

## Цель главы
Научиться реализовывать систему управления портфельным риском и автоматического хеджирования позиций при работе с FIX протоколом. Освоить методы расчета рисковых метрик, лимитов позиций и стратегии хеджирования в режиме реального времени.

## Темы для освещения

### 57.1 Основы портфельного риска
- Value at Risk (VaR) и Conditional VaR
- Greeks (Delta, Gamma, Vega, Theta)
- Position limits и exposure management
- Correlation risk и portfolio diversification

### 57.2 Расчет рисковых метрик в реальном времени
- Streaming risk calculations
- Incremental risk updates
- Market data aggregation для расчета риска
- Performance optimization для real-time calculations

### 57.3 Стратегии хеджирования
- Delta hedging через FIX orders
- Portfolio rebalancing
- Cross-asset hedging
- Dynamic hedging strategies

### 57.4 Лимиты и контроль рисков
- Pre-trade risk checks
- Position limit monitoring
- Stop-loss автоматизация
- Margin и collateral управление

### 57.5 Интеграция с FIX Engine
- Risk checks в order routing
- Automated hedge order generation
- Risk-based order rejection
- Real-time position tracking через ExecutionReports

## Практические задания

1. **Реализовать RiskCalculator**
   - Расчет текущих позиций из FIX ExecutionReports
   - Вычисление VaR для портфеля
   - Real-time Greeks calculations
   - Position exposure по инструментам

2. **Создать систему лимитов**
   - Position limits по символам
   - Notional exposure limits
   - Concentration limits
   - Dynamic limit adjustments

3. **Реализовать автоматическое хеджирование**
   - Delta hedge calculator
   - Automated hedge order generation через FIX
   - Portfolio rebalancing engine
   - Hedge execution tracking

4. **Интегрировать pre-trade risk checks**
   - Order validation против лимитов
   - What-if scenario analysis
   - Risk-based order modification
   - Automatic rejection механизм

## Код для главы

```rust
use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;
use chrono::{DateTime, Utc};

/// Позиция по инструменту
#[derive(Debug, Clone)]
pub struct Position {
    pub symbol: String,
    pub quantity: f64,
    pub avg_price: f64,
    pub current_price: f64,
    pub unrealized_pnl: f64,
    pub realized_pnl: f64,
}

impl Position {
    pub fn market_value(&self) -> f64 {
        self.quantity * self.current_price
    }

    pub fn exposure(&self) -> f64 {
        self.market_value().abs()
    }
}

/// Greeks для опционной позиции
#[derive(Debug, Clone, Default)]
pub struct Greeks {
    pub delta: f64,
    pub gamma: f64,
    pub vega: f64,
    pub theta: f64,
    pub rho: f64,
}

/// Лимиты риска
#[derive(Debug, Clone)]
pub struct RiskLimits {
    pub max_position_size: HashMap<String, f64>,
    pub max_notional_exposure: f64,
    pub max_portfolio_var: f64,
    pub max_concentration: f64, // процент от портфеля
}

/// Результат расчета риска
#[derive(Debug)]
pub struct RiskMetrics {
    pub portfolio_value: f64,
    pub total_exposure: f64,
    pub var_95: f64,
    pub var_99: f64,
    pub portfolio_delta: f64,
    pub largest_position_pct: f64,
    pub timestamp: DateTime<Utc>,
}

/// Risk Calculator для портфеля
pub struct RiskCalculator {
    positions: Arc<RwLock<HashMap<String, Position>>>,
    greeks: Arc<RwLock<HashMap<String, Greeks>>>,
    limits: RiskLimits,
    historical_returns: Arc<RwLock<Vec<f64>>>,
}

impl RiskCalculator {
    pub fn new(limits: RiskLimits) -> Self {
        Self {
            positions: Arc::new(RwLock::new(HashMap::new())),
            greeks: Arc::new(RwLock::new(HashMap::new())),
            limits,
            historical_returns: Arc::new(RwLock::new(Vec::new())),
        }
    }

    /// Обновить позицию из FIX ExecutionReport
    pub async fn update_position(
        &self,
        symbol: String,
        quantity: f64,
        price: f64,
    ) -> Result<(), String> {
        let mut positions = self.positions.write().await;

        let position = positions.entry(symbol.clone()).or_insert(Position {
            symbol: symbol.clone(),
            quantity: 0.0,
            avg_price: 0.0,
            current_price: price,
            unrealized_pnl: 0.0,
            realized_pnl: 0.0,
        });

        // Обновить среднюю цену
        if quantity * position.quantity >= 0.0 {
            // Увеличение позиции
            let total_cost = position.quantity * position.avg_price + quantity * price;
            position.quantity += quantity;
            if position.quantity != 0.0 {
                position.avg_price = total_cost / position.quantity;
            }
        } else {
            // Закрытие или разворот позиции
            let closed_qty = quantity.abs().min(position.quantity.abs());
            position.realized_pnl += closed_qty * (price - position.avg_price)
                * position.quantity.signum();
            position.quantity += quantity;
        }

        position.current_price = price;
        position.unrealized_pnl =
            position.quantity * (position.current_price - position.avg_price);

        Ok(())
    }

    /// Расчет Value at Risk (параметрический метод)
    pub async fn calculate_var(&self, confidence: f64) -> Result<f64, String> {
        let positions = self.positions.read().await;
        let returns = self.historical_returns.read().await;

        if returns.is_empty() {
            return Err("Insufficient historical data".to_string());
        }

        // Расчет волатильности портфеля
        let mean_return: f64 = returns.iter().sum::<f64>() / returns.len() as f64;
        let variance: f64 = returns
            .iter()
            .map(|r| (r - mean_return).powi(2))
            .sum::<f64>() / returns.len() as f64;
        let volatility = variance.sqrt();

        // Текущая стоимость портфеля
        let portfolio_value: f64 = positions
            .values()
            .map(|p| p.market_value())
            .sum();

        // Z-score для заданного уровня доверия
        let z_score = match confidence {
            0.95 => 1.645,
            0.99 => 2.326,
            _ => return Err("Unsupported confidence level".to_string()),
        };

        // VaR = Portfolio Value * Z-score * Volatility
        let var = portfolio_value * z_score * volatility;
        Ok(var)
    }

    /// Расчет портфельной дельты
    pub async fn calculate_portfolio_delta(&self) -> f64 {
        let greeks = self.greeks.read().await;
        greeks.values().map(|g| g.delta).sum()
    }

    /// Проверка лимитов перед торговлей
    pub async fn pre_trade_check(
        &self,
        symbol: &str,
        quantity: f64,
        price: f64,
    ) -> Result<bool, String> {
        let positions = self.positions.read().await;

        // Проверка лимита позиции
        if let Some(max_size) = self.limits.max_position_size.get(symbol) {
            let current_qty = positions
                .get(symbol)
                .map(|p| p.quantity)
                .unwrap_or(0.0);

            if (current_qty + quantity).abs() > *max_size {
                return Ok(false);
            }
        }

        // Проверка notional exposure
        let current_exposure: f64 = positions.values().map(|p| p.exposure()).sum();
        let new_exposure = (quantity * price).abs();

        if current_exposure + new_exposure > self.limits.max_notional_exposure {
            return Ok(false);
        }

        // Проверка концентрации
        let portfolio_value: f64 = positions.values().map(|p| p.market_value()).sum();
        let position_value = quantity * price;
        let concentration = (position_value / portfolio_value).abs();

        if concentration > self.limits.max_concentration {
            return Ok(false);
        }

        Ok(true)
    }

    /// Расчет полных метрик риска
    pub async fn calculate_metrics(&self) -> Result<RiskMetrics, String> {
        let positions = self.positions.read().await;

        let portfolio_value: f64 = positions.values().map(|p| p.market_value()).sum();
        let total_exposure: f64 = positions.values().map(|p| p.exposure()).sum();

        let var_95 = self.calculate_var(0.95).await?;
        let var_99 = self.calculate_var(0.99).await?;
        let portfolio_delta = self.calculate_portfolio_delta().await;

        // Найти самую большую позицию
        let largest_position = positions
            .values()
            .map(|p| p.exposure())
            .max_by(|a, b| a.partial_cmp(b).unwrap())
            .unwrap_or(0.0);

        let largest_position_pct = if portfolio_value != 0.0 {
            largest_position / portfolio_value
        } else {
            0.0
        };

        Ok(RiskMetrics {
            portfolio_value,
            total_exposure,
            var_95,
            var_99,
            portfolio_delta,
            largest_position_pct,
            timestamp: Utc::now(),
        })
    }
}

/// Hedge Calculator для автоматического хеджирования
pub struct HedgeCalculator {
    target_delta: f64,
    rebalance_threshold: f64,
}

impl HedgeCalculator {
    pub fn new(target_delta: f64, rebalance_threshold: f64) -> Self {
        Self {
            target_delta,
            rebalance_threshold,
        }
    }

    /// Расчет хедж-ордера для достижения целевой дельты
    pub fn calculate_hedge_order(
        &self,
        current_delta: f64,
        hedge_instrument_delta: f64,
    ) -> Option<HedgeOrder> {
        let delta_diff = current_delta - self.target_delta;

        // Проверяем, нужен ли ребаланс
        if delta_diff.abs() < self.rebalance_threshold {
            return None;
        }

        // Рассчитываем необходимое количество хедж-инструмента
        let hedge_quantity = -delta_diff / hedge_instrument_delta;

        Some(HedgeOrder {
            quantity: hedge_quantity,
            reason: format!("Delta hedge: current={:.2}, target={:.2}",
                current_delta, self.target_delta),
        })
    }
}

#[derive(Debug)]
pub struct HedgeOrder {
    pub quantity: f64,
    pub reason: String,
}

/// Интеграция с FIX Engine
pub struct RiskAwareFIXRouter {
    risk_calculator: Arc<RiskCalculator>,
    hedge_calculator: Arc<HedgeCalculator>,
}

impl RiskAwareFIXRouter {
    pub fn new(
        risk_calculator: Arc<RiskCalculator>,
        hedge_calculator: Arc<HedgeCalculator>,
    ) -> Self {
        Self {
            risk_calculator,
            hedge_calculator,
        }
    }

    /// Обработка нового ордера с risk checks
    pub async fn process_order(
        &self,
        symbol: String,
        quantity: f64,
        price: f64,
    ) -> Result<OrderAction, String> {
        // Pre-trade risk check
        let passed = self.risk_calculator
            .pre_trade_check(&symbol, quantity, price)
            .await?;

        if !passed {
            return Ok(OrderAction::Reject("Risk limits exceeded".to_string()));
        }

        // Проверяем, нужно ли хеджирование после этого ордера
        let current_delta = self.risk_calculator.calculate_portfolio_delta().await;

        if let Some(hedge_order) = self.hedge_calculator
            .calculate_hedge_order(current_delta, 1.0)
        {
            return Ok(OrderAction::AcceptWithHedge {
                original_order: (symbol, quantity, price),
                hedge_order,
            });
        }

        Ok(OrderAction::Accept)
    }

    /// Обработка ExecutionReport для обновления позиций
    pub async fn on_execution_report(
        &self,
        symbol: String,
        quantity: f64,
        price: f64,
    ) -> Result<(), String> {
        self.risk_calculator
            .update_position(symbol, quantity, price)
            .await
    }
}

#[derive(Debug)]
pub enum OrderAction {
    Accept,
    AcceptWithHedge {
        original_order: (String, f64, f64),
        hedge_order: HedgeOrder,
    },
    Reject(String),
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_position_update() {
        let limits = RiskLimits {
            max_position_size: HashMap::new(),
            max_notional_exposure: 1_000_000.0,
            max_portfolio_var: 50_000.0,
            max_concentration: 0.2,
        };

        let calculator = RiskCalculator::new(limits);

        // Открыть длинную позицию
        calculator.update_position("AAPL".to_string(), 100.0, 150.0)
            .await
            .unwrap();

        let positions = calculator.positions.read().await;
        let position = positions.get("AAPL").unwrap();

        assert_eq!(position.quantity, 100.0);
        assert_eq!(position.avg_price, 150.0);
    }

    #[tokio::test]
    async fn test_pre_trade_check() {
        let mut max_sizes = HashMap::new();
        max_sizes.insert("AAPL".to_string(), 500.0);

        let limits = RiskLimits {
            max_position_size: max_sizes,
            max_notional_exposure: 1_000_000.0,
            max_portfolio_var: 50_000.0,
            max_concentration: 0.2,
        };

        let calculator = RiskCalculator::new(limits);

        // Попытка превысить лимит
        let result = calculator.pre_trade_check("AAPL", 600.0, 150.0)
            .await
            .unwrap();

        assert_eq!(result, false);
    }

    #[test]
    fn test_hedge_calculation() {
        let hedge_calc = HedgeCalculator::new(0.0, 10.0);

        // Текущая дельта 50, целевая 0, порог 10
        let hedge = hedge_calc.calculate_hedge_order(50.0, 1.0);

        assert!(hedge.is_some());
        assert_eq!(hedge.unwrap().quantity, -50.0);
    }
}
```

## Ожидаемый результат

После завершения главы вы сможете:

1. **Реализовывать систему управления рисками**
   - Расчет позиций в реальном времени
   - Вычисление VaR и других метрик риска
   - Отслеживание Greeks для опционов

2. **Контролировать лимиты**
   - Pre-trade проверки лимитов
   - Автоматическое отклонение рискованных ордеров
   - Мониторинг концентрации портфеля

3. **Автоматизировать хеджирование**
   - Delta-neutral стратегии
   - Автоматическая генерация хедж-ордеров
   - Интеграция хеджирования с FIX engine

4. **Интегрировать риск-менеджмент с торговлей**
   - Risk-aware order routing
   - Real-time position updates из ExecutionReports
   - Automated risk reporting

Результатом будет production-ready система риск-менеджмента, интегрированная с FIX протоколом, способная работать в режиме реального времени и автоматически управлять портфельным риском.
