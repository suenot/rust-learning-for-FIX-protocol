# FIX Protocol Trading Course on Rust

Практический курс по FIX протоколу для алготрейдинга на языке Rust.

## О курсе

Этот курс научит вас:
- Понимать FIX протокол на глубоком уровне
- Разрабатывать FIX клиенты и серверы на Rust
- Создавать торговые стратегии
- Работать с симулятором биржи для тестирования

## FIX API на криптобиржах

> **Важно:** FIX API на криптобиржах доступен только институциональным клиентам.
> Для изучения протокола мы используем локальный симулятор.

| Биржа | FIX доступ | Требования |
|-------|-----------|------------|
| **Binance** | Только институционалы | Заявка + одобрение + объёмы |
| **Coinbase** | Coinbase Prime | Институциональный аккаунт |
| **Kraken** | По заявке | Верификация + заявка |
| **OKX** | Институционалы | Заявка + одобрение |
| **Bybit** | Институционалы | Заявка + объёмы |
| **Deribit** | По заявке | Заявка на доступ |

Для розничных трейдеров биржи предоставляют REST и WebSocket API.

## Rust библиотеки для FIX протокола

| Библиотека | Описание | FIX версии | Статус |
|------------|----------|------------|--------|
| [**FerrumFIX (fefix)**](https://github.com/ferrumfix/ferrumfix) | Наиболее полная реализация FIX. Парсинг, валидация, сериализация. Интеграция с Tokio. | 4.2, 4.4, 5.0 SP2 | Активная разработка |
| [**ForgeFIX**](https://lib.rs/crates/forgefix) | Клиентская библиотека для buy-side. Оптимизирована для ордеров. | 4.2 | Стабильная |
| [**fix-rs**](https://crates.io/crates/fix-rs) | Легковесный FIX engine. | 4.x | Минимальная |
| [**HotFIX**](https://crates.io/keywords/fix) | Кодогенерация и derive-макросы для FIX. | 4.x | Разработка |

### FerrumFIX (рекомендуется для курса)

```toml
[dependencies]
fefix = "0.8"
```

**Возможности:**
- Парсинг и валидация FIX сообщений
- Множество кодировок: Tag=Value, JSON, (планируется FIXML, SBE, FAST)
- Слоистая архитектура по модели OSI
- Кодогенерация из FIX Dictionary
- 429+ звёзд на GitHub, MIT/Apache 2.0 лицензия

> **Примечание:** FerrumFIX ещё не достиг версии 1.0 и активно развивается.
> В курсе мы также реализуем собственный FIX engine для глубокого понимания протокола.

### Альтернативы на других языках

| Язык | Библиотека | Примечание |
|------|------------|------------|
| C++ | [QuickFIX](https://github.com/quickfix/quickfix) | Индустриальный стандарт |
| Java | [QuickFIX/J](https://github.com/quickfix-j/quickfixj) | Популярна в enterprise |
| Python | [simplefix](https://github.com/da4089/simplefix) | Для прототипов |
| Go | [quickfix/go](https://github.com/quickfixgo/quickfix) | Порт QuickFIX |

## Структура курса

### Модуль 1: Быстрый старт (4 главы)
- `01-hello-fix` — Первое FIX сообщение
- `02-fix-message-anatomy` — Анатомия FIX сообщения
- `03-dev-environment` — Настройка окружения Rust
- `04-simulator-setup` — Запуск FIX симулятора

### Модуль 2: FIX протокол — основы (6 глав)
- `05-session-layer` — Сессионный уровень
- `06-logon-logout` — Установление и завершение сессии
- `07-heartbeat-testrequest` — Поддержание соединения
- `08-sequence-numbers` — Порядковые номера
- `09-message-recovery` — Восстановление сообщений
- `10-reject-handling` — Обработка ошибок

### Модуль 3: FIX протокол — сообщения (5 глав)
- `11-message-structure` — Структура: Header, Body, Trailer
- `12-data-types` — Типы данных FIX
- `13-common-tags` — Основные теги
- `14-repeating-groups` — Повторяющиеся группы
- `15-fix-dictionary` — FIX словари и кастомизация

### Модуль 4: Реализация на Rust (6 глав)
- `16-rust-fix-parser` — Парсер FIX сообщений
- `17-rust-fix-encoder` — Кодировщик сообщений
- `18-rust-tcp-client` — TCP клиент на tokio
- `19-rust-session-manager` — Менеджер сессий
- `20-rust-message-store` — Хранилище сообщений
- `21-rust-fix-engine` — Собираем FIX engine

### Модуль 5: Order Management (6 глав)
- `22-new-order-single` — Создание заявки (D)
- `23-execution-report` — Отчёт об исполнении (8)
- `24-order-cancel` — Отмена заявки (F)
- `25-order-replace` — Модификация заявки (G)
- `26-order-status` — Запрос статуса (H)
- `27-order-types` — Типы заявок: Market, Limit, Stop

### Модуль 6: Market Data (5 глав)
- `28-market-data-request` — Подписка на данные (V)
- `29-market-data-snapshot` — Снапшот стакана (W)
- `30-market-data-incremental` — Инкрементальные обновления (X)
- `31-order-book-building` — Построение Order Book
- `32-bbo-spread` — BBO и расчёт спреда

### Модуль 7: FIX симулятор (4 главы)
- `33-simulator-architecture` — Архитектура симулятора
- `34-simulator-matching-engine` — Matching Engine
- `35-simulator-market-data` — Генерация Market Data
- `36-simulator-scenarios` — Сценарии тестирования

### Модуль 8: Базовые стратегии (8 глав)
- `37-strategy-interface` — Интерфейс стратегии
- `38-strategy-grid-bot` — Grid Bot
- `39-strategy-dca` — DCA (Dollar Cost Averaging)
- `40-strategy-twap` — TWAP
- `41-strategy-vwap` — VWAP
- `42-strategy-iceberg` — Iceberg Orders
- `43-strategy-sniper` — Sniper Bot
- `44-strategy-trailing` — Trailing Stop

### Модуль 9: Продвинутые стратегии (8 глав)
- `45-strategy-market-maker` — Market Making
- `46-strategy-arbitrage` — Арбитраж между площадками
- `47-strategy-triangular` — Треугольный арбитраж
- `48-strategy-funding-arb` — Funding Rate арбитраж
- `49-strategy-basis-trade` — Basis Trade
- `50-strategy-pairs` — Pairs Trading
- `51-strategy-momentum` — Momentum
- `52-strategy-mean-reversion` — Mean Reversion

### Модуль 10: Риск менеджмент (5 глав)
- `53-position-tracking` — Трекинг позиций и PnL
- `54-risk-limits` — Лимиты и ограничения
- `55-drawdown-control` — Контроль просадки
- `56-kill-switch` — Kill Switch
- `57-portfolio-risk` — Портфельный риск

### Модуль 11: Production (5 глав)
- `58-logging-audit` — Логирование и аудит
- `59-monitoring` — Мониторинг и метрики
- `60-backtesting` — Backtesting framework
- `61-paper-trading` — Paper Trading
- `62-deployment` — Deployment и инфраструктура

## Требования

- Rust 1.70+
- Базовые знания Rust
- Понимание TCP/IP
- Docker (для симулятора)
- Python 3.8+ (для проверки симулятора)

## Быстрый старт

Главы курса пока описаны планами (`README.specify.md`), код появляется по мере написания глав. FIX-симулятор уже готов: это QuickFIX/J Executor в роли биржи. Он принимает сессии FIX 4.2 и FIX 4.4 на порту 9876 (`SenderCompID=SIMULATOR`, `TargetCompID=CLIENT`) и исполняет лимитные и рыночные ордера.

```bash
# Клонируем репозиторий
git clone https://github.com/suenot/rust-learning-for-FIX-protocol.git
cd rust-learning-for-FIX-protocol

# Запускаем симулятор
docker compose up -d fix-simulator

# Проверяем: Logon, лимитный ордер, ExecutionReport (New, затем Filled)
python3 scripts/fix_smoke.py --wait 60
```

Если порт 9876 занят, задайте другой: `FIX_SIM_PORT=9877 docker compose up -d fix-simulator`, затем `python3 scripts/fix_smoke.py --port 9877`.

Настройки симулятора лежат в `simulator/config/executor.cfg`: сессии, типы ордеров, цена для рыночных ордеров. После правки достаточно `docker compose restart fix-simulator`. Логи сессий пишутся в `logs/`.

## Лицензия

MIT
