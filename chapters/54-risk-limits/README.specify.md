# Глава 54: Лимиты и ограничения риска

## Цель главы
Научиться устанавливать и контролировать риск-лимиты для торговых систем. Освоить различные типы ограничений: позиционные, по капиталу, по убыткам, по концентрации и операционные лимиты для обеспечения безопасной торговли.

## Темы для освещения

### 54.1 Типы риск-лимитов
- Position limits (максимальная позиция по символу)
- Capital limits (максимальный используемый капитал)
- Loss limits (максимальный убыток за период)
- Concentration limits (максимальная доля портфеля)
- Order size limits
- Order rate limits (throttling)

### 54.2 Position limits
- Maximum position size (в units и USD)
- Long vs Short limits (могут различаться)
- Gross exposure vs Net exposure
- Per-symbol limits
- Aggregate limits across symbols
- Dynamic limits based on volatility

### 54.3 Loss limits
- Daily loss limit
- Weekly/Monthly loss limits
- Per-trade loss limit (stop-loss)
- Consecutive losses limit
- Drawdown limits
- Recovery mechanisms

### 54.4 Capital и leverage limits
- Maximum capital allocation per strategy
- Maximum leverage (1x, 2x, 5x, etc.)
- Margin utilization limits
- Free capital requirements
- Cross-margining considerations
- Liquidation risk thresholds

### 54.5 Operational limits
- Maximum orders per second (rate limiting)
- Maximum open orders
- Maximum daily trades
- API call limits
- Timeout limits
- Circuit breakers

### 54.6 Monitoring и enforcement
- Real-time limit checking
- Pre-trade risk checks
- Post-trade limit violations
- Alerts и notifications
- Automatic position reduction
- Emergency shutdown procedures

## Практические задания

1. **Position limit checker**
   - Реализовать структуру PositionLimits с max_position_usd
   - Проверять перед каждым ордером: current + new <= limit
   - Учитывать direction (long/short могут иметь разные лимиты)
   - Reject ордер если превышает лимит
   - Логировать все rejections

2. **Loss limit monitor**
   - Отслеживать daily PnL
   - Установить daily_loss_limit (например, -$1000)
   - Если PnL < daily_loss_limit: блокировать новые сделки
   - Auto-reset на начало нового дня
   - Notifications при приближении к лимиту (80%, 90%)

3. **Capital allocation manager**
   - Установить max_capital_per_strategy
   - Отслеживать используемый капитал каждой стратегией
   - Проверять перед allocating: available >= required
   - Deallocate при закрытии позиций
   - Dashboard: capital utilization по стратегиям

4. **Order rate limiter**
   - Implement rate limiting: max N orders per second
   - Token bucket algorithm или sliding window
   - Queue orders если достигнут лимит
   - Reject или delay excess orders
   - Metrics: orders sent, throttled, rejected

5. **Comprehensive risk checker**
   - Объединить все лимиты в единый RiskManager
   - Pre-trade check перед каждым ордером:
     - Position limit OK?
     - Loss limit OK?
     - Capital available?
     - Rate limit OK?
   - Return: Approved/Rejected с reason
   - Logging всех checks

6. **Full risk management system**
   - Real-time monitoring всех лимитов
   - Pre-trade risk gates
   - Post-trade limit enforcement
   - Dashboard:
     - Limit utilization (% used)
     - Breaches today
     - Near-limit warnings
     - Per-strategy breakdown
   - Alerts:
     - Email/SMS при breach
     - Slack notifications при warnings
   - Auto-actions:
     - Block trading при loss limit
     - Reduce positions при concentration breach
     - Emergency shutdown если critical breach

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::HashMap;
use std::time::{SystemTime, UNIX_EPOCH, Duration};

/// Конфигурация лимитов
#[derive(Debug, Clone)]
pub struct RiskLimits {
    // Position limits
    pub max_position_size_usd: Decimal,
    pub max_long_position_usd: Decimal,
    pub max_short_position_usd: Decimal,

    // Loss limits
    pub daily_loss_limit_usd: Decimal,
    pub max_drawdown_pct: Decimal,

    // Capital limits
    pub max_capital_allocation_usd: Decimal,
    pub max_leverage: Decimal,

    // Operational limits
    pub max_orders_per_second: u32,
    pub max_open_orders: u32,
    pub max_order_size_usd: Decimal,
}

