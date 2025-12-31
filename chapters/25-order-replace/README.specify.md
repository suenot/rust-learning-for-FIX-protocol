# Глава 25: Order Replace — модификация заявки

## Цель главы
Научиться модифицировать заявки через FIX.

## Темы для освещения

### 25.1 OrderCancelReplaceRequest (MsgType=G)
```
8=FIX.4.4|9=160|35=G|49=CLIENT|56=SERVER|34=4|52=20231215-10:10:00.000|
41=ORD001|11=REPLACE001|55=BTCUSDT|54=1|40=2|38=1.0|44=41500.00|59=1|60=20231215-10:10:00.000|10=XXX|
```

### 25.2 Что можно менять
| Параметр | Можно менять? |
|----------|---------------|
| Price | Да |
| OrderQty | Да (увеличить или уменьшить) |
| TimeInForce | Да |
| OrdType | Обычно нет |
| Side | Нет |
| Symbol | Нет |

### 25.3 Поля запроса
| Tag | Название | Описание |
|-----|----------|----------|
| 41 | OrigClOrdID | ID оригинальной заявки |
| 11 | ClOrdID | ID запроса на замену |
| 38 | OrderQty | Новое количество |
| 44 | Price | Новая цена |
| 59 | TimeInForce | Новый TIF |

### 25.4 Ответы
- **ExecutionReport с ExecType=5 (Replaced)** — успех
- **OrderCancelReject** — неудача

### 25.5 Cancel-Replace vs Replace
- FIX не гарантирует атомарность
- Replace = Cancel + New (логически)
- Риск: заявка может исполниться между cancel и new

## Практические задания
1. Создать OrderCancelReplaceRequest
2. Изменить цену заявки
3. Изменить количество
4. Обработать успешную замену
5. Обработать отклонение

## Код для главы
```rust
#[derive(Debug, Clone)]
pub struct OrderCancelReplaceRequest {
    pub orig_cl_ord_id: String,
    pub cl_ord_id: String,
    pub order_id: Option<String>,
    pub symbol: String,
    pub side: Side,
    pub ord_type: OrdType,
    pub order_qty: Decimal,
    pub price: Option<Decimal>,
    pub stop_px: Option<Decimal>,
    pub time_in_force: TimeInForce,
    pub transact_time: String,
}

impl OrderCancelReplaceRequest {
    pub fn new(
        orig_cl_ord_id: &str,
        symbol: &str,
        side: Side,
        ord_type: OrdType,
        order_qty: Decimal,
    ) -> Self {
        Self {
            orig_cl_ord_id: orig_cl_ord_id.to_string(),
            cl_ord_id: generate_cl_ord_id(),
            order_id: None,
            symbol: symbol.to_string(),
            side,
            ord_type,
            order_qty,
            price: None,
            stop_px: None,
            time_in_force: TimeInForce::GoodTillCancel,
            transact_time: Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string(),
        }
    }

    pub fn with_price(mut self, price: Decimal) -> Self {
        self.price = Some(price);
        self
    }

    pub fn with_order_id(mut self, order_id: &str) -> Self {
        self.order_id = Some(order_id.to_string());
        self
    }

    pub fn with_time_in_force(mut self, tif: TimeInForce) -> Self {
        self.time_in_force = tif;
        self
    }

    pub fn to_fix_message(&self) -> FixMessage {
        let mut builder = FixMessageBuilder::new("G")
            .field(41, &self.orig_cl_ord_id)
            .field(11, &self.cl_ord_id)
            .field(55, &self.symbol)
            .field(54, self.side)
            .field(40, self.ord_type)
            .field(38, self.order_qty)
            .field(59, self.time_in_force)
            .field(60, &self.transact_time);

        if let Some(ref order_id) = self.order_id {
            builder = builder.field(37, order_id);
        }

        if let Some(price) = self.price {
            builder = builder.field(44, price);
        }

        if let Some(stop_px) = self.stop_px {
            builder = builder.field(99, stop_px);
        }

        builder.build_message()
    }
}

// Удобные методы для модификации
pub struct OrderModifier<'a> {
    order_tracker: &'a OrderTracker,
    engine: &'a FixEngine,
}

impl<'a> OrderModifier<'a> {
    pub fn new(order_tracker: &'a OrderTracker, engine: &'a FixEngine) -> Self {
        Self { order_tracker, engine }
    }

    /// Изменить цену заявки
    pub async fn change_price(
        &self,
        cl_ord_id: &str,
        new_price: Decimal,
    ) -> Result<String, ModifyError> {
        let order = self.order_tracker.get(cl_ord_id)
            .ok_or(ModifyError::OrderNotFound)?;

        if order.status.is_terminal() {
            return Err(ModifyError::OrderNotActive);
        }

        let replace = OrderCancelReplaceRequest::new(
            cl_ord_id,
            &order.symbol,
            order.side,
            OrdType::Limit, // Assuming limit order
            order.order_qty - order.filled_qty, // Remaining qty
        )
        .with_price(new_price)
        .with_order_id(order.order_id.as_ref().unwrap());

        self.engine.send(replace.to_fix_message()).await?;

        Ok(replace.cl_ord_id)
    }

    /// Изменить количество заявки
    pub async fn change_quantity(
        &self,
        cl_ord_id: &str,
        new_qty: Decimal,
    ) -> Result<String, ModifyError> {
        let order = self.order_tracker.get(cl_ord_id)
            .ok_or(ModifyError::OrderNotFound)?;

        if order.status.is_terminal() {
            return Err(ModifyError::OrderNotActive);
        }

        // Нельзя уменьшить меньше уже исполненного
        if new_qty <= order.filled_qty {
            return Err(ModifyError::InvalidQuantity);
        }

        let mut replace = OrderCancelReplaceRequest::new(
            cl_ord_id,
            &order.symbol,
            order.side,
            OrdType::Limit,
            new_qty,
        );

        if let Some(price) = order.limit_price {
            replace = replace.with_price(price);
        }

        self.engine.send(replace.to_fix_message()).await?;

        Ok(replace.cl_ord_id)
    }

    /// Изменить цену и количество
    pub async fn modify(
        &self,
        cl_ord_id: &str,
        new_price: Option<Decimal>,
        new_qty: Option<Decimal>,
    ) -> Result<String, ModifyError> {
        let order = self.order_tracker.get(cl_ord_id)
            .ok_or(ModifyError::OrderNotFound)?;

        if order.status.is_terminal() {
            return Err(ModifyError::OrderNotActive);
        }

        let qty = new_qty.unwrap_or(order.order_qty - order.filled_qty);
        let mut replace = OrderCancelReplaceRequest::new(
            cl_ord_id,
            &order.symbol,
            order.side,
            OrdType::Limit,
            qty,
        );

        if let Some(price) = new_price.or(order.limit_price) {
            replace = replace.with_price(price);
        }

        self.engine.send(replace.to_fix_message()).await?;

        Ok(replace.cl_ord_id)
    }
}

#[derive(Debug, thiserror::Error)]
pub enum ModifyError {
    #[error("Order not found")]
    OrderNotFound,

    #[error("Order is not active")]
    OrderNotActive,

    #[error("Invalid quantity")]
    InvalidQuantity,

    #[error("Engine error: {0}")]
    Engine(#[from] EngineError),
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать OrderCancelReplaceRequest
- Изменять цену и количество
- Обрабатывать замену
- Понимать ограничения модификации
- Работать с OrderModifier
