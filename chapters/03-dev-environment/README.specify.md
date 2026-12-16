# Глава 3: Настройка окружения разработки

## Цель главы
Полностью настроить окружение для разработки FIX приложений на Rust.

## Темы для освещения

### 3.1 Установка Rust
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
rustup default stable
rustup component add clippy rustfmt rust-analyzer
```

### 3.2 IDE настройка
- VS Code + rust-analyzer
- Полезные расширения
- Настройка отладчика

### 3.3 Структура проекта
```
fix-trading/
├── Cargo.toml
├── src/
│   ├── lib.rs
│   ├── main.rs
│   ├── protocol/      # FIX парсер и encoder
│   ├── session/       # Управление сессией
│   ├── strategy/      # Торговые стратегии
│   └── simulator/     # FIX симулятор
├── examples/
├── tests/
└── benches/
```

### 3.4 Зависимости Cargo.toml
```toml
[package]
name = "fix-trading"
version = "0.1.0"
edition = "2021"

[dependencies]
tokio = { version = "1", features = ["full"] }
bytes = "1"
chrono = { version = "0.4", features = ["serde"] }
rust_decimal = { version = "1", features = ["serde"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"
thiserror = "1"
tracing = "0.1"
tracing-subscriber = { version = "0.3", features = ["env-filter"] }
uuid = { version = "1", features = ["v4"] }

[dev-dependencies]
tokio-test = "0.4"
criterion = "0.5"
```

### 3.5 Docker для симулятора
```yaml
# docker-compose.yml
version: '3.8'
services:
  fix-simulator:
    build: ./simulator
    ports:
      - "${FIX_SIM_PORT:-9876}:9876"
    volumes:
      - ./simulator/config:/app/config:ro
      - ./logs:/app/logs
```

### 3.6 Инструменты разработки
- `cargo watch` — автоперезапуск
- `cargo clippy` — линтер
- `cargo fmt` — форматирование
- `cargo test` — тесты
- `cargo bench` — бенчмарки

### 3.7 Логирование
```rust
use tracing::{info, debug, error, Level};
use tracing_subscriber::FmtSubscriber;

fn setup_logging() {
    let subscriber = FmtSubscriber::builder()
        .with_max_level(Level::DEBUG)
        .finish();
    tracing::subscriber::set_global_default(subscriber).unwrap();
}
```

## Практические задания
1. Установить Rust и настроить IDE
2. Создать проект с правильной структурой
3. Настроить Docker compose
4. Настроить логирование
5. Запустить первый тест

## Ожидаемый результат
После изучения главы читатель должен:
- Иметь полностью настроенное окружение
- Понимать структуру проекта
- Уметь запускать тесты и бенчмарки
- Использовать инструменты разработки
