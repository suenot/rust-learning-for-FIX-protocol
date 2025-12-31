# Глава 56: Kill Switch - аварийная остановка

## Цель главы
Научиться реализовывать механизм аварийной остановки (kill switch) для торговых систем. Освоить быстрые и надежные способы немедленного прекращения торговли, закрытия всех позиций и предотвращения дальнейших убытков в критических ситуациях.

## Темы для освещения

### 56.1 Назначение kill switch
- Что такое kill switch
- Когда необходимо использовать
- Типы критических ситуаций
- Manual vs Automatic activation
- Latency requirements (миллисекунды важны)
- Regulatory requirements

### 56.2 Триггеры для активации
- Manual activation (кнопка, команда)
- Excessive losses (rapid drawdown)
- System errors (bugs, crashes)
- Market anomalies (flash crash, halts)
- Network issues (loss of connectivity)
- Exchange problems (API errors)
- Risk limit breaches

### 56.3 Действия при активации
- Stop accepting new orders немедленно
- Cancel all pending orders
- Close all open positions (market orders)
- Disable all strategies
- Disconnect from exchange (optional)
- Log all actions
- Notify administrators

### 56.4 Порядок выполнения
- Priority 1: Stop new orders (microseconds)
- Priority 2: Cancel pending orders (milliseconds)
- Priority 3: Close positions (seconds)
- Priority 4: Cleanup и logging
- Idempotency: безопасно вызвать несколько раз
- Rollback impossibility

### 56.5 Типы kill switches
- Soft kill: stop new trades, keep positions
- Hard kill: stop everything и close positions
- Partial kill: kill specific strategy
- Symbol-specific kill
- Emergency liquidation mode
- Graceful shutdown vs Immediate shutdown

### 56.6 Recovery и restart
- Manual review required
- Root cause analysis
- System health checks
- Gradual restart procedures
- Paper trading mode first
- Full audit trail
- Lessons learned documentation

## Практические задания

1. **Basic kill switch**
   - Создать глобальный флаг `trading_enabled: AtomicBool`
   - Функция `activate_kill_switch()` устанавливает в `false`
   - Все торговые функции проверяют флаг перед исполнением
   - Логирование активации
   - Unit tests для проверки

2. **Order cancellation engine**
   - Получить список всех pending orders
   - Итерировать и отправлять FIX OrderCancelRequest для каждого
   - Параллельная отправка (tokio::spawn)
   - Timeout handling (не ждать бесконечно)
   - Logging успешных и failed cancellations

3. **Position liquidation engine**
   - Получить список всех open positions
   - Для каждой позиции создать противоположный market order
   - Отправить все IOC market orders параллельно
   - Обработать ExecutionReports
   - Retry logic для partial fills
   - Maximum время исполнения: 30 секунд

4. **Automatic kill switch triggers**
   - Monitor rapid drawdown: если PnL падает > $500 за 1 минуту -> activate
   - Monitor system errors: если > 5 errors за 10 секунд -> activate
   - Monitor connectivity: если нет ответа от exchange 10 секунд -> activate
   - Configurable thresholds
   - Testing с симуляцией

5. **Multi-level kill switch**
   - Level 1: Warning (no action, just alert)
   - Level 2: Soft kill (stop new trades)
   - Level 3: Cancel orders
   - Level 4: Hard kill (close positions)
   - Каждый level может быть triggered независимо
   - Manual override для каждого level

6. **Full kill switch system**
   - Multiple activation methods:
     - Manual: HTTP endpoint, CLI command
     - Automatic: drawdown, errors, connectivity
     - Remote: admin dashboard, mobile app
   - Execution priorities:
     1. Set global flag (microseconds)
     2. Cancel pending orders (parallel)
     3. Close positions (parallel, market orders)
     4. Shutdown strategies
   - Logging и notifications:
     - Detailed log всех действий
     - Timestamps для каждого шага
     - Email/SMS alerts
     - Slack notifications
   - Dashboard:
     - Kill switch status
     - Last activation time и reason
     - Orders cancelled count
     - Positions closed count
     - Time to complete
   - Recovery procedure:
     - Manual review checklist
     - System diagnostics
     - Staged restart
   - Testing:
     - Monthly kill switch drills
     - Performance benchmarks
     - Failure scenario simulations

## Код для главы

