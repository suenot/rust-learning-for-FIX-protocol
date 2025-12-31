# Глава 33: Архитектура FIX симулятора

## Цель главы
Спроектировать и реализовать архитектуру FIX симулятора для тестирования торговых стратегий, понять основные компоненты и их взаимодействие, создать расширяемую систему для различных сценариев тестирования.

## Темы для освещения

### 33.1 Требования к симулятору
- Реалистичная имитация биржевого поведения
- Поддержка FIX протокола для взаимодействия
- Детерминированность для воспроизводимости тестов
- Возможность replay исторических данных
- Настраиваемые параметры рынка

### 33.2 Компоненты архитектуры
- FIX Session Manager - управление соединениями
- Order Manager - обработка ордеров
- Matching Engine - исполнение ордеров
- Market Data Generator - генерация рыночных данных
- Event Loop - координация компонентов

### 33.3 Модели исполнения
- Instant Fill - мгновенное исполнение
- Realistic Matching - реалистичный матчинг с Order Book
- Slippage Simulation - имитация проскальзывания
- Partial Fills - частичное исполнение
- Order Rejections - отклонение ордеров

### 33.4 Конфигурация и управление
- Параметры симуляции (latency, fees, slippage)
- Начальное состояние рынка
- Режимы работы (live, replay, deterministic)
- Логирование и мониторинг
- Сбор метрик производительности

## Практические задания

1. Спроектировать общую архитектуру симулятора
2. Реализовать базовый Event Loop
3. Создать конфигурационную систему
4. Реализовать FIX Session для симулятора
5. Добавить систему логирования событий

## Код для главы