impl Default for RiskLimits {
    fn default() -> Self {
        Self {
            max_position_size_usd: Decimal::from(50000),
            max_long_position_usd: Decimal::from(50000),
            max_short_position_usd: Decimal::from(50000),
            daily_loss_limit_usd: Decimal::from(1000),
            max_drawdown_pct: Decimal::from(10),
            max_capital_allocation_usd: Decimal::from(100000),
            max_leverage: Decimal::from(2),
            max_orders_per_second: 10,
            max_open_orders: 50,
            max_order_size_usd: Decimal::from(10000),
        }
    }
}

/// Текущее состояние использования лимитов
#[derive(Debug, Clone)]
pub struct RiskState {
    pub current_position_usd: Decimal,
    pub current_long_exposure_usd: Decimal,
    pub current_short_exposure_usd: Decimal,
    pub daily_pnl: Decimal,
    pub capital_allocated_usd: Decimal,
    pub open_orders_count: u32,
    pub orders_this_second: u32,
    pub last_order_time: u64,
}

impl Default for RiskState {
    fn default() -> Self {
        Self {
            current_position_usd: Decimal::ZERO,
            current_long_exposure_usd: Decimal::ZERO,
            current_short_exposure_usd: Decimal::ZERO,
            daily_pnl: Decimal::ZERO,
            capital_allocated_usd: Decimal::ZERO,
            open_orders_count: 0,
            orders_this_second: 0,
            last_order_time: 0,
        }
    }
}

/// Результат проверки риска
#[derive(Debug, Clone)]
pub enum RiskCheckResult {
    Approved,
    Rejected(RiskViolation),
}

#[derive(Debug, Clone)]
pub enum RiskViolation {
    PositionLimitExceeded,
    LongExposureLimitExceeded,
    ShortExposureLimitExceeded,
    DailyLossLimitReached,
    CapitalLimitExceeded,
    OrderSizeTooLarge,
    RateLimitExceeded,
    TooManyOpenOrders,
}

impl RiskViolation {
    pub fn description(&self) -> &str {
        match self {
            RiskViolation::PositionLimitExceeded => "Position size limit exceeded",
            RiskViolation::LongExposureLimitExceeded => "Long exposure limit exceeded",
            RiskViolation::ShortExposureLimitExceeded => "Short exposure limit exceeded",
            RiskViolation::DailyLossLimitReached => "Daily loss limit reached",
            RiskViolation::CapitalLimitExceeded => "Capital allocation limit exceeded",
            RiskViolation::OrderSizeTooLarge => "Order size too large",
            RiskViolation::RateLimitExceeded => "Order rate limit exceeded",
            RiskViolation::TooManyOpenOrders => "Too many open orders",
        }
    }
}

/// Менеджер рисков
pub struct RiskManager {
    limits: RiskLimits,
    state: RiskState,
    violations_today: Vec<(u64, RiskViolation)>,
}

impl RiskManager {
    pub fn new(limits: RiskLimits) -> Self {
        Self {
            limits,
            state: RiskState::default(),
            violations_today: Vec::new(),
        }
    }

    /// Pre-trade risk check
    pub fn check_order(
        &mut self,
        side: OrderSide,
        size_usd: Decimal,
    ) -> RiskCheckResult {
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();

        // 1. Check order size
        if size_usd > self.limits.max_order_size_usd {
            self.record_violation(RiskViolation::OrderSizeTooLarge);
            return RiskCheckResult::Rejected(RiskViolation::OrderSizeTooLarge);
        }

        // 2. Check position limits
        let new_position = match side {
            OrderSide::Buy => self.state.current_long_exposure_usd + size_usd,
            OrderSide::Sell => self.state.current_short_exposure_usd + size_usd,
        };

        if new_position > self.limits.max_position_size_usd {
            self.record_violation(RiskViolation::PositionLimitExceeded);
            return RiskCheckResult::Rejected(RiskViolation::PositionLimitExceeded);
        }

        // 3. Check directional limits
        match side {
            OrderSide::Buy => {
                if new_position > self.limits.max_long_position_usd {
                    self.record_violation(RiskViolation::LongExposureLimitExceeded);
                    return RiskCheckResult::Rejected(RiskViolation::LongExposureLimitExceeded);
                }
            }
            OrderSide::Sell => {
                if new_position > self.limits.max_short_position_usd {
                    self.record_violation(RiskViolation::ShortExposureLimitExceeded);
                    return RiskCheckResult::Rejected(RiskViolation::ShortExposureLimitExceeded);
                }
            }
        }

        // 4. Check daily loss limit
        if self.state.daily_pnl < -self.limits.daily_loss_limit_usd {
            self.record_violation(RiskViolation::DailyLossLimitReached);
            return RiskCheckResult::Rejected(RiskViolation::DailyLossLimitReached);
        }

        // 5. Check capital allocation
        let required_capital = size_usd / self.limits.max_leverage;
        if self.state.capital_allocated_usd + required_capital > self.limits.max_capital_allocation_usd {
            self.record_violation(RiskViolation::CapitalLimitExceeded);
            return RiskCheckResult::Rejected(RiskViolation::CapitalLimitExceeded);
        }

        // 6. Check rate limit
        if now == self.state.last_order_time {
            if self.state.orders_this_second >= self.limits.max_orders_per_second {
                self.record_violation(RiskViolation::RateLimitExceeded);
                return RiskCheckResult::Rejected(RiskViolation::RateLimitExceeded);
            }
        } else {
            // New second
            self.state.orders_this_second = 0;
            self.state.last_order_time = now;
        }

        // 7. Check open orders count
        if self.state.open_orders_count >= self.limits.max_open_orders {
            self.record_violation(RiskViolation::TooManyOpenOrders);
            return RiskCheckResult::Rejected(RiskViolation::TooManyOpenOrders);
        }

        // All checks passed
        self.state.orders_this_second += 1;
        RiskCheckResult::Approved
    }

