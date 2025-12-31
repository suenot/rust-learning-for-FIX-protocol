# Глава 4: Сессионный уровень протокола

## Цель главы
Объяснить механизмы управления FIX сессией, гарантии доставки сообщений и обработку сетевых проблем.

## Темы для освещения

### 4.1 Концепция FIX сессии
- Определение сессии
- Идентификация сессии (SenderCompID + TargetCompID + BeginString)
- Состояния сессии
- Время жизни сессии

### 4.2 Установление соединения (Logon)
- Сообщение Logon (A)
- Обязательные поля Logon
- Аутентификация (Username/Password)
- ResetSeqNumFlag
- HeartBtInt - интервал heartbeat
- Ответ на Logon

### 4.3 Поддержание соединения
- Heartbeat (0) сообщения
- TestRequest (1) для проверки связи
- Механизм таймаутов
- Обнаружение разрыва соединения

### 4.4 Завершение соединения (Logout)
- Сообщение Logout (5)
- Graceful disconnect
- Причины logout (Text поле)
- Принудительное отключение

### 4.5 Порядковые номера (Sequence Numbers)
- MsgSeqNum (34)
- Incoming и Outgoing sequence numbers
- Gap detection
- Sequence number файлы

### 4.6 Восстановление сообщений (Message Recovery)
- ResendRequest (2)
- SequenceReset (4)
- Gap Fill vs Reset
- PossDupFlag (43)
- PossResend (97)

### 4.7 Reject сообщения
- Session-level Reject (3)
- Коды ошибок SessionRejectReason (373)
- Обработка reject
- Логирование и мониторинг

### 4.8 State Machine сессии
- Диаграмма состояний
- Переходы между состояниями
- Обработка ошибок в каждом состоянии

## Практические задания
1. Реализация Logon/Logout на Rust
2. Heartbeat механизм с таймерами
3. State machine для FIX сессии
4. ResendRequest обработка
5. Sequence number persistence

## Код для главы
```rust
pub enum SessionState {
    Disconnected,
    LogonSent,
    LogonReceived,
    Active,
    LogoutSent,
    LogoutReceived,
}

pub struct Session {
    state: SessionState,
    incoming_seq_num: u64,
    outgoing_seq_num: u64,
    heartbeat_interval: Duration,
    last_received: Instant,
    last_sent: Instant,
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать полный жизненный цикл FIX сессии
- Реализовывать логику Logon/Logout
- Обрабатывать Heartbeat и TestRequest
- Восстанавливать пропущенные сообщения
- Управлять sequence numbers
