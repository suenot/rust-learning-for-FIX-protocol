# Глава 55: Контроль просадки (Drawdown Control)

## Цель главы
Научиться мониторить и контролировать просадку (drawdown) торговой системы. Освоить методы предотвращения катастрофических убытков, автоматическое снижение рисков при просадке и стратегии восстановления капитала.

## Темы для освещения

### 55.1 Основы drawdown
- Что такое drawdown (просадка)
- Maximum drawdown (MDD)
- Current drawdown vs Historical MDD
- Recovery time и recovery factor
- Peak-to-trough analysis
- Drawdown в контексте Sharpe ratio

### 55.2 Типы drawdown
- Absolute drawdown (от начального капитала)
- Relative drawdown (от peak)
- Maximum drawdown (наихудшая просадка)
- Average drawdown
- Drawdown duration
- Underwater curve

### 55.3 Вычисление drawdown
- Running maximum (equity peak)
- Current drawdown = (Peak - Current) / Peak
- Drawdown в процентах
- Dollar drawdown vs Percentage drawdown
- Recovery requirement: если -20%, нужно +25% для recovery
- Real-time tracking

### 55.4 Drawdown thresholds
- Warning level (например, -5%)
- Reduce risk level (например, -10%)
- Stop trading level (например, -15%)
- Emergency shutdown (например, -20%)
- Разные thresholds для разных стратегий
- Dynamic thresholds based on volatility

### 55.5 Автоматические действия при drawdown
- Position size reduction (cut by 50%)
- Stop new trades
- Close all positions
- Switch to defensive mode
- Increase stop-loss tightness
- Notify administrators

### 55.6 Стратегии восстановления
- Reduce risk until recovery
- Gradual ramp-up после recovery
- Conservative mode
- Paper trading для тестирования
- Strategy review и analysis
- Psychological aspects

## Практические задания

1. **Drawdown calculator**
   - Отслеживать equity в реальном времени
   - Вычислять running peak
   - Current drawdown = (peak - current) / peak * 100
   - Maximum drawdown за период
   - Визуализация equity curve с drawdown zones

2. **Drawdown monitor**
   - Непрерывный мониторинг current drawdown
   - Логирование всех новых peaks
   - Алерты при достижении thresholds:
     - Warning: -5%
     - Caution: -10%
     - Critical: -15%
   - Dashboard с метриками

3. **Risk reducer**
   - При drawdown > -10%: reduce position size на 50%
   - При drawdown > -15%: reduce на 75%
   - Автоматическое применение reduction
   - Логирование всех изменений
   - Recovery detection для reverting

4. **Trading stopper**
   - При drawdown > -15%: блокировать новые сделки
   - Allow только closing existing positions
   - Manual override mechanism (для administrators)
   - Auto-resume при recovery к -10%
   - Notifications всем stakeholders

5. **Recovery tracker**
   - Отслеживание recovery progress
   - Recovery percentage = (current - trough) / (peak - trough)
   - Estimated time to full recovery
   - Conservative vs Aggressive recovery modes
   - Metrics: recovery rate, stability

6. **Full drawdown management system**
   - Real-time equity tracking
   - Continuous drawdown calculation
   - Multi-level threshold system:
     - Level 1 (-5%): Warning alert
     - Level 2 (-10%): Reduce position size 50%
     - Level 3 (-15%): Stop new trades
     - Level 4 (-20%): Emergency shutdown
   - Automatic risk reduction
   - Recovery monitoring
   - Dashboard:
     - Current equity
     - Peak equity
     - Current drawdown %
     - Max drawdown today/week/month
     - Days in drawdown
     - Recovery progress
   - Historical analysis:
     - Drawdown distribution
     - Average recovery time
     - Worst drawdowns table

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::VecDeque;
use std::time::{SystemTime, UNIX_EPOCH};

/// Конфигурация drawdown control
#[derive(Debug, Clone)]
pub struct DrawdownConfig {
    pub initial_capital: Decimal,
    pub warning_threshold_pct: Decimal,     // -5%
    pub reduce_risk_threshold_pct: Decimal, // -10%
    pub stop_trading_threshold_pct: Decimal,// -15%
    pub emergency_shutdown_pct: Decimal,    // -20%
    pub risk_reduction_factor: Decimal,     // 0.5 = reduce by 50%
    pub recovery_resume_pct: Decimal,       // -10% = resume when recovered to -10%
}

