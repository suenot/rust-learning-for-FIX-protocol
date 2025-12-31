# Глава 21: Rust FIX Engine — собираем всё вместе

## Цель главы
Объединить все компоненты в полноценный FIX Engine.

## Темы для освещения

### 21.1 Архитектура FIX Engine
```
┌────────────────────────────────────────────────────────────────┐
│                         FIX Engine                              │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────┐ │
│  │ Application │◄──►│   Session   │◄──►│     Transport       │ │
│  │  Callbacks  │    │   Manager   │    │   (TCP Client)      │ │
│  └─────────────┘    └─────────────┘    └─────────────────────┘ │
│                            │                                    │
│                     ┌──────┴──────┐                            │
│                     │             │                             │
│              ┌──────┴──────┐ ┌────┴────┐                       │
│              │   Message   │ │Sequence │                        │
│              │    Store    │ │ Manager │                        │
│              └─────────────┘ └─────────┘                        │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### 21.2 Публичный API
```rust
// Создание engine
let engine = FixEngine::new(config);

// Регистрация callback
engine.set_callbacks(my_callbacks);

// Запуск
engine.start().await?;

// Отправка сообщения
engine.send(new_order_single).await?;

// Остановка
engine.stop().await?;
```

### 21.3 Конфигурация
```toml
[session]
sender_comp_id = "CLIENT"
target_comp_id = "SERVER"
begin_string = "FIX.4.4"
heartbeat_interval = 30

[connection]
host = "127.0.0.1"
port = 9876
reconnect = true
reconnect_interval = 5

[store]
path = "./store"
max_messages = 100000

[logging]
level = "debug"
file = "./logs/fix.log"
```

### 21.4 Lifecycle
1. Initialize components
2. Connect to server
3. Logon
4. Active trading
5. Logout
6. Disconnect
7. Cleanup

### 21.5 Error Handling
- Connection errors → reconnect
- Session errors → notify + recover
- Application errors → callback

## Практические задания
1. Собрать все компоненты
2. Реализовать публичный API
3. Добавить конфигурацию из файла
4. Тестировать полный цикл
5. Нагрузочное тестирование

## Код для главы
```rust
use std::sync::Arc;
use tokio::sync::{mpsc, RwLock, oneshot};

pub struct FixEngine {
    config: EngineConfig,
    state: Arc<RwLock<EngineState>>,
    session: Arc<SessionManager>,
    transport: Arc<FixTcpClient>,
    shutdown_tx: Option<oneshot::Sender<()>>,
}

#[derive(Clone)]
pub struct EngineConfig {
    pub session: SessionConfig,
    pub connection: ConnectionConfig,
    pub store: StoreConfig,
}

#[derive(Clone)]
pub struct ConnectionConfig {
    pub host: String,
    pub port: u16,
    pub reconnect: bool,
    pub reconnect_interval: u64,
    pub connect_timeout: u64,
}

#[derive(Clone)]
pub struct StoreConfig {
    pub path: String,
    pub max_messages: usize,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum EngineState {
    Stopped,
    Starting,
    Running,
    Stopping,
}

impl FixEngine {
    pub async fn new(config: EngineConfig) -> Result<Self, EngineError> {
        let (outgoing_tx, outgoing_rx) = mpsc::channel(1000);

        // Create transport
        let transport = FixTcpClient::connect(ClientConfig {
            host: config.connection.host.clone(),
            port: config.connection.port,
            connect_timeout: Duration::from_secs(config.connection.connect_timeout),
            read_timeout: Duration::from_secs(30),
            max_retries: if config.connection.reconnect { 10 } else { 0 },
            retry_delay: Duration::from_secs(config.connection.reconnect_interval),
        }).await?;

        // Create session manager
        let session = SessionManager::new(
            config.session.clone(),
            outgoing_tx,
            Arc::new(DefaultCallbacks),
        );

        Ok(Self {
            config,
            state: Arc::new(RwLock::new(EngineState::Stopped)),
            session: Arc::new(session),
            transport: Arc::new(transport),
            shutdown_tx: None,
        })
    }

