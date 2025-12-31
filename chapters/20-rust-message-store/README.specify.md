# Глава 20: Rust Message Store — хранилище сообщений

## Цель главы
Создать надёжное хранилище сообщений для поддержки resend.

## Темы для освещения

### 20.1 Зачем нужен Message Store
- Повторная отправка по запросу
- Audit trail
- Recovery после рестарта
- Отладка и анализ

### 20.2 Требования
- Быстрая запись (не блокировать trading)
- Быстрый поиск по диапазону seq num
- Персистентность
- Ротация/очистка старых сообщений

### 20.3 Варианты реализации
1. **In-memory** — быстро, теряется при рестарте
2. **File-based** — просто, надёжно
3. **SQLite** — структурированно, запросы
4. **RocksDB** — высокая производительность

### 20.4 Структура хранения
```
store/
├── FIX.4.4-CLIENT-SERVER/
│   ├── 20231215.log          # Сообщения за день
│   ├── sequence.dat          # Sequence numbers
│   └── index.db              # Индекс для быстрого поиска
```

### 20.5 Формат записи
```
[timestamp][seq_num][msg_type][direction][length][message]
```

## Практические задания
1. Реализовать in-memory store
2. Добавить file persistence
3. Реализовать индексирование
4. Добавить ротацию логов
5. Бенчмарк write throughput

## Код для главы
```rust
use std::collections::BTreeMap;
use std::fs::{File, OpenOptions};
use std::io::{BufWriter, Write, BufRead, BufReader};
use std::path::PathBuf;
use chrono::{DateTime, Utc, NaiveDate};

#[derive(Clone)]
pub struct StoredMessage {
    pub seq_num: u64,
    pub msg_type: String,
    pub direction: Direction,
    pub timestamp: DateTime<Utc>,
    pub raw_message: String,
}

#[derive(Clone, Copy, PartialEq)]
pub enum Direction {
    Incoming,
    Outgoing,
}

pub struct MessageStore {
    session_id: String,
    store_path: PathBuf,
    messages: BTreeMap<u64, StoredMessage>,
    max_messages: usize,
    file_writer: Option<BufWriter<File>>,
    current_date: NaiveDate,
}

impl MessageStore {
    pub fn new(session_id: &str, store_path: &str, max_messages: usize) -> Self {
        let path = PathBuf::from(store_path).join(session_id);
        std::fs::create_dir_all(&path).ok();

        let today = Utc::now().date_naive();

        let mut store = Self {
            session_id: session_id.to_string(),
            store_path: path,
            messages: BTreeMap::new(),
            max_messages,
            file_writer: None,
            current_date: today,
        };

        store.open_log_file(today);
        store.load_today_messages();

        store
    }

    fn open_log_file(&mut self, date: NaiveDate) {
        let filename = format!("{}.log", date.format("%Y%m%d"));
        let path = self.store_path.join(filename);

        let file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&path)
            .expect("Failed to open log file");

        self.file_writer = Some(BufWriter::new(file));
        self.current_date = date;
    }

    fn load_today_messages(&mut self) {
        let filename = format!("{}.log", self.current_date.format("%Y%m%d"));
        let path = self.store_path.join(filename);

        if let Ok(file) = File::open(&path) {
            let reader = BufReader::new(file);

            for line in reader.lines().flatten() {
                if let Some(msg) = Self::parse_log_line(&line) {
                    self.messages.insert(msg.seq_num, msg);
                }
            }
        }
    }

    fn parse_log_line(line: &str) -> Option<StoredMessage> {
        // Format: timestamp|seq_num|msg_type|direction|message
        let parts: Vec<&str> = line.splitn(5, '|').collect();
        if parts.len() != 5 {
            return None;
        }

        Some(StoredMessage {
            timestamp: DateTime::parse_from_rfc3339(parts[0]).ok()?.with_timezone(&Utc),
            seq_num: parts[1].parse().ok()?,
            msg_type: parts[2].to_string(),
            direction: if parts[3] == "O" { Direction::Outgoing } else { Direction::Incoming },
            raw_message: parts[4].to_string(),
        })
    }

    fn format_log_line(msg: &StoredMessage) -> String {
        format!(
            "{}|{}|{}|{}|{}\n",
            msg.timestamp.to_rfc3339(),
            msg.seq_num,
            msg.msg_type,
            if msg.direction == Direction::Outgoing { "O" } else { "I" },
            msg.raw_message
        )
    }

    pub fn store(&mut self, seq_num: u64, msg_type: &str, direction: Direction, raw: &str) {
        // Check date rollover
        let today = Utc::now().date_naive();
        if today != self.current_date {
            self.rotate_log(today);
        }

        let msg = StoredMessage {
            seq_num,
            msg_type: msg_type.to_string(),
            direction,
            timestamp: Utc::now(),
            raw_message: raw.to_string(),
        };

        // Write to file
        if let Some(ref mut writer) = self.file_writer {
            let line = Self::format_log_line(&msg);
            writer.write_all(line.as_bytes()).ok();
            writer.flush().ok();
        }

        // Store in memory
        self.messages.insert(seq_num, msg);

        // Cleanup old messages
        while self.messages.len() > self.max_messages {
            if let Some(oldest) = self.messages.keys().next().copied() {
                self.messages.remove(&oldest);
            }
        }
    }

    fn rotate_log(&mut self, new_date: NaiveDate) {
        // Flush current writer
        if let Some(ref mut writer) = self.file_writer {
            writer.flush().ok();
        }

        // Clear memory
        self.messages.clear();

        // Open new file
        self.open_log_file(new_date);
    }

    pub fn get(&self, seq_num: u64) -> Option<&StoredMessage> {
        self.messages.get(&seq_num)
    }

    pub fn get_range(&self, begin: u64, end: u64) -> Vec<&StoredMessage> {
        let actual_end = if end == 0 {
            *self.messages.keys().last().unwrap_or(&begin)
        } else {
            end
        };

        self.messages
            .range(begin..=actual_end)
            .map(|(_, msg)| msg)
            .collect()
    }

    pub fn get_outgoing_range(&self, begin: u64, end: u64) -> Vec<&StoredMessage> {
        self.get_range(begin, end)
            .into_iter()
            .filter(|m| m.direction == Direction::Outgoing)
            .collect()
    }

    pub fn last_seq_num(&self, direction: Direction) -> Option<u64> {
        self.messages
            .values()
            .filter(|m| m.direction == direction)
            .map(|m| m.seq_num)
            .max()
    }
}

// Async wrapper for non-blocking I/O
pub struct AsyncMessageStore {
    inner: tokio::sync::Mutex<MessageStore>,
}

impl AsyncMessageStore {
    pub fn new(session_id: &str, store_path: &str, max_messages: usize) -> Self {
        Self {
            inner: tokio::sync::Mutex::new(
                MessageStore::new(session_id, store_path, max_messages)
            ),
        }
    }

    pub async fn store(&self, seq_num: u64, msg_type: &str, direction: Direction, raw: &str) {
        self.inner.lock().await.store(seq_num, msg_type, direction, raw);
    }

    pub async fn get_range(&self, begin: u64, end: u64) -> Vec<StoredMessage> {
        self.inner.lock().await
            .get_range(begin, end)
            .into_iter()
            .cloned()
            .collect()
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать persistent message store
- Эффективно хранить и искать сообщения
- Ротировать логи по дате
- Загружать историю при старте
- Обрабатывать resend запросы
