# Глава 46: CEX-CEX арбитраж между биржами

## Цель главы
Освоить стратегию межбиржевого арбитража между централизованными криптовалютными биржами (CEX). Научиться выявлять ценовые расхождения, быстро исполнять арбитражные сделки и управлять рисками переводов между биржами.

## Темы для освещения

### 46.1 Основы CEX-CEX арбитража
- Виды арбитража: простой (spot-spot), треугольный, statistical
- Источники ценовых расхождений между биржами
- Структура арбитражной возможности (opportunity)
- Временное окно для исполнения (latency critical)
- Комиссии: торговые, withdrawal, deposit
- Slippage и его влияние на прибыльность

### 46.2 Мониторинг цен на нескольких биржах
- Подключение к multiple FIX sessions одновременно
- Синхронизация orderbook snapshots
- Вычисление mid-price на каждой бирже
- Нормализация данных от разных бирж (precision, tick size)
- Обработка network latency и clock skew
- Фильтрация outliers и аномальных цен

### 46.3 Детектирование арбитражных возможностей
- Формула расчета арбитражной прибыли
- Учет всех комиссий (taker fees на обеих биржах)
- Минимальный profitable spread
- Проверка достаточной ликвидности на обеих сторонах
- Ranking возможностей по expected profit
- Anti-flapping: избегание ложных сигналов

### 46.4 Быстрое исполнение арбитража
- Одновременная отправка ордеров на обе биржи
- Использование IOC (Immediate-Or-Cancel) ордеров
- Обработка partial fills на одной стороне
- Race conditions и их обработка
- Rollback при неудачном исполнении на одной стороне
- Hedging незакрытой позиции

### 46.5 Управление балансами на биржах
- Трекинг балансов в реальном времени
- Ребалансировка через blockchain переводы
- Учет времени confirmations (BTC: ~60 мин, ETH: ~5 мин)
- Стоимость network fees для переводов
- Оптимизация частоты ребалансировок
- Emergency reserves на каждой бирже

### 46.6 Риски и их минимизация
- Execution risk: невозможность закрыть обе стороны
- Transfer risk: потеря средств при переводе
- Regulatory risk: заморозка счета на бирже
- Smart rebalancing: когда выгодно делать перевод
- Position limits на каждой бирже
- Circuit breakers при аномалиях

## Практические задания

1. **Dual exchange price monitor**
   - Подключиться к двум биржам через FIX (например, симуляторы)
   - Получать MarketDataSnapshotFullRefresh от обеих
   - Синхронизировать timestamps
   - Вычислять и отображать price difference в реальном времени
   - Логировать все расхождения более 0.1%

2. **Арбитражный детектор**
   - Реализовать функцию `detect_arbitrage(exchange_a_price, exchange_b_price, fees)`
   - Учитывать комиссии обеих бирж
   - Вычислять expected profit
   - Фильтровать возможности с profit < минимального порога
   - Ранжировать по профитабельности

3. **Simultaneous order execution**
   - При обнаружении арбитража отправлять IOC ордера на обе биржи одновременно
   - Использовать tokio::spawn для параллельной отправки
   - Собирать ExecutionReports от обеих бирж
   - Проверять, что обе стороны исполнены
   - Если одна сторона failed - отменять или хеджировать

4. **Balance tracking**
   - Отслеживать баланс BTC и USDT на обеих биржах
   - После каждой сделки обновлять локальный state
   - Периодически запрашивать actual balances через FIX CollateralInquiry
   - Обнаруживать discrepancies между expected и actual
   - Логировать все изменения балансов

5. **Rebalancing engine**
   - Определять необходимость ребалансировки (баланс < threshold)
   - Вычислять оптимальный объем перевода
   - Симулировать blockchain transfer (задержка + комиссия)
   - Обновлять балансы после подтверждения
   - Логировать все ребалансировки с метриками

6. **Full arbitrage bot**
   - Объединить все компоненты
   - Непрерывный мониторинг цен
   - Автоматическое исполнение profitable арбитражей
   - Управление балансами и ребалансировка
   - Dashboard с метриками: total profit, успешных trades, failed attempts
   - Backtesting на исторических данных

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::HashMap;
use tokio::sync::RwLock;
use std::sync::Arc;

