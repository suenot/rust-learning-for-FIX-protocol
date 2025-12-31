# Глава 6: Logon и Logout — установление и завершение сессии

## Цель главы
Реализовать полный цикл установления и завершения FIX сессии.

## Темы для освещения

### 6.1 Сообщение Logon (MsgType=A)
```
8=FIX.4.4|9=84|35=A|49=CLIENT|56=SERVER|34=1|52=20231215-10:30:00.000|98=0|108=30|141=Y|10=XXX|
```

#### Обязательные поля Logon
| Tag | Название | Описание |
|-----|----------|----------|
| 98 | EncryptMethod | Метод шифрования (0=None) |
| 108 | HeartBtInt | Интервал heartbeat в секундах |

#### Опциональные поля
| Tag | Название | Описание |
|-----|----------|----------|
| 141 | ResetSeqNumFlag | Сбросить sequence numbers |
| 553 | Username | Логин |
| 554 | Password | Пароль |

### 6.2 Процедура Logon
```
Client                          Server
   │                               │
   │─────── Logon (A) ────────────►│
   │                               │
   │◄─────── Logon (A) ────────────│
   │                               │
   │        Session Active         │
```

### 6.3 Ошибки при Logon
- Неверные credentials → Logout с причиной
- Неверный SenderCompID → Reject
- Сессия уже активна → Logout

### 6.4 Сообщение Logout (MsgType=5)
```
8=FIX.4.4|9=60|35=5|49=CLIENT|56=SERVER|34=10|52=20231215-11:30:00.000|58=Normal disconnect|10=XXX|
```

#### Поля Logout
| Tag | Название | Описание |
|-----|----------|----------|
| 58 | Text | Причина logout (опционально) |

### 6.5 Процедура Logout
```
Client                          Server
   │                               │
   │─────── Logout (5) ───────────►│
   │                               │
   │◄─────── Logout (5) ───────────│
   │                               │
   │       TCP Disconnect          │
```

### 6.6 ResetSeqNumFlag (Tag 141)
- `141=Y` — сбросить sequence numbers в 1
- Используется при первом подключении дня
- Или после проблем с синхронизацией

## Практические задания
1. Сформировать Logon сообщение вручную
2. Реализовать построитель Logon на Rust
3. Реализовать обработчик ответа Logon
4. Реализовать Logout с graceful disconnect
5. Обработать ошибки Logon

## Код для главы
```rust
use chrono::Utc;

pub struct LogonBuilder {
    sender_comp_id: String,
    target_comp_id: String,
    heartbeat_interval: u32,
    reset_seq_num: bool,
    username: Option<String>,
    password: Option<String>,
}

impl LogonBuilder {
    pub fn new(sender: &str, target: &str) -> Self {
        Self {
            sender_comp_id: sender.to_string(),
            target_comp_id: target.to_string(),
            heartbeat_interval: 30,
            reset_seq_num: false,
            username: None,
            password: None,
        }
    }

    pub fn heartbeat_interval(mut self, interval: u32) -> Self {
        self.heartbeat_interval = interval;
        self
    }

    pub fn reset_seq_num(mut self, reset: bool) -> Self {
        self.reset_seq_num = reset;
        self
    }

    pub fn credentials(mut self, user: &str, pass: &str) -> Self {
        self.username = Some(user.to_string());
        self.password = Some(pass.to_string());
        self
    }

    pub fn build(&self, seq_num: u64) -> String {
        let mut body = format!(
            "35=A\x0149={}\x0156={}\x0134={}\x0152={}\x0198=0\x01108={}\x01",
            self.sender_comp_id,
            self.target_comp_id,
            seq_num,
            Utc::now().format("%Y%m%d-%H:%M:%S%.3f"),
            self.heartbeat_interval
        );

        if self.reset_seq_num {
            body.push_str("141=Y\x01");
        }

        if let Some(ref user) = self.username {
            body.push_str(&format!("553={}\x01", user));
        }
        if let Some(ref pass) = self.password {
            body.push_str(&format!("554={}\x01", pass));
        }

        wrap_message("FIX.4.4", &body)
    }
}

fn wrap_message(version: &str, body: &str) -> String {
    let body_length = body.len();
    let header = format!("8={}\x019={}\x01", version, body_length);
    let without_checksum = format!("{}{}", header, body);
    let checksum = calculate_checksum(without_checksum.as_bytes());
    format!("{}10={}\x01", without_checksum, checksum)
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Формировать Logon/Logout сообщения
- Обрабатывать ответы
- Управлять ResetSeqNumFlag
- Обрабатывать ошибки аутентификации
