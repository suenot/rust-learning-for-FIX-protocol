# Глава 4: Запуск FIX симулятора

## Цель главы
Развернуть полнофункциональный FIX симулятор для тестирования.

## Темы для освещения

### 4.1 Зачем нужен симулятор
- FIX API бирж недоступен для розничных трейдеров
- Безопасное тестирование стратегий
- Воспроизводимые сценарии
- Отладка без риска

### 4.2 Архитектура симулятора
```
┌─────────────────────────────────────────────┐
│              FIX Simulator                   │
├─────────────────────────────────────────────┤
│  ┌─────────────┐    ┌──────────────────┐   │
│  │ FIX Engine  │◄──►│ Matching Engine  │   │
│  └─────────────┘    └──────────────────┘   │
│         ▲                    │              │
│         │                    ▼              │
│  ┌─────────────┐    ┌──────────────────┐   │
│  │  Sessions   │    │  Market Data     │   │
│  └─────────────┘    └──────────────────┘   │
└─────────────────────────────────────────────┘
```

### 4.3 Возможности симулятора
- Поддержка FIX 4.2, 4.4, 5.0
- Order Management (D, F, G, 8)
- Market Data (V, W, X)
- Session Layer (A, 0, 1, 2, 5)
- Configurable latency
- Сценарии: fills, partial fills, rejects

### 4.4 Запуск через Docker
```bash
# Сборка образа
docker build -t fix-simulator ./simulator

# Запуск
docker run -p 9876:9876 -v $(pwd)/config:/app/config fix-simulator

# Или через docker-compose
docker-compose up -d fix-simulator
```

### 4.5 Конфигурация симулятора
```toml
# config/simulator.toml
[server]
host = "0.0.0.0"
port = 9876

[session]
sender_comp_id = "SIMULATOR"
target_comp_id = "CLIENT"
heartbeat_interval = 30

[matching]
latency_ms = 1
partial_fill_probability = 0.3
reject_probability = 0.05

[market_data]
symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
update_interval_ms = 100
```

### 4.6 Тестовые сценарии
- `scenario_normal.json` — обычная торговля
- `scenario_high_latency.json` — высокая задержка
- `scenario_rejects.json` — много отклонений
- `scenario_gaps.json` — пропуски sequence numbers

### 4.7 Мониторинг симулятора
- HTTP API для статистики
- Логи сессий
- Метрики latency

## Практические задания
1. Собрать Docker образ симулятора
2. Запустить симулятор и проверить порт
3. Подключиться telnet и отправить Logon
4. Настроить разные сценарии
5. Изучить логи симулятора

## Код для главы
```rust
// Проверка доступности симулятора
use std::net::TcpStream;
use std::time::Duration;

fn check_simulator() -> bool {
    TcpStream::connect_timeout(
        &"127.0.0.1:9876".parse().unwrap(),
        Duration::from_secs(5)
    ).is_ok()
}

#[tokio::main]
async fn main() {
    if check_simulator() {
        println!("Simulator is running!");
    } else {
        eprintln!("Simulator is not available. Run: docker-compose up -d");
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Запускать FIX симулятор
- Настраивать параметры симуляции
- Использовать тестовые сценарии
- Мониторить работу симулятора
