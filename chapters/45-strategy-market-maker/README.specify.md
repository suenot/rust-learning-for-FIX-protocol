# Глава 45: Market Making стратегия для криптовалют

## Цель главы
Изучить и реализовать стратегию маркет-мейкинга для криптовалютных бирж с использованием FIX протокола. Освоить управление спредом, инвентарем и перекосом (skew) котировок для максимизации прибыли при минимизации рисков.

## Темы для освещения

### 45.1 Основы маркет-мейкинга
- Роль маркет-мейкера на бирже
- Bid-Ask спред и источники прибыли
- Inventory risk и adverse selection
- Особенности маркет-мейкинга в криптовалютах vs традиционных рынков
- Волатильность и частота обновления котировок

### 45.2 Управление спредом (Spread Management)
- Динамическое вычисление спреда на основе волатильности
- Учет комиссий биржи в спреде
- Минимальный профитабельный спред
- Адаптация спреда к объему ордербука
- Спред в условиях высокой и низкой ликвидности

### 45.3 Управление инвентарем (Inventory Management)
- Целевая позиция (target position)
- Inventory risk и его минимизация
- Ребалансировка позиции через hedge ордера
- Максимальные лимиты позиции (long/short)
- Агрессивная ликвидация при приближении к лимитам

### 45.4 Перекос котировок (Quote Skewing)
- Skew для снижения inventory risk
- Формула skew на основе текущей позиции
- Асимметричные спреды (wider на одной стороне)
- Динамическая корректировка размеров ордеров
- Балансировка между прибылью и риском

### 45.5 Отмена и обновление ордеров
- Логика отмены старых котировок через FIX Cancel
- Условия для обновления ордеров (изменение mid-price, волатильность)
- Throttling для избежания rate limits
- Обработка partial fills перед отменой
- Race conditions при отмене и исполнении

### 45.6 Мониторинг и метрики
- PnL tracking (realized и unrealized)
- Inventory exposure в реальном времени
- Заполняемость ордеров (fill rate)
- Adverse selection ratio
- Эффективность спреда (spread capture)

## Практические задания

1. **Базовый маркет-мейкер**
   - Реализовать простого маркет-мейкера с фиксированным спредом (0.1%)
   - Размещать bid/ask ордера на расстоянии от mid-price
   - Использовать FIX NewOrderSingle для отправки лимитных ордеров
   - Обрабатывать ExecutionReport для трекинга fills

2. **Динамический спред на основе волатильности**
   - Вычислять волатильность на основе последних N сделок
   - Увеличивать спред при высокой волатильности
   - Формула: `spread = base_spread + volatility_factor * sigma`
   - Тестировать на исторических данных

3. **Inventory management с ребалансировкой**
   - Отслеживать текущую позицию (long/short)
   - При отклонении от target position корректировать размеры ордеров
   - При критическом inventory отправлять IOC ордера для принудительного закрытия
   - Логировать все ребалансировки

4. **Quote skewing**
   - Реализовать функцию вычисления skew: `skew = k * (current_inventory - target_inventory)`
   - Применять skew к bid/ask ценам: `bid_price = mid - spread/2 - skew`, `ask_price = mid + spread/2 - skew`
   - Тестировать с разными коэффициентами k
   - Измерять влияние на inventory и PnL

5. **Умная отмена ордеров**
   - Отменять ордера при изменении mid-price более чем на X%
   - Отменять ордера, если они не исполнены за T секунд
   - Использовать FIX OrderCancelRequest
   - Обрабатывать CancelReject и повторные попытки

6. **Dashboard с метриками**
   - PnL (realized и unrealized)
   - Текущий inventory и inventory risk
   - Количество fills за период
   - Средний захваченный спред
   - Adverse selection events

## Код для главы

