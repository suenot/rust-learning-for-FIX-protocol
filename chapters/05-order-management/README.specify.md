# Глава 5: Прикладной уровень - Order Management

## Цель главы
Научить работать с заявками: создание, модификация, отмена и обработка отчётов об исполнении.

## Темы для освещения

### 5.1 Жизненный цикл заявки
- Создание заявки
- Подтверждение получения
- Частичное исполнение
- Полное исполнение
- Отмена и модификация
- Диаграмма состояний заявки

### 5.2 NewOrderSingle (D)
- Обязательные поля
- ClOrdID - уникальность и формат
- Symbol и SecurityID
- Side, OrdType, OrderQty, Price
- TimeInForce варианты
- Account и участники
- Дополнительные поля (StopPx, ExpireDate и др.)

### 5.3 ExecutionReport (8)
- Назначение и важность
- ExecType - типы отчётов
  - New, PartialFill, Fill
  - Canceled, Replaced, Rejected
  - PendingNew, PendingCancel, PendingReplace
- OrdStatus - статусы заявки
- Cumulative vs Last quantities
- Комиссии и сборы

### 5.4 OrderCancelRequest (F)
- Структура запроса на отмену
- OrigClOrdID связь
- Причины отмены
- OrderCancelReject (9)

### 5.5 OrderCancelReplaceRequest (G)
- Модификация заявки
- Какие поля можно менять
- Atomic replace vs cancel+new
- OrderCancelReject для replace

### 5.6 OrderStatusRequest (H)
- Запрос статуса заявки
- Массовый запрос статусов
- OrderMassStatusRequest (AF)

### 5.7 Сложные типы заявок
- Bracket orders
- OCO (One-Cancels-Other)
- Conditional orders
- Algorithmic order parameters

### 5.8 FIX 5.0 и Parties component
- Идентификация участников
- Repeating group Parties
- PartyID, PartyIDSource, PartyRole

## Практические задания
1. Создание структуры NewOrderSingle на Rust
2. Парсинг ExecutionReport
3. State machine для заявки
4. Order книга (простая реализация)
5. Cancel/Replace логика

## Код для главы
```rust
pub struct NewOrderSingle {
    cl_ord_id: String,
    symbol: String,
    side: Side,
    order_qty: Decimal,
    ord_type: OrdType,
    price: Option<Decimal>,
    time_in_force: TimeInForce,
    account: Option<String>,
}

pub struct ExecutionReport {
    order_id: String,
    exec_id: String,
    exec_type: ExecType,
    ord_status: OrdStatus,
    symbol: String,
    side: Side,
    leaves_qty: Decimal,
    cum_qty: Decimal,
    avg_px: Decimal,
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать и отправлять заявки
- Обрабатывать ExecutionReport всех типов
- Реализовывать отмену и модификацию заявок
- Отслеживать состояние заявок
- Понимать различные типы заявок