    pub fn set_callbacks(&mut self, callbacks: Arc<dyn SessionCallbacks>) {
        // Update session callbacks
    }

    pub async fn start(&mut self) -> Result<(), EngineError> {
        let mut state = self.state.write().await;
        if *state != EngineState::Stopped {
            return Err(EngineError::AlreadyRunning);
        }
        *state = EngineState::Starting;
        drop(state);

        // Start session
        self.session.start().await?;

        // Start message loop
        let (shutdown_tx, shutdown_rx) = oneshot::channel();
        self.shutdown_tx = Some(shutdown_tx);

        let session = self.session.clone();
        let transport = self.transport.clone();
        let state = self.state.clone();

        tokio::spawn(async move {
            Self::message_loop(session, transport, state, shutdown_rx).await;
        });

        *self.state.write().await = EngineState::Running;
        Ok(())
    }

    async fn message_loop(
        session: Arc<SessionManager>,
        mut transport: Arc<FixTcpClient>,
        state: Arc<RwLock<EngineState>>,
        mut shutdown_rx: oneshot::Receiver<()>,
    ) {
        loop {
            tokio::select! {
                _ = &mut shutdown_rx => {
                    tracing::info!("Shutdown signal received");
                    break;
                }
                msg = Arc::get_mut(&mut transport).unwrap().recv() => {
                    match msg {
                        Some(message) => {
                            if let Err(e) = session.on_message_received(message).await {
                                tracing::error!("Error processing message: {:?}", e);
                            }
                        }
                        None => {
                            tracing::warn!("Transport disconnected");
                            break;
                        }
                    }
                }
            }
        }

        *state.write().await = EngineState::Stopped;
    }

    pub async fn send(&self, message: FixMessage) -> Result<u64, EngineError> {
        let state = self.state.read().await;
        if *state != EngineState::Running {
            return Err(EngineError::NotRunning);
        }
        drop(state);

        self.session.send_application_message(message).await
            .map_err(EngineError::Session)
    }

    pub async fn send_new_order(
        &self,
        cl_ord_id: &str,
        symbol: &str,
        side: Side,
        qty: Decimal,
        ord_type: OrdType,
        price: Option<Decimal>,
    ) -> Result<u64, EngineError> {
        let msg = NewOrderSingleBuilder::new()
            .cl_ord_id(cl_ord_id)
            .symbol(symbol)
            .side(side)
            .order_qty(qty)
            .ord_type(ord_type)
            .price(price)
            .build()?;

        self.send(msg).await
    }

    pub async fn stop(&mut self) -> Result<(), EngineError> {
        let mut state = self.state.write().await;
        if *state != EngineState::Running {
            return Ok(());
        }
        *state = EngineState::Stopping;
        drop(state);

        // Send Logout
        self.session.send_logout(None).await?;

        // Signal shutdown
        if let Some(tx) = self.shutdown_tx.take() {
            let _ = tx.send(());
        }

        // Wait for clean shutdown
        tokio::time::sleep(Duration::from_secs(2)).await;

        *self.state.write().await = EngineState::Stopped;
        Ok(())
    }

    pub async fn state(&self) -> EngineState {
        *self.state.read().await
    }

    pub async fn is_logged_in(&self) -> bool {
        self.session.is_active().await
    }
}

// Configuration loading
impl EngineConfig {
    pub fn load(path: &str) -> Result<Self, ConfigError> {
        let content = std::fs::read_to_string(path)?;
        let config: EngineConfigFile = toml::from_str(&content)?;
        Ok(config.into())
    }
}

#[derive(Debug, thiserror::Error)]
pub enum EngineError {
    #[error("Engine already running")]
    AlreadyRunning,

    #[error("Engine not running")]
    NotRunning,

    #[error("Connection error: {0}")]
    Connection(#[from] ConnectionError),

    #[error("Session error: {0}")]
    Session(#[from] SessionError),

    #[error("Build error: {0}")]
    Build(#[from] BuildError),
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Собрать полноценный FIX Engine
- Использовать удобный публичный API
- Конфигурировать из файла
- Управлять lifecycle
- Обрабатывать ошибки на всех уровнях