/// Информация о бирже
#[derive(Debug, Clone)]
pub struct ExchangeInfo {
    pub name: String,
    pub taker_fee: Decimal,      // Комиссия в процентах
    pub withdrawal_fee: Decimal, // Комиссия за вывод
    pub min_trade_size: Decimal,
}

/// Цена на бирже с timestamp
#[derive(Debug, Clone)]
pub struct ExchangePrice {
    pub exchange: String,
    pub symbol: String,
    pub bid: Decimal,
    pub ask: Decimal,
    pub bid_size: Decimal,
    pub ask_size: Decimal,
    pub timestamp: u64,
}

/// Арбитражная возможность
#[derive(Debug, Clone)]
pub struct ArbitrageOpportunity {
    pub buy_exchange: String,
    pub sell_exchange: String,
    pub symbol: String,
    pub buy_price: Decimal,
    pub sell_price: Decimal,
    pub max_quantity: Decimal,
    pub gross_profit_pct: Decimal,
    pub net_profit_pct: Decimal,
    pub expected_profit_usd: Decimal,
}

/// Баланс на бирже
#[derive(Debug, Clone)]
pub struct ExchangeBalance {
    pub exchange: String,
    pub balances: HashMap<String, Decimal>, // Currency -> Amount
}

/// CEX-CEX арбитраж движок
pub struct CexArbitrageEngine {
    exchanges: HashMap<String, ExchangeInfo>,
    prices: Arc<RwLock<HashMap<String, ExchangePrice>>>, // exchange -> price
    balances: Arc<RwLock<HashMap<String, ExchangeBalance>>>,
    min_profit_threshold: Decimal,
    min_rebalance_threshold: Decimal,
}

impl CexArbitrageEngine {
    pub fn new(min_profit_threshold: Decimal, min_rebalance_threshold: Decimal) -> Self {
        Self {
            exchanges: HashMap::new(),
            prices: Arc::new(RwLock::new(HashMap::new())),
            balances: Arc::new(RwLock::new(HashMap::new())),
            min_profit_threshold,
            min_rebalance_threshold,
        }
    }

    /// Регистрация биржи
    pub fn add_exchange(&mut self, info: ExchangeInfo) {
        self.exchanges.insert(info.name.clone(), info);
    }

    /// Обновление цены от биржи
    pub async fn update_price(&self, price: ExchangePrice) {
        let mut prices = self.prices.write().await;
        prices.insert(price.exchange.clone(), price);
    }

    /// Поиск арбитражных возможностей
    pub async fn find_opportunities(&self, symbol: &str) -> Vec<ArbitrageOpportunity> {
        let prices = self.prices.read().await;
        let mut opportunities = Vec::new();

        // Получаем все биржи с ценами для символа
        let exchange_prices: Vec<_> = prices.values()
            .filter(|p| p.symbol == symbol)
            .collect();

        // Сравниваем все пары бирж
        for (i, price_a) in exchange_prices.iter().enumerate() {
            for price_b in exchange_prices.iter().skip(i + 1) {
                // Проверяем арбитраж A -> B
                if let Some(opp) = self.calculate_arbitrage(
                    price_a,
                    price_b,
                    &price_a.exchange,
                    &price_b.exchange,
                ) {
                    if opp.net_profit_pct >= self.min_profit_threshold {
                        opportunities.push(opp);
                    }
                }

                // Проверяем арбитраж B -> A
                if let Some(opp) = self.calculate_arbitrage(
                    price_b,
                    price_a,
                    &price_b.exchange,
                    &price_a.exchange,
                ) {
                    if opp.net_profit_pct >= self.min_profit_threshold {
                        opportunities.push(opp);
                    }
                }
            }
        }

        // Сортируем по ожидаемой прибыли
        opportunities.sort_by(|a, b| {
            b.expected_profit_usd.cmp(&a.expected_profit_usd)
        });

        opportunities
    }

