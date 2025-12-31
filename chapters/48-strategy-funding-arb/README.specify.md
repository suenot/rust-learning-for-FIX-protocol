# Глава 48: Funding Rate арбитраж (spot + perp)

## Цель главы
Изучить стратегию арбитража на основе funding rate в криптовалютных perpetual futures контрактах. Научиться зарабатывать на разнице между spot и perpetual позициями, получая funding payments.

## Темы для освещения

### 48.1 Основы perpetual futures и funding rate
- Что такое perpetual futures (бессрочные фьючерсы)
- Механизм funding rate для привязки к spot цене
- Positive vs Negative funding rate
- Частота funding payments (обычно каждые 8 часов)
- Почему funding rate может быть высоким (leverage demand)
- Типичные значения: от -0.1% до +0.3% каждые 8 часов

### 48.2 Стратегия funding rate арбитража
- Long spot + Short perpetual (при положительном funding)
- Short spot + Long perpetual (при отрицательном funding)
- Delta-neutral позиция (hedged против движения цены)
- Источник прибыли: funding payments
- Риски: basis risk, liquidation risk, execution risk
- Требуемый капитал и leverage

### 48.3 Мониторинг funding rate
- Получение текущего funding rate через FIX или REST API
- Predicted funding rate vs Realized funding rate
- История funding rate для анализа
- Корреляция funding rate с волатильностью
- Определение благоприятных условий для входа
- Threshold для открытия позиции

### 48.4 Исполнение арбитража
- Одновременное открытие spot и perpetual позиций
- Расчет оптимального размера позиции
- Учет margin requirements для perpetual
- Использование leverage на perpetual стороне
- Балансировка позиций при partial fills
- Monitoring незакрытого basis risk

### 48.5 Управление позицией
- Трекинг accumulated funding payments
- Ребалансировка при price drift
- Закрытие позиции: когда выходить
- Управление margin для perpetual
- Auto-deleveraging risk
- Liquidation price monitoring

### 48.6 Расчет прибыльности
- Expected return = funding_rate * holding_period
- Учет комиссий: spot taker fee + perpetual open/close fees
- Слипедж при открытии и закрытии
- Opportunity cost (капитал заблокирован)
- APR расчет для сравнения с другими стратегиями
- Risk-adjusted returns (Sharpe ratio)

## Практические задания

1. **Funding rate monitor**
   - Подключиться к бирже и получать текущий funding rate для BTC-PERP
   - Отображать: current rate, next payment time, predicted rate
   - Рассчитывать 8-hour и daily APR
   - Логировать historical funding rates
   - Алерт при funding rate > threshold

2. **Spot + Perp price tracker**
   - Мониторить цены BTC spot и BTC-PERP одновременно
   - Вычислять basis = perp_price - spot_price
   - Basis in percentage terms
   - Correlation с funding rate
   - Визуализация basis и funding rate

3. **Position size calculator**
   - Input: available capital, funding rate, target leverage
   - Output: spot size, perp size, required margin
   - Учет fees и slippage
   - Expected daily profit
   - Liquidation price для perp
   - Risk metrics

4. **Arbitrage executor**
   - При funding rate > threshold открывать позицию
   - Одновременно: buy spot, short perpetual
   - Использовать IOC ордера
   - Обрабатывать partial fills
   - Балансировать позиции до полного hedging
   - Логировать все открытия

5. **Funding payments tracker**
   - Отслеживать каждые 8 часов funding payment
   - Обновлять accumulated profit
   - Сравнивать actual vs expected payments
   - Вычислять realized APR
   - Dashboard с метриками

6. **Full funding arbitrage bot**
   - Автоматическое открытие при favorable funding rate
   - Holding позиции и сбор funding payments
   - Автоматическое закрытие при:
     - Funding rate стал unfavorable
     - Accumulated profit достиг target
     - Basis risk слишком велик
   - Risk management: margin monitoring, liquidation alerts
   - Backtesting на исторических данных

## Код для главы

