# Глава 13: Основные теги FIX

## Цель главы
Изучить наиболее используемые теги для торговли.

## Темы для освещения

### 13.1 Идентификаторы

| Tag | Название | Описание | Пример |
|-----|----------|----------|--------|
| 11 | ClOrdID | ID заявки клиента | "ORD-001" |
| 37 | OrderID | ID заявки на бирже | "EXC-123" |
| 17 | ExecID | ID исполнения | "EXEC-456" |
| 41 | OrigClOrdID | Оригинальный ClOrdID | "ORD-001" |
| 790 | OrdStatusReqID | ID запроса статуса | "REQ-789" |

### 13.2 Инструмент

| Tag | Название | Описание | Пример |
|-----|----------|----------|--------|
| 55 | Symbol | Тикер | "BTCUSDT" |
| 48 | SecurityID | ID инструмента | "BTC" |
| 22 | SecurityIDSource | Источник ID | "8" (Exchange Symbol) |
| 167 | SecurityType | Тип инструмента | "SPOT", "FUT" |
| 15 | Currency | Валюта | "USDT" |

### 13.3 Сторона и тип заявки

| Tag | Название | Значения |
|-----|----------|----------|
| 54 | Side | 1=Buy, 2=Sell, 5=SellShort |
| 40 | OrdType | 1=Market, 2=Limit, 3=Stop, 4=StopLimit |
| 59 | TimeInForce | 0=Day, 1=GTC, 3=IOC, 4=FOK, 6=GTD |

### 13.4 Цена и количество

| Tag | Название | Описание |
|-----|----------|----------|
| 44 | Price | Лимитная цена |
| 99 | StopPx | Стоп-цена |
| 38 | OrderQty | Количество заявки |
| 32 | LastQty | Последнее исполненное кол-во |
| 31 | LastPx | Последняя цена исполнения |
| 14 | CumQty | Накопленное исполнение |
| 151 | LeavesQty | Остаток |
| 6 | AvgPx | Средняя цена исполнения |

### 13.5 Статус и тип исполнения

| Tag 39 (OrdStatus) | Значение |
|-------------------|----------|
| 0 | New |
| 1 | PartiallyFilled |
| 2 | Filled |
| 4 | Canceled |
| 8 | Rejected |
| A | PendingNew |
| 6 | PendingCancel |

| Tag 150 (ExecType) | Значение |
|-------------------|----------|
| 0 | New |
| F | Trade (Fill) |
| 4 | Canceled |
| 8 | Rejected |
| I | OrderStatus |

### 13.6 Время

| Tag | Название | Описание |
|-----|----------|----------|
| 60 | TransactTime | Время транзакции клиента |
| 52 | SendingTime | Время отправки сообщения |

### 13.7 Аккаунт

| Tag | Название | Описание |
|-----|----------|----------|
| 1 | Account | Номер счёта |
| 581 | AccountType | Тип счёта |

### 13.8 Теги для крипто (кастомные)
Биржи добавляют свои теги (5000+):
- Leverage
- Margin type
- Position side
- Reduce only

## Практические задания
1. Создать enum Side, OrdType, TimeInForce
2. Создать enum OrdStatus, ExecType
3. Реализовать маппинг тегов в структуры
4. Парсить реальные сообщения с биржи
5. Валидировать обязательные теги

## Код для главы
```rust
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy = 1,
    Sell = 2,
    BuyMinus = 3,
    SellPlus = 4,
    SellShort = 5,
    SellShortExempt = 6,
    Undisclosed = 7,
    Cross = 8,
    CrossShort = 9,
}

impl Side {
    pub fn from_fix(value: &str) -> Option<Self> {
        match value {
            "1" => Some(Side::Buy),
            "2" => Some(Side::Sell),
            "5" => Some(Side::SellShort),
            _ => None,
        }
    }

    pub fn to_fix(&self) -> &'static str {
        match self {
            Side::Buy => "1",
            Side::Sell => "2",
            Side::SellShort => "5",
            _ => "1",
        }
    }

    pub fn is_buy(&self) -> bool {
        matches!(self, Side::Buy | Side::BuyMinus)
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrdType {
    Market = 1,
    Limit = 2,
    Stop = 3,
    StopLimit = 4,
    MarketOnClose = 5,
    WithOrWithout = 6,
    LimitOrBetter = 7,
    LimitWithOrWithout = 8,
    OnBasis = 9,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum TimeInForce {
    Day = 0,
    GoodTillCancel = 1,
    AtTheOpening = 2,
    ImmediateOrCancel = 3,
    FillOrKill = 4,
    GoodTillCrossing = 5,
    GoodTillDate = 6,
    AtTheClose = 7,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrdStatus {
    New,
    PartiallyFilled,
    Filled,
    DoneForDay,
    Canceled,
    Replaced,
    PendingCancel,
    Stopped,
    Rejected,
    Suspended,
    PendingNew,
    Calculated,
    Expired,
    AcceptedForBidding,
    PendingReplace,
}

impl OrdStatus {
    pub fn from_fix(value: &str) -> Option<Self> {
        match value {
            "0" => Some(OrdStatus::New),
            "1" => Some(OrdStatus::PartiallyFilled),
            "2" => Some(OrdStatus::Filled),
            "4" => Some(OrdStatus::Canceled),
            "8" => Some(OrdStatus::Rejected),
            "A" => Some(OrdStatus::PendingNew),
            "6" => Some(OrdStatus::PendingCancel),
            "C" => Some(OrdStatus::Expired),
            "E" => Some(OrdStatus::PendingReplace),
            _ => None,
        }
    }

    pub fn is_terminal(&self) -> bool {
        matches!(self,
            OrdStatus::Filled |
            OrdStatus::Canceled |
            OrdStatus::Rejected |
            OrdStatus::Expired
        )
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum ExecType {
    New,
    Trade,
    Canceled,
    Replaced,
    Rejected,
    PendingCancel,
    PendingNew,
    PendingReplace,
    OrderStatus,
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Знать основные теги наизусть
- Использовать типобезопасные enum
- Понимать семантику каждого тега
- Различать OrdStatus и ExecType
