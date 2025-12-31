# Глава 10: Reject — обработка ошибок сессионного уровня

## Цель главы
Научиться обрабатывать и генерировать Reject сообщения.

## Темы для освещения

### 10.1 Session Reject (MsgType=3)
```
8=FIX.4.4|9=100|35=3|49=SERVER|56=CLIENT|34=5|52=20231215-10:45:00.000|45=3|373=1|58=Required tag missing|10=XXX|
```

| Tag | Название | Описание |
|-----|----------|----------|
| 45 | RefSeqNum | Sequence number отклонённого сообщения |
| 371 | RefTagID | Тег, вызвавший ошибку |
| 372 | RefMsgType | Тип отклонённого сообщения |
| 373 | SessionRejectReason | Код причины |
| 58 | Text | Описание ошибки |

### 10.2 SessionRejectReason коды (Tag 373)
| Код | Описание |
|-----|----------|
| 0 | Invalid tag number |
| 1 | Required tag missing |
| 2 | Tag not defined for this message type |
| 3 | Undefined tag |
| 4 | Tag specified without value |
| 5 | Value is incorrect (out of range) |
| 6 | Incorrect data format |
| 7 | Decryption problem |
| 8 | Signature problem |
| 9 | CompID problem |
| 10 | SendingTime accuracy problem |
| 11 | Invalid MsgType |
| 99 | Other |

### 10.3 Когда отправлять Reject
- Неизвестный тег
- Отсутствует обязательное поле
- Неверный формат значения
- Неверный тип сообщения
- Проблемы с sequence number

### 10.4 Обработка полученного Reject
1. Залогировать ошибку
2. Проанализировать RefSeqNum и RefTagID
3. Исправить проблему
4. Продолжить работу (не переотправлять сообщение)

### 10.5 Reject vs Business Reject
- **Session Reject (3)** — ошибки протокола
- **Business Reject (j)** — бизнес-ошибки
- **OrderCancelReject (9)** — отклонение отмены

### 10.6 Валидация входящих сообщений
```rust
fn validate_message(msg: &FixMessage) -> Result<(), RejectInfo> {
    // 1. Проверить обязательные поля Header
    // 2. Проверить MsgType
    // 3. Проверить формат полей
    // 4. Проверить обязательные поля Body
}
```

## Практические задания
1. Реализовать генератор Reject сообщений
2. Реализовать валидатор сообщений
3. Обработать разные типы ошибок
4. Тестировать с невалидными сообщениями
5. Логирование Reject с контекстом

## Код для главы
```rust
#[derive(Debug, Clone)]
pub struct RejectInfo {
    pub ref_seq_num: u64,
    pub ref_tag_id: Option<u32>,
    pub ref_msg_type: Option<String>,
    pub reason: SessionRejectReason,
    pub text: String,
}

#[derive(Debug, Clone, Copy)]
#[repr(u8)]
pub enum SessionRejectReason {
    InvalidTagNumber = 0,
    RequiredTagMissing = 1,
    TagNotDefinedForThisMessage = 2,
    UndefinedTag = 3,
    TagWithoutValue = 4,
    IncorrectValue = 5,
    IncorrectDataFormat = 6,
    DecryptionProblem = 7,
    SignatureProblem = 8,
    CompIdProblem = 9,
    SendingTimeAccuracy = 10,
    InvalidMsgType = 11,
    Other = 99,
}

pub struct MessageValidator {
    dictionary: FixDictionary,
}

impl MessageValidator {
    pub fn validate(&self, msg: &FixMessage) -> Result<(), RejectInfo> {
        // Проверяем обязательные поля заголовка
        self.validate_header(msg)?;

        // Проверяем тип сообщения
        let msg_type = msg.get_field(35)
            .ok_or_else(|| RejectInfo {
                ref_seq_num: msg.seq_num(),
                ref_tag_id: Some(35),
                ref_msg_type: None,
                reason: SessionRejectReason::RequiredTagMissing,
                text: "MsgType (35) is required".to_string(),
            })?;

        // Проверяем поля согласно словарю
        self.validate_body(msg, &msg_type)?;

        Ok(())
    }

    fn validate_header(&self, msg: &FixMessage) -> Result<(), RejectInfo> {
        let required = [8, 9, 35, 49, 56, 34, 52];
        for tag in required {
            if msg.get_field(tag).is_none() {
                return Err(RejectInfo {
                    ref_seq_num: msg.seq_num(),
                    ref_tag_id: Some(tag),
                    ref_msg_type: msg.get_field(35).map(|s| s.to_string()),
                    reason: SessionRejectReason::RequiredTagMissing,
                    text: format!("Required tag {} missing in header", tag),
                });
            }
        }
        Ok(())
    }
}

pub fn build_reject(info: &RejectInfo, seq_num: u64) -> String {
    let mut fields = vec![
        format!("35=3"),
        format!("45={}", info.ref_seq_num),
        format!("373={}", info.reason as u8),
        format!("58={}", info.text),
    ];

    if let Some(tag) = info.ref_tag_id {
        fields.push(format!("371={}", tag));
    }
    if let Some(ref msg_type) = info.ref_msg_type {
        fields.push(format!("372={}", msg_type));
    }

    // Добавить header и trailer
    build_message(&fields, seq_num)
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать причины Reject
- Генерировать Reject сообщения
- Валидировать входящие сообщения
- Обрабатывать полученные Reject
- Различать типы отклонений