```rust
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use tokio::sync::RwLock;
use std::time::{SystemTime, UNIX_EPOCH, Instant};
use rust_decimal::Decimal;

/// Kill switch конфигурация
#[derive(Debug, Clone)]
pub struct KillSwitchConfig {
    pub rapid_drawdown_threshold_usd: Decimal,  // $500 за минуту
    pub rapid_drawdown_window_secs: u64,        // 60 секунд
    pub max_errors_threshold: u32,               // 5 errors
    pub max_errors_window_secs: u64,             // 10 секунд
    pub connectivity_timeout_secs: u64,          // 10 секунд
    pub position_close_timeout_secs: u64,        // 30 секунд
}

impl Default for KillSwitchConfig {
    fn default() -> Self {
        Self {
            rapid_drawdown_threshold_usd: Decimal::from(500),
            rapid_drawdown_window_secs: 60,
            max_errors_threshold: 5,
            max_errors_window_secs: 10,
            connectivity_timeout_secs: 10,
            position_close_timeout_secs: 30,
        }
    }
}

/// Kill switch типы
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum KillSwitchType {
    Soft,    // Stop new trades только
    Hard,    // Stop + cancel + close
    Partial, // Kill specific strategy
}

/// Причина активации
#[derive(Debug, Clone)]
pub enum KillSwitchReason {
    Manual(String),
    RapidDrawdown(Decimal),
    ExcessiveErrors(u32),
    ConnectivityLoss,
    SystemError(String),
    MarketAnomaly(String),
}

impl KillSwitchReason {
    pub fn description(&self) -> String {
        match self {
            KillSwitchReason::Manual(msg) => format!("Manual activation: {}", msg),
            KillSwitchReason::RapidDrawdown(amount) => format!("Rapid drawdown: ${}", amount),
            KillSwitchReason::ExcessiveErrors(count) => format!("Excessive errors: {}", count),
            KillSwitchReason::ConnectivityLoss => "Connectivity loss".to_string(),
            KillSwitchReason::SystemError(msg) => format!("System error: {}", msg),
            KillSwitchReason::MarketAnomaly(msg) => format!("Market anomaly: {}", msg),
        }
    }
}

/// Kill switch состояние
#[derive(Debug)]
pub struct KillSwitchState {
    pub activated: bool,
    pub activation_time: Option<u64>,
    pub reason: Option<KillSwitchReason>,
    pub orders_cancelled: u32,
    pub positions_closed: u32,
    pub execution_time_ms: u64,
}

/// Kill switch manager
pub struct KillSwitch {
    config: KillSwitchConfig,
    trading_enabled: Arc<AtomicBool>,
    state: Arc<RwLock<KillSwitchState>>,
}

impl KillSwitch {
    pub fn new(config: KillSwitchConfig) -> Self {
        Self {
            config,
            trading_enabled: Arc::new(AtomicBool::new(true)),
            state: Arc::new(RwLock::new(KillSwitchState {
                activated: false,
                activation_time: None,
                reason: None,
                orders_cancelled: 0,
                positions_closed: 0,
                execution_time_ms: 0,
            })),
        }
    }

    /// Проверка: торговля разрешена?
    pub fn is_trading_enabled(&self) -> bool {
        self.trading_enabled.load(Ordering::SeqCst)
    }

    /// Активация kill switch
    pub async fn activate(
        &self,
        reason: KillSwitchReason,
        kill_type: KillSwitchType,
    ) -> Result<KillSwitchReport, String> {
        let start_time = Instant::now();
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();

        println!("\n╔═══════════════════════════════════════════╗");
        println!("║     KILL SWITCH ACTIVATED                 ║");
        println!("╚═══════════════════════════════════════════╝");
        println!("Reason: {}", reason.description());
        println!("Type: {:?}", kill_type);
        println!("Time: {}", now);

        // Step 1: Немедленно останавливаем торговлю (microseconds)
        self.trading_enabled.store(false, Ordering::SeqCst);
        println!("\n[STEP 1] Trading disabled (immediate)");

        let mut orders_cancelled = 0;
        let mut positions_closed = 0;

        // Step 2: Отменяем все pending orders (если hard kill)
        if kill_type == KillSwitchType::Hard {
            println!("\n[STEP 2] Cancelling all pending orders...");
            orders_cancelled = self.cancel_all_orders().await?;
            println!("Cancelled {} orders", orders_cancelled);
        }

        // Step 3: Закрываем все позиции (если hard kill)
        if kill_type == KillSwitchType::Hard {
            println!("\n[STEP 3] Closing all positions...");
            positions_closed = self.close_all_positions().await?;
            println!("Closed {} positions", positions_closed);
        }

        let execution_time_ms = start_time.elapsed().as_millis() as u64;

        // Обновляем state
        let mut state = self.state.write().await;
        state.activated = true;
        state.activation_time = Some(now);
        state.reason = Some(reason);
        state.orders_cancelled = orders_cancelled;
        state.positions_closed = positions_closed;
        state.execution_time_ms = execution_time_ms;

        println!("\n[COMPLETE] Kill switch executed in {} ms", execution_time_ms);

        Ok(KillSwitchReport {
            success: true,
            execution_time_ms,
            orders_cancelled,
            positions_closed,
        })
    }

    /// Отмена всех ордеров
    async fn cancel_all_orders(&self) -> Result<u32, String> {
        // Симуляция получения pending orders
        let pending_orders = vec![
            "order1", "order2", "order3", "order4", "order5",
        ];

        let mut cancelled = 0;

        // В реальности: параллельная отправка FIX OrderCancelRequest
        for order_id in pending_orders {
            // Симуляция отмены
            tokio::time::sleep(tokio::time::Duration::from_millis(10)).await;
            println!("  Cancelled order: {}", order_id);
            cancelled += 1;
        }

        Ok(cancelled)
    }

    /// Закрытие всех позиций
    async fn close_all_positions(&self) -> Result<u32, String> {
        // Симуляция получения open positions
        let positions = vec![
            ("BTC/USDT", "Long", Decimal::from_str_exact("0.5").unwrap()),
            ("ETH/USDT", "Short", Decimal::from(2)),
        ];

        let mut closed = 0;

        // В реальности: параллельная отправка IOC market orders
        for (symbol, side, quantity) in positions {
            // Симуляция закрытия
            tokio::time::sleep(tokio::time::Duration::from_millis(50)).await;
            println!("  Closed {} {} position: {} units", symbol, side, quantity);
            closed += 1;
        }

        Ok(closed)
    }

    /// Ручная активация
    pub async fn manual_activate(&self, message: String) -> Result<KillSwitchReport, String> {
        self.activate(
            KillSwitchReason::Manual(message),
            KillSwitchType::Hard,
        ).await
    }

    /// Проверка rapid drawdown trigger
    pub async fn check_rapid_drawdown(&self, recent_pnl: Decimal) -> Option<KillSwitchReason> {
        if recent_pnl < -self.config.rapid_drawdown_threshold_usd {
            Some(KillSwitchReason::RapidDrawdown(recent_pnl.abs()))
        } else {
            None
        }
    }

    /// Проверка excessive errors trigger
    pub async fn check_excessive_errors(&self, error_count: u32) -> Option<KillSwitchReason> {
        if error_count >= self.config.max_errors_threshold {
            Some(KillSwitchReason::ExcessiveErrors(error_count))
        } else {
            None
        }
    }

    /// Reset kill switch (только вручную!)
    pub async fn reset(&self, admin_approval: bool) -> Result<(), String> {
        if !admin_approval {
            return Err("Admin approval required for reset".to_string());
        }

        println!("\n=== Resetting Kill Switch ===");
        println!("WARNING: Ensure all issues are resolved before resuming trading!");

        self.trading_enabled.store(true, Ordering::SeqCst);

        let mut state = self.state.write().await;
        state.activated = false;
        state.activation_time = None;
        state.reason = None;
        state.orders_cancelled = 0;
        state.positions_closed = 0;
        state.execution_time_ms = 0;

        println!("Kill switch reset complete. Trading enabled.");

        Ok(())
    }

    /// Получить текущее состояние
    pub async fn get_state(&self) -> KillSwitchState {
        let state = self.state.read().await;
        KillSwitchState {
            activated: state.activated,
            activation_time: state.activation_time,
            reason: state.reason.clone(),
            orders_cancelled: state.orders_cancelled,
            positions_closed: state.positions_closed,
            execution_time_ms: state.execution_time_ms,
        }
    }
}

#[derive(Debug)]
pub struct KillSwitchReport {
    pub success: bool,
    pub execution_time_ms: u64,
    pub orders_cancelled: u32,
    pub positions_closed: u32,
}

/// Монитор для автоматической активации
pub struct KillSwitchMonitor {
    kill_switch: Arc<KillSwitch>,
    last_pnl: RwLock<Decimal>,
    error_count: RwLock<u32>,
    last_heartbeat: RwLock<u64>,
}

impl KillSwitchMonitor {
    pub fn new(kill_switch: Arc<KillSwitch>) -> Self {
        Self {
            kill_switch,
            last_pnl: RwLock::new(Decimal::ZERO),
            error_count: RwLock::new(0),
            last_heartbeat: RwLock::new(
                SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs()
            ),
        }
    }

    /// Обновление PnL и проверка drawdown
    pub async fn update_pnl(&self, current_pnl: Decimal) {
        let mut last = self.last_pnl.write().await;
        let pnl_change = current_pnl - *last;

        if let Some(reason) = self.kill_switch.check_rapid_drawdown(pnl_change).await {
            println!("AUTOMATIC KILL SWITCH TRIGGER!");
            let _ = self.kill_switch.activate(reason, KillSwitchType::Hard).await;
        }

        *last = current_pnl;
    }

    /// Регистрация ошибки
    pub async fn register_error(&self) {
        let mut count = self.error_count.write().await;
        *count += 1;

        if let Some(reason) = self.kill_switch.check_excessive_errors(*count).await {
            println!("AUTOMATIC KILL SWITCH TRIGGER!");
            let _ = self.kill_switch.activate(reason, KillSwitchType::Hard).await;
        }
    }

    /// Сброс счетчика ошибок (каждые N секунд)
    pub async fn reset_error_count(&self) {
        let mut count = self.error_count.write().await;
        *count = 0;
    }
}

/// Пример использования
pub async fn run_kill_switch_example() {
    let config = KillSwitchConfig::default();
    let kill_switch = Arc::new(KillSwitch::new(config.clone()));
    let monitor = KillSwitchMonitor::new(kill_switch.clone());

    println!("=== Kill Switch System ===\n");

    // Проверка нормальной работы
    println!("Trading enabled: {}", kill_switch.is_trading_enabled());

    // Симуляция: rapid drawdown
    println!("\n--- Simulating rapid drawdown ---");
    monitor.update_pnl(Decimal::from(-600)).await;

    // Проверка состояния
    let state = kill_switch.get_state().await;
    if state.activated {
        println!("\nKill Switch Status:");
        println!("  Activated: {}", state.activated);
        if let Some(reason) = &state.reason {
            println!("  Reason: {}", reason.description());
        }
        println!("  Orders cancelled: {}", state.orders_cancelled);
        println!("  Positions closed: {}", state.positions_closed);
        println!("  Execution time: {} ms", state.execution_time_ms);
    }

    // Попытка торговли (должна быть заблокирована)
    println!("\n--- Attempting to trade ---");
    if kill_switch.is_trading_enabled() {
        println!("Trade executed");
    } else {
        println!("BLOCKED: Kill switch is active");
    }

    // Manual reset (требует admin approval)
    println!("\n--- Manual Reset (Admin Approved) ---");
    match kill_switch.reset(true).await {
        Ok(_) => println!("Reset successful"),
        Err(e) => println!("Reset failed: {}", e),
    }

    println!("\nTrading enabled: {}", kill_switch.is_trading_enabled());

    // Manual activation
    println!("\n--- Manual Kill Switch Activation ---");
    match kill_switch.manual_activate("Testing manual kill switch".to_string()).await {
        Ok(report) => {
            println!("Manual activation successful");
            println!("  Orders cancelled: {}", report.orders_cancelled);
            println!("  Positions closed: {}", report.positions_closed);
            println!("  Execution time: {} ms", report.execution_time_ms);
        }
        Err(e) => println!("Activation failed: {}", e),
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать kill switch:**
   - Назначение и важность
   - Типы критических ситуаций
   - Manual vs Automatic
   - Regulatory context

2. **Реализовать триггеры:**
   - Rapid drawdown detection
   - Error threshold monitoring
   - Connectivity checking
   - Market anomaly detection

3. **Выполнять shutdown sequence:**
   - Priority ordering
   - Stop new orders
   - Cancel pending orders
   - Close positions
   - Logging

4. **Поддерживать типы kill switch:**
   - Soft kill
   - Hard kill
   - Partial kill
   - Symbol-specific

5. **Обеспечивать надежность:**
   - Idempotency
   - Timeout handling
   - Parallel execution
   - Error recovery

6. **Управлять recovery:**
   - Manual review process
   - System diagnostics
   - Staged restart
   - Lessons learned

7. **Тестировать регулярно:**
   - Monthly drills
   - Performance benchmarks
   - Failure scenarios
   - Continuous improvement
