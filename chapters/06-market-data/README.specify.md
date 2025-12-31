# Глава 6: Market Data сообщения

## Цель главы
Научить получать и обрабатывать рыночные данные через FIX протокол.

## Темы для освещения

### 6.1 Обзор Market Data в FIX
- Различие между Order flow и Market Data
- Snapshot vs Incremental updates
- Full book vs Top of Book
- Aggregated vs Order-by-order

### 6.2 MarketDataRequest (V)
- Структура запроса
- MDReqID - идентификатор подписки
- SubscriptionRequestType (263)
  - Snapshot (0)
  - Subscribe (1)
  - Unsubscribe (2)
- MarketDepth (264)
- MDUpdateType (265) - Full/Incremental
- Список инструментов
- Список типов данных (MDEntryType)

### 6.3 MDEntryType - типы данных
- Bid (0), Offer (1)
- Trade (2)
- Index Value (3)
- Opening/Closing Price (4/5)
- Settlement Price (6)
- Trading Session High/Low (7/8)
- Volume (B), Open Interest (C)
- Imbalance (A)

### 6.4 MarketDataSnapshotFullRefresh (W)
- Полный снимок книги заявок
- MDReqID связь с запросом
- Группа MDEntries
- MDEntryPx, MDEntrySize
- MDEntryDate, MDEntryTime

### 6.5 MarketDataIncrementalRefresh (X)
- Инкрементальные обновления
- MDUpdateAction (279)
  - New (0), Change (1), Delete (2)
- Оптимизация трафика
- Обработка пропущенных обновлений

### 6.6 MarketDataRequestReject (Y)
- Причины отклонения
- MDReqRejReason коды
- Обработка ошибок

### 6.7 SecurityList и SecurityDefinition
- SecurityListRequest (x)
- SecurityList (y)
- SecurityDefinitionRequest (c)
- SecurityDefinition (d)
- Получение списка инструментов

### 6.8 Построение Order Book
- Level 1 (Top of Book)
- Level 2 (Aggregated)
- Level 3 (Full order book)
- Обновление книги по инкрементам
- BBO (Best Bid/Offer) расчёт

### 6.9 Trade Tape
- Лента сделок
- Агрегация trades
- VWAP расчёт

## Практические задания
1. Подписка на Market Data
2. Построение Order Book из снапшотов
3. Обновление книги инкрементами
4. Расчёт BBO и spread
5. Визуализация глубины рынка

## Код для главы
```rust
pub struct OrderBook {
    symbol: String,
    bids: BTreeMap<Decimal, Decimal>,  // price -> size
    asks: BTreeMap<Decimal, Decimal>,
    last_update: DateTime<Utc>,
}

impl OrderBook {
    pub fn apply_snapshot(&mut self, entries: Vec<MDEntry>);
    pub fn apply_increment(&mut self, action: MDUpdateAction, entry: MDEntry);
    pub fn best_bid(&self) -> Option<(Decimal, Decimal)>;
    pub fn best_ask(&self) -> Option<(Decimal, Decimal)>;
    pub fn spread(&self) -> Option<Decimal>;
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Подписываться на рыночные данные
- Обрабатывать snapshot и incremental обновления
- Строить и поддерживать Order Book
- Работать с различными типами рыночных данных
- Обрабатывать ошибки Market Data
