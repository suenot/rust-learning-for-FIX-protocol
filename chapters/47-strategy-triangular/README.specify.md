# Глава 47: Треугольный арбитраж (BTC→ETH→USDT→BTC)

## Цель главы
Изучить и реализовать стратегию треугольного арбитража на криптовалютных рынках. Научиться выявлять циклические арбитражные возможности между тремя валютными парами и исполнять их с минимальными задержками.

## Темы для освещения

### 47.1 Основы треугольного арбитража
- Что такое треугольный арбитраж
- Циклические валютные пути (BTC → ETH → USDT → BTC)
- Теоретическая прибыль от несоответствия кросс-курсов
- Разница между triangular и simple arbitrage
- Почему возникают такие возможности
- Частота и продолжительность окон арбитража

### 47.2 Математика треугольного арбитража
- Формула расчета результирующего коэффициента
- Forward cycle: A → B → C → A
- Reverse cycle: A → C → B → A
- Учет комиссий на каждом шаге
- Минимальный profitable cycle ratio
- Пример расчета: начиная с 1 BTC, заканчивая с 1.002 BTC

### 47.3 Мониторинг трех валютных пар
- Подписка на MarketData для BTC/USDT, ETH/USDT, BTC/ETH
- Синхронизация цен трех пар
- Вычисление implied price и actual price
- Обнаружение рассинхронизации
- Time window для consistency проверки
- Latency между обновлениями

### 47.4 Детектирование циклов
- Алгоритм поиска profitable циклов
- Forward vs Reverse направление
- Проверка достаточной ликвидности на всех трех шагах
- Ranking циклов по expected profit
- Фильтрация слишком малых возможностей
- Anti-flapping mechanisms

### 47.5 Последовательное исполнение
- Три последовательных сделки: leg1, leg2, leg3
- Использование IOC ордеров для каждого leg
- Обработка partial fills на промежуточных шагах
- Rollback strategy при failure на leg2 или leg3
- Hedging незавершенного цикла
- Timeout для каждого leg

### 47.6 Управление рисками
- Execution risk на каждом leg
- Price slippage между legs
- Inventory risk между legs
- Maximum position limits
- Circuit breakers при аномалиях
- Emergency exit strategies

## Практические задания

1. **Трехвалютный price monitor**
   - Подключиться к FIX и получать цены для BTC/USDT, ETH/USDT, BTC/ETH
   - Отображать mid-price для каждой пары
   - Вычислять implied BTC/ETH через BTC/USDT и ETH/USDT
   - Сравнивать implied vs actual BTC/ETH
   - Логировать расхождения более 0.1%

2. **Cycle profitability calculator**
   - Реализовать функцию `calculate_forward_cycle(btc_usdt, eth_usdt, btc_eth, fees)`
   - Реализовать функцию `calculate_reverse_cycle(...)`
   - Вычислять final amount после трех конверсий
   - Учитывать комиссии на каждом шаге
   - Возвращать net profit в процентах

3. **Triangular arbitrage detector**
   - Непрерывно мониторить цены трех пар
   - Каждую секунду проверять оба направления цикла
   - Детектировать profitable циклы (profit > threshold)
   - Проверять достаточность ликвидности
   - Логировать все найденные возможности с метриками

4. **Sequential execution engine**
   - При обнаружении profitable цикла исполнять три legs последовательно
   - Leg 1: Buy ETH with BTC
   - Leg 2: Sell ETH for USDT
   - Leg 3: Buy BTC with USDT
   - Отправлять IOC ордера через FIX
   - Ждать ExecutionReport перед следующим leg
   - Обрабатывать partial fills

5. **Rollback and hedging**
   - Если leg2 failed после успешного leg1 - откатывать leg1
   - Если leg3 failed после leg1 и leg2 - хеджировать позицию
   - Вести учет incomplete cycles
   - Логировать все rollback events
   - Метрики: success rate, rollback rate

6. **Full triangular arbitrage bot**
   - Объединить все компоненты
   - Непрерывный мониторинг и исполнение
   - Управление балансами трех валют
   - Dashboard: cycles executed, success rate, total profit
   - Backtesting на исторических данных
   - Оптимизация параметров (min profit threshold, timeouts)

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::HashMap;

