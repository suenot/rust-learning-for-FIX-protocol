# Глава 35: Генерация Market Data в симуляторе

## Цель главы
Реализовать генератор рыночных данных для симулятора, создать различные модели движения цены, научиться генерировать реалистичные снапшоты и инкрементальные обновления Order Book.

## Темы для освещения

### 35.1 Модели движения цены
- Random Walk (Geometric Brownian Motion)
- Mean Reversion
- Trend Following
- Sine Wave (для тестирования)
- Replay исторических данных

### 35.2 Генерация Order Book
- Синтетический Order Book вокруг текущей цены
- Распределение ликвидности по уровням
- Динамическое обновление уровней
- Realistic spread и depth

### 35.3 Market Data сообщения
- MarketDataSnapshotFullRefresh (W)
- MarketDataIncrementalRefresh (X)
- Периодичность обновлений
- Throttling и batching

### 35.4 Реалистичность симуляции
- Микроструктура рынка
- Bid-Ask Spread dynamics
- Volume distribution
- Time-of-day patterns
- Volatility clustering

## Практические задания

1. Реализовать генератор цен на основе Random Walk
2. Создать генератор синтетического Order Book
3. Реализовать периодическую отправку Market Data
4. Добавить Mean Reversion модель
5. Реализовать replay исторических данных

## Код для главы