```rust
use rust_decimal::Decimal;
use std::collections::HashMap;
use tokio::time::{Duration, Instant};

/// Конфигурация маркет-мейкера
#[derive(Debug, Clone)]
pub struct MarketMakerConfig {
    pub symbol: String,
    pub base_spread_bps: u32,           // Базовый спред в базисных пунктах
    pub order_size: Decimal,            // Размер одного ордера
    pub max_position: Decimal,          // Максимальная позиция (long или short)
    pub target_position: Decimal,       // Целевая позиция (обычно 0)
    pub skew_coefficient: Decimal,      // Коэффициент для skew расчета
    pub volatility_factor: Decimal,     // Множитель волатильности для спреда
    pub quote_refresh_ms: u64,          // Частота обновления котировок
}

/// Состояние маркет-мейкера
#[derive(Debug)]
pub struct MarketMakerState {
    pub current_position: Decimal,
    pub realized_pnl: Decimal,
    pub unrealized_pnl: Decimal,
    pub active_bids: HashMap<String, OrderInfo>,
    pub active_asks: HashMap<String, OrderInfo>,
    pub last_mid_price: Option<Decimal>,
    pub recent_volatility: Decimal,
}

#[derive(Debug, Clone)]
pub struct OrderInfo {
    pub clord_id: String,
    pub price: Decimal,
    pub quantity: Decimal,
    pub side: Side,
    pub timestamp: Instant,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

/// Основной маркет-мейкер
pub struct MarketMaker {
    config: MarketMakerConfig,
    state: MarketMakerState,
}

impl MarketMaker {
    pub fn new(config: MarketMakerConfig) -> Self {
        Self {
            config,
            state: MarketMakerState {
                current_position: Decimal::ZERO,
                realized_pnl: Decimal::ZERO,
                unrealized_pnl: Decimal::ZERO,
                active_bids: HashMap::new(),
                active_asks: HashMap::new(),
                last_mid_price: None,
                recent_volatility: Decimal::ZERO,
            },
        }
    }

    /// Вычисление динамического спреда с учетом волатильности
    pub fn calculate_spread(&self, mid_price: Decimal) -> Decimal {
        let base_spread = mid_price * Decimal::from(self.config.base_spread_bps) / Decimal::from(10000);
        let volatility_adjustment = self.state.recent_volatility * self.config.volatility_factor;
        base_spread + volatility_adjustment
    }

    /// Вычисление skew на основе текущего inventory
    pub fn calculate_skew(&self) -> Decimal {
        let inventory_deviation = self.state.current_position - self.config.target_position;
        inventory_deviation * self.config.skew_coefficient
    }

    /// Вычисление цен bid/ask с учетом спреда и skew
    pub fn calculate_quote_prices(&self, mid_price: Decimal) -> (Decimal, Decimal) {
        let spread = self.calculate_spread(mid_price);
        let skew = self.calculate_skew();

        let bid_price = mid_price - spread / Decimal::from(2) - skew;
        let ask_price = mid_price + spread / Decimal::from(2) - skew;

        (bid_price, ask_price)
    }

    /// Корректировка размеров ордеров на основе inventory
    pub fn adjust_order_sizes(&self) -> (Decimal, Decimal) {
        let inventory_ratio = (self.state.current_position - self.config.target_position)
            / self.config.max_position;

        // Если позиция слишком long, уменьшаем размер bid и увеличиваем ask
        let bid_size = if inventory_ratio > Decimal::ZERO {
            self.config.order_size * (Decimal::ONE - inventory_ratio.abs())
        } else {
            self.config.order_size
        };

        let ask_size = if inventory_ratio < Decimal::ZERO {
            self.config.order_size * (Decimal::ONE - inventory_ratio.abs())
        } else {
            self.config.order_size
        };

        (bid_size.max(Decimal::ZERO), ask_size.max(Decimal::ZERO))
    }

    /// Проверка, нужна ли агрессивная ребалансировка
    pub fn needs_aggressive_rebalance(&self) -> Option<Side> {
        let position_ratio = self.state.current_position.abs() / self.config.max_position;

        if position_ratio > Decimal::from_str_exact("0.8").unwrap() {
            if self.state.current_position > Decimal::ZERO {
                Some(Side::Sell) // Слишком long, нужно продавать
            } else {
                Some(Side::Buy) // Слишком short, нужно покупать
            }
        } else {
            None
        }
    }

    /// Обновление позиции после fill
    pub fn update_position(&mut self, side: Side, quantity: Decimal, price: Decimal) {
        match side {
            Side::Buy => {
                self.state.current_position += quantity;
                self.state.realized_pnl -= quantity * price; // Потратили деньги
            }
            Side::Sell => {
                self.state.current_position -= quantity;
                self.state.realized_pnl += quantity * price; // Получили деньги
            }
        }
    }

    /// Вычисление unrealized PnL
    pub fn calculate_unrealized_pnl(&mut self, current_price: Decimal) {
        self.state.unrealized_pnl = self.state.current_position * current_price;
    }

    /// Проверка, нужно ли обновить котировки
    pub fn should_refresh_quotes(&self, current_mid: Decimal) -> bool {
        if let Some(last_mid) = self.state.last_mid_price {
            let price_change = ((current_mid - last_mid) / last_mid).abs();
            // Обновляем если цена изменилась более чем на 0.05%
            price_change > Decimal::from_str_exact("0.0005").unwrap()
        } else {
            true // Первый раз - всегда обновляем
        }
    }

    /// Обновление волатильности (упрощенная версия)
    pub fn update_volatility(&mut self, price_changes: &[Decimal]) {
        if price_changes.is_empty() {
            return;
        }

        // Вычисляем стандартное отклонение процентных изменений
        let mean = price_changes.iter().sum::<Decimal>() / Decimal::from(price_changes.len());
        let variance = price_changes.iter()
            .map(|&x| (x - mean).powi(2))
            .sum::<Decimal>() / Decimal::from(price_changes.len());

        self.state.recent_volatility = variance.sqrt().unwrap_or(Decimal::ZERO);
    }

    /// Получение метрик для мониторинга
    pub fn get_metrics(&self) -> MarketMakerMetrics {
        MarketMakerMetrics {
            position: self.state.current_position,
            realized_pnl: self.state.realized_pnl,
            unrealized_pnl: self.state.unrealized_pnl,
            total_pnl: self.state.realized_pnl + self.state.unrealized_pnl,
            position_ratio: self.state.current_position / self.config.max_position,
            active_bids: self.state.active_bids.len(),
            active_asks: self.state.active_asks.len(),
            volatility: self.state.recent_volatility,
        }
    }
}

#[derive(Debug)]
pub struct MarketMakerMetrics {
    pub position: Decimal,
    pub realized_pnl: Decimal,
    pub unrealized_pnl: Decimal,
    pub total_pnl: Decimal,
    pub position_ratio: Decimal,
    pub active_bids: usize,
    pub active_asks: usize,
    pub volatility: Decimal,
}

/// Пример использования маркет-мейкера
pub async fn run_market_maker_example() {
    let config = MarketMakerConfig {
        symbol: "BTC/USDT".to_string(),
        base_spread_bps: 10, // 0.1%
        order_size: Decimal::from_str_exact("0.01").unwrap(),
        max_position: Decimal::from_str_exact("0.5").unwrap(),
        target_position: Decimal::ZERO,
        skew_coefficient: Decimal::from_str_exact("0.0001").unwrap(),
        volatility_factor: Decimal::from_str_exact("2.0").unwrap(),
        quote_refresh_ms: 1000,
    };

    let mut mm = MarketMaker::new(config);

    // Симуляция работы
    let mid_price = Decimal::from(50000);

    // 1. Вычисляем цены котировок
    let (bid_price, ask_price) = mm.calculate_quote_prices(mid_price);
    println!("Bid: {}, Ask: {}", bid_price, ask_price);

    // 2. Корректируем размеры на основе inventory
    let (bid_size, ask_size) = mm.adjust_order_sizes();
    println!("Bid size: {}, Ask size: {}", bid_size, ask_size);

    // 3. Симулируем fill на bid
    mm.update_position(Side::Buy, Decimal::from_str_exact("0.01").unwrap(), bid_price);

    // 4. Проверяем метрики
    let metrics = mm.get_metrics();
    println!("Position: {}, PnL: {}", metrics.position, metrics.total_pnl);

    // 5. Проверяем необходимость ребалансировки
    if let Some(side) = mm.needs_aggressive_rebalance() {
        println!("Aggressive rebalance needed: {:?}", side);
    }
}
```

## Ожидаемый результат

После завершения главы студент должен:

1. **Понимать основы маркет-мейкинга:**
   - Как маркет-мейкер зарабатывает на спреде
   - Риски inventory и adverse selection
   - Специфику криптовалютных рынков

2. **Уметь управлять спредом:**
   - Вычислять динамический спред на основе волатильности
   - Учитывать комиссии в расчетах
   - Адаптироваться к рыночным условиям

3. **Владеть техниками inventory management:**
   - Отслеживать текущую позицию
   - Использовать skew для балансировки
   - Проводить агрессивную ребалансировку при необходимости

4. **Реализовать полноценного маркет-мейкера:**
   - Размещение и отмена ордеров через FIX
   - Обработка частичных исполнений
   - Мониторинг метрик и PnL
   - Адаптация к изменяющимся рыночным условиям

5. **Оптимизировать стратегию:**
   - Находить оптимальные параметры (spread, skew coefficient)
   - Минимизировать inventory risk
   - Максимизировать spread capture
   - Избегать adverse selection
