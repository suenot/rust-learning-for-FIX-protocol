# Глава 53: Трекинг позиций и PnL

## Цель главы
Научиться профессионально отслеживать торговые позиции и вычислять прибыль/убыток (PnL) в реальном времени. Освоить методы учета комиссий, слипеджа и корректной агрегации позиций по множественным символам и стратегиям.

## Темы для освещения

### 53.1 Основы position tracking
- Что такое позиция (position)
- Open position vs Closed position
- Long vs Short positions
- Position quantity и average entry price
- Multi-leg позиции (spread trades)
- Position netting vs Position keeping

### 53.2 Виды PnL
- Realized PnL (закрытые сделки)
- Unrealized PnL (открытые позиции)
- Total PnL = Realized + Unrealized
- Gross PnL vs Net PnL (с учетом комиссий)
- Mark-to-market PnL
- Intraday PnL vs Cumulative PnL

### 53.3 Обработка fills и updates
- Обработка ExecutionReport от FIX
- Partial fills и их агрегация
- Вычисление average entry price
- Updates при добавлении к позиции (pyramiding)
- Position flipping (from long to short)
- Handling corrections и cancels

### 53.4 Учет комиссий и costs
- Taker fees vs Maker fees
- Per-trade fees
- Cumulative fee tracking
- Funding fees (для perpetual)
- Slippage estimation
- Break-even price calculation

### 53.5 Multi-symbol и multi-strategy tracking
- Портфельный PnL across symbols
- Strategy attribution (какая стратегия сколько заработала)
- Cross-margining considerations
- Currency conversion для multi-currency portfolios
- Aggregation и reporting
- Dashboard visualization

### 53.6 Persistence и recovery
- Сохранение state позиций в database
- Recovery после restart
- Reconciliation с биржей
- Handling discrepancies
- Audit trail
- Historical position snapshots

## Практические задания

1. **Basic position tracker**
   - Создать структуру Position с полями: symbol, side, quantity, avg_entry_price
   - Обрабатывать fills: update quantity и avg_entry_price
   - Формула: new_avg = (old_avg * old_qty + fill_price * fill_qty) / (old_qty + fill_qty)
   - Вычислять unrealized PnL = (current_price - avg_entry) * quantity
   - Unit tests для различных сценариев

2. **Fill processor**
   - Симулировать ExecutionReport сообщения от FIX
   - Извлекать: symbol, side, filled_qty, price, fees
   - Обновлять позицию при каждом fill
   - Обрабатывать partial fills
   - Логировать все изменения позиций

3. **Realized PnL calculator**
   - При закрытии части позиции вычислять realized PnL
   - FIFO (First In First Out) методология
   - Формула: realized = (exit_price - entry_price) * closed_qty
   - Учет fees: net_realized = realized - fees
   - Cumulative realized PnL tracking

4. **Fee tracker**
   - Отдельный учет всех комиссий
   - Breakdown: taker fees, maker fees, funding fees
   - Per-symbol fee summary
   - Daily/Weekly/Monthly aggregation
   - Rebates tracking (если есть)

5. **Multi-symbol portfolio tracker**
   - Управление позициями по нескольким символам (BTC, ETH, etc.)
   - Вычисление portfolio total PnL
   - Per-symbol PnL contribution
   - Position concentration analysis
   - Exposure limits checking

6. **Full position management system**
   - Real-time position tracking
   - Live PnL updates при изменении цен
   - Dashboard:
     - Active positions таблица
     - Realized vs Unrealized PnL
     - Total fees paid
     - Per-symbol breakdown
     - Historical PnL chart
   - Persistence: сохранение в SQLite/PostgreSQL
   - Reconciliation: сверка с биржей каждые N минут
   - Alerts при достижении PnL thresholds

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::HashMap;
use std::time::{SystemTime, UNIX_EPOCH};

/// Сторона позиции
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum PositionSide {
    Long,
    Short,
    Flat,  // Нет позиции
}

/// Позиция по символу
#[derive(Debug, Clone)]
pub struct Position {
    pub symbol: String,
    pub side: PositionSide,
    pub quantity: Decimal,              // Всегда положительная
    pub avg_entry_price: Decimal,
    pub realized_pnl: Decimal,
    pub fees_paid: Decimal,
    pub first_entry_time: u64,
    pub last_update_time: u64,
}

