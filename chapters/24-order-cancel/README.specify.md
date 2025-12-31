# Глава 24: Order Cancel — отмена заявки

## Цель главы
Научиться отменять заявки через FIX.

## Темы для освещения

### 24.1 OrderCancelRequest (MsgType=F)
```
8=FIX.4.4|9=120|35=F|49=CLIENT|56=SERVER|34=3|52=20231215-10:05:00.000|
41=ORD001|11=CANCEL001|55=BTCUSDT|54=1|60=20231215-10:05:00.000|10=XXX|
```

### 24.2 Поля запроса отмены
| Tag | Название | Описание |
|-----|----------|----------|
| 41 | OrigClOrdID | ID оригинальной заявки |
| 11 | ClOrdID | ID запроса на отмену |
| 37 | OrderID | ID на бирже (опционально) |
| 55 | Symbol | Инструмент |
| 54 | Side | Сторона |
| 60 | TransactTime | Время запроса |

### 24.3 OrderCancelReject (MsgType=9)
```
8=FIX.4.4|9=130|35=9|49=SERVER|56=CLIENT|34=6|52=20231215-10:05:01.000|
37=EXC001|11=CANCEL001|41=ORD001|39=0|434=1|102=0|58=Order already filled|10=XXX|
```

### 24.4 Причины отклонения (CxlRejReason, Tag 102)
| Значение | Описание |
|----------|----------|
| 0 | Too late to cancel |
| 1 | Unknown order |
| 2 | Broker option |
| 3 | Order already pending cancel |
| 4 | Unable to process |
| 5 | OrigOrdModTime mismatch |
| 6 | Duplicate ClOrdID |
| 99 | Other |

### 24.5 Процесс отмены
```
Client                          Server
   │                               │
   │─── OrderCancelRequest (F) ───►│
   │                               │
   │◄── ExecutionReport (8)        │  ExecType=4 (Canceled)
   │    OrdStatus=4                │
   │                               │
   или
   │                               │
   │◄── OrderCancelReject (9) ─────│  Отмена не удалась
```

## Практические задания
1. Создать OrderCancelRequest
2. Обработать успешную отмену
3. Обработать OrderCancelReject
4. Реализовать Cancel All
5. Timeout для отмены

## Код для главы
```rust
#[derive(Debug, Clone)]
pub struct OrderCancelRequest {
    pub orig_cl_ord_id: String,
    pub cl_ord_id: String,
    pub order_id: Option<String>,
    pub symbol: String,
    pub side: Side,
    pub transact_time: String,
}

impl OrderCancelRequest {
    pub fn new(orig_cl_ord_id: &str, symbol: &str, side: Side) -> Self {
        Self {
            orig_cl_ord_id: orig_cl_ord_id.to_string(),
            cl_ord_id: generate_cl_ord_id(),
            order_id: None,
            symbol: symbol.to_string(),
            side,
            transact_time: Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string(),
        }
    }

    pub fn with_order_id(mut self, order_id: &str) -> Self {
        self.order_id = Some(order_id.to_string());
        self
    }

    pub fn to_fix_message(&self) -> FixMessage {
        let mut builder = FixMessageBuilder::new("F")
            .field(41, &self.orig_cl_ord_id)
            .field(11, &self.cl_ord_id)
            .field(55, &self.symbol)
            .field(54, self.side)
            .field(60, &self.transact_time);

        if let Some(ref order_id) = self.order_id {
            builder = builder.field(37, order_id);
        }

        builder.build_message()
    }
}

#[derive(Debug, Clone)]
pub struct OrderCancelReject {
    pub order_id: String,
    pub cl_ord_id: String,
    pub orig_cl_ord_id: String,
    pub ord_status: OrdStatus,
    pub cxl_rej_response_to: CxlRejResponseTo,
    pub cxl_rej_reason: CxlRejReason,
    pub text: Option<String>,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum CxlRejResponseTo {
    OrderCancelRequest = 1,
    OrderCancelReplaceRequest = 2,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum CxlRejReason {
    TooLateToCancel = 0,
    UnknownOrder = 1,
    BrokerOption = 2,
    AlreadyPendingCancel = 3,
    UnableToProcess = 4,
    OrigOrdModTimeMismatch = 5,
    DuplicateClOrdId = 6,
    Other = 99,
}

impl OrderCancelReject {
    pub fn from_fix_message(msg: &FixMessage) -> Result<Self, ParseError> {
        Ok(Self {
            order_id: msg.get_string(37)?,
            cl_ord_id: msg.get_string(11)?,
            orig_cl_ord_id: msg.get_string(41)?,
            ord_status: OrdStatus::from_fix(msg.get_char(39)?)?,
            cxl_rej_response_to: CxlRejResponseTo::from_fix(msg.get_char(434)?)?,
            cxl_rej_reason: CxlRejReason::from_fix(msg.get_int(102)?)?,
            text: msg.get_string_opt(58),
        })
    }
}

pub struct CancelManager {
    pending_cancels: HashMap<String, PendingCancel>,
    timeout: Duration,
}

struct PendingCancel {
    orig_cl_ord_id: String,
    cancel_cl_ord_id: String,
    sent_at: Instant,
}

impl CancelManager {
    pub fn new(timeout: Duration) -> Self {
        Self {
            pending_cancels: HashMap::new(),
            timeout,
        }
    }

    pub fn register_cancel(&mut self, orig_cl_ord_id: &str, cancel_cl_ord_id: &str) {
        self.pending_cancels.insert(
            cancel_cl_ord_id.to_string(),
            PendingCancel {
                orig_cl_ord_id: orig_cl_ord_id.to_string(),
                cancel_cl_ord_id: cancel_cl_ord_id.to_string(),
                sent_at: Instant::now(),
            },
        );
    }

    pub fn on_cancel_confirmed(&mut self, cl_ord_id: &str) {
        self.pending_cancels.remove(cl_ord_id);
    }

    pub fn on_cancel_rejected(&mut self, reject: &OrderCancelReject) {
        self.pending_cancels.remove(&reject.cl_ord_id);
        tracing::warn!(
            "Cancel rejected for {}: {:?} - {}",
            reject.orig_cl_ord_id,
            reject.cxl_rej_reason,
            reject.text.as_deref().unwrap_or("no reason")
        );
    }

    pub fn check_timeouts(&mut self) -> Vec<String> {
        let now = Instant::now();
        let mut timed_out = Vec::new();

        self.pending_cancels.retain(|_, pending| {
            if now.duration_since(pending.sent_at) > self.timeout {
                timed_out.push(pending.orig_cl_ord_id.clone());
                false
            } else {
                true
            }
        });

        timed_out
    }
}

// Cancel All открытых заявок
pub async fn cancel_all_orders(
    engine: &FixEngine,
    orders: &[TrackedOrder],
) -> Vec<Result<(), CancelError>> {
    let futures: Vec<_> = orders
        .iter()
        .filter(|o| !o.status.is_terminal())
        .map(|order| {
            let cancel = OrderCancelRequest::new(
                &order.cl_ord_id,
                &order.symbol,
                order.side,
            );
            engine.send(cancel.to_fix_message())
        })
        .collect();

    futures::future::join_all(futures)
        .await
        .into_iter()
        .map(|r| r.map(|_| ()).map_err(CancelError::from))
        .collect()
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать OrderCancelRequest
- Обрабатывать успешную отмену
- Обрабатывать OrderCancelReject
- Управлять pending cancels
- Реализовывать Cancel All
