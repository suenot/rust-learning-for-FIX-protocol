# Глава 32: Best Bid/Offer и расчёт спреда

## Цель главы
Изучить методы извлечения Best Bid/Offer (BBO) из Order Book, научиться рассчитывать различные метрики спреда, mid price и другие важные индикаторы ликвидности рынка.

## Темы для освещения

### 32.1 Best Bid/Offer (BBO)
- Определение лучших цен bid и ask
- Top of Book vs Full Book
- Агрегация ликвидности на одном уровне
- Обновление BBO при изменениях Order Book

### 32.2 Виды спредов
- Absolute Spread = Ask - Bid
- Relative Spread = (Ask - Bid) / Mid Price
- Percentage Spread = Relative Spread * 100%
- Basis Point Spread (bps)

### 32.3 Mid Price и его применение
- Mid Price = (Ask + Bid) / 2
- Weighted Mid Price с учётом объёмов
- Использование mid price в стратегиях
- Сглаживание mid price для снижения шума

### 32.4 Метрики ликвидности
- Bid-Ask Spread как мера ликвидности
- Depth at Best - объём на лучших уровнях
- Imbalance = (BidSize - AskSize) / (BidSize + AskSize)
- Micro price для высокочастотной торговли

## Практические задания

1. Реализовать структуру BBO с автоматическим обновлением
2. Создать калькулятор различных типов спреда
3. Реализовать вычисление weighted mid price
4. Добавить расчёт order book imbalance
5. Создать систему мониторинга метрик ликвидности

## Код для главы