```rust
use rust_decimal::Decimal;
use std::time::{SystemTime, UNIX_EPOCH, Duration};

/// Информация о funding rate
#[derive(Debug, Clone)]
pub struct FundingRateInfo {
    pub symbol: String,
    pub current_rate: Decimal,      // Текущий funding rate (в процентах)
    pub predicted_rate: Decimal,    // Предсказанный funding rate
    pub next_funding_time: u64,     // Unix timestamp следующей выплаты
    pub interval_hours: u32,        // Интервал (обычно 8 часов)
}

impl FundingRateInfo {
    /// Вычислить APR на основе funding rate
    pub fn calculate_apr(&self) -> Decimal {
        let payments_per_day = Decimal::from(24) / Decimal::from(self.interval_hours);
        let daily_rate = self.current_rate * payments_per_day;
        daily_rate * Decimal::from(365)
    }

    /// Время до следующего funding payment
    pub fn time_until_next_funding(&self) -> Duration {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();

        if self.next_funding_time > now {
            Duration::from_secs(self.next_funding_time - now)
        } else {
            Duration::from_secs(0)
        }
    }
}

/// Spot и Perpetual цены
#[derive(Debug, Clone)]
pub struct SpotPerpPrices {
    pub spot_bid: Decimal,
    pub spot_ask: Decimal,
    pub perp_bid: Decimal,
    pub perp_ask: Decimal,
    pub timestamp: u64,
}

impl SpotPerpPrices {
    /// Вычислить basis (perp - spot)
    pub fn calculate_basis(&self) -> Decimal {
        let spot_mid = (self.spot_bid + self.spot_ask) / Decimal::from(2);
        let perp_mid = (self.perp_bid + self.perp_ask) / Decimal::from(2);
        perp_mid - spot_mid
    }

    /// Basis в процентах
    pub fn calculate_basis_pct(&self) -> Decimal {
        let spot_mid = (self.spot_bid + self.spot_ask) / Decimal::from(2);
        let basis = self.calculate_basis();
        (basis / spot_mid) * Decimal::from(100)
    }
}

/// Конфигурация funding арбитража
#[derive(Debug, Clone)]
pub struct FundingArbConfig {
    pub symbol: String,
    pub min_funding_rate: Decimal,  // Минимальный funding rate для входа (%)
    pub max_basis_risk: Decimal,    // Максимальный допустимый basis (%)
    pub position_size_usd: Decimal, // Размер позиции в USD
    pub leverage: u32,              // Leverage для perpetual
    pub spot_fee: Decimal,          // Комиссия spot
    pub perp_fee: Decimal,          // Комиссия perpetual
}

/// Позиция funding арбитража
#[derive(Debug, Clone)]
pub struct FundingArbPosition {
    pub symbol: String,
    pub spot_quantity: Decimal,     // Количество в spot
    pub perp_quantity: Decimal,     // Количество в perpetual
    pub entry_spot_price: Decimal,
    pub entry_perp_price: Decimal,
    pub entry_time: u64,
    pub accumulated_funding: Decimal,
    pub realized_pnl: Decimal,
}

impl FundingArbPosition {
    /// Вычислить unrealized PnL
    pub fn calculate_unrealized_pnl(&self, current_prices: &SpotPerpPrices) -> Decimal {
        // Spot PnL
        let spot_mid = (current_prices.spot_bid + current_prices.spot_ask) / Decimal::from(2);
        let spot_pnl = (spot_mid - self.entry_spot_price) * self.spot_quantity;

        // Perp PnL (short position)
        let perp_mid = (current_prices.perp_bid + current_prices.perp_ask) / Decimal::from(2);
        let perp_pnl = (self.entry_perp_price - perp_mid) * self.perp_quantity;

        spot_pnl + perp_pnl
    }

    /// Текущий basis risk
    pub fn calculate_basis_risk(&self, current_prices: &SpotPerpPrices) -> Decimal {
        let entry_basis = self.entry_perp_price - self.entry_spot_price;
        let current_basis = current_prices.calculate_basis();
        let basis_change = current_basis - entry_basis;

        (basis_change / self.entry_spot_price).abs() * Decimal::from(100)
    }

    /// Общий PnL (realized + unrealized + funding)
    pub fn calculate_total_pnl(&self, current_prices: &SpotPerpPrices) -> Decimal {
        let unrealized = self.calculate_unrealized_pnl(current_prices);
        self.realized_pnl + unrealized + self.accumulated_funding
    }
}

/// Движок funding арбитража
pub struct FundingArbEngine {
    config: FundingArbConfig,
    position: Option<FundingArbPosition>,
    funding_history: Vec<FundingPayment>,
}

#[derive(Debug, Clone)]
pub struct FundingPayment {
    pub timestamp: u64,
    pub rate: Decimal,
    pub amount: Decimal,
}

impl FundingArbEngine {
    pub fn new(config: FundingArbConfig) -> Self {
        Self {
            config,
            position: None,
            funding_history: Vec::new(),
        }
    }

    /// Проверка условий для открытия позиции
    pub fn should_open_position(
        &self,
        funding_info: &FundingRateInfo,
        prices: &SpotPerpPrices,
    ) -> bool {
        // Уже есть позиция
        if self.position.is_some() {
            return false;
        }

        // Funding rate слишком низкий
        if funding_info.current_rate < self.config.min_funding_rate {
            return false;
        }

        // Basis risk слишком большой
        if prices.calculate_basis_pct().abs() > self.config.max_basis_risk {
            return false;
        }

        true
    }

    /// Расчет размеров позиций
    pub fn calculate_position_sizes(&self, spot_price: Decimal) -> (Decimal, Decimal) {
        // Spot: полностью на капитал
        let spot_quantity = self.config.position_size_usd / spot_price;

        // Perp: с учетом leverage
        let perp_quantity = spot_quantity;

        (spot_quantity, perp_quantity)
    }

    /// Открытие позиции
    pub fn open_position(&mut self, prices: &SpotPerpPrices) -> Result<FundingArbPosition, String> {
        if self.position.is_some() {
            return Err("Position already exists".to_string());
        }

        let spot_mid = (prices.spot_bid + prices.spot_ask) / Decimal::from(2);
        let (spot_qty, perp_qty) = self.calculate_position_sizes(spot_mid);

        let position = FundingArbPosition {
            symbol: self.config.symbol.clone(),
            spot_quantity: spot_qty,
            perp_quantity: perp_qty,
            entry_spot_price: prices.spot_ask,  // Покупаем по ask
            entry_perp_price: prices.perp_bid,  // Шортим по bid
            entry_time: SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs(),
            accumulated_funding: Decimal::ZERO,
            realized_pnl: Decimal::ZERO,
        };

        println!("Opening funding arbitrage position:");
        println!("  Spot: Buy {} at {}", position.spot_quantity, position.entry_spot_price);
        println!("  Perp: Short {} at {}", position.perp_quantity, position.entry_perp_price);

        self.position = Some(position.clone());
        Ok(position)
    }

    /// Обработка funding payment
    pub fn process_funding_payment(&mut self, funding_rate: Decimal) {
        if let Some(ref mut position) = self.position {
            // Funding payment = rate * position_size
            // Мы short perp, так что получаем payment при positive rate
            let payment = funding_rate / Decimal::from(100) * position.perp_quantity * position.entry_perp_price;

            position.accumulated_funding += payment;

            self.funding_history.push(FundingPayment {
                timestamp: SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs(),
                rate: funding_rate,
                amount: payment,
            });

            println!("Funding payment received: {} (rate: {}%)", payment, funding_rate);
        }
    }

    /// Проверка условий для закрытия позиции
    pub fn should_close_position(
        &self,
        funding_info: &FundingRateInfo,
        prices: &SpotPerpPrices,
    ) -> bool {
        if let Some(ref position) = self.position {
            // Funding rate стал unfavorable
            if funding_info.current_rate < Decimal::ZERO {
                println!("Closing: funding rate became negative");
                return true;
            }

            // Basis risk слишком велик
            let basis_risk = position.calculate_basis_risk(prices);
            if basis_risk > self.config.max_basis_risk {
                println!("Closing: basis risk too high ({}%)", basis_risk);
                return true;
            }

            // Можно добавить: target profit достигнут
            let total_pnl = position.calculate_total_pnl(prices);
            let target_profit = self.config.position_size_usd * Decimal::from_str_exact("0.05").unwrap();
            if total_pnl > target_profit {
                println!("Closing: target profit reached");
                return true;
            }
        }

        false
    }

    /// Закрытие позиции
    pub fn close_position(&mut self, prices: &SpotPerpPrices) -> Result<ClosedPositionResult, String> {
        let position = self.position.take()
            .ok_or("No position to close")?;

        // Закрываем: sell spot, buy back perp
        let spot_exit_price = prices.spot_bid;  // Продаем по bid
        let perp_exit_price = prices.perp_ask;  // Покупаем обратно по ask

        let spot_pnl = (spot_exit_price - position.entry_spot_price) * position.spot_quantity;
        let perp_pnl = (position.entry_perp_price - perp_exit_price) * position.perp_quantity;

        // Комиссии
        let total_fees =
            (position.entry_spot_price * position.spot_quantity * self.config.spot_fee / Decimal::from(100)) +
            (spot_exit_price * position.spot_quantity * self.config.spot_fee / Decimal::from(100)) +
            (position.entry_perp_price * position.perp_quantity * self.config.perp_fee / Decimal::from(100)) +
            (perp_exit_price * position.perp_quantity * self.config.perp_fee / Decimal::from(100));

        let total_pnl = spot_pnl + perp_pnl + position.accumulated_funding - total_fees;

        let result = ClosedPositionResult {
            spot_pnl,
            perp_pnl,
            funding_received: position.accumulated_funding,
            fees: total_fees,
            net_pnl: total_pnl,
        };

        println!("Position closed:");
        println!("  Spot PnL: {}", result.spot_pnl);
        println!("  Perp PnL: {}", result.perp_pnl);
        println!("  Funding: {}", result.funding_received);
        println!("  Fees: {}", result.fees);
        println!("  Net PnL: {}", result.net_pnl);

        Ok(result)
    }

    /// Получение метрик
    pub fn get_metrics(&self, prices: &SpotPerpPrices) -> Option<FundingArbMetrics> {
        self.position.as_ref().map(|pos| {
            FundingArbMetrics {
                position_size_usd: self.config.position_size_usd,
                unrealized_pnl: pos.calculate_unrealized_pnl(prices),
                accumulated_funding: pos.accumulated_funding,
                total_pnl: pos.calculate_total_pnl(prices),
                basis_risk_pct: pos.calculate_basis_risk(prices),
                funding_payments_count: self.funding_history.len(),
            }
        })
    }
}

#[derive(Debug)]
pub struct ClosedPositionResult {
    pub spot_pnl: Decimal,
    pub perp_pnl: Decimal,
    pub funding_received: Decimal,
    pub fees: Decimal,
    pub net_pnl: Decimal,
}

#[derive(Debug)]
pub struct FundingArbMetrics {
    pub position_size_usd: Decimal,
    pub unrealized_pnl: Decimal,
    pub accumulated_funding: Decimal,
    pub total_pnl: Decimal,
    pub basis_risk_pct: Decimal,
    pub funding_payments_count: usize,
}

/// Пример использования
pub async fn run_funding_arbitrage_example() {
    let config = FundingArbConfig {
        symbol: "BTC".to_string(),
        min_funding_rate: Decimal::from_str_exact("0.1").unwrap(),  // 0.1% каждые 8 часов
        max_basis_risk: Decimal::from_str_exact("0.5").unwrap(),
        position_size_usd: Decimal::from(10000),
        leverage: 1,
        spot_fee: Decimal::from_str_exact("0.1").unwrap(),
        perp_fee: Decimal::from_str_exact("0.05").unwrap(),
    };

    let mut engine = FundingArbEngine::new(config);

    // Симуляция funding info
    let funding_info = FundingRateInfo {
        symbol: "BTC-PERP".to_string(),
        current_rate: Decimal::from_str_exact("0.15").unwrap(),
        predicted_rate: Decimal::from_str_exact("0.14").unwrap(),
        next_funding_time: SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() + 3600,
        interval_hours: 8,
    };

    println!("Funding Rate: {}%", funding_info.current_rate);
    println!("Annualized APR: {}%", funding_info.calculate_apr());

    // Симуляция цен
    let prices = SpotPerpPrices {
        spot_bid: Decimal::from(50000),
        spot_ask: Decimal::from(50010),
        perp_bid: Decimal::from(50050),
        perp_ask: Decimal::from(50060),
        timestamp: 1234567890,
    };

    println!("Basis: {} ({}%)", prices.calculate_basis(), prices.calculate_basis_pct());

    // Проверяем условия для входа
    if engine.should_open_position(&funding_info, &prices) {
        // Открываем позицию
        match engine.open_position(&prices) {
            Ok(_) => println!("Position opened successfully"),
            Err(e) => println!("Failed to open position: {}", e),
        }

        // Симуляция funding payment
        engine.process_funding_payment(funding_info.current_rate);

        // Метрики
        if let Some(metrics) = engine.get_metrics(&prices) {
            println!("\nCurrent metrics:");
            println!("  Unrealized PnL: {}", metrics.unrealized_pnl);
            println!("  Accumulated funding: {}", metrics.accumulated_funding);
            println!("  Total PnL: {}", metrics.total_pnl);
            println!("  Basis risk: {}%", metrics.basis_risk_pct);
        }

        // Закрываем позицию
        if engine.should_close_position(&funding_info, &prices) {
            match engine.close_position(&prices) {
                Ok(result) => println!("\nPosition closed: Net PnL = {}", result.net_pnl),
                Err(e) => println!("Failed to close: {}", e),
            }
        }
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать механику perpetual futures:**
   - Как работает funding rate
   - Зачем нужны funding payments
   - Positive vs negative funding

2. **Владеть стратегией funding арбитража:**
   - Delta-neutral позиция
   - Источник прибыли (funding payments)
   - Риски: basis, liquidation, execution

3. **Мониторить funding rate:**
   - Получение данных от биржи
   - Расчет APR
   - Определение благоприятных условий

4. **Исполнять арбитраж:**
   - Одновременное открытие spot и perp
   - Расчет оптимальных размеров
   - Использование leverage
   - Балансировка позиций

5. **Управлять позицией:**
   - Трекинг funding payments
   - Мониторинг basis risk
   - Ребалансировка при необходимости
   - Условия для закрытия

6. **Анализировать прибыльность:**
   - Expected vs realized returns
   - Risk-adjusted metrics
   - Сравнение с альтернативами
   - Оптимизация параметров
