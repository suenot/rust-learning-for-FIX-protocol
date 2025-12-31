# Глава 17: Rust FIX Encoder — кодировщик сообщений

## Цель главы
Создать эффективный и удобный encoder для FIX сообщений.

## Темы для освещения

### 17.1 Требования к encoder
- Корректный порядок полей
- Автоматический расчёт BodyLength
- Автоматический расчёт CheckSum
- Builder pattern для удобства
- Типобезопасность

### 17.2 Структура encoder
```rust
FixMessageBuilder::new("D")      // MsgType
    .sender("CLIENT")
    .target("SERVER")
    .field(11, "ORD001")         // ClOrdID
    .field(55, "BTCUSDT")        // Symbol
    .field(54, Side::Buy)        // Side
    .build()
```

### 17.3 Порядок полей
1. Header поля (8, 9, 35, 49, 56, 34, 52, ...)
2. Body поля (в любом порядке)
3. Trailer (10)

### 17.4 Автоматические поля
- BodyLength (9) — вычисляется
- CheckSum (10) — вычисляется
- SendingTime (52) — текущее время
- MsgSeqNum (34) — из SequenceManager

### 17.5 Оптимизация
- Pre-allocated buffer
- Avoid string concatenation
- Reusable builder

## Практические задания
1. Реализовать базовый encoder
2. Добавить builder pattern
3. Реализовать типобезопасные методы
4. Добавить поддержку групп
5. Бенчмарк производительности

## Код для главы
```rust
use chrono::Utc;
use std::io::Write;

const SOH: u8 = 0x01;

pub struct FixMessageBuilder {
    version: String,
    msg_type: String,
    sender_comp_id: String,
    target_comp_id: String,
    seq_num: u64,
    fields: Vec<(u32, String)>,
    buffer: Vec<u8>,
}

impl FixMessageBuilder {
    pub fn new(msg_type: &str) -> Self {
        Self {
            version: "FIX.4.4".to_string(),
            msg_type: msg_type.to_string(),
            sender_comp_id: String::new(),
            target_comp_id: String::new(),
            seq_num: 0,
            fields: Vec::with_capacity(32),
            buffer: Vec::with_capacity(512),
        }
    }

    pub fn version(mut self, version: &str) -> Self {
        self.version = version.to_string();
        self
    }

    pub fn sender(mut self, sender: &str) -> Self {
        self.sender_comp_id = sender.to_string();
        self
    }

    pub fn target(mut self, target: &str) -> Self {
        self.target_comp_id = target.to_string();
        self
    }

    pub fn seq_num(mut self, seq: u64) -> Self {
        self.seq_num = seq;
        self
    }

    pub fn field<V: ToFixValue>(mut self, tag: u32, value: V) -> Self {
        self.fields.push((tag, value.to_fix_value()));
        self
    }

    pub fn field_if<V: ToFixValue>(self, tag: u32, value: Option<V>) -> Self {
        match value {
            Some(v) => self.field(tag, v),
            None => self,
        }
    }

    pub fn group<F>(mut self, count_tag: u32, items: &[F], builder_fn: fn(&F, GroupBuilder) -> GroupBuilder) -> Self
    where
        F: Sized,
    {
        self.fields.push((count_tag, items.len().to_string()));

        for item in items {
            let group_builder = GroupBuilder::new();
            let built = builder_fn(item, group_builder);
            self.fields.extend(built.fields);
        }

        self
    }

    pub fn build(mut self) -> Result<Vec<u8>, BuildError> {
        self.buffer.clear();

        // Формируем body (от 35 до 10)
        let mut body = Vec::with_capacity(256);

        // MsgType
        write!(body, "35={}\x01", self.msg_type)?;

        // Header fields
        write!(body, "49={}\x01", self.sender_comp_id)?;
        write!(body, "56={}\x01", self.target_comp_id)?;
        write!(body, "34={}\x01", self.seq_num)?;
        write!(body, "52={}\x01", Utc::now().format("%Y%m%d-%H:%M:%S%.3f"))?;

        // Body fields
        for (tag, value) in &self.fields {
            write!(body, "{}={}\x01", tag, value)?;
        }

        // Header
        write!(self.buffer, "8={}\x01", self.version)?;
        write!(self.buffer, "9={}\x01", body.len())?;

        // Body
        self.buffer.extend_from_slice(&body);

        // CheckSum
        let checksum = self.calculate_checksum();
        write!(self.buffer, "10={:03}\x01", checksum)?;

        Ok(std::mem::take(&mut self.buffer))
    }

    fn calculate_checksum(&self) -> u32 {
        self.buffer.iter().map(|&b| b as u32).sum::<u32>() % 256
    }
}

pub struct GroupBuilder {
    fields: Vec<(u32, String)>,
}

impl GroupBuilder {
    pub fn new() -> Self {
        Self { fields: Vec::new() }
    }

    pub fn field<V: ToFixValue>(mut self, tag: u32, value: V) -> Self {
        self.fields.push((tag, value.to_fix_value()));
        self
    }
}

// Trait для конвертации в FIX значения
pub trait ToFixValue {
    fn to_fix_value(&self) -> String;
}

impl ToFixValue for &str {
    fn to_fix_value(&self) -> String {
        self.to_string()
    }
}

impl ToFixValue for String {
    fn to_fix_value(&self) -> String {
        self.clone()
    }
}

impl ToFixValue for i64 {
    fn to_fix_value(&self) -> String {
        self.to_string()
    }
}

impl ToFixValue for Decimal {
    fn to_fix_value(&self) -> String {
        self.to_string()
    }
}

impl ToFixValue for Side {
    fn to_fix_value(&self) -> String {
        (*self as u8).to_string()
    }
}

impl ToFixValue for OrdType {
    fn to_fix_value(&self) -> String {
        (*self as u8).to_string()
    }
}

// Пример использования
pub fn build_new_order_single(
    cl_ord_id: &str,
    symbol: &str,
    side: Side,
    qty: Decimal,
    price: Option<Decimal>,
    ord_type: OrdType,
) -> Vec<u8> {
    FixMessageBuilder::new("D")
        .sender("CLIENT")
        .target("SERVER")
        .seq_num(1)
        .field(11, cl_ord_id)
        .field(55, symbol)
        .field(54, side)
        .field(38, qty)
        .field(40, ord_type)
        .field_if(44, price)
        .field(59, 0)  // TimeInForce::Day
        .field(60, Utc::now().format("%Y%m%d-%H:%M:%S%.3f").to_string())
        .build()
        .unwrap()
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать FIX сообщения программно
- Использовать builder pattern
- Автоматически вычислять служебные поля
- Работать с типобезопасными значениями
- Формировать группы