    /// Обновление состояния после открытия позиции
    pub fn update_position(&mut self, side: OrderSide, size_usd: Decimal) {
        match side {
            OrderSide::Buy => {
                self.state.current_long_exposure_usd += size_usd;
            }
            OrderSide::Sell => {
                self.state.current_short_exposure_usd += size_usd;
            }
        }

        let capital_required = size_usd / self.limits.max_leverage;
        self.state.capital_allocated_usd += capital_required;
    }

    /// Обновление состояния после закрытия позиции
    pub fn close_position(&mut self, side: OrderSide, size_usd: Decimal, pnl: Decimal) {
        match side {
            OrderSide::Buy => {
                self.state.current_long_exposure_usd -= size_usd;
            }
            OrderSide::Sell => {
                self.state.current_short_exposure_usd -= size_usd;
            }
        }

        let capital_released = size_usd / self.limits.max_leverage;
        self.state.capital_allocated_usd -= capital_released;

        self.state.daily_pnl += pnl;
    }

    /// Обновление количества open orders
    pub fn update_open_orders(&mut self, count: u32) {
        self.state.open_orders_count = count;
    }

    /// Запись нарушения
    fn record_violation(&mut self, violation: RiskViolation) {
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();
        self.violations_today.push((now, violation.clone()));
        println!("RISK VIOLATION: {}", violation.description());
    }

    /// Сброс дневных лимитов
    pub fn reset_daily_limits(&mut self) {
        self.state.daily_pnl = Decimal::ZERO;
        self.violations_today.clear();
        println!("Daily risk limits reset");
    }

    /// Метрики утилизации лимитов
    pub fn get_utilization(&self) -> RiskUtilization {
        RiskUtilization {
            position_utilization_pct: self.calculate_utilization_pct(
                self.state.current_position_usd,
                self.limits.max_position_size_usd,
            ),
            long_utilization_pct: self.calculate_utilization_pct(
                self.state.current_long_exposure_usd,
                self.limits.max_long_position_usd,
            ),
            short_utilization_pct: self.calculate_utilization_pct(
                self.state.current_short_exposure_usd,
                self.limits.max_short_position_usd,
            ),
            capital_utilization_pct: self.calculate_utilization_pct(
                self.state.capital_allocated_usd,
                self.limits.max_capital_allocation_usd,
            ),
            daily_loss_used_pct: self.calculate_utilization_pct(
                self.state.daily_pnl.abs(),
                self.limits.daily_loss_limit_usd,
            ),
            violations_count: self.violations_today.len(),
        }
    }

    fn calculate_utilization_pct(&self, current: Decimal, limit: Decimal) -> Decimal {
        if limit > Decimal::ZERO {
            (current / limit * Decimal::from(100)).min(Decimal::from(100))
        } else {
            Decimal::ZERO
        }
    }

    /// Проверка: в пределах лимита?
    pub fn is_within_limit(&self, current: Decimal, limit: Decimal, threshold_pct: Decimal) -> bool {
        let utilization = self.calculate_utilization_pct(current, limit);
        utilization < threshold_pct
    }