impl Default for DrawdownConfig {
    fn default() -> Self {
        Self {
            initial_capital: Decimal::from(100000),
            warning_threshold_pct: Decimal::from(-5),
            reduce_risk_threshold_pct: Decimal::from(-10),
            stop_trading_threshold_pct: Decimal::from(-15),
            emergency_shutdown_pct: Decimal::from(-20),
            risk_reduction_factor: Decimal::from_str_exact("0.5").unwrap(),
            recovery_resume_pct: Decimal::from(-10),
        }
    }
}

/// Состояние drawdown
#[derive(Debug, Clone)]
pub struct DrawdownState {
    pub current_equity: Decimal,
    pub peak_equity: Decimal,
    pub trough_equity: Decimal,         // Низшая точка текущей drawdown
    pub current_drawdown_pct: Decimal,
    pub max_drawdown_pct: Decimal,
    pub in_drawdown: bool,
    pub drawdown_start_time: Option<u64>,
    pub days_in_drawdown: u32,
    pub risk_level: RiskLevel,
    pub trading_allowed: bool,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum RiskLevel {
    Normal,      // No drawdown или очень малая
    Warning,     // -5%
    ReducedRisk, // -10%
    Stopped,     // -15%
    Emergency,   // -20%
}

impl DrawdownState {
    pub fn new(initial_capital: Decimal) -> Self {
        Self {
            current_equity: initial_capital,
            peak_equity: initial_capital,
            trough_equity: initial_capital,
            current_drawdown_pct: Decimal::ZERO,
            max_drawdown_pct: Decimal::ZERO,
            in_drawdown: false,
            drawdown_start_time: None,
            days_in_drawdown: 0,
            risk_level: RiskLevel::Normal,
            trading_allowed: true,
        }
    }
}

/// Drawdown event для истории
#[derive(Debug, Clone)]
pub struct DrawdownEvent {
    pub timestamp: u64,
    pub event_type: DrawdownEventType,
    pub equity: Decimal,
    pub drawdown_pct: Decimal,
}

#[derive(Debug, Clone)]
pub enum DrawdownEventType {
    NewPeak,
    WarningReached,
    RiskReduced,
    TradingStopped,
    EmergencyShutdown,
    RecoveryStarted,
    FullRecovery,
}

/// Менеджер drawdown
pub struct DrawdownManager {
    config: DrawdownConfig,
    state: DrawdownState,
    equity_history: VecDeque<(u64, Decimal)>,
    events: Vec<DrawdownEvent>,
}

impl DrawdownManager {
    pub fn new(config: DrawdownConfig) -> Self {
        let state = DrawdownState::new(config.initial_capital);
        Self {
            config,
            state,
            equity_history: VecDeque::new(),
            events: Vec::new(),
        }
    }

    /// Обновление equity
    pub fn update_equity(&mut self, new_equity: Decimal) {
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();

        // Сохраняем в историю
        self.equity_history.push_back((now, new_equity));
        if self.equity_history.len() > 10000 {
            self.equity_history.pop_front();
        }

        let old_equity = self.state.current_equity;
        self.state.current_equity = new_equity;

        // Обновляем peak
        if new_equity > self.state.peak_equity {
            self.state.peak_equity = new_equity;
            self.record_event(DrawdownEventType::NewPeak);

            // Если был в drawdown - вышли
            if self.state.in_drawdown {
                self.state.in_drawdown = false;
                self.state.drawdown_start_time = None;
                self.state.days_in_drawdown = 0;
                self.record_event(DrawdownEventType::FullRecovery);
            }
        }

        // Вычисляем current drawdown
        self.state.current_drawdown_pct = if self.state.peak_equity > Decimal::ZERO {
            (self.state.current_equity - self.state.peak_equity) / self.state.peak_equity * Decimal::from(100)
        } else {
            Decimal::ZERO
        };

        // Обновляем trough
        if !self.state.in_drawdown && self.state.current_drawdown_pct < Decimal::ZERO {
            // Начало новой drawdown
            self.state.in_drawdown = true;
            self.state.drawdown_start_time = Some(now);
            self.state.trough_equity = new_equity;
        } else if self.state.in_drawdown && new_equity < self.state.trough_equity {
            self.state.trough_equity = new_equity;
        }

        // Обновляем max drawdown
        if self.state.current_drawdown_pct < self.state.max_drawdown_pct {
            self.state.max_drawdown_pct = self.state.current_drawdown_pct;
        }

        // Обновляем days in drawdown
        if self.state.in_drawdown {
            if let Some(start) = self.state.drawdown_start_time {
                self.state.days_in_drawdown = ((now - start) / 86400) as u32;
            }
        }

        // Проверяем thresholds и обновляем risk level
        self.check_thresholds();
    }

