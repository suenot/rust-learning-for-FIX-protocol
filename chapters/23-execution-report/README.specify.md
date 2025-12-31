# Глава 23: ExecutionReport — отчёт об исполнении

## Цель главы
Научиться обрабатывать ExecutionReport — главное сообщение для отслеживания заявок.

## Темы для освещения

### 23.1 Сообщение ExecutionReport (MsgType=8)
```
8=FIX.4.4|9=200|35=8|49=SERVER|56=CLIENT|34=5|52=20231215-10:00:01.000|
37=EXC001|11=ORD001|17=EXEC001|150=F|39=2|55=BTCUSDT|54=1|
38=0.5|32=0.5|31=42050.00|14=0.5|151=0|6=42050.00|60=20231215-10:00:01.000|10=XXX|
```

### 23.2 Ключевые поля
| Tag | Название | Описание |
|-----|----------|----------|
| 37 | OrderID | ID заявки на бирже |
| 11 | ClOrdID | ID заявки клиента |
| 17 | ExecID | Уникальный ID исполнения |
| 150 | ExecType | Тип события |
| 39 | OrdStatus | Текущий статус заявки |
| 32 | LastQty | Исполненное количество в этом event |
| 31 | LastPx | Цена исполнения |
| 14 | CumQty | Накопленное исполнение |
| 151 | LeavesQty | Остаток |
| 6 | AvgPx | Средняя цена |

### 23.3 ExecType (Tag 150)
| Значение | Описание |
|----------|----------|
| 0 | New — заявка принята |
| F | Trade — сделка |
| 4 | Canceled — отменена |
| 5 | Replaced — модифицирована |
| 8 | Rejected — отклонена |
| C | Expired — истекла |
| I | OrderStatus — ответ на запрос |

### 23.4 OrdStatus (Tag 39)
| Значение | Описание |
|----------|----------|
| 0 | New |
| 1 | PartiallyFilled |
| 2 | Filled |
| 4 | Canceled |
| 8 | Rejected |
| A | PendingNew |
| 6 | PendingCancel |

### 23.5 Обработка разных событий
- **New**: заявка принята, сохраняем OrderID
- **Trade**: обновляем позицию, PnL
- **Canceled**: убираем из активных
- **Rejected**: логируем причину (Tag 58)

## Практические задания
1. Парсить ExecutionReport
2. Обрабатывать все ExecType
3. Обновлять Order tracker
4. Вычислять PnL по сделкам
5. Связывать с ClOrdID

## Код для главы
```rust
use rust_decimal::Decimal;

#[derive(Debug, Clone)]
pub struct ExecutionReport {
    pub order_id: String,
    pub cl_ord_id: String,
    pub orig_cl_ord_id: Option<String>,
    pub exec_id: String,
    pub exec_type: ExecType,
    pub ord_status: OrdStatus,
    pub symbol: String,
    pub side: Side,
    pub order_qty: Decimal,
    pub last_qty: Option<Decimal>,
    pub last_px: Option<Decimal>,
    pub cum_qty: Decimal,
    pub leaves_qty: Decimal,
    pub avg_px: Decimal,
    pub text: Option<String>,
    pub transact_time: String,
}

impl ExecutionReport {
    pub fn from_fix_message(msg: &FixMessage) -> Result<Self, ParseError> {
        Ok(Self {
            order_id: msg.get_string(37)?,
            cl_ord_id: msg.get_string(11)?,
            orig_cl_ord_id: msg.get_string_opt(41),
            exec_id: msg.get_string(17)?,
            exec_type: ExecType::from_fix(msg.get_char(150)?)?,
            ord_status: OrdStatus::from_fix(msg.get_char(39)?)?,
            symbol: msg.get_string(55)?,
            side: Side::from_fix(msg.get_char(54)?)?,
            order_qty: msg.get_decimal(38)?,
            last_qty: msg.get_decimal_opt(32),
            last_px: msg.get_decimal_opt(31),
            cum_qty: msg.get_decimal(14)?,
            leaves_qty: msg.get_decimal(151)?,
            avg_px: msg.get_decimal(6)?,
            text: msg.get_string_opt(58),
            transact_time: msg.get_string(60)?,
        })
    }

    pub fn is_fill(&self) -> bool {
        self.exec_type == ExecType::Trade
    }

    pub fn is_terminal(&self) -> bool {
        self.ord_status.is_terminal()
    }

    pub fn fill_value(&self) -> Option<Decimal> {
        match (self.last_qty, self.last_px) {
            (Some(qty), Some(px)) => Some(qty * px),
            _ => None,
        }
    }
}

pub struct ExecutionReportHandler {
    order_tracker: OrderTracker,
    position_manager: PositionManager,
    callbacks: Arc<dyn ExecutionCallbacks>,
}

#[async_trait::async_trait]
pub trait ExecutionCallbacks: Send + Sync {
    async fn on_order_new(&self, report: &ExecutionReport);
    async fn on_order_fill(&self, report: &ExecutionReport);
    async fn on_order_canceled(&self, report: &ExecutionReport);
    async fn on_order_rejected(&self, report: &ExecutionReport);
}

impl ExecutionReportHandler {
    pub async fn handle(&mut self, report: ExecutionReport) {
        match report.exec_type {
            ExecType::New => {
                self.order_tracker.on_new(&report);
                self.callbacks.on_order_new(&report).await;
            }
            ExecType::Trade => {
                self.order_tracker.on_fill(&report);
                self.position_manager.apply_fill(&report);
                self.callbacks.on_order_fill(&report).await;
            }
            ExecType::Canceled => {
                self.order_tracker.on_canceled(&report);
                self.callbacks.on_order_canceled(&report).await;
            }
            ExecType::Rejected => {
                self.order_tracker.on_rejected(&report);
                self.callbacks.on_order_rejected(&report).await;

                if let Some(ref text) = report.text {
                    tracing::warn!(
                        "Order {} rejected: {}",
                        report.cl_ord_id,
                        text
                    );
                }
            }
            ExecType::Replaced => {
                self.order_tracker.on_replaced(&report);
            }
            ExecType::Expired => {
                self.order_tracker.on_expired(&report);
            }
            ExecType::OrderStatus => {
                // Just update status, no action needed
            }
            _ => {}
        }
    }
}

pub struct OrderTracker {
    orders: HashMap<String, TrackedOrder>,
}

#[derive(Debug, Clone)]
pub struct TrackedOrder {
    pub cl_ord_id: String,
    pub order_id: Option<String>,
    pub symbol: String,
    pub side: Side,
    pub order_qty: Decimal,
    pub filled_qty: Decimal,
    pub avg_price: Decimal,
    pub status: OrdStatus,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

impl OrderTracker {
    pub fn on_new(&mut self, report: &ExecutionReport) {
        if let Some(order) = self.orders.get_mut(&report.cl_ord_id) {
            order.order_id = Some(report.order_id.clone());
            order.status = report.ord_status;
            order.updated_at = Utc::now();
        }
    }

    pub fn on_fill(&mut self, report: &ExecutionReport) {
        if let Some(order) = self.orders.get_mut(&report.cl_ord_id) {
            order.filled_qty = report.cum_qty;
            order.avg_price = report.avg_px;
            order.status = report.ord_status;
            order.updated_at = Utc::now();
        }
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Парсить ExecutionReport
- Различать ExecType и OrdStatus
- Отслеживать состояние заявок
- Обновлять позиции по сделкам
- Обрабатывать ошибки и отклонения
