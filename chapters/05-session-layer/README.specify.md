# Глава 5: Сессионный уровень FIX

## Цель главы
Понять сессионный уровень FIX протокола — основу надёжной доставки сообщений.

## Темы для освещения

### 5.1 Два уровня FIX
```
┌────────────────────────────────┐
│   Application Layer            │  ← Бизнес-логика (ордера, данные)
├────────────────────────────────┤
│   Session Layer                │  ← Надёжная доставка
├────────────────────────────────┤
│   TCP/IP                       │
└────────────────────────────────┘
```

### 5.2 Функции сессионного уровня
- Установление соединения (Logon)
- Поддержание соединения (Heartbeat)
- Гарантия доставки (Sequence Numbers)
- Восстановление после сбоев (ResendRequest)
- Корректное завершение (Logout)

### 5.3 Идентификация сессии
```
Session ID = BeginString + SenderCompID + TargetCompID
```
- BeginString: FIX.4.4 (версия)
- SenderCompID: идентификатор отправителя
- TargetCompID: идентификатор получателя

### 5.4 Состояния сессии
```
     ┌──────────────┐
     │ Disconnected │
     └──────┬───────┘
            │ connect
            ▼
     ┌──────────────┐
     │ Logon Sent   │
     └──────┬───────┘
            │ Logon received
            ▼
     ┌──────────────┐
     │   Active     │◄────┐
     └──────┬───────┘     │ Heartbeat/Messages
            │             │
            └─────────────┘
            │ Logout
            ▼
     ┌──────────────┐
     │ Disconnected │
     └──────────────┘
```

### 5.5 Типы сообщений сессионного уровня
| MsgType | Название | Описание |
|---------|----------|----------|
| A | Logon | Установление сессии |
| 0 | Heartbeat | Проверка связи |
| 1 | TestRequest | Запрос heartbeat |
| 2 | ResendRequest | Запрос повторной отправки |
| 4 | SequenceReset | Сброс sequence number |
| 5 | Logout | Завершение сессии |
| 3 | Reject | Отклонение сообщения |

### 5.6 Инициатор vs Акцептор
- **Initiator** — клиент, инициирует подключение
- **Acceptor** — сервер, принимает подключения

## Практические задания
1. Нарисовать диаграмму состояний сессии
2. Реализовать enum SessionState на Rust
3. Реализовать state machine сессии
4. Тестировать переходы состояний

## Код для главы
```rust
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum SessionState {
    Disconnected,
    LogonSent,
    LogonReceived,
    Active,
    LogoutSent,
    Disconnecting,
}

pub struct Session {
    state: SessionState,
    sender_comp_id: String,
    target_comp_id: String,
    begin_string: String,
    incoming_seq_num: u64,
    outgoing_seq_num: u64,
}

impl Session {
    pub fn new(sender: &str, target: &str, version: &str) -> Self {
        Self {
            state: SessionState::Disconnected,
            sender_comp_id: sender.to_string(),
            target_comp_id: target.to_string(),
            begin_string: version.to_string(),
            incoming_seq_num: 1,
            outgoing_seq_num: 1,
        }
    }

    pub fn session_id(&self) -> String {
        format!("{}:{}->{}",
            self.begin_string,
            self.sender_comp_id,
            self.target_comp_id
        )
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать роль сессионного уровня
- Знать все типы сессионных сообщений
- Реализовывать state machine сессии
- Различать Initiator и Acceptor
