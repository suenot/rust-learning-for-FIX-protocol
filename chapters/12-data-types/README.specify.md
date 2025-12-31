# Глава 12: Типы данных FIX

## Цель главы
Освоить систему типов данных FIX и их представление в Rust.

## Темы для освещения

### 12.1 Базовые типы

| Тип FIX | Описание | Rust тип |
|---------|----------|----------|
| int | Целое число | i64 |
| Length | Длина | usize |
| TagNum | Номер тега | u32 |
| SeqNum | Sequence number | u64 |
| NumInGroup | Кол-во в группе | u32 |
| char | Один символ | char |
| Boolean | Y или N | bool |

### 12.2 Строковые типы

| Тип FIX | Описание | Пример |
|---------|----------|--------|
| String | Любая строка | "Hello" |
| Currency | Код валюты (ISO 4217) | "USD", "BTC" |
| Exchange | Код биржи (MIC) | "XNAS", "BINANCE" |
| Country | Код страны (ISO 3166) | "US", "RU" |

### 12.3 Числовые типы

| Тип FIX | Описание | Rust тип | Пример |
|---------|----------|----------|--------|
| float | Десятичное число | Decimal | 123.45 |
| Price | Цена | Decimal | 42150.50 |
| Qty | Количество | Decimal | 1.5 |
| Amt | Сумма денег | Decimal | 63225.75 |
| Percentage | Процент | Decimal | 0.05 |
| PriceOffset | Смещение цены | Decimal | -100.00 |

### 12.4 Временные типы

| Тип FIX | Формат | Пример |
|---------|--------|--------|
| UTCTimestamp | YYYYMMDD-HH:MM:SS.sss | 20231215-10:30:00.123 |
| UTCTimeOnly | HH:MM:SS.sss | 10:30:00.123 |
| UTCDateOnly | YYYYMMDD | 20231215 |
| LocalMktDate | YYYYMMDD | 20231215 |
| MonthYear | YYYYMM[DD][w] | 202312 |

### 12.5 Специальные типы

| Тип FIX | Описание |
|---------|----------|
| data | Бинарные данные (с Length полем) |
| XMLData | XML данные |
| MultipleCharValue | Несколько символов через пробел |
| MultipleStringValue | Несколько строк через пробел |

### 12.6 Rust типы для FIX

```rust
use rust_decimal::Decimal;
use chrono::{DateTime, Utc, NaiveDate, NaiveTime};

pub enum FixValue {
    Int(i64),
    Float(Decimal),
    Char(char),
    String(String),
    Boolean(bool),
    Timestamp(DateTime<Utc>),
    Date(NaiveDate),
    Time(NaiveTime),
    Data(Vec<u8>),
}
```

### 12.7 Парсинг временных типов
```rust
// UTCTimestamp: 20231215-10:30:00.123
fn parse_timestamp(s: &str) -> Result<DateTime<Utc>, ParseError> {
    // Форматы:
    // YYYYMMDD-HH:MM:SS
    // YYYYMMDD-HH:MM:SS.sss
    // YYYYMMDD-HH:MM:SS.ssssss
}
```

### 12.8 Precision для Price и Qty
- Крипто: обычно 8 знаков после запятой
- Используем `rust_decimal` для точности
- Избегаем f64 для финансовых расчётов!

## Практические задания
1. Реализовать FixValue enum
2. Парсить все базовые типы
3. Сериализовать типы обратно в строку
4. Тестировать граничные случаи
5. Бенчмарк парсинга Decimal

## Код для главы
```rust
use rust_decimal::Decimal;
use chrono::{DateTime, Utc, NaiveDate, NaiveTime, TimeZone};
use std::str::FromStr;

#[derive(Debug, Clone, PartialEq)]
pub enum FixValue {
    Int(i64),
    Float(Decimal),
    Char(char),
    String(String),
    Boolean(bool),
    Timestamp(DateTime<Utc>),
    Date(NaiveDate),
    Time(NaiveTime),
    Data(Vec<u8>),
}

impl FixValue {
    pub fn parse_int(s: &str) -> Result<Self, ParseError> {
        Ok(FixValue::Int(s.parse()?))
    }

    pub fn parse_decimal(s: &str) -> Result<Self, ParseError> {
        Ok(FixValue::Float(Decimal::from_str(s)?))
    }

    pub fn parse_bool(s: &str) -> Result<Self, ParseError> {
        match s {
            "Y" => Ok(FixValue::Boolean(true)),
            "N" => Ok(FixValue::Boolean(false)),
            _ => Err(ParseError::InvalidBoolean),
        }
    }

    pub fn parse_timestamp(s: &str) -> Result<Self, ParseError> {
        // Поддерживаем разные форматы
        let formats = [
            "%Y%m%d-%H:%M:%S%.3f",
            "%Y%m%d-%H:%M:%S%.6f",
            "%Y%m%d-%H:%M:%S",
        ];

        for fmt in formats {
            if let Ok(dt) = DateTime::parse_from_str(
                &format!("{}+00:00", s),
                &format!("{}%:z", fmt)
            ) {
                return Ok(FixValue::Timestamp(dt.with_timezone(&Utc)));
            }
        }

        Err(ParseError::InvalidTimestamp)
    }

    pub fn to_fix_string(&self) -> String {
        match self {
            FixValue::Int(v) => v.to_string(),
            FixValue::Float(v) => v.to_string(),
            FixValue::Char(c) => c.to_string(),
            FixValue::String(s) => s.clone(),
            FixValue::Boolean(b) => if *b { "Y" } else { "N" }.to_string(),
            FixValue::Timestamp(dt) => dt.format("%Y%m%d-%H:%M:%S%.3f").to_string(),
            FixValue::Date(d) => d.format("%Y%m%d").to_string(),
            FixValue::Time(t) => t.format("%H:%M:%S%.3f").to_string(),
            FixValue::Data(d) => base64::encode(d),
        }
    }
}

// Типы-обёртки для семантики
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Price(pub Decimal);

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Qty(pub Decimal);

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SeqNum(pub u64);

impl Price {
    pub fn new(value: &str) -> Result<Self, ParseError> {
        Ok(Price(Decimal::from_str(value)?))
    }
}

impl Qty {
    pub fn new(value: &str) -> Result<Self, ParseError> {
        Ok(Qty(Decimal::from_str(value)?))
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Знать все типы данных FIX
- Парсить и сериализовать значения
- Использовать правильные Rust типы
- Избегать потери точности в числах