```rust
use rand::Rng;
use rand_distr::{Distribution, Normal};
use std::collections::BTreeMap;

// Параметры генератора Market Data
#[derive(Debug, Clone)]
pub struct MarketDataConfig {
    pub initial_price: f64,
    pub volatility: f64,        // Годовая волатильность (0.2 = 20%)
    pub tick_size: f64,
    pub spread_bps: f64,         // Спред в basis points
    pub depth_levels: usize,     // Количество уровней в Order Book
    pub base_liquidity: f64,     // Базовый объём на уровне
    pub update_interval_ms: u64, // Частота обновлений
}

impl Default for MarketDataConfig {
    fn default() -> Self {
        Self {
            initial_price: 50000.0,
            volatility: 0.5,  // 50% годовых (криптовалюты)
            tick_size: 0.01,
            spread_bps: 5.0,  // 5 basis points
            depth_levels: 10,
            base_liquidity: 1.0,
            update_interval_ms: 100,
        }
    }
}

// Модель движения цены
pub trait PriceModel: Send + Sync {
    fn next_price(&mut self, current_price: f64, dt: f64) -> f64;
}

// Geometric Brownian Motion (Random Walk)
pub struct RandomWalkModel {
    volatility: f64,
    drift: f64,
    rng: rand::rngs::ThreadRng,
    normal: Normal<f64>,
}

impl RandomWalkModel {
    pub fn new(volatility: f64, drift: f64) -> Self {
        Self {
            volatility,
            drift,
            rng: rand::thread_rng(),
            normal: Normal::new(0.0, 1.0).unwrap(),
        }
    }
}

impl PriceModel for RandomWalkModel {
    fn next_price(&mut self, current_price: f64, dt: f64) -> f64 {
        let z = self.normal.sample(&mut self.rng);
        let drift_component = self.drift * dt;
        let diffusion_component = self.volatility * dt.sqrt() * z;

        current_price * (1.0 + drift_component + diffusion_component)
    }
}

// Mean Reversion модель
pub struct MeanReversionModel {
    mean_price: f64,
    reversion_speed: f64,
    volatility: f64,
    rng: rand::rngs::ThreadRng,
    normal: Normal<f64>,
}

impl MeanReversionModel {
    pub fn new(mean_price: f64, reversion_speed: f64, volatility: f64) -> Self {
        Self {
            mean_price,
            reversion_speed,
            volatility,
            rng: rand::thread_rng(),
            normal: Normal::new(0.0, 1.0).unwrap(),
        }
    }
}

impl PriceModel for MeanReversionModel {
    fn next_price(&mut self, current_price: f64, dt: f64) -> f64 {
        let z = self.normal.sample(&mut self.rng);
        let mean_reversion = self.reversion_speed * (self.mean_price - current_price) * dt;
        let diffusion = self.volatility * dt.sqrt() * z;

        current_price + mean_reversion + diffusion
    }
}

// Sine Wave (для тестирования стратегий)
pub struct SineWaveModel {
    amplitude: f64,
    period: f64,
    time: f64,
    base_price: f64,
}

impl SineWaveModel {
    pub fn new(base_price: f64, amplitude: f64, period: f64) -> Self {
        Self {
            amplitude,
            period,
            time: 0.0,
            base_price,
        }
    }
}

impl PriceModel for SineWaveModel {
    fn next_price(&mut self, _current_price: f64, dt: f64) -> f64 {
        self.time += dt;
        let angle = 2.0 * std::f64::consts::PI * self.time / self.period;
        self.base_price + self.amplitude * angle.sin()
    }
}

// Уровень Order Book
#[derive(Debug, Clone)]
pub struct BookLevel {
    pub price: f64,
    pub size: f64,
}

// Синтетический Order Book
#[derive(Debug, Clone)]
pub struct SyntheticOrderBook {
    pub symbol: String,
    pub mid_price: f64,
    pub bids: Vec<BookLevel>,
    pub asks: Vec<BookLevel>,
    pub timestamp: i64,
}

// Генератор Market Data
pub struct MarketDataGenerator {
    config: MarketDataConfig,
    price_model: Box<dyn PriceModel>,
    current_price: f64,
    current_book: Option<SyntheticOrderBook>,
    rng: rand::rngs::ThreadRng,
}

impl MarketDataGenerator {
    pub fn new(config: MarketDataConfig, price_model: Box<dyn PriceModel>) -> Self {
        Self {
            current_price: config.initial_price,
            price_model,
            config,
            current_book: None,
            rng: rand::thread_rng(),
        }
    }

    pub fn with_random_walk(config: MarketDataConfig) -> Self {
        let model = Box::new(RandomWalkModel::new(config.volatility, 0.0));
        Self::new(config, model)
    }

    pub fn with_mean_reversion(config: MarketDataConfig) -> Self {
        let model = Box::new(MeanReversionModel::new(
            config.initial_price,
            0.1,
            config.volatility,
        ));
        Self::new(config, model)
    }

    // Генерация следующего снапшота
    pub fn generate_snapshot(&mut self, symbol: String) -> SyntheticOrderBook {
        // Обновляем цену
        let dt = self.config.update_interval_ms as f64 / 1000.0;
        self.current_price = self.price_model.next_price(self.current_price, dt);

        // Округляем до tick size
        self.current_price = self.round_to_tick(self.current_price);

        // Генерируем Order Book
        let book = self.generate_order_book(symbol);
        self.current_book = Some(book.clone());

        book
    }

    fn generate_order_book(&mut self, symbol: String) -> SyntheticOrderBook {
        let half_spread = self.current_price * self.config.spread_bps / 20000.0;
        let best_bid = self.round_to_tick(self.current_price - half_spread);
        let best_ask = self.round_to_tick(self.current_price + half_spread);

        let mut bids = Vec::new();
        let mut asks = Vec::new();

        // Генерируем уровни
        for i in 0..self.config.depth_levels {
            // Bid levels (убывающие цены)
            let bid_price = self.round_to_tick(best_bid - i as f64 * self.config.tick_size);
            let bid_size = self.generate_level_size(i);
            bids.push(BookLevel {
                price: bid_price,
                size: bid_size,
            });

            // Ask levels (возрастающие цены)
            let ask_price = self.round_to_tick(best_ask + i as f64 * self.config.tick_size);
            let ask_size = self.generate_level_size(i);
            asks.push(BookLevel {
                price: ask_price,
                size: ask_size,
            });
        }

        SyntheticOrderBook {
            symbol,
            mid_price: self.current_price,
            bids,
            asks,
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    fn generate_level_size(&mut self, level: usize) -> f64 {
        // Ликвидность уменьшается с удалением от лучшей цены
        let decay = (-0.1 * level as f64).exp();
        let base_size = self.config.base_liquidity * decay;

        // Добавляем случайность
        let noise = self.rng.gen_range(0.8..1.2);

        self.round_to_lot_size(base_size * noise)
    }

    fn round_to_tick(&self, price: f64) -> f64 {
        (price / self.config.tick_size).round() * self.config.tick_size
    }

    fn round_to_lot_size(&self, size: f64) -> f64 {
        (size * 100.0).round() / 100.0
    }

    pub fn get_current_price(&self) -> f64 {
        self.current_price
    }

    pub fn get_current_book(&self) -> Option<&SyntheticOrderBook> {
        self.current_book.as_ref()
    }
}

// Конвертер в FIX сообщения
pub struct MarketDataConverter;

impl MarketDataConverter {
    // Конвертация в MarketDataSnapshotFullRefresh
    pub fn to_snapshot_message(book: &SyntheticOrderBook, md_req_id: &str) -> String {
        let mut message = format!(
            "8=FIX.4.4|9=XXX|35=W|49=SIM|56=CLIENT|34=1|52={}|",
            chrono::Utc::now().format("%Y%m%d-%H:%M:%S%.3f")
        );

        message.push_str(&format!("262={}|", md_req_id));
        message.push_str(&format!("55={}|", book.symbol));

        // NoMDEntries
        let num_entries = book.bids.len() + book.asks.len();
        message.push_str(&format!("268={}|", num_entries));

        // Bids
        for bid in &book.bids {
            message.push_str("269=0|");  // Bid
            message.push_str(&format!("270={}|", bid.price));
            message.push_str(&format!("271={}|", bid.size));
        }

        // Asks
        for ask in &book.asks {
            message.push_str("269=1|");  // Offer
            message.push_str(&format!("270={}|", ask.price));
            message.push_str(&format!("271={}|", ask.size));
        }

        message.push_str("10=XXX|");
        message
    }

    // Конвертация в MarketDataIncrementalRefresh
    pub fn to_incremental_message(
        symbol: &str,
        updates: Vec<(String, f64, f64)>,  // (action, price, size)
    ) -> String {
        let mut message = format!(
            "8=FIX.4.4|9=XXX|35=X|49=SIM|56=CLIENT|34=1|52={}|",
            chrono::Utc::now().format("%Y%m%d-%H:%M:%S%.3f")
        );

        message.push_str(&format!("268={}|", updates.len()));

        for (action, price, size) in updates {
            message.push_str(&format!("279={}|", action));
            message.push_str(&format!("270={}|", price));
            message.push_str(&format!("271={}|", size));
        }

        message.push_str("10=XXX|");
        message
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_random_walk() {
        let mut model = RandomWalkModel::new(0.2, 0.0);
        let price = 100.0;
        let dt = 1.0 / 365.0;  // 1 день

        let new_price = model.next_price(price, dt);

        // Цена должна измениться, но остаться положительной
        assert!(new_price > 0.0);
        assert_ne!(new_price, price);
    }

    #[test]
    fn test_mean_reversion() {
        let mean = 100.0;
        let mut model = MeanReversionModel::new(mean, 0.1, 0.1);

        // Начинаем далеко от среднего
        let mut price = 120.0;

        // После многих шагов должны двигаться к среднему
        for _ in 0..100 {
            price = model.next_price(price, 0.1);
        }

        // Не гарантированно, но вероятно будем ближе к среднему
        assert!(price < 120.0);
    }

    #[test]
    fn test_sine_wave() {
        let mut model = SineWaveModel::new(100.0, 10.0, 10.0);

        let price1 = model.next_price(0.0, 0.0);
        let price2 = model.next_price(0.0, 2.5);  // 1/4 периода
        let price3 = model.next_price(0.0, 5.0);  // 1/2 периода

        assert!((price1 - 100.0).abs() < 0.1);
        assert!(price2 > 100.0);  // На подъёме
        assert!((price3 - 100.0).abs() < 0.1);
    }

    #[test]
    fn test_order_book_generation() {
        let config = MarketDataConfig::default();
        let mut generator = MarketDataGenerator::with_random_walk(config);

        let book = generator.generate_snapshot("BTCUSD".to_string());

        assert_eq!(book.bids.len(), 10);
        assert_eq!(book.asks.len(), 10);

        // Лучший bid < лучший ask
        assert!(book.bids[0].price < book.asks[0].price);

        // Bid цены убывают
        for i in 1..book.bids.len() {
            assert!(book.bids[i].price < book.bids[i - 1].price);
        }

        // Ask цены возрастают
        for i in 1..book.asks.len() {
            assert!(book.asks[i].price > book.asks[i - 1].price);
        }
    }

    #[test]
    fn test_market_data_converter() {
        let book = SyntheticOrderBook {
            symbol: "BTCUSD".to_string(),
            mid_price: 50000.0,
            bids: vec![BookLevel { price: 49999.0, size: 1.0 }],
            asks: vec![BookLevel { price: 50001.0, size: 1.0 }],
            timestamp: 0,
        };

        let message = MarketDataConverter::to_snapshot_message(&book, "MD-001");

        assert!(message.contains("35=W"));
        assert!(message.contains("55=BTCUSD"));
        assert!(message.contains("268=2"));  // 2 entries
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать различные модели движения цены
- Генерировать реалистичные Order Books
- Создавать FIX Market Data сообщения
- Настраивать параметры генератора для разных сценариев
- Тестировать стратегии на синтетических данных

Практические навыки:
- Использование trait objects для полиморфизма
- Работа с rand и статистическими распределениями
- Реализация финансовых моделей в Rust
- Генерация детерминированных и случайных данных
- Конвертация между бизнес-объектами и протокольными сообщениями
