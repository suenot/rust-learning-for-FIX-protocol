# Глава 8: Sequence Numbers — гарантия доставки

## Цель главы
Освоить механизм sequence numbers для гарантированной доставки сообщений.

## Темы для освещения

### 8.1 Зачем нужны Sequence Numbers
- TCP гарантирует порядок, но не сохраняет состояние
- Обнаружение пропущенных сообщений
- Восстановление после разрыва
- Защита от дублей

### 8.2 Два счётчика
```
Сторона A                    Сторона B
┌─────────────┐              ┌─────────────┐
│ Outgoing: 5 │─────────────►│ Incoming: 5 │
│ Incoming: 3 │◄─────────────│ Outgoing: 3 │
└─────────────┘              └─────────────┘
```

- **Outgoing SeqNum** — номер следующего отправляемого
- **Incoming SeqNum** — ожидаемый номер входящего

### 8.3 MsgSeqNum (Tag 34)
- Присутствует в каждом сообщении
- Монотонно возрастает
- Начинается с 1 (или после reset)

### 8.4 Обнаружение разрыва (Gap Detection)
```
Ожидаем: 5
Получили: 8

Gap detected! Пропущены: 5, 6, 7
→ Отправляем ResendRequest
```

### 8.5 Сохранение Sequence Numbers
- Должны сохраняться между сессиями
- Файл или база данных
- Формат: `session_id -> (incoming, outgoing)`

### 8.6 Сброс Sequence Numbers
Когда сбрасывать:
- Начало торгового дня
- После длительного простоя
- При проблемах синхронизации
- `ResetSeqNumFlag=Y` в Logon

### 8.7 Sequence Number в разных сообщениях
- Обычные сообщения: используют и инкрементируют
- Admin сообщения: тоже используют sequence
- SequenceReset-GapFill: особый случай

## Практические задания
1. Реализовать SequenceManager на Rust
2. Реализовать persistence в файл
3. Реализовать gap detection
4. Тестировать восстановление после restart
5. Симулировать пропуски и проверить recovery

## Код для главы
```rust
use std::fs::{File, OpenOptions};
use std::io::{Read, Write};
use std::path::Path;

pub struct SequenceManager {
    session_id: String,
    incoming_seq_num: u64,
    outgoing_seq_num: u64,
    store_path: String,
}

impl SequenceManager {
    pub fn new(session_id: &str, store_path: &str) -> Self {
        let mut manager = Self {
            session_id: session_id.to_string(),
            incoming_seq_num: 1,
            outgoing_seq_num: 1,
            store_path: store_path.to_string(),
        };
        manager.load();
        manager
    }

    pub fn next_outgoing(&mut self) -> u64 {
        let seq = self.outgoing_seq_num;
        self.outgoing_seq_num += 1;
        self.save();
        seq
    }

    pub fn validate_incoming(&mut self, seq_num: u64) -> SeqNumResult {
        if seq_num == self.incoming_seq_num {
            self.incoming_seq_num += 1;
            self.save();
            SeqNumResult::Ok
        } else if seq_num > self.incoming_seq_num {
            SeqNumResult::Gap {
                expected: self.incoming_seq_num,
                received: seq_num,
            }
        } else {
            SeqNumResult::Duplicate(seq_num)
        }
    }

    pub fn reset(&mut self) {
        self.incoming_seq_num = 1;
        self.outgoing_seq_num = 1;
        self.save();
    }

    fn save(&self) {
        let data = format!("{},{}", self.incoming_seq_num, self.outgoing_seq_num);
        let path = format!("{}/{}.seq", self.store_path, self.session_id);
        std::fs::write(&path, data).ok();
    }

    fn load(&mut self) {
        let path = format!("{}/{}.seq", self.store_path, self.session_id);
        if let Ok(data) = std::fs::read_to_string(&path) {
            let parts: Vec<&str> = data.split(',').collect();
            if parts.len() == 2 {
                self.incoming_seq_num = parts[0].parse().unwrap_or(1);
                self.outgoing_seq_num = parts[1].parse().unwrap_or(1);
            }
        }
    }
}

#[derive(Debug)]
pub enum SeqNumResult {
    Ok,
    Gap { expected: u64, received: u64 },
    Duplicate(u64),
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать механизм sequence numbers
- Реализовывать SequenceManager
- Сохранять состояние между сессиями
- Обнаруживать gaps и дубликаты
