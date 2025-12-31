# Глава 19: Rust Session Manager — менеджер сессий

## Цель главы
Создать полноценный менеджер FIX сессий с поддержкой всех сессионных операций.

## Темы для освещения

### 19.1 Ответственности Session Manager
- Управление состоянием сессии
- Sequence numbers
- Heartbeat/TestRequest
- Message recovery
- Logon/Logout

### 19.2 Архитектура
```
┌─────────────────────────────────────────────────────┐
│                 Session Manager                      │
├─────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │ State Machine│  │ Seq Manager  │  │ Heartbeat │ │
│  └──────────────┘  └──────────────┘  └───────────┘ │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │ Msg Store    │  │ Recovery     │  │ Callbacks │ │
│  └──────────────┘  └──────────────┘  └───────────┘ │
└─────────────────────────────────────────────────────┘
```

### 19.3 Session State Machine
```rust
enum SessionState {
    Disconnected,
    LogonSent,
    Active,
    ResendRequested,
    LogoutPending,
}
```

### 19.4 Обработка входящих сообщений
1. Валидация sequence number
2. Обработка admin сообщений
3. Вызов application callback
4. Обновление состояния

### 19.5 Обработка исходящих сообщений
1. Присвоение sequence number
2. Сохранение в store
3. Отправка через transport

## Практические задания
1. Реализовать Session struct
2. Реализовать state machine
3. Интегрировать с Heartbeat
4. Добавить message recovery
5. Тестировать все сценарии

