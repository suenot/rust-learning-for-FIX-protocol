# Глава 27: Типы заявок — Market, Limit, Stop

## Цель главы
Детально изучить все типы заявок и их применение.

## Темы для освещения

### 27.1 Market Order
- Исполняется немедленно по лучшей цене
- Гарантия исполнения, но не цены
- Риск проскальзывания

```rust
NewOrderSingle::market("BTCUSDT", Side::Buy, dec!(0.5))
```

### 27.2 Limit Order
- Исполняется по указанной цене или лучше
- Гарантия цены, но не исполнения
- Buy Limit <= текущая цена
- Sell Limit >= текущая цена

```rust
NewOrderSingle::limit("BTCUSDT", Side::Buy, dec!(0.5), dec!(40000))
```

### 27.3 Stop Order (Stop Market)
- Становится Market при достижении стоп-цены
- Для ограничения убытков или входа на пробое
- Buy Stop > текущая цена
- Sell Stop < текущая цена

```rust
NewOrderSingle::stop("BTCUSDT", Side::Sell, dec!(0.5), dec!(38000))
```

### 27.4 Stop Limit Order
- Становится Limit при достижении стоп-цены
- Больше контроля, меньше гарантий
- StopPx — триггер, Price — лимитная цена

```rust
NewOrderSingle::stop_limit(
    "BTCUSDT",
    Side::Sell,
    dec!(0.5),
    dec!(37900),  // limit price
    dec!(38000),  // stop trigger
)
```

### 27.5 TimeInForce варианты
| TIF | Описание | Применение |
|-----|----------|------------|
| Day | До конца дня | Обычные заявки |
| GTC | До отмены | Долгосрочные |
| IOC | Немедленно или отменить | Ликвидность |
| FOK | Полностью или ничего | Крупные заявки |
| GTD | До указанной даты | По расписанию |

### 27.6 Специальные типы (крипто)
- Post-Only (Maker only)
- Reduce-Only
- Hidden/Iceberg
- Trailing Stop

## Практические задания
1. Создать все типы заявок
2. Реализовать Trailing Stop логику
3. Симулировать исполнение разных типов
4. Сравнить slippage для Market vs Limit
5. Bracket Order (Entry + TP + SL)