impl Position {
    pub fn new(symbol: String) -> Self {
        Self {
            symbol,
            side: PositionSide::Flat,
            quantity: Decimal::ZERO,
            avg_entry_price: Decimal::ZERO,
            realized_pnl: Decimal::ZERO,
            fees_paid: Decimal::ZERO,
            first_entry_time: 0,
            last_update_time: 0,
        }
    }

    /// Вычисление unrealized PnL
    pub fn unrealized_pnl(&self, current_price: Decimal) -> Decimal {
        if self.side == PositionSide::Flat {
            return Decimal::ZERO;
        }

        match self.side {
            PositionSide::Long => (current_price - self.avg_entry_price) * self.quantity,
            PositionSide::Short => (self.avg_entry_price - current_price) * self.quantity,
            PositionSide::Flat => Decimal::ZERO,
        }
    }

    /// Общий PnL
    pub fn total_pnl(&self, current_price: Decimal) -> Decimal {
        self.realized_pnl + self.unrealized_pnl(current_price)
    }

    /// Net PnL (с учетом комиссий)
    pub fn net_pnl(&self, current_price: Decimal) -> Decimal {
        self.total_pnl(current_price) - self.fees_paid
    }

    /// Break-even цена
    pub fn break_even_price(&self) -> Decimal {
        if self.quantity == Decimal::ZERO {
            return Decimal::ZERO;
        }

        let fee_per_unit = self.fees_paid / self.quantity;

        match self.side {
            PositionSide::Long => self.avg_entry_price + fee_per_unit,
            PositionSide::Short => self.avg_entry_price - fee_per_unit,
            PositionSide::Flat => Decimal::ZERO,
        }
    }
}

/// Fill информация
#[derive(Debug, Clone)]
pub struct Fill {
    pub symbol: String,
    pub side: FillSide,
    pub quantity: Decimal,
    pub price: Decimal,
    pub fee: Decimal,
    pub timestamp: u64,
    pub order_id: String,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum FillSide {
    Buy,
    Sell,
}

/// Трекер позиций
pub struct PositionTracker {
    positions: HashMap<String, Position>,
}

impl PositionTracker {
    pub fn new() -> Self {
        Self {
            positions: HashMap::new(),
        }
    }

    /// Обработка fill
    pub fn process_fill(&mut self, fill: Fill) {
        let position = self.positions
            .entry(fill.symbol.clone())
            .or_insert_with(|| Position::new(fill.symbol.clone()));

        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();

        if position.first_entry_time == 0 {
            position.first_entry_time = now;
        }
        position.last_update_time = now;

        // Добавляем комиссию
        position.fees_paid += fill.fee;

        // Обновляем позицию в зависимости от side
        match (position.side, fill.side) {
            // Открываем или добавляем к long позиции
            (PositionSide::Flat, FillSide::Buy) | (PositionSide::Long, FillSide::Buy) => {
                let old_value = position.avg_entry_price * position.quantity;
                let new_value = fill.price * fill.quantity;
                let total_quantity = position.quantity + fill.quantity;

                position.avg_entry_price = (old_value + new_value) / total_quantity;
                position.quantity = total_quantity;
                position.side = PositionSide::Long;
            }

            // Открываем или добавляем к short позиции
            (PositionSide::Flat, FillSide::Sell) | (PositionSide::Short, FillSide::Sell) => {
                let old_value = position.avg_entry_price * position.quantity;
                let new_value = fill.price * fill.quantity;
                let total_quantity = position.quantity + fill.quantity;

                position.avg_entry_price = (old_value + new_value) / total_quantity;
                position.quantity = total_quantity;
                position.side = PositionSide::Short;
            }

            // Закрываем часть long позиции
            (PositionSide::Long, FillSide::Sell) => {
                if fill.quantity >= position.quantity {
                    // Полностью закрываем long
                    let realized = (fill.price - position.avg_entry_price) * position.quantity;
                    position.realized_pnl += realized;

                    if fill.quantity > position.quantity {
                        // Flip to short
                        let remaining = fill.quantity - position.quantity;
                        position.quantity = remaining;
                        position.avg_entry_price = fill.price;
                        position.side = PositionSide::Short;
                    } else {
                        // Закрыли полностью
                        position.quantity = Decimal::ZERO;
                        position.avg_entry_price = Decimal::ZERO;
                        position.side = PositionSide::Flat;
                    }
                } else {
                    // Частичное закрытие
                    let realized = (fill.price - position.avg_entry_price) * fill.quantity;
                    position.realized_pnl += realized;
                    position.quantity -= fill.quantity;
                }
            }

            // Закрываем часть short позиции
            (PositionSide::Short, FillSide::Buy) => {
                if fill.quantity >= position.quantity {
                    // Полностью закрываем short
                    let realized = (position.avg_entry_price - fill.price) * position.quantity;
                    position.realized_pnl += realized;

                    if fill.quantity > position.quantity {
                        // Flip to long
                        let remaining = fill.quantity - position.quantity;
                        position.quantity = remaining;
                        position.avg_entry_price = fill.price;
                        position.side = PositionSide::Long;
                    } else {
                        // Закрыли полностью
                        position.quantity = Decimal::ZERO;
                        position.avg_entry_price = Decimal::ZERO;
                        position.side = PositionSide::Flat;
                    }
                } else {
                    // Частичное закрытие
                    let realized = (position.avg_entry_price - fill.price) * fill.quantity;
                    position.realized_pnl += realized;
                    position.quantity -= fill.quantity;
                }
            }
        }

        println!("Fill processed: {} {:?} {} @ {} (fee: {})",
            fill.symbol, fill.side, fill.quantity, fill.price, fill.fee);
        println!("Position: {:?} qty={}, avg={}, realized={}",
            position.side, position.quantity, position.avg_entry_price, position.realized_pnl);
    }