    /// Warnings для приближающихся лимитов
    pub fn check_warnings(&self) -> Vec<String> {
        let mut warnings = Vec::new();
        let utilization = self.get_utilization();

        if utilization.position_utilization_pct > Decimal::from(80) {
            warnings.push(format!(
                "Position limit at {}%",
                utilization.position_utilization_pct
            ));
        }

        if utilization.capital_utilization_pct > Decimal::from(90) {
            warnings.push(format!(
                "Capital utilization at {}%",
                utilization.capital_utilization_pct
            ));
        }

        if utilization.daily_loss_used_pct > Decimal::from(80) {
            warnings.push(format!(
                "Daily loss limit at {}%",
                utilization.daily_loss_used_pct
            ));
        }

        warnings
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrderSide {
    Buy,
    Sell,
}

#[derive(Debug)]
pub struct RiskUtilization {
    pub position_utilization_pct: Decimal,
    pub long_utilization_pct: Decimal,
    pub short_utilization_pct: Decimal,
    pub capital_utilization_pct: Decimal,
    pub daily_loss_used_pct: Decimal,
    pub violations_count: usize,
}

/// Пример использования
pub async fn run_risk_management_example() {
    let limits = RiskLimits {
        max_position_size_usd: Decimal::from(50000),
        max_long_position_usd: Decimal::from(30000),
        max_short_position_usd: Decimal::from(30000),
        daily_loss_limit_usd: Decimal::from(1000),
        max_capital_allocation_usd: Decimal::from(100000),
        max_leverage: Decimal::from(2),
        max_orders_per_second: 5,
        max_open_orders: 20,
        max_order_size_usd: Decimal::from(10000),
    };

    let mut risk_mgr = RiskManager::new(limits);

    println!("=== Risk Management Example ===\n");

    // Проверка 1: Нормальный ордер
    println!("--- Check 1: Normal order ---");
    match risk_mgr.check_order(OrderSide::Buy, Decimal::from(5000)) {
        RiskCheckResult::Approved => {
            println!("Order approved");
            risk_mgr.update_position(OrderSide::Buy, Decimal::from(5000));
        }
        RiskCheckResult::Rejected(v) => println!("Order rejected: {}", v.description()),
    }

    // Проверка 2: Слишком большой ордер
    println!("\n--- Check 2: Order too large ---");
    match risk_mgr.check_order(OrderSide::Buy, Decimal::from(15000)) {
        RiskCheckResult::Approved => println!("Order approved"),
        RiskCheckResult::Rejected(v) => println!("Order rejected: {}", v.description()),
    }

    // Проверка 3: Превышение long limit
    println!("\n--- Check 3: Exceeding long exposure ---");
    risk_mgr.update_position(OrderSide::Buy, Decimal::from(20000)); // Уже есть 5000
    match risk_mgr.check_order(OrderSide::Buy, Decimal::from(10000)) {
        RiskCheckResult::Approved => println!("Order approved"),
        RiskCheckResult::Rejected(v) => println!("Order rejected: {}", v.description()),
    }

    // Проверка 4: Daily loss limit
    println!("\n--- Check 4: Daily loss limit ---");
    risk_mgr.close_position(OrderSide::Buy, Decimal::from(5000), Decimal::from(-800));
    risk_mgr.close_position(OrderSide::Buy, Decimal::from(5000), Decimal::from(-300));
    println!("Daily PnL: {}", risk_mgr.state.daily_pnl);

    match risk_mgr.check_order(OrderSide::Buy, Decimal::from(1000)) {
        RiskCheckResult::Approved => println!("Order approved"),
        RiskCheckResult::Rejected(v) => println!("Order rejected: {}", v.description()),
    }

    // Утилизация лимитов
    println!("\n--- Limit Utilization ---");
    let utilization = risk_mgr.get_utilization();
    println!("Position: {}%", utilization.position_utilization_pct);
    println!("Long: {}%", utilization.long_utilization_pct);
    println!("Capital: {}%", utilization.capital_utilization_pct);
    println!("Daily loss: {}%", utilization.daily_loss_used_pct);
    println!("Violations today: {}", utilization.violations_count);

    // Warnings
    println!("\n--- Warnings ---");
    for warning in risk_mgr.check_warnings() {
        println!("WARNING: {}", warning);
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать риск-лимиты:**
   - Типы лимитов
   - Зачем нужны
   - Как устанавливать
   - Trade-offs

2. **Реализовать position limits:**
   - Maximum size
   - Directional limits
   - Gross vs Net
   - Dynamic adjustment

3. **Контролировать убытки:**
   - Daily loss limits
   - Drawdown monitoring
   - Stop-loss enforcement
   - Recovery procedures

4. **Управлять капиталом:**
   - Allocation limits
   - Leverage control
   - Margin management
   - Free capital

5. **Обеспечивать operational safety:**
   - Rate limiting
   - Order count limits
   - Circuit breakers
   - Emergency stops

6. **Мониторить и реагировать:**
   - Real-time checks
   - Utilization tracking
   - Warning system
   - Automatic enforcement