    /// Проверка thresholds
    fn check_thresholds(&mut self) {
        let dd = self.state.current_drawdown_pct;
        let old_level = self.state.risk_level;

        let new_level = if dd <= self.config.emergency_shutdown_pct {
            RiskLevel::Emergency
        } else if dd <= self.config.stop_trading_threshold_pct {
            RiskLevel::Stopped
        } else if dd <= self.config.reduce_risk_threshold_pct {
            RiskLevel::ReducedRisk
        } else if dd <= self.config.warning_threshold_pct {
            RiskLevel::Warning
        } else {
            RiskLevel::Normal
        };

        if new_level != old_level {
            self.state.risk_level = new_level;
            self.handle_risk_level_change(old_level, new_level);
        }

        // Обновляем trading_allowed
        self.state.trading_allowed = match self.state.risk_level {
            RiskLevel::Normal | RiskLevel::Warning | RiskLevel::ReducedRisk => true,
            RiskLevel::Stopped | RiskLevel::Emergency => false,
        };
    }

    /// Обработка изменения risk level
    fn handle_risk_level_change(&mut self, old: RiskLevel, new: RiskLevel) {
        println!("\n*** RISK LEVEL CHANGE: {:?} -> {:?} ***", old, new);
        println!("Current drawdown: {}%", self.state.current_drawdown_pct);

        match new {
            RiskLevel::Warning => {
                self.record_event(DrawdownEventType::WarningReached);
                println!("ACTION: Warning alert sent");
            }
            RiskLevel::ReducedRisk => {
                self.record_event(DrawdownEventType::RiskReduced);
                println!("ACTION: Reduce position sizes by {}%",
                    (Decimal::ONE - self.config.risk_reduction_factor) * Decimal::from(100));
            }
            RiskLevel::Stopped => {
                self.record_event(DrawdownEventType::TradingStopped);
                println!("ACTION: Trading stopped - only position closing allowed");
            }
            RiskLevel::Emergency => {
                self.record_event(DrawdownEventType::EmergencyShutdown);
                println!("ACTION: EMERGENCY SHUTDOWN - Close all positions immediately");
            }
            RiskLevel::Normal => {
                if old != RiskLevel::Normal {
                    println!("ACTION: Risk level normalized - resume normal operations");
                }
            }
        }
    }

    /// Запись события
    fn record_event(&mut self, event_type: DrawdownEventType) {
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();
        self.events.push(DrawdownEvent {
            timestamp: now,
            event_type,
            equity: self.state.current_equity,
            drawdown_pct: self.state.current_drawdown_pct,
        });
    }

    /// Проверка: можно ли открывать новые позиции?
    pub fn can_open_new_position(&self) -> bool {
        self.state.trading_allowed
    }

    /// Получить текущий position size multiplier
    pub fn get_position_size_multiplier(&self) -> Decimal {
        match self.state.risk_level {
            RiskLevel::Normal | RiskLevel::Warning => Decimal::ONE,
            RiskLevel::ReducedRisk => self.config.risk_reduction_factor,
            RiskLevel::Stopped | RiskLevel::Emergency => Decimal::ZERO,
        }
    }

    /// Recovery progress (0-100%)
    pub fn recovery_progress(&self) -> Decimal {
        if !self.state.in_drawdown {
            return Decimal::from(100);
        }

        let range = self.state.peak_equity - self.state.trough_equity;
        if range == Decimal::ZERO {
            return Decimal::ZERO;
        }

        let recovered = self.state.current_equity - self.state.trough_equity;
        (recovered / range * Decimal::from(100)).max(Decimal::ZERO).min(Decimal::from(100))
    }

