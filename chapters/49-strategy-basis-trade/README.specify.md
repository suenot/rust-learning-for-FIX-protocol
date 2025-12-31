# Глава 49: Basis Trade (spot vs futures)

## Цель главы
Освоить стратегию basis trade - арбитраж между spot и dated futures контрактами. Научиться зарабатывать на конвергенции basis при приближении к expiry, управляя рисками carry trade.

## Темы для освещения

### 49.1 Основы basis trade
- Что такое basis = futures_price - spot_price
- Contango (basis > 0) и Backwardation (basis < 0)
- Convergence к нулю при приближении к expiry
- Cash-and-carry arbitrage
- Reverse cash-and-carry
- Факторы влияния: процентные ставки, storage costs, convenience yield

### 49.2 Типы futures контрактов в крипто
- Quarterly futures (3-месячные)
- Monthly futures
- Weekly futures
- Expiry dates и settlement
- Physical delivery vs Cash settlement
- Differences между биржами (CME, Binance, Deribit)

### 49.3 Расчет fair value basis
- Формула: Fair Basis = Spot * (Risk_Free_Rate + Storage_Cost) * Time_to_Expiry / 365
- В крипто: storage cost = 0, но есть funding costs
- Comparison: implied rate vs market rate
- Annualized basis yield
- Идентификация mispricing

### 49.4 Исполнение basis trade
- Long basis: Buy spot + Sell futures (при contango)
- Short basis: Sell spot + Buy futures (при backwardation)
- Одновременное исполнение обеих сторон
- Margin requirements для futures
- Collateral management
- Rolling futures при приближении к expiry

### 49.5 Carry и convergence PnL
- Carry profit от удержания позиции
- Convergence profit при схлопывании basis
- Mark-to-market на futures
- Funding costs на spot
- Daily PnL decomposition
- Time decay analysis

### 49.6 Риски basis trade
- Basis risk: расширение вместо сужения
- Liquidity risk при rolling
- Margin call risk на futures
- Settlement risk
- Counterparty risk
- Regulatory changes

## Практические задания

1. **Spot vs Futures price monitor**
   - Получать цены BTC spot и BTC-QUARTERLY futures
   - Вычислять basis = futures - spot
   - Basis в абсолютных и процентных терминах
   - Annualized basis yield
   - График исторического basis

2. **Fair value calculator**
   - Input: spot price, risk-free rate, days to expiry
   - Вычислить fair futures price
   - Сравнить с actual futures price
   - Identify over/under pricing
   - Signal generation для entry

3. **Basis trade opportunity detector**
   - Мониторить basis для multiple expiries
   - Детектировать mispriced contracts
   - Учитывать transaction costs
   - Ranking по expected profit
   - Минимальный profitable basis threshold

4. **Position executor**
   - При обнаружении opportunity:
     - Buy spot (или sell для reverse)
     - Sell futures (или buy для reverse)
   - IOC ордера для минимизации slippage
   - Балансировка позиций
   - Margin allocation для futures

5. **Convergence tracker**
   - Отслеживать basis каждый день
   - Вычислять daily convergence PnL
   - Carry PnL vs Convergence PnL
   - Cumulative profit
   - Days to expiry countdown

6. **Full basis trade system**
   - Автоматическое открытие позиций
   - Daily monitoring и PnL tracking
   - Rolling futures за N дней до expiry
   - Автоматическое закрытие при:
     - Достижение target profit
     - Basis стал unfavorable
     - Близко к expiry (последние дни)
   - Risk management и margin monitoring
   - Backtesting на исторических данных

## Код для главы

