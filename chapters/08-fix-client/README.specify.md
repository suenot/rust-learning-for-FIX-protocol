# Глава 8: Реализация FIX клиента на Rust

## Цель главы
Пошагово создать полнофункциональный FIX клиент (Initiator) на Rust.

## Темы для освещения

### 8.1 Архитектура FIX клиента
- Initiator роль
- Компоненты клиента
- Event-driven архитектура
- Многопоточность и async

### 8.2 TCP соединение
- Асинхронное подключение с tokio
- Reconnection логика
- Backoff стратегии
- Connection pooling (если нужно)

### 8.3 Message Codec
- tokio-util Codec trait
- Framing FIX сообщений
- Encoder implementation
- Decoder implementation
- Обработка частичных сообщений

### 8.4 Session Layer реализация
- Session state machine
- Logon процедура
- Heartbeat scheduler
- Sequence number management
- Message store

### 8.5 Application Layer
- Callback интерфейс
- Message routing
- Обработка ExecutionReport
- Обработка Market Data

### 8.6 Message Builder
- Fluent API для создания сообщений
- Валидация на этапе компиляции
- Type-safe поля
- Builder pattern

### 8.7 Configuration
- Session settings
- Connection parameters
- Credentials
- Timeouts и retry policy

### 8.8 Order Management
- Order tracker
- Pending orders
- Fill tracking
- Position management

### 8.9 Graceful Shutdown
- Logout перед отключением
- Сохранение состояния
- Signal handling (SIGTERM, SIGINT)

## Практические задания
1. Базовый TCP connector
2. FIX Codec implementation
3. Session state machine
4. Отправка NewOrderSingle
5. Полный клиент с Order Management

## Код для главы
```rust
pub struct FixClient {
    config: ClientConfig,
    session: Session,
    connection: Option<FixConnection>,
    order_tracker: OrderTracker,
}

impl FixClient {
    pub async fn connect(&mut self) -> Result<(), FixError>;
    pub async fn logon(&mut self) -> Result<(), FixError>;
    pub async fn logout(&mut self) -> Result<(), FixError>;
    pub async fn send_order(&mut self, order: NewOrderSingle) -> Result<String, FixError>;
    pub async fn cancel_order(&mut self, cl_ord_id: &str) -> Result<(), FixError>;
    pub async fn run(&mut self) -> Result<(), FixError>;
}

#[async_trait]
pub trait FixClientCallback {
    async fn on_logon(&self, session_id: &SessionId);
    async fn on_logout(&self, session_id: &SessionId);
    async fn on_execution_report(&self, report: &ExecutionReport);
    async fn on_market_data(&self, data: &MarketDataSnapshot);
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать архитектуру FIX клиента
- Реализовывать TCP соединение с reconnect
- Создавать FIX codec для tokio
- Управлять FIX сессией
- Отправлять заявки и получать отчёты
- Корректно завершать работу клиента