## Код для главы
```rust
use rust_decimal::Decimal;
use rust_decimal_macros::dec;

/// Фабрика заявок с валидацией
pub struct OrderFactory {
    symbol: String,
    default_tif: TimeInForce,
}

impl OrderFactory {
    pub fn new(symbol: &str) -> Self {
        Self {
            symbol: symbol.to_string(),
            default_tif: TimeInForce::GoodTillCancel,
        }
    }

    /// Market Buy
    pub fn market_buy(&self, qty: Decimal) -> NewOrderSingle {
        NewOrderSingle::market(&self.symbol, Side::Buy, qty)
    }

    /// Market Sell
    pub fn market_sell(&self, qty: Decimal) -> NewOrderSingle {
        NewOrderSingle::market(&self.symbol, Side::Sell, qty)
    }

    /// Limit Buy (цена должна быть <= текущей)
    pub fn limit_buy(&self, qty: Decimal, price: Decimal) -> NewOrderSingle {
        NewOrderSingle::limit(&self.symbol, Side::Buy, qty, price)
            .with_time_in_force(self.default_tif)
    }

    /// Limit Sell (цена должна быть >= текущей)
    pub fn limit_sell(&self, qty: Decimal, price: Decimal) -> NewOrderSingle {
        NewOrderSingle::limit(&self.symbol, Side::Sell, qty, price)
            .with_time_in_force(self.default_tif)
    }

    /// Stop Loss (продажа при падении)
    pub fn stop_loss(&self, qty: Decimal, stop_price: Decimal) -> NewOrderSingle {
        NewOrderSingle::stop(&self.symbol, Side::Sell, qty, stop_price)
    }

    /// Take Profit (продажа при росте)
    pub fn take_profit(&self, qty: Decimal, price: Decimal) -> NewOrderSingle {
        NewOrderSingle::limit(&self.symbol, Side::Sell, qty, price)
    }

    /// Buy on breakout (покупка при пробое вверх)
    pub fn buy_stop(&self, qty: Decimal, stop_price: Decimal) -> NewOrderSingle {
        NewOrderSingle::stop(&self.symbol, Side::Buy, qty, stop_price)
    }
}

/// Bracket Order — вход + Take Profit + Stop Loss
#[derive(Debug, Clone)]
pub struct BracketOrder {
    pub entry: NewOrderSingle,
    pub take_profit: NewOrderSingle,
    pub stop_loss: NewOrderSingle,
}

impl BracketOrder {
    pub fn long(
        symbol: &str,
        qty: Decimal,
        entry_price: Decimal,
        take_profit_price: Decimal,
        stop_loss_price: Decimal,
    ) -> Self {
        let entry = NewOrderSingle::limit(symbol, Side::Buy, qty, entry_price);
        let take_profit = NewOrderSingle::limit(symbol, Side::Sell, qty, take_profit_price);
        let stop_loss = NewOrderSingle::stop(symbol, Side::Sell, qty, stop_loss_price);

        Self {
            entry,
            take_profit,
            stop_loss,
        }
    }

    pub fn short(
        symbol: &str,
        qty: Decimal,
        entry_price: Decimal,
        take_profit_price: Decimal,
        stop_loss_price: Decimal,
    ) -> Self {
        let entry = NewOrderSingle::limit(symbol, Side::Sell, qty, entry_price);
        let take_profit = NewOrderSingle::limit(symbol, Side::Buy, qty, take_profit_price);
        let stop_loss = NewOrderSingle::stop(symbol, Side::Buy, qty, stop_loss_price);

        Self {
            entry,
            take_profit,
            stop_loss,
        }
    }
}

/// Trailing Stop логика
pub struct TrailingStop {
    symbol: String,
    side: Side,
    qty: Decimal,
    trail_amount: Decimal,     // Абсолютное значение
    trail_percent: Option<f64>, // Или процент
    highest_price: Decimal,     // Для Long
    lowest_price: Decimal,      // Для Short
    is_active: bool,
}

impl TrailingStop {
    pub fn new_long(symbol: &str, qty: Decimal, trail_amount: Decimal) -> Self {
        Self {
            symbol: symbol.to_string(),
            side: Side::Sell,
            qty,
            trail_amount,
            trail_percent: None,
            highest_price: Decimal::ZERO,
            lowest_price: Decimal::MAX,
            is_active: false,
        }
    }

    pub fn new_short(symbol: &str, qty: Decimal, trail_amount: Decimal) -> Self {
        Self {
            symbol: symbol.to_string(),
            side: Side::Buy,
            qty,
            trail_amount,
            trail_percent: None,
            highest_price: Decimal::ZERO,
            lowest_price: Decimal::MAX,
            is_active: false,
        }
    }

    pub fn update_price(&mut self, current_price: Decimal) -> Option<NewOrderSingle> {
        match self.side {
            Side::Sell => {
                // Long position - trailing stop sell
                if current_price > self.highest_price {
                    self.highest_price = current_price;
                }

                let stop_price = self.highest_price - self.trail_amount;

                if current_price <= stop_price && !self.is_active {
                    self.is_active = true;
                    return Some(NewOrderSingle::market(&self.symbol, Side::Sell, self.qty));
                }
            }
            Side::Buy => {
                // Short position - trailing stop buy
                if current_price < self.lowest_price {
                    self.lowest_price = current_price;
                }

                let stop_price = self.lowest_price + self.trail_amount;

                if current_price >= stop_price && !self.is_active {
                    self.is_active = true;
                    return Some(NewOrderSingle::market(&self.symbol, Side::Buy, self.qty));
                }
            }
            _ => {}
        }

        None
    }

    pub fn current_stop_price(&self) -> Decimal {
        match self.side {
            Side::Sell => self.highest_price - self.trail_amount,
            Side::Buy => self.lowest_price + self.trail_amount,
            _ => Decimal::ZERO,
        }
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать все типы заявок
- Выбирать правильный тип для задачи
- Реализовывать сложные типы (Trailing, Bracket)
- Понимать риски каждого типа
- Валидировать параметры заявок