/// Цены для треугольного арбитража
#[derive(Debug, Clone)]
pub struct TriangularPrices {
    pub btc_usdt: TradingPair,
    pub eth_usdt: TradingPair,
    pub btc_eth: TradingPair,
    pub timestamp: u64,
}

#[derive(Debug, Clone)]
pub struct TradingPair {
    pub symbol: String,
    pub bid: Decimal,
    pub ask: Decimal,
    pub bid_size: Decimal,
    pub ask_size: Decimal,
}

/// Направление цикла
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum CycleDirection {
    Forward,  // BTC → ETH → USDT → BTC
    Reverse,  // BTC → USDT → ETH → BTC
}

/// Арбитражный цикл
#[derive(Debug, Clone)]
pub struct TriangularCycle {
    pub direction: CycleDirection,
    pub start_amount: Decimal,
    pub final_amount: Decimal,
    pub profit_pct: Decimal,
    pub profit_absolute: Decimal,
    pub legs: Vec<CycleLeg>,
}

#[derive(Debug, Clone)]
pub struct CycleLeg {
    pub pair: String,
    pub side: Side,
    pub price: Decimal,
    pub quantity: Decimal,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

/// Движок треугольного арбитража
pub struct TriangularArbitrageEngine {
    taker_fee: Decimal,  // Комиссия на каждый leg
    min_profit_threshold: Decimal,
}

impl TriangularArbitrageEngine {
    pub fn new(taker_fee: Decimal, min_profit_threshold: Decimal) -> Self {
        Self {
            taker_fee,
            min_profit_threshold,
        }
    }

    /// Расчет forward цикла: BTC → ETH → USDT → BTC
    pub fn calculate_forward_cycle(
        &self,
        prices: &TriangularPrices,
        start_btc: Decimal,
    ) -> Option<TriangularCycle> {
        let mut legs = Vec::new();

        // Leg 1: BTC → ETH (покупаем ETH за BTC)
        // Используем BTC/ETH ask (покупаем ETH)
        let btc_eth_rate = prices.btc_eth.ask;
        let eth_amount = start_btc / btc_eth_rate;
        let eth_after_fee = eth_amount * (Decimal::ONE - self.taker_fee / Decimal::from(100));

        legs.push(CycleLeg {
            pair: "BTC/ETH".to_string(),
            side: Side::Buy,
            price: btc_eth_rate,
            quantity: eth_after_fee,
        });

        // Leg 2: ETH → USDT (продаем ETH за USDT)
        // Используем ETH/USDT bid (продаем ETH)
        let eth_usdt_rate = prices.eth_usdt.bid;
        let usdt_amount = eth_after_fee * eth_usdt_rate;
        let usdt_after_fee = usdt_amount * (Decimal::ONE - self.taker_fee / Decimal::from(100));

        legs.push(CycleLeg {
            pair: "ETH/USDT".to_string(),
            side: Side::Sell,
            price: eth_usdt_rate,
            quantity: eth_after_fee,
        });

        // Leg 3: USDT → BTC (покупаем BTC за USDT)
        // Используем BTC/USDT ask (покупаем BTC)
        let btc_usdt_rate = prices.btc_usdt.ask;
        let final_btc = usdt_after_fee / btc_usdt_rate;
        let final_btc_after_fee = final_btc * (Decimal::ONE - self.taker_fee / Decimal::from(100));

        legs.push(CycleLeg {
            pair: "BTC/USDT".to_string(),
            side: Side::Buy,
            price: btc_usdt_rate,
            quantity: final_btc_after_fee,
        });

        // Вычисляем прибыль
        let profit_absolute = final_btc_after_fee - start_btc;
        let profit_pct = (profit_absolute / start_btc) * Decimal::from(100);

        if profit_pct < self.min_profit_threshold {
            return None;
        }

        Some(TriangularCycle {
            direction: CycleDirection::Forward,
            start_amount: start_btc,
            final_amount: final_btc_after_fee,
            profit_pct,
            profit_absolute,
            legs,
        })
    }