## Код для главы
```rust
use std::sync::Arc;
use tokio::sync::{Mutex, mpsc};
use tokio::time::{interval, Duration, Instant};

pub struct SessionManager {
    config: SessionConfig,
    state: Arc<Mutex<SessionState>>,
    sequence: Arc<Mutex<SequenceManager>>,
    message_store: Arc<Mutex<MessageStore>>,
    heartbeat: Arc<Mutex<HeartbeatManager>>,
    transport: mpsc::Sender<Vec<u8>>,
    callbacks: Arc<dyn SessionCallbacks>,
}

#[derive(Clone)]
pub struct SessionConfig {
    pub sender_comp_id: String,
    pub target_comp_id: String,
    pub begin_string: String,
    pub heartbeat_interval: u32,
    pub reconnect_interval: Duration,
    pub store_path: String,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum SessionState {
    Disconnected,
    LogonSent,
    Active,
    ResendRequested { begin: u64, end: u64 },
    LogoutSent,
    LogoutReceived,
}

#[async_trait::async_trait]
pub trait SessionCallbacks: Send + Sync {
    async fn on_logon(&self, session_id: &str);
    async fn on_logout(&self, session_id: &str, reason: Option<&str>);
    async fn on_message(&self, message: &FixMessage);
    async fn on_error(&self, error: SessionError);
}

impl SessionManager {
    pub fn new(
        config: SessionConfig,
        transport: mpsc::Sender<Vec<u8>>,
        callbacks: Arc<dyn SessionCallbacks>,
    ) -> Self {
        let store_path = config.store_path.clone();
        let session_id = format!("{}:{}->{}",
            config.begin_string,
            config.sender_comp_id,
            config.target_comp_id
        );

        Self {
            config: config.clone(),
            state: Arc::new(Mutex::new(SessionState::Disconnected)),
            sequence: Arc::new(Mutex::new(
                SequenceManager::new(&session_id, &store_path)
            )),
            message_store: Arc::new(Mutex::new(MessageStore::new(10000))),
            heartbeat: Arc::new(Mutex::new(
                HeartbeatManager::new(config.heartbeat_interval)
            )),
            transport,
            callbacks,
        }
    }

    pub async fn start(&self) -> Result<(), SessionError> {
        // Start heartbeat loop
        let hb = self.heartbeat.clone();
        let transport = self.transport.clone();
        let state = self.state.clone();

        tokio::spawn(async move {
            Self::heartbeat_loop(hb, transport, state).await;
        });

        // Send Logon
        self.send_logon().await
    }

    pub async fn send_logon(&self) -> Result<(), SessionError> {
        let mut state = self.state.lock().await;
        *state = SessionState::LogonSent;

        let seq = self.sequence.lock().await.next_outgoing();

        let logon = FixMessageBuilder::new("A")
            .sender(&self.config.sender_comp_id)
            .target(&self.config.target_comp_id)
            .seq_num(seq)
            .field(98, 0)  // EncryptMethod
            .field(108, self.config.heartbeat_interval)
            .field(141, "Y")  // ResetSeqNumFlag
            .build()?;

        self.send_raw(logon).await
    }

    pub async fn on_message_received(&self, msg: FixMessage) -> Result<(), SessionError> {
        // Update heartbeat
        self.heartbeat.lock().await.message_received();

        // Validate sequence
        let seq_result = self.sequence.lock().await
            .validate_incoming(msg.seq_num());

        match seq_result {
            SeqNumResult::Ok => {}
            SeqNumResult::Gap { expected, received } => {
                self.request_resend(expected, received - 1).await?;
                return Ok(());
            }
            SeqNumResult::Duplicate(seq) => {
                // Если PossDupFlag=Y, обрабатываем
                if !msg.is_poss_dup() {
                    tracing::warn!("Unexpected duplicate: {}", seq);
                }
                return Ok(());
            }
        }

        // Handle by message type
        match msg.msg_type() {
            "A" => self.handle_logon(&msg).await?,
            "0" => self.handle_heartbeat(&msg).await?,
            "1" => self.handle_test_request(&msg).await?,
            "2" => self.handle_resend_request(&msg).await?,
            "4" => self.handle_sequence_reset(&msg).await?,
            "5" => self.handle_logout(&msg).await?,
            "3" => self.handle_reject(&msg).await?,
            _ => {
                // Application message
                self.callbacks.on_message(&msg).await;
            }
        }

        Ok(())
    }

    async fn handle_logon(&self, msg: &FixMessage) -> Result<(), SessionError> {
        let mut state = self.state.lock().await;

        if *state == SessionState::LogonSent {
            *state = SessionState::Active;
            let session_id = format!("{}:{}->{}",
                self.config.begin_string,
                self.config.sender_comp_id,
                self.config.target_comp_id
            );
            self.callbacks.on_logon(&session_id).await;
        }

        Ok(())
    }

    async fn handle_test_request(&self, msg: &FixMessage) -> Result<(), SessionError> {
        let test_req_id = msg.get_field(112).unwrap_or("");

        let seq = self.sequence.lock().await.next_outgoing();
        let heartbeat = FixMessageBuilder::new("0")
            .sender(&self.config.sender_comp_id)
            .target(&self.config.target_comp_id)
            .seq_num(seq)
            .field(112, test_req_id)
            .build()?;

        self.send_raw(heartbeat).await
    }

    async fn request_resend(&self, begin: u64, end: u64) -> Result<(), SessionError> {
        let mut state = self.state.lock().await;
        *state = SessionState::ResendRequested { begin, end };

        let seq = self.sequence.lock().await.next_outgoing();
        let resend_req = FixMessageBuilder::new("2")
            .sender(&self.config.sender_comp_id)
            .target(&self.config.target_comp_id)
            .seq_num(seq)
            .field(7, begin)
            .field(16, end)
            .build()?;

        self.send_raw(resend_req).await
    }

    async fn send_raw(&self, data: Vec<u8>) -> Result<(), SessionError> {
        self.heartbeat.lock().await.message_sent();
        self.transport.send(data).await
            .map_err(|_| SessionError::TransportClosed)
    }

    pub async fn send_application_message(&self, msg: FixMessage) -> Result<u64, SessionError> {
        let state = self.state.lock().await;
        if *state != SessionState::Active {
            return Err(SessionError::NotLoggedIn);
        }
        drop(state);

        let seq = self.sequence.lock().await.next_outgoing();

        // Rebuild with correct seq num
        let data = msg.rebuild_with_seq(seq)?;

        // Store for potential resend
        self.message_store.lock().await
            .store(seq, msg.msg_type(), &String::from_utf8_lossy(&data));

        self.send_raw(data).await?;
        Ok(seq)
    }

    async fn heartbeat_loop(
        heartbeat: Arc<Mutex<HeartbeatManager>>,
        transport: mpsc::Sender<Vec<u8>>,
        state: Arc<Mutex<SessionState>>,
    ) {
        let mut ticker = interval(Duration::from_secs(1));

        loop {
            ticker.tick().await;

            let current_state = *state.lock().await;
            if current_state != SessionState::Active {
                continue;
            }

            let mut hb = heartbeat.lock().await;

            if hb.is_connection_dead() {
                tracing::error!("Connection dead, closing session");
                break;
            }

            if hb.should_send_heartbeat() {
                // Send heartbeat
                hb.message_sent();
            }
        }
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Управлять состоянием FIX сессии
- Обрабатывать все admin сообщения
- Интегрировать компоненты сессии
- Обрабатывать ошибки
- Поддерживать callbacks