    /// Расчет арбитражной возможности
    fn calculate_arbitrage(
        &self,
        buy_price_info: &ExchangePrice,
        sell_price_info: &ExchangePrice,
        buy_exchange: &str,
        sell_exchange: &str,
    ) -> Option<ArbitrageOpportunity> {
        let buy_price = buy_price_info.ask;  // Покупаем по ask
        let sell_price = sell_price_info.bid; // Продаем по bid

        // Если sell_price <= buy_price, арбитража нет
        if sell_price <= buy_price {
            return None;
        }

        // Получаем комиссии
        let buy_fee = self.exchanges.get(buy_exchange)?.taker_fee;
        let sell_fee = self.exchanges.get(sell_exchange)?.taker_fee;

        // Gross profit
        let gross_profit_pct = (sell_price - buy_price) / buy_price * Decimal::from(100);

        // Net profit с учетом комиссий
        let net_profit_pct = gross_profit_pct - buy_fee - sell_fee;

        // Максимальное количество (ограничено ликвидностью)
        let max_quantity = buy_price_info.ask_size.min(sell_price_info.bid_size);

        // Ожидаемая прибыль в USD
        let expected_profit_usd = max_quantity * buy_price * net_profit_pct / Decimal::from(100);

        Some(ArbitrageOpportunity {
            buy_exchange: buy_exchange.to_string(),
            sell_exchange: sell_exchange.to_string(),
            symbol: buy_price_info.symbol.clone(),
            buy_price,
            sell_price,
            max_quantity,
            gross_profit_pct,
            net_profit_pct,
            expected_profit_usd,
        })
    }

    /// Исполнение арбитража (заглушка)
    pub async fn execute_arbitrage(&self, opp: &ArbitrageOpportunity) -> Result<ArbitrageResult, String> {
        println!("Executing arbitrage:");
        println!("  Buy {} {} on {} at {}", opp.max_quantity, opp.symbol, opp.buy_exchange, opp.buy_price);
        println!("  Sell {} {} on {} at {}", opp.max_quantity, opp.symbol, opp.sell_exchange, opp.sell_price);

        // В реальности здесь параллельная отправка IOC ордеров через FIX
        // let (buy_result, sell_result) = tokio::join!(
        //     send_ioc_order(buy_exchange, Side::Buy, quantity, price),
        //     send_ioc_order(sell_exchange, Side::Sell, quantity, price)
        // );

        // Симуляция успешного исполнения
        Ok(ArbitrageResult {
            buy_filled: opp.max_quantity,
            sell_filled: opp.max_quantity,
            realized_profit_usd: opp.expected_profit_usd,
        })
    }

    /// Обновление баланса
    pub async fn update_balance(&self, balance: ExchangeBalance) {
        let mut balances = self.balances.write().await;
        balances.insert(balance.exchange.clone(), balance);
    }

    /// Проверка необходимости ребалансировки
    pub async fn check_rebalance_needed(&self, currency: &str) -> Vec<RebalanceAction> {
        let balances = self.balances.read().await;
        let mut actions = Vec::new();

        // Вычисляем общий баланс по всем биржам
        let mut total_balance = Decimal::ZERO;
        let mut exchange_balances = Vec::new();

        for (exchange, balance) in balances.iter() {
            if let Some(&amount) = balance.balances.get(currency) {
                total_balance += amount;
                exchange_balances.push((exchange.clone(), amount));
            }
        }

        if exchange_balances.is_empty() {
            return actions;
        }

        // Целевой баланс на каждой бирже (равномерное распределение)
        let target_per_exchange = total_balance / Decimal::from(exchange_balances.len());

        // Проверяем каждую биржу
        for (exchange, current) in exchange_balances {
            let deviation = current - target_per_exchange;
            let deviation_pct = (deviation / target_per_exchange).abs();

            // Если отклонение больше порога - нужна ребалансировка
            if deviation_pct > self.min_rebalance_threshold {
                if deviation < Decimal::ZERO {
                    // Нужно пополнить
                    actions.push(RebalanceAction {
                        from_exchange: "other".to_string(), // Упрощение
                        to_exchange: exchange,
                        currency: currency.to_string(),
                        amount: deviation.abs(),
                    });
                }
            }
        }

        actions
    }
}

#[derive(Debug)]
pub struct ArbitrageResult {
    pub buy_filled: Decimal,
    pub sell_filled: Decimal,
    pub realized_profit_usd: Decimal,
}

