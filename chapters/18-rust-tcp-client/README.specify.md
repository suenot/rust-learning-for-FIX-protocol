# Глава 18: Rust TCP Client — сетевой клиент

## Цель главы
Создать асинхронный TCP клиент для FIX соединений на tokio.

## Темы для освещения

### 18.1 Архитектура клиента
```
┌─────────────────────────────────────────────┐
│              FIX TCP Client                  │
├─────────────────────────────────────────────┤
│  ┌─────────────┐    ┌──────────────────┐   │
│  │   Reader    │    │     Writer       │   │
│  │   Task      │    │     Task         │   │
│  └──────┬──────┘    └────────┬─────────┘   │
│         │                    │              │
│         ▼                    ▼              │
│  ┌─────────────────────────────────────┐   │
│  │         TcpStream (split)            │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
```

### 18.2 Tokio основы
- `TcpStream::connect()`
- `stream.split()` для read/write
- Channels для коммуникации
- Graceful shutdown

### 18.3 FIX Codec для tokio
- `tokio_util::codec::Decoder`
- `tokio_util::codec::Encoder`
- Framing по SOH и CheckSum

### 18.4 Reconnection логика
- Exponential backoff
- Max retry attempts
- Connection state tracking

### 18.5 Buffering
- Read buffer для неполных сообщений
- Write buffer для батчинга
- Flush стратегии

## Практические задания
1. Реализовать базовый TCP клиент
2. Добавить FIX codec
3. Реализовать reconnection
4. Добавить graceful shutdown
5. Тестировать с симулятором

