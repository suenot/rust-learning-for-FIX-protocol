# Глава 9: Message Recovery — восстановление сообщений

## Цель главы
Реализовать механизм восстановления пропущенных сообщений.

## Темы для освещения

### 9.1 Когда нужно восстановление
- Обнаружен gap в sequence numbers
- Переподключение после разрыва
- Рестарт приложения

### 9.2 ResendRequest (MsgType=2)
```
8=FIX.4.4|9=70|35=2|49=CLIENT|56=SERVER|34=10|52=20231215-10:40:00.000|7=5|16=8|10=XXX|
```

| Tag | Название | Описание |
|-----|----------|----------|
| 7 | BeginSeqNo | Начальный номер |
| 16 | EndSeqNo | Конечный номер (0 = до конца) |

### 9.3 Ответ на ResendRequest
Сервер должен повторно отправить сообщения с 7 по 16.
Три варианта:
1. Отправить оригинальные сообщения с `PossDupFlag=Y`
2. Отправить SequenceReset-GapFill для admin сообщений
3. Отправить SequenceReset-Reset если нет сохранённых сообщений

### 9.4 SequenceReset (MsgType=4)
```
# GapFill mode (пропуск admin сообщений)
35=4|123=Y|36=15|

# Reset mode (полный сброс)
35=4|123=N|36=100|
```

| Tag | Название | Описание |
|-----|----------|----------|
| 123 | GapFillFlag | Y=GapFill, N=Reset |
| 36 | NewSeqNo | Новый sequence number |

### 9.5 PossDupFlag (Tag 43)
- `43=Y` — это повторная отправка
- Получатель должен проверить на дубликат
- Если уже обработано — игнорировать

### 9.6 Алгоритм восстановления
```
1. Обнаружен gap: ожидали 5, получили 10
2. Отправляем ResendRequest(7=5, 16=9)
3. Получаем сообщения 5-9 с PossDupFlag=Y
4. Или получаем SequenceReset-GapFill
5. Продолжаем нормальную работу
```

### 9.7 Message Store для Resend
- Сохранять все отправленные сообщения
- По session_id и seq_num
- Хранить минимум 1 день
- Эффективный поиск по диапазону

## Практические задания
1. Реализовать ResendRequest builder
2. Реализовать обработку ResendRequest
3. Реализовать SequenceReset-GapFill
4. Реализовать Message Store
5. Тестировать recovery сценарии

## Код для главы
```rust
pub struct MessageStore {
    messages: HashMap<u64, StoredMessage>,
    max_messages: usize,
}

pub struct StoredMessage {
    seq_num: u64,
    msg_type: String,
    raw_message: String,
    timestamp: DateTime<Utc>,
}

impl MessageStore {
    pub fn new(max_messages: usize) -> Self {
        Self {
            messages: HashMap::new(),
            max_messages,
        }
    }

    pub fn store(&mut self, seq_num: u64, msg_type: &str, raw: &str) {
        if self.messages.len() >= self.max_messages {
            // Удаляем самые старые
            if let Some(min_seq) = self.messages.keys().min().copied() {
                self.messages.remove(&min_seq);
            }
        }

        self.messages.insert(seq_num, StoredMessage {
            seq_num,
            msg_type: msg_type.to_string(),
            raw_message: raw.to_string(),
            timestamp: Utc::now(),
        });
    }

    pub fn get_range(&self, begin: u64, end: u64) -> Vec<&StoredMessage> {
        let actual_end = if end == 0 {
            *self.messages.keys().max().unwrap_or(&begin)
        } else {
            end
        };

        (begin..=actual_end)
            .filter_map(|seq| self.messages.get(&seq))
            .collect()
    }
}

pub fn handle_resend_request(
    store: &MessageStore,
    begin_seq: u64,
    end_seq: u64,
) -> Vec<ResendAction> {
    let messages = store.get_range(begin_seq, end_seq);
    let mut actions = Vec::new();
    let mut gap_start: Option<u64> = None;

    for msg in messages {
        if is_admin_message(&msg.msg_type) {
            // Admin сообщения не пересылаем, делаем gap fill
            if gap_start.is_none() {
                gap_start = Some(msg.seq_num);
            }
        } else {
            // Сначала закрываем gap если был
            if let Some(start) = gap_start.take() {
                actions.push(ResendAction::GapFill {
                    new_seq_no: msg.seq_num,
                });
            }
            // Пересылаем бизнес-сообщение
            actions.push(ResendAction::Resend {
                message: msg.raw_message.clone(),
            });
        }
    }

    actions
}

pub enum ResendAction {
    Resend { message: String },
    GapFill { new_seq_no: u64 },
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать механизм восстановления
- Отправлять ResendRequest
- Обрабатывать ResendRequest
- Использовать SequenceReset-GapFill
- Хранить сообщения для resend