#[derive(Debug)]
pub struct RebalanceAction {
    pub from_exchange: String,
    pub to_exchange: String,
    pub currency: String,
    pub amount: Decimal,
}

/// Пример использования
pub async fn run_arbitrage_example() {
    let mut engine = CexArbitrageEngine::new(
        Decimal::from_str_exact("0.1").unwrap(),  // Min 0.1% profit
        Decimal::from_str_exact("0.2").unwrap(),  // Rebalance if >20% deviation
    );

    // Регистрируем биржи
    engine.add_exchange(ExchangeInfo {
        name: "Binance".to_string(),
        taker_fee: Decimal::from_str_exact("0.1").unwrap(),
        withdrawal_fee: Decimal::from_str_exact("0.0005").unwrap(),
        min_trade_size: Decimal::from_str_exact("0.001").unwrap(),
    });

    engine.add_exchange(ExchangeInfo {
        name: "Kraken".to_string(),
        taker_fee: Decimal::from_str_exact("0.16").unwrap(),
        withdrawal_fee: Decimal::from_str_exact("0.0004").unwrap(),
        min_trade_size: Decimal::from_str_exact("0.001").unwrap(),
    });

    // Обновляем цены
    engine.update_price(ExchangePrice {
        exchange: "Binance".to_string(),
        symbol: "BTC/USDT".to_string(),
        bid: Decimal::from(50000),
        ask: Decimal::from(50010),
        bid_size: Decimal::from_str_exact("0.5").unwrap(),
        ask_size: Decimal::from_str_exact("0.5").unwrap(),
        timestamp: 1234567890,
    }).await;

    engine.update_price(ExchangePrice {
        exchange: "Kraken".to_string(),
        symbol: "BTC/USDT".to_string(),
        bid: Decimal::from(50100),
        ask: Decimal::from(50110),
        bid_size: Decimal::from_str_exact("0.3").unwrap(),
        ask_size: Decimal::from_str_exact("0.3").unwrap(),
        timestamp: 1234567891,
    }).await;

    // Ищем возможности
    let opportunities = engine.find_opportunities("BTC/USDT").await;

    for opp in &opportunities {
        println!("Arbitrage opportunity:");
        println!("  Buy on {}: {} at {}", opp.buy_exchange, opp.max_quantity, opp.buy_price);
        println!("  Sell on {}: {} at {}", opp.sell_exchange, opp.max_quantity, opp.sell_price);
        println!("  Net profit: {}%, ${}", opp.net_profit_pct, opp.expected_profit_usd);
    }

    // Исполняем лучшую возможность
    if let Some(best) = opportunities.first() {
        match engine.execute_arbitrage(best).await {
            Ok(result) => {
                println!("Arbitrage executed successfully!");
                println!("  Realized profit: ${}", result.realized_profit_usd);
            }
            Err(e) => {
                println!("Arbitrage failed: {}", e);
            }
        }
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать механику межбиржевого арбитража:**
   - Источники ценовых расхождений
   - Структуру арбитражной сделки
   - Учет всех комиссий и slippage
   - Временные ограничения исполнения

2. **Уметь мониторить несколько бирж:**
   - Поддерживать множественные FIX connections
   - Синхронизировать данные от разных источников
   - Нормализовать форматы данных
   - Обрабатывать latency и delays

3. **Реализовать арбитражный детектор:**
   - Выявлять profitable возможности
   - Ранжировать по expected profit
   - Проверять достаточность ликвидности
   - Фильтровать ложные сигналы

4. **Исполнять арбитраж быстро и надежно:**
   - Одновременная отправка ордеров
   - Обработка partial fills
   - Rollback при ошибках
   - Hedging незакрытых позиций

5. **Управлять балансами между биржами:**
   - Отслеживать балансы в реальном времени
   - Определять необходимость ребалансировки
   - Оптимизировать переводы
   - Минимизировать downtime из-за нехватки средств

6. **Управлять рисками:**
   - Execution risk mitigation
   - Position limits на каждой бирже
   - Emergency stop mechanisms
   - Мониторинг и алерты