    /// Получение метрик
    pub fn get_metrics(&self) -> DrawdownMetrics {
        DrawdownMetrics {
            current_equity: self.state.current_equity,
            peak_equity: self.state.peak_equity,
            current_drawdown_pct: self.state.current_drawdown_pct,
            max_drawdown_pct: self.state.max_drawdown_pct,
            in_drawdown: self.state.in_drawdown,
            days_in_drawdown: self.state.days_in_drawdown,
            risk_level: self.state.risk_level,
            trading_allowed: self.state.trading_allowed,
            recovery_progress_pct: self.recovery_progress(),
        }
    }

    /// Получение последних событий
    pub fn recent_events(&self, count: usize) -> Vec<&DrawdownEvent> {
        self.events.iter().rev().take(count).collect()
    }
}

#[derive(Debug)]
pub struct DrawdownMetrics {
    pub current_equity: Decimal,
    pub peak_equity: Decimal,
    pub current_drawdown_pct: Decimal,
    pub max_drawdown_pct: Decimal,
    pub in_drawdown: bool,
    pub days_in_drawdown: u32,
    pub risk_level: RiskLevel,
    pub trading_allowed: bool,
    pub recovery_progress_pct: Decimal,
}

/// Пример использования
pub async fn run_drawdown_control_example() {
    let config = DrawdownConfig::default();
    let mut dd_mgr = DrawdownManager::new(config);

    println!("=== Drawdown Control Example ===");
    println!("Initial capital: ${}\n", dd_mgr.state.current_equity);

    // Симуляция серии сделок с убытками
    let equity_sequence = vec![
        100000.0, // Start
        98000.0,  // -2%
        96000.0,  // -4%
        94000.0,  // -6% -> Warning
        92000.0,  // -8%
        90000.0,  // -10% -> Risk reduced
        88000.0,  // -12%
        85000.0,  // -15% -> Trading stopped
        83000.0,  // -17%
        81000.0,  // -19%
        80000.0,  // -20% -> Emergency
        82000.0,  // Recovery start
        85000.0,  // Recovering
        90000.0,  // More recovery
        95000.0,  // Almost there
        100000.0, // Full recovery!
        102000.0, // New peak!
    ];

    for (i, &equity) in equity_sequence.iter().enumerate() {
        println!("\n--- Update {} ---", i + 1);
        dd_mgr.update_equity(Decimal::from_f64_retain(equity).unwrap());

        let metrics = dd_mgr.get_metrics();
        println!("Equity: ${}", metrics.current_equity);
        println!("Peak: ${}", metrics.peak_equity);
        println!("Drawdown: {}%", metrics.current_drawdown_pct);
        println!("Max DD: {}%", metrics.max_drawdown_pct);
        println!("Risk Level: {:?}", metrics.risk_level);
        println!("Trading Allowed: {}", metrics.trading_allowed);
        println!("Position Size Multiplier: {}", dd_mgr.get_position_size_multiplier());

        if metrics.in_drawdown {
            println!("Days in Drawdown: {}", metrics.days_in_drawdown);
            println!("Recovery Progress: {}%", metrics.recovery_progress_pct);
        }

        // Проверка возможности торговли
        if dd_mgr.can_open_new_position() {
            let multiplier = dd_mgr.get_position_size_multiplier();
            if multiplier < Decimal::ONE {
                println!("Can trade, but reduce size to {}%", multiplier * Decimal::from(100));
            }
        } else {
            println!("CANNOT OPEN NEW POSITIONS");
        }
    }

    // История событий
    println!("\n=== Recent Events ===");
    for event in dd_mgr.recent_events(10) {
        println!("{:?}: Equity=${}, DD={}%",
            event.event_type, event.equity, event.drawdown_pct);
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать drawdown:**
   - Типы drawdown
   - Maximum vs Current
   - Recovery mechanics
   - Impact на strategy

2. **Вычислять drawdown:**
   - Peak tracking
   - Drawdown percentage
   - Recovery requirement
   - Real-time updates

3. **Устанавливать thresholds:**
   - Warning levels
   - Action triggers
   - Emergency levels
   - Dynamic adjustment

4. **Автоматизировать responses:**
   - Risk reduction
   - Trading suspension
   - Emergency shutdown
   - Position closing

5. **Управлять recovery:**
   - Progress tracking
   - Gradual ramp-up
   - Conservative mode
   - Full recovery detection

6. **Анализировать performance:**
   - Drawdown distribution
   - Recovery times
   - Historical analysis
   - Strategy improvement