```rust
use rust_decimal::Decimal;
use std::time::{SystemTime, UNIX_EPOCH, Duration};

/// Информация о futures контракте
#[derive(Debug, Clone)]
pub struct FuturesContract {
    pub symbol: String,
    pub underlying: String,
    pub expiry_date: u64,           // Unix timestamp
    pub contract_type: ContractType,
    pub tick_size: Decimal,
    pub contract_size: Decimal,
}

#[derive(Debug, Clone, PartialEq)]
pub enum ContractType {
    Weekly,
    Monthly,
    Quarterly,
}

/// Spot и Futures цены
#[derive(Debug, Clone)]
pub struct SpotFuturesPrices {
    pub spot_bid: Decimal,
    pub spot_ask: Decimal,
    pub futures_bid: Decimal,
    pub futures_ask: Decimal,
    pub timestamp: u64,
}

impl SpotFuturesPrices {
    /// Вычислить basis
    pub fn calculate_basis(&self) -> Decimal {
        let spot_mid = (self.spot_bid + self.spot_ask) / Decimal::from(2);
        let futures_mid = (self.futures_bid + self.futures_ask) / Decimal::from(2);
        futures_mid - spot_mid
    }

    /// Basis в процентах
    pub fn calculate_basis_pct(&self) -> Decimal {
        let spot_mid = (self.spot_bid + self.spot_ask) / Decimal::from(2);
        let basis = self.calculate_basis();
        (basis / spot_mid) * Decimal::from(100)
    }

    /// Annualized basis yield
    pub fn calculate_annualized_basis(&self, days_to_expiry: u32) -> Decimal {
        let basis_pct = self.calculate_basis_pct();
        (basis_pct / Decimal::from(days_to_expiry)) * Decimal::from(365)
    }
}

/// Конфигурация basis trade
#[derive(Debug, Clone)]
pub struct BasisTradeConfig {
    pub symbol: String,
    pub position_size: Decimal,
    pub min_annualized_basis: Decimal,  // Минимальный annualized basis для входа (%)
    pub spot_fee: Decimal,
    pub futures_fee: Decimal,
    pub risk_free_rate: Decimal,        // Годовая процентная ставка (%)
    pub roll_days_before_expiry: u32,   // За сколько дней до expiry делать roll
}

/// Позиция basis trade
#[derive(Debug, Clone)]
pub struct BasisTradePosition {
    pub contract: FuturesContract,
    pub spot_quantity: Decimal,
    pub futures_quantity: Decimal,
    pub entry_spot_price: Decimal,
    pub entry_futures_price: Decimal,
    pub entry_basis: Decimal,
    pub entry_time: u64,
    pub carry_pnl: Decimal,
    pub convergence_pnl: Decimal,
}

impl BasisTradePosition {
    /// Дни до expiry
    pub fn days_to_expiry(&self) -> u32 {
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();
        if self.contract.expiry_date > now {
            ((self.contract.expiry_date - now) / 86400) as u32
        } else {
            0
        }
    }

    /// Вычислить convergence PnL
    pub fn calculate_convergence_pnl(&self, current_prices: &SpotFuturesPrices) -> Decimal {
        let current_basis = current_prices.calculate_basis();
        let basis_change = self.entry_basis - current_basis;

        // Мы long basis (long spot, short futures), прибыль от сужения basis
        basis_change * self.spot_quantity
    }

    /// Вычислить unrealized PnL
    pub fn calculate_unrealized_pnl(&self, current_prices: &SpotFuturesPrices) -> Decimal {
        let spot_mid = (current_prices.spot_bid + current_prices.spot_ask) / Decimal::from(2);
        let futures_mid = (current_prices.futures_bid + current_prices.futures_ask) / Decimal::from(2);

        let spot_pnl = (spot_mid - self.entry_spot_price) * self.spot_quantity;
        let futures_pnl = (self.entry_futures_price - futures_mid) * self.futures_quantity;

        spot_pnl + futures_pnl
    }

    /// Общий PnL
    pub fn calculate_total_pnl(&self, current_prices: &SpotFuturesPrices) -> Decimal {
        let unrealized = self.calculate_unrealized_pnl(current_prices);
        unrealized + self.carry_pnl
    }

    /// Нужен ли roll
    pub fn needs_roll(&self, roll_threshold_days: u32) -> bool {
        self.days_to_expiry() <= roll_threshold_days
    }
}

/// Движок basis trade
pub struct BasisTradeEngine {
    config: BasisTradeConfig,
    position: Option<BasisTradePosition>,
}

impl BasisTradeEngine {
    pub fn new(config: BasisTradeConfig) -> Self {
        Self {
            config,
            position: None,
        }
    }

    /// Вычислить fair futures price
    pub fn calculate_fair_futures_price(
        &self,
        spot_price: Decimal,
        days_to_expiry: u32,
    ) -> Decimal {
        let time_fraction = Decimal::from(days_to_expiry) / Decimal::from(365);
        let carry_cost = spot_price * (self.config.risk_free_rate / Decimal::from(100)) * time_fraction;
        spot_price + carry_cost
    }

    /// Проверка условий для открытия позиции
    pub fn should_open_position(
        &self,
        prices: &SpotFuturesPrices,
        contract: &FuturesContract,
    ) -> bool {
        if self.position.is_some() {
            return false;
        }

        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();
        let days_to_expiry = ((contract.expiry_date - now) / 86400) as u32;

        // Слишком близко к expiry
        if days_to_expiry < 7 {
            return false;
        }

        let annualized_basis = prices.calculate_annualized_basis(days_to_expiry);

        // Basis должен быть выше минимального порога
        annualized_basis >= self.config.min_annualized_basis
    }

    /// Открытие long basis позиции
    pub fn open_position(
        &mut self,
        prices: &SpotFuturesPrices,
        contract: FuturesContract,
    ) -> Result<BasisTradePosition, String> {
        if self.position.is_some() {
            return Err("Position already exists".to_string());
        }

        let spot_mid = (prices.spot_bid + prices.spot_ask) / Decimal::from(2);
        let quantity = self.config.position_size / spot_mid;

        let position = BasisTradePosition {
            contract,
            spot_quantity: quantity,
            futures_quantity: quantity,
            entry_spot_price: prices.spot_ask,      // Покупаем spot по ask
            entry_futures_price: prices.futures_bid, // Продаем futures по bid
            entry_basis: prices.calculate_basis(),
            entry_time: SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs(),
            carry_pnl: Decimal::ZERO,
            convergence_pnl: Decimal::ZERO,
        };

        println!("Opening basis trade:");
        println!("  Spot: Buy {} at {}", position.spot_quantity, position.entry_spot_price);
        println!("  Futures: Sell {} at {}", position.futures_quantity, position.entry_futures_price);
        println!("  Entry basis: {} ({}%)", position.entry_basis, prices.calculate_basis_pct());
        println!("  Days to expiry: {}", position.days_to_expiry());

        self.position = Some(position.clone());
        Ok(position)
    }

    /// Rolling futures
    pub fn roll_futures(
        &mut self,
        current_prices: &SpotFuturesPrices,
        new_contract: FuturesContract,
        new_prices: &SpotFuturesPrices,
    ) -> Result<(), String> {
        let mut position = self.position.take()
            .ok_or("No position to roll")?;

        // Закрываем текущий futures
        let futures_close_price = current_prices.futures_ask; // Покупаем обратно по ask
        let futures_pnl = (position.entry_futures_price - futures_close_price) * position.futures_quantity;

        position.carry_pnl += futures_pnl;

        // Открываем новый futures
        position.contract = new_contract;
        position.entry_futures_price = new_prices.futures_bid; // Продаем новый по bid
        position.entry_basis = new_prices.calculate_basis();

        println!("Rolling futures:");
        println!("  Closed old futures at {}, PnL: {}", futures_close_price, futures_pnl);
        println!("  Opened new futures at {}", position.entry_futures_price);
        println!("  New basis: {}", position.entry_basis);
        println!("  Days to expiry: {}", position.days_to_expiry());

        self.position = Some(position);
        Ok(())
    }

    /// Закрытие позиции
    pub fn close_position(&mut self, prices: &SpotFuturesPrices) -> Result<BasisTradeResult, String> {
        let position = self.position.take()
            .ok_or("No position to close")?;

        // Закрываем spot и futures
        let spot_exit_price = prices.spot_bid;      // Продаем spot по bid
        let futures_exit_price = prices.futures_ask; // Покупаем futures обратно по ask

        let spot_pnl = (spot_exit_price - position.entry_spot_price) * position.spot_quantity;
        let futures_pnl = (position.entry_futures_price - futures_exit_price) * position.futures_quantity;

        // Комиссии
        let total_fees =
            (position.entry_spot_price * position.spot_quantity * self.config.spot_fee / Decimal::from(100)) +
            (spot_exit_price * position.spot_quantity * self.config.spot_fee / Decimal::from(100)) +
            (position.entry_futures_price * position.futures_quantity * self.config.futures_fee / Decimal::from(100)) +
            (futures_exit_price * position.futures_quantity * self.config.futures_fee / Decimal::from(100));

        let convergence_pnl = position.calculate_convergence_pnl(prices);
        let total_pnl = spot_pnl + futures_pnl + position.carry_pnl - total_fees;

        let result = BasisTradeResult {
            spot_pnl,
            futures_pnl,
            carry_pnl: position.carry_pnl,
            convergence_pnl,
            fees: total_fees,
            net_pnl: total_pnl,
            days_held: ((SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() - position.entry_time) / 86400) as u32,
        };

        println!("Basis trade closed:");
        println!("  Spot PnL: {}", result.spot_pnl);
        println!("  Futures PnL: {}", result.futures_pnl);
        println!("  Carry PnL: {}", result.carry_pnl);
        println!("  Convergence PnL: {}", result.convergence_pnl);
        println!("  Fees: {}", result.fees);
        println!("  Net PnL: {}", result.net_pnl);
        println!("  Days held: {}", result.days_held);

        Ok(result)
    }

    /// Получение метрик
    pub fn get_metrics(&self, prices: &SpotFuturesPrices) -> Option<BasisTradeMetrics> {
        self.position.as_ref().map(|pos| {
            BasisTradeMetrics {
                days_to_expiry: pos.days_to_expiry(),
                entry_basis: pos.entry_basis,
                current_basis: prices.calculate_basis(),
                basis_convergence: pos.entry_basis - prices.calculate_basis(),
                unrealized_pnl: pos.calculate_unrealized_pnl(prices),
                convergence_pnl: pos.calculate_convergence_pnl(prices),
                total_pnl: pos.calculate_total_pnl(prices),
            }
        })
    }
}

#[derive(Debug)]
pub struct BasisTradeResult {
    pub spot_pnl: Decimal,
    pub futures_pnl: Decimal,
    pub carry_pnl: Decimal,
    pub convergence_pnl: Decimal,
    pub fees: Decimal,
    pub net_pnl: Decimal,
    pub days_held: u32,
}

#[derive(Debug)]
pub struct BasisTradeMetrics {
    pub days_to_expiry: u32,
    pub entry_basis: Decimal,
    pub current_basis: Decimal,
    pub basis_convergence: Decimal,
    pub unrealized_pnl: Decimal,
    pub convergence_pnl: Decimal,
    pub total_pnl: Decimal,
}

/// Пример использования
pub async fn run_basis_trade_example() {
    let config = BasisTradeConfig {
        symbol: "BTC".to_string(),
        position_size: Decimal::from(10000),
        min_annualized_basis: Decimal::from(5), // 5% годовых
        spot_fee: Decimal::from_str_exact("0.1").unwrap(),
        futures_fee: Decimal::from_str_exact("0.05").unwrap(),
        risk_free_rate: Decimal::from(2),       // 2% годовых
        roll_days_before_expiry: 7,
    };

    let mut engine = BasisTradeEngine::new(config);

    // Futures контракт с expiry через 90 дней
    let contract = FuturesContract {
        symbol: "BTCUSD_PERP_0331".to_string(),
        underlying: "BTC".to_string(),
        expiry_date: SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() + 90 * 86400,
        contract_type: ContractType::Quarterly,
        tick_size: Decimal::from_str_exact("0.5").unwrap(),
        contract_size: Decimal::ONE,
    };

    // Симуляция цен с contango
    let prices = SpotFuturesPrices {
        spot_bid: Decimal::from(50000),
        spot_ask: Decimal::from(50010),
        futures_bid: Decimal::from(50500),
        futures_ask: Decimal::from(50510),
        timestamp: 1234567890,
    };

    println!("Spot: {}", (prices.spot_bid + prices.spot_ask) / Decimal::from(2));
    println!("Futures: {}", (prices.futures_bid + prices.futures_ask) / Decimal::from(2));
    println!("Basis: {} ({}%)", prices.calculate_basis(), prices.calculate_basis_pct());
    println!("Annualized: {}%", prices.calculate_annualized_basis(90));

    // Проверяем условия для входа
    if engine.should_open_position(&prices, &contract) {
        // Открываем позицию
        match engine.open_position(&prices, contract.clone()) {
            Ok(_) => println!("\nPosition opened successfully"),
            Err(e) => println!("Failed to open: {}", e),
        }

        // Симуляция: через 45 дней basis сузился
        let new_prices = SpotFuturesPrices {
            spot_bid: Decimal::from(51000),
            spot_ask: Decimal::from(51010),
            futures_bid: Decimal::from(51250),
            futures_ask: Decimal::from(51260),
            timestamp: 1234567890 + 45 * 86400,
        };

        println!("\n45 days later:");
        if let Some(metrics) = engine.get_metrics(&new_prices) {
            println!("  Days to expiry: {}", metrics.days_to_expiry);
            println!("  Current basis: {}", metrics.current_basis);
            println!("  Basis convergence: {}", metrics.basis_convergence);
            println!("  Convergence PnL: {}", metrics.convergence_pnl);
            println!("  Total PnL: {}", metrics.total_pnl);
        }

        // Закрываем позицию
        match engine.close_position(&new_prices) {
            Ok(result) => println!("\nNet profit: {} USD", result.net_pnl),
            Err(e) => println!("Failed to close: {}", e),
        }
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать basis trade:**
   - Механика contango и backwardation
   - Convergence при приближении к expiry
   - Cash-and-carry арбитраж
   - Fair value вычисления

2. **Работать с futures контрактами:**
   - Типы контрактов и expiry
   - Margin requirements
   - Settlement процесс
   - Различия между биржами

3. **Детектировать возможности:**
   - Вычисление fair value
   - Идентификация mispricing
   - Annualized basis yield
   - Учет transaction costs

4. **Исполнять basis trade:**
   - Одновременное открытие spot и futures
   - Margin management
   - Балансировка позиций
   - Rolling futures

5. **Анализировать PnL:**
   - Carry profit
   - Convergence profit
   - Mark-to-market
   - Fee impact

6. **Управлять рисками:**
   - Basis risk monitoring
   - Margin call prevention
   - Liquidity management
   - Settlement risk
