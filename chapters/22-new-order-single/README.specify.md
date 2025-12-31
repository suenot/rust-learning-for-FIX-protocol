# Глава 22: NewOrderSingle — создание заявки

## Цель главы
Научиться создавать и отправлять заявки через FIX.

## Темы для освещения

### 22.1 Сообщение NewOrderSingle (MsgType=D)
```
8=FIX.4.4|9=150|35=D|49=CLIENT|56=SERVER|34=2|52=20231215-10:00:00.000|
11=ORD001|55=BTCUSDT|54=1|38=0.5|40=2|44=42000.00|59=1|60=20231215-10:00:00.000|10=XXX|
```

### 22.2 Обязательные поля
| Tag | Название | Описание |
|-----|----------|----------|
| 11 | ClOrdID | Уникальный ID заявки клиента |
| 55 | Symbol | Тикер инструмента |
| 54 | Side | 1=Buy, 2=Sell |
| 38 | OrderQty | Количество |
| 40 | OrdType | Тип заявки |
| 60 | TransactTime | Время создания |

### 22.3 Опциональные поля
| Tag | Название | Когда нужен |
|-----|----------|-------------|
| 44 | Price | Для Limit, StopLimit |
| 99 | StopPx | Для Stop, StopLimit |
| 59 | TimeInForce | Если не Day |
| 1 | Account | Если несколько счетов |

### 22.4 Типы заявок (OrdType)
| Значение | Тип | Требуемые поля |
|----------|-----|----------------|
| 1 | Market | - |
| 2 | Limit | Price (44) |
| 3 | Stop | StopPx (99) |
| 4 | StopLimit | Price (44), StopPx (99) |

### 22.5 TimeInForce
| Значение | Описание |
|----------|----------|
| 0 | Day |
| 1 | GTC (Good Till Cancel) |
| 3 | IOC (Immediate Or Cancel) |
| 4 | FOK (Fill Or Kill) |
| 6 | GTD (Good Till Date) |

### 22.6 Генерация ClOrdID
- Должен быть уникальным
- В пределах торгового дня
- Рекомендации: UUID, timestamp+counter

## Практические задания
1. Создать Market Order
2. Создать Limit Order
3. Создать Stop Order
4. Реализовать ClOrdID генератор
5. Валидировать заявку перед отправкой

## Код для главы
```rust
use rust_decimal::Decimal;
use chrono::Utc;
use uuid::Uuid;

#[derive(Debug, Clone)]
pub struct NewOrderSingle {
    pub cl_ord_id: String,
    pub symbol: String,
    pub side: Side,
    pub order_qty: Decimal,
    pub ord_type: OrdType,
    pub price: Option<Decimal>,
    pub stop_px: Option<Decimal>,
    pub time_in_force: TimeInForce,
    pub account: Option<String>,
    pub transact_time: String,
}

impl NewOrderSingle {
    pub fn market(symbol: &str, side: Side, qty: Decimal) -> Self {
        Self {
            cl_ord_id: generate_cl_ord_id(),
            symbol: symbol.to_string(),
            side,
            order_qty: qty,
            ord_type: OrdType::Market,
            price: None,
            stop_px: None,
            time_in_force: TimeInForce::Day,
            account: None,
            transact_time: Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string(),
        }
    }

    pub fn limit(symbol: &str, side: Side, qty: Decimal, price: Decimal) -> Self {
        Self {
            cl_ord_id: generate_cl_ord_id(),
            symbol: symbol.to_string(),
            side,
            order_qty: qty,
            ord_type: OrdType::Limit,
            price: Some(price),
            stop_px: None,
            time_in_force: TimeInForce::GoodTillCancel,
            account: None,
            transact_time: Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string(),
        }
    }

    pub fn stop(symbol: &str, side: Side, qty: Decimal, stop_px: Decimal) -> Self {
        Self {
            cl_ord_id: generate_cl_ord_id(),
            symbol: symbol.to_string(),
            side,
            order_qty: qty,
            ord_type: OrdType::Stop,
            price: None,
            stop_px: Some(stop_px),
            time_in_force: TimeInForce::GoodTillCancel,
            account: None,
            transact_time: Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string(),
        }
    }

    pub fn stop_limit(
        symbol: &str,
        side: Side,
        qty: Decimal,
        price: Decimal,
        stop_px: Decimal,
    ) -> Self {
        Self {
            cl_ord_id: generate_cl_ord_id(),
            symbol: symbol.to_string(),
            side,
            order_qty: qty,
            ord_type: OrdType::StopLimit,
            price: Some(price),
            stop_px: Some(stop_px),
            time_in_force: TimeInForce::GoodTillCancel,
            account: None,
            transact_time: Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string(),
        }
    }

    pub fn with_time_in_force(mut self, tif: TimeInForce) -> Self {
        self.time_in_force = tif;
        self
    }

    pub fn with_account(mut self, account: &str) -> Self {
        self.account = Some(account.to_string());
        self
    }

    pub fn with_cl_ord_id(mut self, id: &str) -> Self {
        self.cl_ord_id = id.to_string();
        self
    }

    pub fn validate(&self) -> Result<(), ValidationError> {
        // Validate qty > 0
        if self.order_qty <= Decimal::ZERO {
            return Err(ValidationError::InvalidQuantity);
        }

        // Validate price for Limit orders
        if matches!(self.ord_type, OrdType::Limit | OrdType::StopLimit) {
            if self.price.is_none() || self.price.unwrap() <= Decimal::ZERO {
                return Err(ValidationError::MissingPrice);
            }
        }

        // Validate stop_px for Stop orders
        if matches!(self.ord_type, OrdType::Stop | OrdType::StopLimit) {
            if self.stop_px.is_none() || self.stop_px.unwrap() <= Decimal::ZERO {
                return Err(ValidationError::MissingStopPrice);
            }
        }

        Ok(())
    }

    pub fn to_fix_message(&self) -> FixMessage {
        let mut builder = FixMessageBuilder::new("D")
            .field(11, &self.cl_ord_id)
            .field(55, &self.symbol)
            .field(54, self.side)
            .field(38, self.order_qty)
            .field(40, self.ord_type)
            .field(59, self.time_in_force)
            .field(60, &self.transact_time);

        if let Some(price) = self.price {
            builder = builder.field(44, price);
        }

        if let Some(stop_px) = self.stop_px {
            builder = builder.field(99, stop_px);
        }

        if let Some(ref account) = self.account {
            builder = builder.field(1, account);
        }

        builder.build_message()
    }
}

fn generate_cl_ord_id() -> String {
    Uuid::new_v4().to_string()
}

// Альтернативный генератор с timestamp
pub struct ClOrdIdGenerator {
    prefix: String,
    counter: std::sync::atomic::AtomicU64,
}

impl ClOrdIdGenerator {
    pub fn new(prefix: &str) -> Self {
        Self {
            prefix: prefix.to_string(),
            counter: std::sync::atomic::AtomicU64::new(0),
        }
    }

    pub fn next(&self) -> String {
        let count = self.counter.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        let timestamp = Utc::now().format("%Y%m%d%H%M%S");
        format!("{}-{}-{:06}", self.prefix, timestamp, count)
    }
}

#[derive(Debug, thiserror::Error)]
pub enum ValidationError {
    #[error("Order quantity must be positive")]
    InvalidQuantity,

    #[error("Price is required for Limit orders")]
    MissingPrice,

    #[error("Stop price is required for Stop orders")]
    MissingStopPrice,
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать все типы заявок
- Генерировать уникальные ClOrdID
- Валидировать заявки перед отправкой
- Понимать TimeInForce опции
- Конвертировать в FIX сообщения