```rust
use std::collections::BTreeMap;

#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct OrderedFloat(f64);

impl OrderedFloat {
    pub fn new(value: f64) -> Self {
        Self(value)
    }

    pub fn value(&self) -> f64 {
        self.0
    }
}

impl Eq for OrderedFloat {}

impl Ord for OrderedFloat {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        self.partial_cmp(other).unwrap_or(std::cmp::Ordering::Equal)
    }
}

// Структура Best Bid/Offer
#[derive(Debug, Clone)]
pub struct BBO {
    pub bid_price: f64,
    pub bid_size: f64,
    pub ask_price: f64,
    pub ask_size: f64,
    pub timestamp: i64,
}

impl BBO {
    pub fn new(bid_price: f64, bid_size: f64, ask_price: f64, ask_size: f64) -> Self {
        Self {
            bid_price,
            bid_size,
            ask_price,
            ask_size,
            timestamp: chrono::Utc::now().timestamp_millis(),
        }
    }

    // Absolute spread
    pub fn spread(&self) -> f64 {
        self.ask_price - self.bid_price
    }

    // Mid price
    pub fn mid_price(&self) -> f64 {
        (self.ask_price + self.bid_price) / 2.0
    }

    // Weighted mid price
    pub fn weighted_mid_price(&self) -> f64 {
        let total_size = self.bid_size + self.ask_size;
        if total_size == 0.0 {
            return self.mid_price();
        }
        (self.ask_price * self.bid_size + self.bid_price * self.ask_size) / total_size
    }

    // Micro price (для HFT)
    pub fn micro_price(&self) -> f64 {
        self.weighted_mid_price()
    }

    // Relative spread
    pub fn relative_spread(&self) -> f64 {
        let mid = self.mid_price();
        if mid == 0.0 {
            return 0.0;
        }
        self.spread() / mid
    }

    // Percentage spread
    pub fn percentage_spread(&self) -> f64 {
        self.relative_spread() * 100.0
    }

    // Basis point spread
    pub fn bps_spread(&self) -> f64 {
        self.relative_spread() * 10000.0
    }

    // Order book imbalance
    pub fn imbalance(&self) -> f64 {
        let total = self.bid_size + self.ask_size;
        if total == 0.0 {
            return 0.0;
        }
        (self.bid_size - self.ask_size) / total
    }

    // Проверка на crossed market (bid >= ask)
    pub fn is_crossed(&self) -> bool {
        self.bid_price >= self.ask_price
    }

    // Проверка на locked market (bid == ask)
    pub fn is_locked(&self) -> bool {
        (self.bid_price - self.ask_price).abs() < 1e-8
    }
}

// Калькулятор метрик для Order Book
pub struct OrderBookMetrics {
    pub symbol: String,
    bids: BTreeMap<OrderedFloat, f64>,
    asks: BTreeMap<OrderedFloat, f64>,
}

impl OrderBookMetrics {
    pub fn new(symbol: String) -> Self {
        Self {
            symbol,
            bids: BTreeMap::new(),
            asks: BTreeMap::new(),
        }
    }

    pub fn update_level(&mut self, is_bid: bool, price: f64, size: f64) {
        let price_key = OrderedFloat::new(price);
        if is_bid {
            if size > 0.0 {
                self.bids.insert(price_key, size);
            } else {
                self.bids.remove(&price_key);
            }
        } else {
            if size > 0.0 {
                self.asks.insert(price_key, size);
            } else {
                self.asks.remove(&price_key);
            }
        }
    }

    pub fn get_bbo(&self) -> Option<BBO> {
        let best_bid = self.bids.iter().next_back()?;
        let best_ask = self.asks.iter().next()?;

        Some(BBO::new(
            best_bid.0.value(),
            *best_bid.1,
            best_ask.0.value(),
            *best_ask.1,
        ))
    }

    // Depth at top N levels
    pub fn get_depth(&self, levels: usize) -> (f64, f64) {
        let bid_depth: f64 = self.bids.iter()
            .rev()
            .take(levels)
            .map(|(_, size)| size)
            .sum();

        let ask_depth: f64 = self.asks.iter()
            .take(levels)
            .map(|(_, size)| size)
            .sum();

        (bid_depth, ask_depth)
    }

    // Volume-weighted average price для top N levels
    pub fn get_vwap(&self, levels: usize) -> (f64, f64) {
        let bid_vwap = self.calculate_vwap(&self.bids, levels, true);
        let ask_vwap = self.calculate_vwap(&self.asks, levels, false);
        (bid_vwap, ask_vwap)
    }

    fn calculate_vwap(&self, book_side: &BTreeMap<OrderedFloat, f64>, levels: usize, is_bid: bool) -> f64 {
        let iter: Box<dyn Iterator<Item = _>> = if is_bid {
            Box::new(book_side.iter().rev())
        } else {
            Box::new(book_side.iter())
        };

        let mut total_value = 0.0;
        let mut total_volume = 0.0;

        for (price, size) in iter.take(levels) {
            total_value += price.value() * size;
            total_volume += size;
        }

        if total_volume == 0.0 {
            0.0
        } else {
            total_value / total_volume
        }
    }

    // Accumulated depth до определённой цены
    pub fn get_accumulated_depth_to_price(&self, target_price: f64, is_bid: bool) -> f64 {
        if is_bid {
            self.bids.iter()
                .rev()
                .take_while(|(price, _)| price.value() >= target_price)
                .map(|(_, size)| size)
                .sum()
        } else {
            self.asks.iter()
                .take_while(|(price, _)| price.value() <= target_price)
                .map(|(_, size)| size)
                .sum()
        }
    }
}

// Трекер BBO с историей
pub struct BBOTracker {
    pub symbol: String,
    current_bbo: Option<BBO>,
    history: Vec<BBO>,
    max_history: usize,
}

impl BBOTracker {
    pub fn new(symbol: String, max_history: usize) -> Self {
        Self {
            symbol,
            current_bbo: None,
            history: Vec::new(),
            max_history,
        }
    }

    pub fn update(&mut self, bbo: BBO) {
        self.current_bbo = Some(bbo.clone());
        self.history.push(bbo);

        if self.history.len() > self.max_history {
            self.history.remove(0);
        }
    }

    pub fn get_current(&self) -> Option<&BBO> {
        self.current_bbo.as_ref()
    }

    pub fn get_history(&self) -> &[BBO] {
        &self.history
    }

    // Средний спред за период
    pub fn average_spread(&self, window: usize) -> Option<f64> {
        if self.history.is_empty() {
            return None;
        }

        let start = self.history.len().saturating_sub(window);
        let spreads: Vec<f64> = self.history[start..]
            .iter()
            .map(|bbo| bbo.spread())
            .collect();

        if spreads.is_empty() {
            None
        } else {
            Some(spreads.iter().sum::<f64>() / spreads.len() as f64)
        }
    }

    // Средний mid price за период
    pub fn average_mid_price(&self, window: usize) -> Option<f64> {
        if self.history.is_empty() {
            return None;
        }

        let start = self.history.len().saturating_sub(window);
        let mids: Vec<f64> = self.history[start..]
            .iter()
            .map(|bbo| bbo.mid_price())
            .collect();

        if mids.is_empty() {
            None
        } else {
            Some(mids.iter().sum::<f64>() / mids.len() as f64)
        }
    }

    // Волатильность mid price
    pub fn mid_price_volatility(&self, window: usize) -> Option<f64> {
        let avg = self.average_mid_price(window)?;

        let start = self.history.len().saturating_sub(window);
        let variance: f64 = self.history[start..]
            .iter()
            .map(|bbo| {
                let diff = bbo.mid_price() - avg;
                diff * diff
            })
            .sum::<f64>() / window as f64;

        Some(variance.sqrt())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_bbo_calculations() {
        let bbo = BBO::new(100.0, 10.0, 101.0, 5.0);

        assert_eq!(bbo.spread(), 1.0);
        assert_eq!(bbo.mid_price(), 100.5);
        assert!((bbo.percentage_spread() - 0.995).abs() < 0.01);

        // Weighted mid price склоняется в сторону большего объёма (bid)
        assert!(bbo.weighted_mid_price() < bbo.mid_price());
    }

    #[test]
    fn test_imbalance() {
        let bbo1 = BBO::new(100.0, 10.0, 101.0, 10.0);
        assert_eq!(bbo1.imbalance(), 0.0);

        let bbo2 = BBO::new(100.0, 15.0, 101.0, 5.0);
        assert_eq!(bbo2.imbalance(), 0.5);  // Больше bid

        let bbo3 = BBO::new(100.0, 5.0, 101.0, 15.0);
        assert_eq!(bbo3.imbalance(), -0.5);  // Больше ask
    }

    #[test]
    fn test_order_book_metrics() {
        let mut metrics = OrderBookMetrics::new("BTCUSD".to_string());

        metrics.update_level(true, 100.0, 10.0);
        metrics.update_level(true, 99.0, 5.0);
        metrics.update_level(false, 101.0, 8.0);
        metrics.update_level(false, 102.0, 12.0);

        let bbo = metrics.get_bbo().unwrap();
        assert_eq!(bbo.bid_price, 100.0);
        assert_eq!(bbo.ask_price, 101.0);

        let (bid_depth, ask_depth) = metrics.get_depth(2);
        assert_eq!(bid_depth, 15.0);
        assert_eq!(ask_depth, 20.0);
    }

    #[test]
    fn test_bbo_tracker() {
        let mut tracker = BBOTracker::new("BTCUSD".to_string(), 100);

        tracker.update(BBO::new(100.0, 10.0, 101.0, 5.0));
        tracker.update(BBO::new(100.5, 10.0, 101.5, 5.0));
        tracker.update(BBO::new(101.0, 10.0, 102.0, 5.0));

        assert_eq!(tracker.history.len(), 3);

        let avg_spread = tracker.average_spread(3).unwrap();
        assert_eq!(avg_spread, 1.0);

        let avg_mid = tracker.average_mid_price(3).unwrap();
        assert_eq!(avg_mid, 101.0);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Эффективно извлекать BBO из Order Book
- Рассчитывать различные виды спреда
- Вычислять weighted mid price и micro price
- Определять order book imbalance
- Отслеживать метрики ликвидности в реальном времени

Практические навыки:
- Реализация математических расчётов для финансовых метрик
- Работа с историческими данными и скользящими окнами
- Вычисление статистических показателей (средние, волатильность)
- Оптимизация расчётов для high-frequency обработки
- Создание систем мониторинга рыночной ликвидности