## Код для главы
```rust
use tokio::net::TcpStream;
use tokio::io::{AsyncReadExt, AsyncWriteExt, ReadHalf, WriteHalf};
use tokio::sync::{mpsc, oneshot};
use tokio::time::{timeout, Duration, sleep};
use bytes::BytesMut;

pub struct FixTcpClient {
    config: ClientConfig,
    state: ConnectionState,
    command_tx: mpsc::Sender<Command>,
    message_rx: mpsc::Receiver<FixMessage>,
}

#[derive(Clone)]
pub struct ClientConfig {
    pub host: String,
    pub port: u16,
    pub connect_timeout: Duration,
    pub read_timeout: Duration,
    pub max_retries: u32,
    pub retry_delay: Duration,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum ConnectionState {
    Disconnected,
    Connecting,
    Connected,
    Reconnecting,
}

enum Command {
    Send(Vec<u8>),
    Disconnect,
}

impl FixTcpClient {
    pub async fn connect(config: ClientConfig) -> Result<Self, ConnectionError> {
        let (command_tx, command_rx) = mpsc::channel(100);
        let (message_tx, message_rx) = mpsc::channel(100);

        let client = Self {
            config: config.clone(),
            state: ConnectionState::Connecting,
            command_tx,
            message_rx,
        };

        // Spawn connection task
        tokio::spawn(Self::connection_loop(config, command_rx, message_tx));

        Ok(client)
    }

    async fn connection_loop(
        config: ClientConfig,
        mut command_rx: mpsc::Receiver<Command>,
        message_tx: mpsc::Sender<FixMessage>,
    ) {
        let mut retry_count = 0;

        loop {
            match Self::try_connect(&config).await {
                Ok(stream) => {
                    retry_count = 0;
                    let (reader, writer) = stream.into_split();

                    let (write_tx, write_rx) = mpsc::channel::<Vec<u8>>(100);

                    // Spawn reader and writer tasks
                    let reader_handle = tokio::spawn(
                        Self::reader_loop(reader, message_tx.clone())
                    );
                    let writer_handle = tokio::spawn(
                        Self::writer_loop(writer, write_rx)
                    );

                    // Forward commands to writer
                    loop {
                        tokio::select! {
                            Some(cmd) = command_rx.recv() => {
                                match cmd {
                                    Command::Send(data) => {
                                        if write_tx.send(data).await.is_err() {
                                            break;
                                        }
                                    }
                                    Command::Disconnect => {
                                        break;
                                    }
                                }
                            }
                            _ = reader_handle => {
                                break;
                            }
                        }
                    }

                    // Cleanup
                    writer_handle.abort();
                }
                Err(e) => {
                    retry_count += 1;
                    if retry_count > config.max_retries {
                        tracing::error!("Max retries exceeded: {}", e);
                        return;
                    }

                    let delay = config.retry_delay * 2u32.pow(retry_count - 1);
                    tracing::warn!("Connection failed, retrying in {:?}", delay);
                    sleep(delay).await;
                }
            }
        }
    }

    async fn try_connect(config: &ClientConfig) -> Result<TcpStream, ConnectionError> {
        let addr = format!("{}:{}", config.host, config.port);

        let stream = timeout(
            config.connect_timeout,
            TcpStream::connect(&addr)
        ).await
            .map_err(|_| ConnectionError::Timeout)?
            .map_err(ConnectionError::Io)?;

        stream.set_nodelay(true)?;

        tracing::info!("Connected to {}", addr);
        Ok(stream)
    }

    async fn reader_loop(
        mut reader: ReadHalf<TcpStream>,
        message_tx: mpsc::Sender<FixMessage>,
    ) {
        let mut buffer = BytesMut::with_capacity(8192);
        let mut codec = FixCodec::new();

        loop {
            // Read data
            match reader.read_buf(&mut buffer).await {
                Ok(0) => {
                    tracing::info!("Connection closed by server");
                    break;
                }
                Ok(_) => {
                    // Try to decode messages
                    while let Some(msg) = codec.decode(&mut buffer) {
                        if message_tx.send(msg).await.is_err() {
                            return;
                        }
                    }
                }
                Err(e) => {
                    tracing::error!("Read error: {}", e);
                    break;
                }
            }
        }
    }

    async fn writer_loop(
        mut writer: WriteHalf<TcpStream>,
        mut write_rx: mpsc::Receiver<Vec<u8>>,
    ) {
        while let Some(data) = write_rx.recv().await {
            if let Err(e) = writer.write_all(&data).await {
                tracing::error!("Write error: {}", e);
                break;
            }
        }
    }

    pub async fn send(&self, message: Vec<u8>) -> Result<(), SendError> {
        self.command_tx.send(Command::Send(message)).await
            .map_err(|_| SendError::ChannelClosed)
    }

    pub async fn recv(&mut self) -> Option<FixMessage> {
        self.message_rx.recv().await
    }

    pub async fn disconnect(&self) {
        let _ = self.command_tx.send(Command::Disconnect).await;
    }
}

// FIX Codec для framing
pub struct FixCodec {
    max_message_size: usize,
}

impl FixCodec {
    pub fn new() -> Self {
        Self {
            max_message_size: 65536,
        }
    }

    pub fn decode(&mut self, buf: &mut BytesMut) -> Option<FixMessage> {
        // Ищем 8=FIX
        let start = buf.iter().position(|&b| b == b'8')?;

        // Ищем 10=XXX\x01
        let end = self.find_message_end(&buf[start..])?;

        // Извлекаем сообщение
        let msg_bytes = buf.split_to(start + end + 1);
        let msg_slice = &msg_bytes[start..];

        FixParser::parse(msg_slice).ok()
    }

    fn find_message_end(&self, data: &[u8]) -> Option<usize> {
        // Ищем 10=
        for i in 0..data.len().saturating_sub(6) {
            if &data[i..i+3] == b"10=" {
                // Ищем SOH после checksum
                if let Some(soh) = data[i+3..].iter().position(|&b| b == 0x01) {
                    return Some(i + 3 + soh);
                }
            }
        }
        None
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Создавать асинхронные TCP клиенты
- Использовать tokio для сетевого I/O
- Реализовывать FIX codec
- Обрабатывать reconnection
- Управлять graceful shutdown