    /// Расчет reverse цикла: BTC → USDT → ETH → BTC
    pub fn calculate_reverse_cycle(
        &self,
        prices: &TriangularPrices,
        start_btc: Decimal,
    ) -> Option<TriangularCycle> {
        let mut legs = Vec::new();

        // Leg 1: BTC → USDT (продаем BTC за USDT)
        // Используем BTC/USDT bid (продаем BTC)
        let btc_usdt_rate = prices.btc_usdt.bid;
        let usdt_amount = start_btc * btc_usdt_rate;
        let usdt_after_fee = usdt_amount * (Decimal::ONE - self.taker_fee / Decimal::from(100));

        legs.push(CycleLeg {
            pair: "BTC/USDT".to_string(),
            side: Side::Sell,
            price: btc_usdt_rate,
            quantity: start_btc,
        });

        // Leg 2: USDT → ETH (покупаем ETH за USDT)
        // Используем ETH/USDT ask (покупаем ETH)
        let eth_usdt_rate = prices.eth_usdt.ask;
        let eth_amount = usdt_after_fee / eth_usdt_rate;
        let eth_after_fee = eth_amount * (Decimal::ONE - self.taker_fee / Decimal::from(100));

        legs.push(CycleLeg {
            pair: "ETH/USDT".to_string(),
            side: Side::Buy,
            price: eth_usdt_rate,
            quantity: eth_after_fee,
        });

        // Leg 3: ETH → BTC (продаем ETH за BTC)
        // Используем BTC/ETH bid (продаем ETH, получаем BTC)
        let btc_eth_rate = prices.btc_eth.bid;
        let final_btc = eth_after_fee * btc_eth_rate;
        let final_btc_after_fee = final_btc * (Decimal::ONE - self.taker_fee / Decimal::from(100));

        legs.push(CycleLeg {
            pair: "BTC/ETH".to_string(),
            side: Side::Sell,
            price: btc_eth_rate,
            quantity: eth_after_fee,
        });

        // Вычисляем прибыль
        let profit_absolute = final_btc_after_fee - start_btc;
        let profit_pct = (profit_absolute / start_btc) * Decimal::from(100);

        if profit_pct < self.min_profit_threshold {
            return None;
        }

        Some(TriangularCycle {
            direction: CycleDirection::Reverse,
            start_amount: start_btc,
            final_amount: final_btc_after_fee,
            profit_pct,
            profit_absolute,
            legs,
        })
    }

    /// Поиск лучшего цикла (forward или reverse)
    pub fn find_best_cycle(
        &self,
        prices: &TriangularPrices,
        start_btc: Decimal,
    ) -> Option<TriangularCycle> {
        let forward = self.calculate_forward_cycle(prices, start_btc);
        let reverse = self.calculate_reverse_cycle(prices, start_btc);

        match (forward, reverse) {
            (Some(f), Some(r)) => {
                if f.profit_pct > r.profit_pct {
                    Some(f)
                } else {
                    Some(r)
                }
            }
            (Some(f), None) => Some(f),
            (None, Some(r)) => Some(r),
            (None, None) => None,
        }
    }

    /// Проверка достаточности ликвидности для цикла
    pub fn check_liquidity(
        &self,
        cycle: &TriangularCycle,
        prices: &TriangularPrices,
    ) -> bool {
        for leg in &cycle.legs {
            let available_size = match leg.pair.as_str() {
                "BTC/USDT" => {
                    if leg.side == Side::Buy {
                        prices.btc_usdt.ask_size
                    } else {
                        prices.btc_usdt.bid_size
                    }
                }
                "ETH/USDT" => {
                    if leg.side == Side::Buy {
                        prices.eth_usdt.ask_size
                    } else {
                        prices.eth_usdt.bid_size
                    }
                }
                "BTC/ETH" => {
                    if leg.side == Side::Buy {
                        prices.btc_eth.ask_size
                    } else {
                        prices.btc_eth.bid_size
                    }
                }
                _ => return false,
            };

            if leg.quantity > available_size {
                return false;
            }
        }

        true
    }