    /// Получить позицию по символу
    pub fn get_position(&self, symbol: &str) -> Option<&Position> {
        self.positions.get(symbol)
    }

    /// Все активные позиции
    pub fn active_positions(&self) -> Vec<&Position> {
        self.positions.values()
            .filter(|p| p.side != PositionSide::Flat)
            .collect()
    }

    /// Портфельный PnL
    pub fn portfolio_pnl(&self, prices: &HashMap<String, Decimal>) -> PortfolioPnL {
        let mut total_realized = Decimal::ZERO;
        let mut total_unrealized = Decimal::ZERO;
        let mut total_fees = Decimal::ZERO;

        for position in self.positions.values() {
            total_realized += position.realized_pnl;
            total_fees += position.fees_paid;

            if let Some(&current_price) = prices.get(&position.symbol) {
                total_unrealized += position.unrealized_pnl(current_price);
            }
        }

        PortfolioPnL {
            realized: total_realized,
            unrealized: total_unrealized,
            total: total_realized + total_unrealized,
            fees: total_fees,
            net: total_realized + total_unrealized - total_fees,
        }
    }

    /// Статистика по символу
    pub fn symbol_stats(&self, symbol: &str, current_price: Decimal) -> Option<SymbolStats> {
        let position = self.get_position(symbol)?;

        Some(SymbolStats {
            symbol: symbol.to_string(),
            side: position.side,
            quantity: position.quantity,
            avg_entry: position.avg_entry_price,
            current_price,
            unrealized_pnl: position.unrealized_pnl(current_price),
            realized_pnl: position.realized_pnl,
            total_pnl: position.total_pnl(current_price),
            fees_paid: position.fees_paid,
            net_pnl: position.net_pnl(current_price),
            break_even: position.break_even_price(),
        })
    }
}

#[derive(Debug)]
pub struct PortfolioPnL {
    pub realized: Decimal,
    pub unrealized: Decimal,
    pub total: Decimal,
    pub fees: Decimal,
    pub net: Decimal,
}

#[derive(Debug)]
pub struct SymbolStats {
    pub symbol: String,
    pub side: PositionSide,
    pub quantity: Decimal,
    pub avg_entry: Decimal,
    pub current_price: Decimal,
    pub unrealized_pnl: Decimal,
    pub realized_pnl: Decimal,
    pub total_pnl: Decimal,
    pub fees_paid: Decimal,
    pub net_pnl: Decimal,
    pub break_even: Decimal,
}

/// Пример использования
pub async fn run_position_tracking_example() {
    let mut tracker = PositionTracker::new();

    println!("=== Position Tracking Example ===\n");

    // Сценарий 1: Открываем long позицию
    println!("--- Opening long BTC position ---");
    tracker.process_fill(Fill {
        symbol: "BTC/USDT".to_string(),
        side: FillSide::Buy,
        quantity: Decimal::from_str_exact("0.1").unwrap(),
        price: Decimal::from(50000),
        fee: Decimal::from(5),
        timestamp: 1000,
        order_id: "order1".to_string(),
    });

    // Сценарий 2: Добавляем к позиции (pyramiding)
    println!("\n--- Adding to long position ---");
    tracker.process_fill(Fill {
        symbol: "BTC/USDT".to_string(),
        side: FillSide::Buy,
        quantity: Decimal::from_str_exact("0.1").unwrap(),
        price: Decimal::from(51000),
        fee: Decimal::from(5),
        timestamp: 2000,
        order_id: "order2".to_string(),
    });

    // Сценарий 3: Частичное закрытие
    println!("\n--- Partial close ---");
    tracker.process_fill(Fill {
        symbol: "BTC/USDT".to_string(),
        side: FillSide::Sell,
        quantity: Decimal::from_str_exact("0.1").unwrap(),
        price: Decimal::from(52000),
        fee: Decimal::from(5),
        timestamp: 3000,
        order_id: "order3".to_string(),
    });

    // Проверяем текущее состояние
    println!("\n--- Current Position State ---");
    let current_price = Decimal::from(52000);
    if let Some(stats) = tracker.symbol_stats("BTC/USDT", current_price) {
        println!("Symbol: {}", stats.symbol);
        println!("Side: {:?}", stats.side);
        println!("Quantity: {}", stats.quantity);
        println!("Avg Entry: {}", stats.avg_entry);
        println!("Current Price: {}", stats.current_price);
        println!("Unrealized PnL: {}", stats.unrealized_pnl);
        println!("Realized PnL: {}", stats.realized_pnl);
        println!("Total PnL: {}", stats.total_pnl);
        println!("Fees: {}", stats.fees_paid);
        println!("Net PnL: {}", stats.net_pnl);
        println!("Break-even: {}", stats.break_even);
    }

    // Открываем позицию по ETH
    println!("\n--- Opening ETH position ---");
    tracker.process_fill(Fill {
        symbol: "ETH/USDT".to_string(),
        side: FillSide::Buy,
        quantity: Decimal::from(2),
        price: Decimal::from(3000),
        fee: Decimal::from(6),
        timestamp: 4000,
        order_id: "order4".to_string(),
    });

    // Портфельный PnL
    println!("\n--- Portfolio PnL ---");
    let mut prices = HashMap::new();
    prices.insert("BTC/USDT".to_string(), Decimal::from(52000));
    prices.insert("ETH/USDT".to_string(), Decimal::from(3100));

    let portfolio = tracker.portfolio_pnl(&prices);
    println!("Realized PnL: {}", portfolio.realized);
    println!("Unrealized PnL: {}", portfolio.unrealized);
    println!("Total PnL: {}", portfolio.total);
    println!("Fees: {}", portfolio.fees);
    println!("Net PnL: {}", portfolio.net);

    // Активные позиции
    println!("\n--- Active Positions ---");
    for position in tracker.active_positions() {
        println!("{}: {:?} qty={}", position.symbol, position.side, position.quantity);
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать position tracking:**
   - Структура позиции
   - Long vs Short mechanics
   - Average entry price calculation
   - Position states

2. **Вычислять PnL корректно:**
   - Realized vs Unrealized
   - Gross vs Net (with fees)
   - Mark-to-market
   - Break-even price

3. **Обрабатывать fills:**
   - Parsing ExecutionReport
   - Partial fills aggregation
   - Position updates
   - Flipping positions

4. **Учитывать все costs:**
   - Trading fees
   - Slippage
   - Funding fees
   - Fee attribution

5. **Управлять portfolio:**
   - Multi-symbol tracking
   - Aggregated PnL
   - Per-symbol attribution
   - Exposure monitoring

6. **Обеспечивать надежность:**
   - State persistence
   - Recovery mechanisms
   - Reconciliation
   - Audit trail
