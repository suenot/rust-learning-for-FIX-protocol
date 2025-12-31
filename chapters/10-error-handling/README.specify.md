# Глава 10: Обработка ошибок и восстановление сессии

## Цель главы
Научить правильно обрабатывать ошибки и восстанавливать FIX сессии после сбоев.

## Темы для освещения

### 10.1 Типы ошибок в FIX
- Session-level ошибки
- Application-level ошибки
- Network ошибки
- Validation ошибки
- Business logic ошибки

### 10.2 Session Reject (3)
- SessionRejectReason коды
  - Invalid tag number (0)
  - Required tag missing (1)
  - Tag not defined (2)
  - Undefined tag (3)
  - Tag specified without value (4)
  - Incorrect value (5)
  - Incorrect data format (6)
  - Decryption problem (7)
  - Signature problem (8)
  - CompID problem (9)
  - SendingTime accuracy (10)
  - Invalid MsgType (11)
- Генерация Reject
- Обработка входящих Reject

### 10.3 Business Message Reject (j)
- BusinessRejectReason коды
- Отличие от Session Reject
- Когда использовать

### 10.4 Sequence Number Recovery
- Gap detection алгоритм
- ResendRequest (2) генерация
- SequenceReset-GapFill (4)
- SequenceReset-Reset (4)
- PossDupFlag обработка

### 10.5 Message Store
- Persistence сообщений
- File-based store
- Database store
- In-memory с persistence
- Replay capability

### 10.6 Network Errors
- Connection timeout
- Read/Write timeout
- Connection reset
- Reconnection стратегии
- Exponential backoff

### 10.7 Graceful Degradation
- Circuit breaker pattern
- Fallback mechanisms
- Partial functionality
- User notification

### 10.8 Rust Error Handling
- thiserror для определения ошибок
- anyhow для propagation
- Error context
- Recovery strategies

### 10.9 Monitoring и Alerting
- Error metrics
- Alert thresholds
- PagerDuty/OpsGenie integration
- Runbooks

## Практические задания
1. Реализация типов ошибок с thiserror
2. Session Reject генератор
3. Gap recovery механизм
4. Message store с persistence
5. Reconnection с backoff

## Код для главы
```rust
#[derive(Debug, thiserror::Error)]
pub enum FixError {
    #[error("Session error: {reason}")]
    Session { reason: SessionRejectReason, ref_tag: Option<u32> },

    #[error("Business error: {reason}")]
    Business { reason: BusinessRejectReason, ref_msg_type: String },

    #[error("Network error: {0}")]
    Network(#[from] std::io::Error),

    #[error("Validation error: {0}")]
    Validation(String),

    #[error("Sequence gap detected: expected {expected}, got {received}")]
    SequenceGap { expected: u64, received: u64 },
}

pub struct MessageStore {
    messages: HashMap<u64, StoredMessage>,
    persistence: Box<dyn MessagePersistence>,
}

impl MessageStore {
    pub fn store(&mut self, seq_num: u64, msg: &FixMessage) -> Result<(), FixError>;
    pub fn retrieve(&self, seq_num: u64) -> Option<&StoredMessage>;
    pub fn retrieve_range(&self, begin: u64, end: u64) -> Vec<&StoredMessage>;
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Классифицировать типы ошибок FIX
- Генерировать и обрабатывать Reject сообщения
- Реализовывать gap recovery
- Создавать persistent message store
- Обрабатывать сетевые ошибки
- Применять паттерны отказоустойчивости
