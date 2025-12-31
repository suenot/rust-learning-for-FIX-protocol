# Глава 7: Настройка Rust окружения для FIX

## Цель главы
Подготовить полноценное окружение разработки для создания FIX приложений на Rust.

## Темы для освещения

### 7.1 Установка и настройка Rust
- rustup и управление версиями
- Стабильная vs nightly версия
- Компоненты: rustfmt, clippy, rust-analyzer
- Настройка IDE (VS Code, IntelliJ)

### 7.2 Структура проекта
- Cargo.toml конфигурация
- Workspace для нескольких crates
- Разделение на библиотеку и бинарники
- Feature flags

### 7.3 Основные зависимости
```toml
[dependencies]
tokio = { version = "1", features = ["full"] }
bytes = "1"
chrono = "0.4"
rust_decimal = "1"
serde = { version = "1", features = ["derive"] }
thiserror = "1"
tracing = "0.1"
```

### 7.4 FIX библиотеки для Rust
- Обзор существующих решений
- fefix - Feature-rich FIX engine
- quickfix-rust - биндинги к QuickFIX/C++
- Собственная реализация vs готовые решения
- Критерии выбора

### 7.5 Сетевые библиотеки
- tokio для асинхронного I/O
- tokio-util для кодеков
- rustls/native-tls для TLS
- TCP vs Unix sockets

### 7.6 Сериализация
- serde для структур данных
- Кастомные сериализаторы для FIX
- Производительность сериализации

### 7.7 Логирование и трейсинг
- tracing framework
- Структурированные логи
- Уровни логирования
- Ротация и хранение логов

### 7.8 Конфигурация
- config crate
- TOML/YAML конфигурация
- Environment variables
- Секреты и credentials

### 7.9 Инструменты разработки
- cargo-watch для hot reload
- cargo-edit для управления зависимостями
- cargo-audit для безопасности
- cargo-flamegraph для профилирования

## Практические задания
1. Создание нового проекта с правильной структурой
2. Настройка асинхронного runtime
3. Конфигурирование логирования
4. Базовый TCP клиент/сервер
5. Интеграция с fefix

## Код для главы
```rust
// Cargo.toml
[package]
name = "fix-trading"
version = "0.1.0"
edition = "2021"

[lib]
name = "fix_trading"
path = "src/lib.rs"

[[bin]]
name = "fix-client"
path = "src/bin/client.rs"

[[bin]]
name = "fix-server"
path = "src/bin/server.rs"

[dependencies]
tokio = { version = "1", features = ["full"] }
# ...

[dev-dependencies]
tokio-test = "0.4"
```

## Ожидаемый результат
После изучения главы читатель должен:
- Иметь настроенное окружение для FIX разработки
- Понимать структуру проекта
- Знать ключевые зависимости
- Уметь выбирать между библиотеками
- Настраивать логирование и конфигурацию
