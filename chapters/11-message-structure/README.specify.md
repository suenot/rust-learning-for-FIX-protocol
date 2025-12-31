# Глава 11: Структура сообщения — Header, Body, Trailer

## Цель главы
Глубокое понимание структуры FIX сообщения для правильной реализации парсера.

## Темы для освещения

### 11.1 Общая структура
```
┌──────────────────────────────────────────────────────────────┐
│                        FIX Message                            │
├────────────────┬─────────────────────────┬───────────────────┤
│     Header     │          Body           │      Trailer      │
├────────────────┼─────────────────────────┼───────────────────┤
│ 8=FIX.4.4      │ (зависит от MsgType)    │ 10=XXX            │
│ 9=XXX          │                         │                   │
│ 35=X           │                         │                   │
│ 49=SENDER      │                         │                   │
│ 56=TARGET      │                         │                   │
│ 34=X           │                         │                   │
│ 52=TIMESTAMP   │                         │                   │
└────────────────┴─────────────────────────┴───────────────────┘
```

### 11.2 Header — подробно
| Tag | Название | Обязательный | Описание |
|-----|----------|--------------|----------|
| 8 | BeginString | Да | Всегда первый, версия FIX |
| 9 | BodyLength | Да | Всегда второй, длина тела |
| 35 | MsgType | Да | Тип сообщения |
| 49 | SenderCompID | Да | Отправитель |
| 56 | TargetCompID | Да | Получатель |
| 34 | MsgSeqNum | Да | Sequence number |
| 52 | SendingTime | Да | Время отправки UTC |
| 43 | PossDupFlag | Нет | Повторная отправка |
| 97 | PossResend | Нет | Возможная пересылка |
| 122 | OrigSendingTime | Условно | Оригинальное время (если PossDup) |
| 115 | OnBehalfOfCompID | Нет | От имени кого |
| 128 | DeliverToCompID | Нет | Конечный получатель |

### 11.3 Body — зависит от MsgType
Примеры:

**Logon (A)**
```
98=0|108=30|141=Y|
```

**NewOrderSingle (D)**
```
11=ORD001|55=BTCUSDT|54=1|38=1.5|40=2|44=42000|59=0|60=20231215-10:00:00|
```

**ExecutionReport (8)**
```
37=EXE001|11=ORD001|17=FILL001|150=F|39=2|55=BTCUSDT|54=1|38=1.5|32=1.5|31=42050|14=1.5|6=42050|
```

### 11.4 Trailer
| Tag | Название | Описание |
|-----|----------|----------|
| 10 | CheckSum | Всегда последний, 3 цифры |

### 11.5 Порядок полей
- Header: 8 → 9 → 35 → остальные
- Body: любой порядок (кроме групп)
- Trailer: 10 всегда последний
- В группах: порядок фиксированный!

### 11.6 Версии FIX и различия Header
- FIX 4.0-4.4: `8=FIX.4.X`
- FIX 5.0+: `8=FIXT.1.1` + отдельно версия приложения
- FIXT разделяет transport и application layer

## Практические задания
1. Написать структуру FixMessage
2. Реализовать Header struct
3. Реализовать извлечение Body
4. Тестировать разные типы сообщений
5. Валидировать порядок полей

## Код для главы
```rust
use std::collections::HashMap;

#[derive(Debug, Clone)]
pub struct FixMessage {
    raw: String,
    header: Header,
    body: Vec<Field>,
    checksum: String,
}

#[derive(Debug, Clone)]
pub struct Header {
    pub begin_string: String,      // 8
    pub body_length: usize,        // 9
    pub msg_type: String,          // 35
    pub sender_comp_id: String,    // 49
    pub target_comp_id: String,    // 56
    pub msg_seq_num: u64,          // 34
    pub sending_time: String,      // 52
    pub poss_dup_flag: bool,       // 43
    pub poss_resend: bool,         // 97
    pub orig_sending_time: Option<String>,  // 122
}

#[derive(Debug, Clone)]
pub struct Field {
    pub tag: u32,
    pub value: String,
}

impl FixMessage {
    pub fn parse(raw: &str) -> Result<Self, ParseError> {
        let fields = Self::parse_fields(raw)?;

        let header = Self::parse_header(&fields)?;
        let body = Self::extract_body(&fields);
        let checksum = Self::extract_checksum(&fields)?;

        Ok(Self {
            raw: raw.to_string(),
            header,
            body,
            checksum,
        })
    }

    fn parse_fields(raw: &str) -> Result<Vec<Field>, ParseError> {
        raw.split('\x01')
            .filter(|s| !s.is_empty())
            .map(|pair| {
                let mut parts = pair.splitn(2, '=');
                let tag = parts.next()
                    .ok_or(ParseError::InvalidFormat)?
                    .parse::<u32>()
                    .map_err(|_| ParseError::InvalidTag)?;
                let value = parts.next()
                    .ok_or(ParseError::InvalidFormat)?
                    .to_string();
                Ok(Field { tag, value })
            })
            .collect()
    }

    pub fn get_field(&self, tag: u32) -> Option<&str> {
        // Сначала в header
        match tag {
            8 => Some(&self.header.begin_string),
            35 => Some(&self.header.msg_type),
            49 => Some(&self.header.sender_comp_id),
            56 => Some(&self.header.target_comp_id),
            52 => Some(&self.header.sending_time),
            _ => self.body.iter()
                .find(|f| f.tag == tag)
                .map(|f| f.value.as_str())
        }
    }

    pub fn msg_type(&self) -> &str {
        &self.header.msg_type
    }

    pub fn seq_num(&self) -> u64 {
        self.header.msg_seq_num
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Знать все поля Header
- Понимать структуру Body для разных типов
- Понимать правила порядка полей
- Парсить сообщения в структуры Rust
