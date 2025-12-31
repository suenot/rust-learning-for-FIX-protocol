# Глава 3: Типы данных и теги FIX

## Цель главы
Дать исчерпывающее понимание системы типов данных FIX и наиболее важных тегов для трейдинга.

## Темы для освещения

### 3.1 Базовые типы данных
- int - целые числа
- Length - длина
- TagNum - номер тега
- SeqNum - порядковый номер
- NumInGroup - количество в группе
- DayOfMonth - день месяца

### 3.2 Строковые типы
- char - одиночный символ
- String - строка
- MultipleCharValue - множественные значения
- MultipleStringValue
- Country, Currency, Exchange - коды
- Language - код языка

### 3.3 Числовые типы
- float - число с плавающей точкой
- Qty - количество
- Price - цена
- PriceOffset - смещение цены
- Amt - сумма
- Percentage - процент

### 3.4 Временные типы
- UTCTimestamp - полная временная метка UTC
- UTCTimeOnly - только время UTC
- UTCDateOnly - только дата UTC
- LocalMktDate - локальная дата рынка
- LocalMktTime - локальное время рынка
- TZTimeOnly, TZTimestamp - с часовым поясом
- MonthYear - месяц и год

### 3.5 Бинарные типы
- data - бинарные данные
- XMLData - XML данные
- Связь Length и Data полей

### 3.6 Основные теги по категориям

#### Идентификаторы
- ClOrdID (11) - идентификатор заявки клиента
- OrderID (37) - идентификатор заявки биржи
- ExecID (17) - идентификатор исполнения
- Symbol (55) - тикер инструмента
- SecurityID (48) - идентификатор ценной бумаги

#### Цены и объёмы
- Price (44) - цена
- StopPx (99) - стоп-цена
- OrderQty (38) - количество
- CumQty (14) - исполненное количество
- LeavesQty (151) - остаток
- AvgPx (6) - средняя цена

#### Стороны и типы
- Side (54) - сторона (Buy/Sell)
- OrdType (40) - тип заявки
- TimeInForce (59) - время действия
- ExecType (150) - тип исполнения
- OrdStatus (39) - статус заявки

### 3.7 FIX Dictionary и Data Dictionary
- Структура FIX Dictionary
- XML формат описания
- Валидация по словарю
- Кастомные теги (5000+)

## Практические задания
1. Создание Rust enum для OrdType, Side, TimeInForce
2. Реализация парсера типов данных
3. Сериализация/десериализация временных меток
4. Работа с FIX Dictionary XML

## Код для главы
```rust
#[derive(Debug, Clone, Copy)]
pub enum Side {
    Buy = 1,
    Sell = 2,
    BuyMinus = 3,
    SellPlus = 4,
    SellShort = 5,
    SellShortExempt = 6,
}

#[derive(Debug, Clone, Copy)]
pub enum OrdType {
    Market = 1,
    Limit = 2,
    Stop = 3,
    StopLimit = 4,
    // ...
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Знать все базовые типы данных FIX
- Понимать семантику основных тегов
- Уметь работать с FIX Dictionary
- Реализовывать типобезопасные структуры на Rust