```rust
use std::collections::HashMap;
use std::sync::{Arc, Mutex};
use tokio::sync::mpsc;

// Конфигурация симулятора
#[derive(Debug, Clone)]
pub struct SimulatorConfig {
    pub symbols: Vec<String>,
    pub initial_prices: HashMap<String, f64>,
    pub latency_ms: u64,
    pub commission_rate: f64,      // 0.001 = 0.1%
    pub slippage_bps: f64,          // basis points
    pub enable_partial_fills: bool,
    pub max_order_size: f64,
    pub tick_size: f64,
}

impl Default for SimulatorConfig {
    fn default() -> Self {
        Self {
            symbols: vec!["BTCUSD".to_string()],
            initial_prices: HashMap::from([("BTCUSD".to_string(), 50000.0)]),
            latency_ms: 10,
            commission_rate: 0.001,
            slippage_bps: 5.0,
            enable_partial_fills: false,
            max_order_size: 100.0,
            tick_size: 0.01,
        }
    }
}

// События в симуляторе
#[derive(Debug, Clone)]
pub enum SimulatorEvent {
    // FIX события
    NewOrderReceived { order_id: String, symbol: String, side: Side, price: f64, quantity: f64 },
    OrderCancelled { order_id: String },
    OrderReplaced { orig_order_id: String, new_order_id: String, price: f64, quantity: f64 },

    // Исполнение
    OrderFilled { order_id: String, fill_price: f64, fill_quantity: f64 },
    OrderRejected { order_id: String, reason: String },

    // Market Data
    MarketDataRequest { req_id: String, symbols: Vec<String> },
    MarketTick { symbol: String, price: f64, size: f64 },

    // Система
    Shutdown,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

// Компонент симулятора
#[async_trait::async_trait]
pub trait SimulatorComponent: Send + Sync {
    async fn handle_event(&mut self, event: SimulatorEvent) -> Vec<SimulatorEvent>;
    fn name(&self) -> &str;
}

// Центральный Event Bus
pub struct EventBus {
    tx: mpsc::UnboundedSender<SimulatorEvent>,
    rx: Arc<Mutex<mpsc::UnboundedReceiver<SimulatorEvent>>>,
}

impl EventBus {
    pub fn new() -> Self {
        let (tx, rx) = mpsc::unbounded_channel();
        Self {
            tx,
            rx: Arc::new(Mutex::new(rx)),
        }
    }

    pub fn sender(&self) -> mpsc::UnboundedSender<SimulatorEvent> {
        self.tx.clone()
    }

    pub fn subscribe(&self) -> mpsc::UnboundedReceiver<SimulatorEvent> {
        let (tx, rx) = mpsc::unbounded_channel();
        // В реальности нужен broadcast channel
        rx
    }
}

// Главный симулятор
pub struct FixSimulator {
    config: SimulatorConfig,
    components: Vec<Box<dyn SimulatorComponent>>,
    event_bus: EventBus,
    running: Arc<Mutex<bool>>,
}

impl FixSimulator {
    pub fn new(config: SimulatorConfig) -> Self {
        Self {
            config,
            components: Vec::new(),
            event_bus: EventBus::new(),
            running: Arc::new(Mutex::new(false)),
        }
    }

    pub fn add_component(&mut self, component: Box<dyn SimulatorComponent>) {
        self.components.push(component);
    }

    pub fn get_sender(&self) -> mpsc::UnboundedSender<SimulatorEvent> {
        self.event_bus.sender()
    }

    pub async fn run(&mut self) -> Result<(), String> {
        *self.running.lock().unwrap() = true;

        println!("FIX Simulator starting...");
        println!("Config: {:?}", self.config);

        let (tx, mut rx) = mpsc::unbounded_channel::<SimulatorEvent>();

        // Main event loop
        while *self.running.lock().unwrap() {
            if let Some(event) = rx.recv().await {
                match event {
                    SimulatorEvent::Shutdown => {
                        println!("Shutdown signal received");
                        *self.running.lock().unwrap() = false;
                        break;
                    }
                    _ => {
                        // Обрабатываем событие всеми компонентами
                        for component in &mut self.components {
                            let new_events = component.handle_event(event.clone()).await;
                            for new_event in new_events {
                                let _ = tx.send(new_event);
                            }
                        }
                    }
                }
            }
        }

        println!("FIX Simulator stopped");
        Ok(())
    }

    pub fn stop(&self) {
        *self.running.lock().unwrap() = false;
    }
}

// Менеджер состояния ордеров
#[derive(Debug, Clone)]
pub struct Order {
    pub order_id: String,
    pub symbol: String,
    pub side: Side,
    pub price: f64,
    pub quantity: f64,
    pub filled_quantity: f64,
    pub status: OrderStatus,
    pub created_at: i64,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum OrderStatus {
    New,
    PartiallyFilled,
    Filled,
    Cancelled,
    Rejected,
}

impl Order {
    pub fn new(order_id: String, symbol: String, side: Side, price: f64, quantity: f64) -> Self {
        Self {
            order_id,
            symbol,
            side,
            price,
            quantity,
            filled_quantity: 0.0,
            status: OrderStatus::New,
            created_at: chrono::Utc::now().timestamp_millis(),
        }
    }

    pub fn remaining_quantity(&self) -> f64 {
        self.quantity - self.filled_quantity
    }

    pub fn is_active(&self) -> bool {
        matches!(self.status, OrderStatus::New | OrderStatus::PartiallyFilled)
    }
}

pub struct OrderManager {
    orders: HashMap<String, Order>,
    orders_by_symbol: HashMap<String, Vec<String>>,
}

impl OrderManager {
    pub fn new() -> Self {
        Self {
            orders: HashMap::new(),
            orders_by_symbol: HashMap::new(),
        }
    }

    pub fn add_order(&mut self, order: Order) {
        let order_id = order.order_id.clone();
        let symbol = order.symbol.clone();

        self.orders.insert(order_id.clone(), order);

        self.orders_by_symbol
            .entry(symbol)
            .or_insert_with(Vec::new)
            .push(order_id);
    }

    pub fn get_order(&self, order_id: &str) -> Option<&Order> {
        self.orders.get(order_id)
    }

    pub fn get_order_mut(&mut self, order_id: &str) -> Option<&mut Order> {
        self.orders.get_mut(order_id)
    }

    pub fn get_active_orders(&self, symbol: &str) -> Vec<&Order> {
        self.orders_by_symbol
            .get(symbol)
            .map(|order_ids| {
                order_ids.iter()
                    .filter_map(|id| self.orders.get(id))
                    .filter(|order| order.is_active())
                    .collect()
            })
            .unwrap_or_default()
    }

    pub fn cancel_order(&mut self, order_id: &str) -> Result<(), String> {
        let order = self.orders.get_mut(order_id)
            .ok_or_else(|| format!("Order {} not found", order_id))?;

        if !order.is_active() {
            return Err(format!("Order {} is not active", order_id));
        }

        order.status = OrderStatus::Cancelled;
        Ok(())
    }
}

// Logger для симулятора
pub struct SimulatorLogger {
    log_file: Option<String>,
}

impl SimulatorLogger {
    pub fn new(log_file: Option<String>) -> Self {
        Self { log_file }
    }

    pub fn log_event(&self, event: &SimulatorEvent) {
        let timestamp = chrono::Utc::now().to_rfc3339();
        println!("[{}] {:?}", timestamp, event);

        // В реальности записываем в файл
    }

    pub fn log_info(&self, message: &str) {
        let timestamp = chrono::Utc::now().to_rfc3339();
        println!("[{}] INFO: {}", timestamp, message);
    }

    pub fn log_error(&self, message: &str) {
        let timestamp = chrono::Utc::now().to_rfc3339();
        eprintln!("[{}] ERROR: {}", timestamp, message);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_order_creation() {
        let order = Order::new(
            "ORD-001".to_string(),
            "BTCUSD".to_string(),
            Side::Buy,
            50000.0,
            1.0,
        );

        assert_eq!(order.status, OrderStatus::New);
        assert_eq!(order.remaining_quantity(), 1.0);
        assert!(order.is_active());
    }

    #[test]
    fn test_order_manager() {
        let mut manager = OrderManager::new();

        let order = Order::new(
            "ORD-001".to_string(),
            "BTCUSD".to_string(),
            Side::Buy,
            50000.0,
            1.0,
        );

        manager.add_order(order);

        assert_eq!(manager.orders.len(), 1);
        assert!(manager.get_order("ORD-001").is_some());

        let active = manager.get_active_orders("BTCUSD");
        assert_eq!(active.len(), 1);

        manager.cancel_order("ORD-001").unwrap();
        let active = manager.get_active_orders("BTCUSD");
        assert_eq!(active.len(), 0);
    }

    #[test]
    fn test_config() {
        let config = SimulatorConfig::default();
        assert_eq!(config.symbols.len(), 1);
        assert_eq!(config.latency_ms, 10);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Проектировать архитектуру сложных систем с множеством компонентов
- Реализовать event-driven архитектуру
- Создать конфигурируемый и расширяемый симулятор
- Управлять состоянием ордеров в симуляторе
- Организовать логирование и мониторинг событий

Практические навыки:
- Использование trait objects для полиморфизма
- Работа с async/await и tokio channels
- Реализация Event Bus паттерна
- Управление lifecycle компонентов системы
- Создание тестируемой и расширяемой архитектуры
