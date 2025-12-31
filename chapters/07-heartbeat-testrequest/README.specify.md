# Глава 7: Heartbeat и TestRequest — поддержание соединения

## Цель главы
Реализовать механизм поддержания FIX соединения и обнаружения разрывов.

## Темы для освещения

### 7.1 Зачем нужен Heartbeat
- Обнаружение "мёртвых" соединений
- TCP keep-alive недостаточен
- Гарантия активности обеих сторон

### 7.2 Сообщение Heartbeat (MsgType=0)
```
8=FIX.4.4|9=55|35=0|49=CLIENT|56=SERVER|34=5|52=20231215-10:35:00.000|10=XXX|
```
- Минимальное сообщение
- Отправляется при отсутствии активности
- Интервал задаётся в Logon (108=HeartBtInt)

### 7.3 Сообщение TestRequest (MsgType=1)
```
8=FIX.4.4|9=70|35=1|49=CLIENT|56=SERVER|34=6|52=20231215-10:35:30.000|112=TEST123|10=XXX|
```

| Tag | Название | Описание |
|-----|----------|----------|
| 112 | TestReqID | Идентификатор запроса |

### 7.4 Алгоритм Heartbeat
```
┌─────────────────────────────────────────────────┐
│                Heartbeat Logic                   │
├─────────────────────────────────────────────────┤
│                                                  │
│  if (now - last_sent) > HeartBtInt:             │
│      send Heartbeat                              │
│                                                  │
│  if (now - last_received) > HeartBtInt:         │
│      send TestRequest                            │
│                                                  │
│  if (now - last_received) > HeartBtInt * 2:     │
│      disconnect (считаем соединение мёртвым)    │
│                                                  │
└─────────────────────────────────────────────────┘
```

### 7.5 Ответ на TestRequest
- При получении TestRequest → отправить Heartbeat
- В Heartbeat включить TestReqID (112) из запроса

```
Получен: 35=1|112=TEST123|
Ответ:   35=0|112=TEST123|
```

### 7.6 Таймауты
- HeartBtInt — интервал heartbeat (обычно 30 сек)
- TestRequest timeout — HeartBtInt + небольшой запас
- Disconnect timeout — 2 * HeartBtInt

## Практические задания
1. Реализовать таймер heartbeat на tokio
2. Реализовать отправку Heartbeat
3. Реализовать обработку TestRequest
4. Реализовать обнаружение мёртвого соединения
5. Тестировать с искусственными задержками

## Код для главы
```rust
use std::time::{Duration, Instant};
use tokio::time::interval;

pub struct HeartbeatManager {
    interval: Duration,
    last_sent: Instant,
    last_received: Instant,
    test_request_sent: Option<(Instant, String)>,
}

impl HeartbeatManager {
    pub fn new(heartbeat_interval_secs: u32) -> Self {
        let now = Instant::now();
        Self {
            interval: Duration::from_secs(heartbeat_interval_secs as u64),
            last_sent: now,
            last_received: now,
            test_request_sent: None,
        }
    }

    pub fn message_sent(&mut self) {
        self.last_sent = Instant::now();
    }

    pub fn message_received(&mut self) {
        self.last_received = Instant::now();
        self.test_request_sent = None; // Получили ответ
    }

    pub fn should_send_heartbeat(&self) -> bool {
        self.last_sent.elapsed() >= self.interval
    }

    pub fn should_send_test_request(&self) -> bool {
        self.test_request_sent.is_none()
            && self.last_received.elapsed() >= self.interval
    }

    pub fn is_connection_dead(&self) -> bool {
        if let Some((sent_time, _)) = &self.test_request_sent {
            sent_time.elapsed() >= self.interval
        } else {
            self.last_received.elapsed() >= self.interval * 2
        }
    }

    pub fn send_test_request(&mut self, test_req_id: String) {
        self.test_request_sent = Some((Instant::now(), test_req_id));
    }
}

// Heartbeat loop
pub async fn heartbeat_loop(
    manager: Arc<Mutex<HeartbeatManager>>,
    sender: mpsc::Sender<FixMessage>,
) {
    let mut ticker = interval(Duration::from_secs(1));

    loop {
        ticker.tick().await;

        let mut mgr = manager.lock().await;

        if mgr.is_connection_dead() {
            // Отключаемся
            break;
        }

        if mgr.should_send_test_request() {
            let id = uuid::Uuid::new_v4().to_string();
            mgr.send_test_request(id.clone());
            sender.send(FixMessage::test_request(&id)).await.ok();
        } else if mgr.should_send_heartbeat() {
            sender.send(FixMessage::heartbeat(None)).await.ok();
        }
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать механизм heartbeat
- Реализовывать heartbeat loop
- Обрабатывать TestRequest
- Обнаруживать мёртвые соединения
