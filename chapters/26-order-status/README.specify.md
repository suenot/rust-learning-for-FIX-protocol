# Глава 26: Order Status — запрос статуса заявки

## Цель главы
Научиться запрашивать статус заявок.

## Темы для освещения

### 26.1 OrderStatusRequest (MsgType=H)
```
8=FIX.4.4|9=90|35=H|49=CLIENT|56=SERVER|34=5|52=20231215-10:15:00.000|
11=ORD001|55=BTCUSDT|54=1|10=XXX|
```

### 26.2 Поля запроса
| Tag | Название | Описание |
|-----|----------|----------|
| 11 | ClOrdID | ID заявки клиента |
| 37 | OrderID | ID заявки на бирже (опционально) |
| 55 | Symbol | Инструмент |
| 54 | Side | Сторона |

### 26.3 Ответ
- ExecutionReport с ExecType=I (OrderStatus)
- Содержит текущий статус заявки

### 26.4 OrderMassStatusRequest (MsgType=AF)
Запрос статуса нескольких заявок:
```
8=FIX.4.4|9=80|35=AF|49=CLIENT|56=SERVER|34=6|52=20231215-10:15:00.000|
584=STATUS001|585=7|10=XXX|
```

| Tag | Название | Значения |
|-----|----------|----------|
| 584 | MassStatusReqID | ID запроса |
| 585 | MassStatusReqType | 1=Symbol, 7=All |

### 26.5 Когда запрашивать статус
- После reconnect
- При расхождении локального состояния
- Периодическая синхронизация
- По требованию пользователя

## Практические задания
1. Создать OrderStatusRequest
2. Обработать ответ
3. Реализовать Mass Status Request
4. Синхронизация после reconnect
5. Периодическая проверка статусов

## Код для главы
```rust
#[derive(Debug, Clone)]
pub struct OrderStatusRequest {
    pub cl_ord_id: String,
    pub order_id: Option<String>,
    pub symbol: String,
    pub side: Side,
}

impl OrderStatusRequest {
    pub fn new(cl_ord_id: &str, symbol: &str, side: Side) -> Self {
        Self {
            cl_ord_id: cl_ord_id.to_string(),
            order_id: None,
            symbol: symbol.to_string(),
            side,
        }
    }

    pub fn with_order_id(mut self, order_id: &str) -> Self {
        self.order_id = Some(order_id.to_string());
        self
    }

    pub fn to_fix_message(&self) -> FixMessage {
        let mut builder = FixMessageBuilder::new("H")
            .field(11, &self.cl_ord_id)
            .field(55, &self.symbol)
            .field(54, self.side);

        if let Some(ref order_id) = self.order_id {
            builder = builder.field(37, order_id);
        }

        builder.build_message()
    }
}

#[derive(Debug, Clone)]
pub struct OrderMassStatusRequest {
    pub mass_status_req_id: String,
    pub mass_status_req_type: MassStatusReqType,
    pub symbol: Option<String>,
    pub account: Option<String>,
}

#[derive(Debug, Clone, Copy)]
pub enum MassStatusReqType {
    StatusForSymbol = 1,
    StatusForSecurityType = 2,
    StatusForProduct = 3,
    StatusForCFICode = 4,
    StatusForSecurityType2 = 5,
    StatusForTradingSession = 6,
    StatusForAllOrders = 7,
    StatusForPartyID = 8,
}

impl OrderMassStatusRequest {
    pub fn all_orders() -> Self {
        Self {
            mass_status_req_id: Uuid::new_v4().to_string(),
            mass_status_req_type: MassStatusReqType::StatusForAllOrders,
            symbol: None,
            account: None,
        }
    }

    pub fn for_symbol(symbol: &str) -> Self {
        Self {
            mass_status_req_id: Uuid::new_v4().to_string(),
            mass_status_req_type: MassStatusReqType::StatusForSymbol,
            symbol: Some(symbol.to_string()),
            account: None,
        }
    }

    pub fn to_fix_message(&self) -> FixMessage {
        let mut builder = FixMessageBuilder::new("AF")
            .field(584, &self.mass_status_req_id)
            .field(585, self.mass_status_req_type as i32);

        if let Some(ref symbol) = self.symbol {
            builder = builder.field(55, symbol);
        }

        if let Some(ref account) = self.account {
            builder = builder.field(1, account);
        }

        builder.build_message()
    }
}

pub struct OrderSynchronizer {
    order_tracker: Arc<Mutex<OrderTracker>>,
    engine: Arc<FixEngine>,
}

impl OrderSynchronizer {
    pub fn new(order_tracker: Arc<Mutex<OrderTracker>>, engine: Arc<FixEngine>) -> Self {
        Self { order_tracker, engine }
    }

    /// Синхронизация после reconnect
    pub async fn sync_all_orders(&self) -> Result<(), SyncError> {
        let request = OrderMassStatusRequest::all_orders();
        self.engine.send(request.to_fix_message()).await?;
        Ok(())
    }

    /// Запросить статус конкретной заявки
    pub async fn query_order_status(&self, cl_ord_id: &str) -> Result<(), SyncError> {
        let tracker = self.order_tracker.lock().await;
        let order = tracker.get(cl_ord_id)
            .ok_or(SyncError::OrderNotFound)?;

        let request = OrderStatusRequest::new(
            cl_ord_id,
            &order.symbol,
            order.side,
        );

        drop(tracker);

        self.engine.send(request.to_fix_message()).await?;
        Ok(())
    }

    /// Обработать ответ на status request
    pub async fn handle_status_response(&self, report: &ExecutionReport) {
        if report.exec_type != ExecType::OrderStatus {
            return;
        }

        let mut tracker = self.order_tracker.lock().await;

        if let Some(order) = tracker.get_mut(&report.cl_ord_id) {
            // Обновляем локальное состояние
            order.status = report.ord_status;
            order.filled_qty = report.cum_qty;
            order.avg_price = report.avg_px;
            order.updated_at = Utc::now();

            tracing::info!(
                "Synced order {}: status={:?}, filled={}/{}",
                report.cl_ord_id,
                report.ord_status,
                report.cum_qty,
                order.order_qty
            );
        }
    }

    /// Периодическая синхронизация
    pub async fn start_periodic_sync(self: Arc<Self>, interval: Duration) {
        let mut ticker = tokio::time::interval(interval);

        loop {
            ticker.tick().await;

            if let Err(e) = self.sync_all_orders().await {
                tracing::warn!("Periodic sync failed: {:?}", e);
            }
        }
    }
}

#[derive(Debug, thiserror::Error)]
pub enum SyncError {
    #[error("Order not found")]
    OrderNotFound,

    #[error("Engine error: {0}")]
    Engine(#[from] EngineError),
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Запрашивать статус одной заявки
- Запрашивать статус всех заявок
- Синхронизировать после reconnect
- Обновлять локальное состояние
- Периодически проверять статусы