    /// Исполнение цикла (заглушка)
    pub async fn execute_cycle(&self, cycle: &TriangularCycle) -> Result<CycleExecutionResult, String> {
        println!("Executing {} cycle:", if cycle.direction == CycleDirection::Forward { "FORWARD" } else { "REVERSE" });

        for (i, leg) in cycle.legs.iter().enumerate() {
            println!("  Leg {}: {} {} on {} at {}",
                i + 1,
                if leg.side == Side::Buy { "BUY" } else { "SELL" },
                leg.quantity,
                leg.pair,
                leg.price
            );

            // В реальности здесь отправка IOC ордера через FIX
            // и ожидание ExecutionReport
        }

        Ok(CycleExecutionResult {
            success: true,
            final_amount: cycle.final_amount,
            realized_profit: cycle.profit_absolute,
        })
    }
}

#[derive(Debug)]
pub struct CycleExecutionResult {
    pub success: bool,
    pub final_amount: Decimal,
    pub realized_profit: Decimal,
}

/// Пример использования
pub async fn run_triangular_arbitrage_example() {
    let engine = TriangularArbitrageEngine::new(
        Decimal::from_str_exact("0.1").unwrap(),   // 0.1% fee per trade
        Decimal::from_str_exact("0.2").unwrap(),   // Min 0.2% profit
    );

    // Симуляция цен с арбитражной возможностью
    let prices = TriangularPrices {
        btc_usdt: TradingPair {
            symbol: "BTC/USDT".to_string(),
            bid: Decimal::from(50000),
            ask: Decimal::from(50010),
            bid_size: Decimal::from(10),
            ask_size: Decimal::from(10),
        },
        eth_usdt: TradingPair {
            symbol: "ETH/USDT".to_string(),
            bid: Decimal::from(3000),
            ask: Decimal::from(3002),
            bid_size: Decimal::from(100),
            ask_size: Decimal::from(100),
        },
        btc_eth: TradingPair {
            symbol: "BTC/ETH".to_string(),
            bid: Decimal::from_str_exact("16.5").unwrap(),
            ask: Decimal::from_str_exact("16.52").unwrap(),
            bid_size: Decimal::from(5),
            ask_size: Decimal::from(5),
        },
        timestamp: 1234567890,
    };

    // Поиск лучшего цикла
    let start_btc = Decimal::from_str_exact("0.1").unwrap();

    if let Some(cycle) = engine.find_best_cycle(&prices, start_btc) {
        println!("Found profitable cycle!");
        println!("  Direction: {:?}", cycle.direction);
        println!("  Start: {} BTC", cycle.start_amount);
        println!("  Final: {} BTC", cycle.final_amount);
        println!("  Profit: {}% ({} BTC)", cycle.profit_pct, cycle.profit_absolute);

        // Проверяем ликвидность
        if engine.check_liquidity(&cycle, &prices) {
            println!("  Liquidity: OK");

            // Исполняем
            match engine.execute_cycle(&cycle).await {
                Ok(result) => {
                    println!("Cycle executed successfully!");
                    println!("  Realized profit: {} BTC", result.realized_profit);
                }
                Err(e) => {
                    println!("Cycle execution failed: {}", e);
                }
            }
        } else {
            println!("  Liquidity: INSUFFICIENT");
        }
    } else {
        println!("No profitable cycles found");
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать треугольный арбитраж:**
   - Механика циклических конверсий
   - Forward vs Reverse циклы
   - Математика расчета прибыли
   - Источники арбитражных возможностей

2. **Мониторить три валютных пары:**
   - Синхронизация цен
   - Вычисление implied vs actual rates
   - Обнаружение рассинхронизации
   - Учет latency

3. **Детектировать profitable циклы:**
   - Расчет обоих направлений
   - Учет комиссий на каждом leg
   - Проверка ликвидности
   - Ranking по expected profit

4. **Исполнять циклы последовательно:**
   - Три IOC ордера через FIX
   - Обработка partial fills
   - Rollback при failures
   - Hedging незавершенных циклов

5. **Управлять рисками:**
   - Execution risk на каждом leg
   - Price movement между legs
   - Position limits
   - Emergency exits

6. **Оптимизировать производительность:**
   - Минимизация latency
   - Параллельная обработка данных
   - Caching и предвычисления
   - Backtesting и параметризация
