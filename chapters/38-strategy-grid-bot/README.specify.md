# Глава 38: Grid Bot стратегия для крипто

## Цель главы
Реализовать Grid Trading стратегию - популярный подход для криптовалютных рынков, научиться размещать ордера на сетке цен, управлять множеством одновременных позиций и оптимизировать параметры.

## Темы для освещения

### 38.1 Принципы Grid Trading
- Размещение ордеров на равномерной сетке
- Buy low, sell high на каждом уровне
- Profit от волатильности без прогноза направления
- Arithmetic vs Geometric grid
- Neutral vs Directional grid

### 38.2 Параметры Grid Bot
- Price range (верхняя и нижняя границы)
- Number of grids (количество уровней)
- Grid spacing (расстояние между уровнями)
- Order size на каждом уровне
- Rebalancing strategy

### 38.3 Управление ордерами
- Одновременное размещение buy и sell ордеров
- Автоматическое перевыставление после исполнения
- Cancellation при выходе за границы
- Tracking открытых ордеров
- Inventory management

### 38.4 Оптимизация и риски
- Backtest на исторических данных
- Оптимизация параметров сетки
- Управление инвентарём
- Риски trending рынков
- Stop loss для всей стратегии

## Практические задания

1. Реализовать базовую Grid Bot стратегию
2. Добавить расчёт arithmetic и geometric grid
3. Реализовать автоматическое перевыставление ордеров
4. Добавить inventory management
5. Создать backtest и оптимизацию параметров

## Код для главы

```rust
use std::collections::HashMap;
use async_trait::async_trait;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Side {
    Buy,
    Sell,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum GridType {
    Arithmetic,  // Равномерные интервалы по цене
    Geometric,   // Равномерные интервалы в процентах
}

// Конфигурация Grid Bot
#[derive(Debug, Clone)]
pub struct GridBotConfig {
    pub symbol: String,
    pub grid_type: GridType,
    pub lower_price: f64,
    pub upper_price: f64,
    pub num_grids: usize,
    pub order_size: f64,
    pub max_inventory: f64,  // Максимальное отклонение от нейтральной позиции
}

impl GridBotConfig {
    pub fn validate(&self) -> Result<(), String> {
        if self.lower_price >= self.upper_price {
            return Err("Lower price must be less than upper price".to_string());
        }

        if self.num_grids < 2 {
            return Err("Number of grids must be at least 2".to_string());
        }

        if self.order_size <= 0.0 {
            return Err("Order size must be positive".to_string());
        }

        Ok(())
    }
}

// Уровень сетки
#[derive(Debug, Clone)]
pub struct GridLevel {
    pub level_id: usize,
    pub price: f64,
    pub buy_order_id: Option<String>,
    pub sell_order_id: Option<String>,
}

impl GridLevel {
    pub fn new(level_id: usize, price: f64) -> Self {
        Self {
            level_id,
            price,
            buy_order_id: None,
            sell_order_id: None,
        }
    }

    pub fn has_active_orders(&self) -> bool {
        self.buy_order_id.is_some() || self.sell_order_id.is_some()
    }
}

// Grid Bot стратегия
pub struct GridBot {
    config: GridBotConfig,
    grid_levels: Vec<GridLevel>,
    current_inventory: f64,  // Текущее количество базовой валюты
    total_profit: f64,
    trades_count: usize,
    is_initialized: bool,
}

impl GridBot {
    pub fn new(config: GridBotConfig) -> Result<Self, String> {
        config.validate()?;

        Ok(Self {
            config,
            grid_levels: Vec::new(),
            current_inventory: 0.0,
            total_profit: 0.0,
            trades_count: 0,
            is_initialized: false,
        })
    }

    // Инициализация сетки
    pub fn initialize_grid(&mut self) {
        self.grid_levels = match self.config.grid_type {
            GridType::Arithmetic => self.create_arithmetic_grid(),
            GridType::Geometric => self.create_geometric_grid(),
        };

        self.is_initialized = true;
    }

    fn create_arithmetic_grid(&self) -> Vec<GridLevel> {
        let mut levels = Vec::new();
        let price_step = (self.config.upper_price - self.config.lower_price)
            / (self.config.num_grids - 1) as f64;

        for i in 0..self.config.num_grids {
            let price = self.config.lower_price + i as f64 * price_step;
            levels.push(GridLevel::new(i, price));
        }

        levels
    }

    fn create_geometric_grid(&self) -> Vec<GridLevel> {
        let mut levels = Vec::new();
        let ratio = (self.config.upper_price / self.config.lower_price)
            .powf(1.0 / (self.config.num_grids - 1) as f64);

        for i in 0..self.config.num_grids {
            let price = self.config.lower_price * ratio.powi(i as i32);
            levels.push(GridLevel::new(i, price));
        }

        levels
    }

    // Получить ордера для размещения
    pub fn get_orders_to_place(&self, current_price: f64) -> Vec<(Side, f64, f64)> {
        let mut orders = Vec::new();

        if !self.is_initialized {
            return orders;
        }

        for level in &self.grid_levels {
            // Buy orders ниже текущей цены
            if level.price < current_price && level.buy_order_id.is_none() {
                if self.can_place_buy_order() {
                    orders.push((Side::Buy, level.price, self.config.order_size));
                }
            }

            // Sell orders выше текущей цены
            if level.price > current_price && level.sell_order_id.is_none() {
                if self.can_place_sell_order() {
                    orders.push((Side::Sell, level.price, self.config.order_size));
                }
            }
        }

        orders
    }

    fn can_place_buy_order(&self) -> bool {
        // Проверяем, не превысим ли max inventory
        self.current_inventory + self.config.order_size <= self.config.max_inventory
    }

    fn can_place_sell_order(&self) -> bool {
        // Проверяем, не уйдём ли в слишком большой short
        self.current_inventory - self.config.order_size >= -self.config.max_inventory
    }

    // Обработка исполнения ордера
    pub fn on_order_filled(&mut self, order_id: &str, side: Side, price: f64, quantity: f64) {
        // Обновляем инвентарь
        match side {
            Side::Buy => {
                self.current_inventory += quantity;
            }
            Side::Sell => {
                self.current_inventory -= quantity;
                // При продаже фиксируем прибыль
                if let Some(profit) = self.calculate_profit(price, quantity) {
                    self.total_profit += profit;
                }
            }
        }

        self.trades_count += 1;

        // Находим уровень и очищаем order_id
        for level in &mut self.grid_levels {
            if level.buy_order_id.as_deref() == Some(order_id) {
                level.buy_order_id = None;
            } else if level.sell_order_id.as_deref() == Some(order_id) {
                level.sell_order_id = None;
            }
        }
    }

    fn calculate_profit(&self, sell_price: f64, quantity: f64) -> Option<f64> {
        // Упрощенный расчёт: прибыль = (sell_price - avg_buy_price) * quantity
        // В реальности нужно вести FIFO/LIFO учёт
        let grid_spacing = self.get_average_grid_spacing();
        Some(grid_spacing * quantity)
    }

    fn get_average_grid_spacing(&self) -> f64 {
        if self.grid_levels.len() < 2 {
            return 0.0;
        }

        let total_spacing: f64 = self.grid_levels.windows(2)
            .map(|w| w[1].price - w[0].price)
            .sum();

        total_spacing / (self.grid_levels.len() - 1) as f64
    }

    // Регистрация размещённого ордера
    pub fn register_order(&mut self, level_id: usize, side: Side, order_id: String) {
        if let Some(level) = self.grid_levels.get_mut(level_id) {
            match side {
                Side::Buy => level.buy_order_id = Some(order_id),
                Side::Sell => level.sell_order_id = Some(order_id),
            }
        }
    }

    // Проверка, нужно ли перебалансировать сетку
    pub fn should_rebalance(&self, current_price: f64) -> bool {
        current_price <= self.config.lower_price || current_price >= self.config.upper_price
    }

    // Перебалансировка: сдвиг сетки под новую цену
    pub fn rebalance(&mut self, new_center_price: f64) {
        let range = self.config.upper_price - self.config.lower_price;
        self.config.lower_price = new_center_price - range / 2.0;
        self.config.upper_price = new_center_price + range / 2.0;

        // Пересоздаём сетку
        self.initialize_grid();
    }

    // Получить статистику
    pub fn get_stats(&self) -> GridBotStats {
        GridBotStats {
            total_profit: self.total_profit,
            trades_count: self.trades_count,
            current_inventory: self.current_inventory,
            active_grids: self.grid_levels.iter().filter(|l| l.has_active_orders()).count(),
            total_grids: self.grid_levels.len(),
        }
    }

    pub fn get_grid_levels(&self) -> &[GridLevel] {
        &self.grid_levels
    }

    pub fn find_level_by_price(&self, price: f64, tolerance: f64) -> Option<usize> {
        self.grid_levels.iter()
            .position(|level| (level.price - price).abs() < tolerance)
    }
}

#[derive(Debug, Clone)]
pub struct GridBotStats {
    pub total_profit: f64,
    pub trades_count: usize,
    pub current_inventory: f64,
    pub active_grids: usize,
    pub total_grids: usize,
}

// Оптимизатор параметров Grid Bot
pub struct GridOptimizer {
    symbol: String,
    historical_prices: Vec<f64>,
}

impl GridOptimizer {
    pub fn new(symbol: String, historical_prices: Vec<f64>) -> Self {
        Self {
            symbol,
            historical_prices,
        }
    }

    // Простой backtest для заданных параметров
    pub fn backtest(&self, config: &GridBotConfig) -> Result<GridBotStats, String> {
        let mut bot = GridBot::new(config.clone())?;
        bot.initialize_grid();

        // Упрощенная симуляция
        for &price in &self.historical_prices {
            let orders = bot.get_orders_to_place(price);

            // Симулируем исполнение
            for (side, order_price, quantity) in orders {
                // В реальности проверяем, был ли price достигнут
                if (side == Side::Buy && price <= order_price)
                    || (side == Side::Sell && price >= order_price)
                {
                    let order_id = format!("SIM-{}", uuid::Uuid::new_v4());
                    bot.on_order_filled(&order_id, side, order_price, quantity);
                }
            }
        }

        Ok(bot.get_stats())
    }

    // Поиск оптимальных параметров
    pub fn optimize(
        &self,
        num_grids_range: std::ops::Range<usize>,
        order_size_range: std::ops::Range<f64>,
    ) -> Option<(GridBotConfig, GridBotStats)> {
        let mut best_config: Option<GridBotConfig> = None;
        let mut best_profit = f64::NEG_INFINITY;
        let mut best_stats: Option<GridBotStats> = None;

        let min_price = self.historical_prices.iter().cloned().fold(f64::INFINITY, f64::min);
        let max_price = self.historical_prices.iter().cloned().fold(f64::NEG_INFINITY, f64::max);

        for num_grids in num_grids_range.clone() {
            for order_size_steps in 0..10 {
                let order_size = order_size_range.start
                    + (order_size_range.end - order_size_range.start) * order_size_steps as f64 / 10.0;

                let config = GridBotConfig {
                    symbol: self.symbol.clone(),
                    grid_type: GridType::Arithmetic,
                    lower_price: min_price * 0.95,
                    upper_price: max_price * 1.05,
                    num_grids,
                    order_size,
                    max_inventory: order_size * num_grids as f64,
                };

                if let Ok(stats) = self.backtest(&config) {
                    if stats.total_profit > best_profit {
                        best_profit = stats.total_profit;
                        best_config = Some(config);
                        best_stats = Some(stats);
                    }
                }
            }
        }

        best_config.and_then(|c| best_stats.map(|s| (c, s)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_arithmetic_grid() {
        let config = GridBotConfig {
            symbol: "BTCUSD".to_string(),
            grid_type: GridType::Arithmetic,
            lower_price: 100.0,
            upper_price: 200.0,
            num_grids: 11,
            order_size: 1.0,
            max_inventory: 10.0,
        };

        let mut bot = GridBot::new(config).unwrap();
        bot.initialize_grid();

        assert_eq!(bot.grid_levels.len(), 11);
        assert_eq!(bot.grid_levels[0].price, 100.0);
        assert_eq!(bot.grid_levels[10].price, 200.0);

        // Проверяем равномерность
        let spacing = bot.grid_levels[1].price - bot.grid_levels[0].price;
        for i in 1..bot.grid_levels.len() {
            let current_spacing = bot.grid_levels[i].price - bot.grid_levels[i - 1].price;
            assert!((current_spacing - spacing).abs() < 0.01);
        }
    }

    #[test]
    fn test_geometric_grid() {
        let config = GridBotConfig {
            symbol: "BTCUSD".to_string(),
            grid_type: GridType::Geometric,
            lower_price: 100.0,
            upper_price: 200.0,
            num_grids: 11,
            order_size: 1.0,
            max_inventory: 10.0,
        };

        let mut bot = GridBot::new(config).unwrap();
        bot.initialize_grid();

        assert_eq!(bot.grid_levels.len(), 11);
        assert!((bot.grid_levels[0].price - 100.0).abs() < 0.01);
        assert!((bot.grid_levels[10].price - 200.0).abs() < 0.01);

        // Проверяем геометрическую прогрессию
        if bot.grid_levels.len() >= 3 {
            let ratio1 = bot.grid_levels[1].price / bot.grid_levels[0].price;
            let ratio2 = bot.grid_levels[2].price / bot.grid_levels[1].price;
            assert!((ratio1 - ratio2).abs() < 0.01);
        }
    }

    #[test]
    fn test_order_placement() {
        let config = GridBotConfig {
            symbol: "BTCUSD".to_string(),
            grid_type: GridType::Arithmetic,
            lower_price: 100.0,
            upper_price: 200.0,
            num_grids: 5,
            order_size: 1.0,
            max_inventory: 5.0,
        };

        let mut bot = GridBot::new(config).unwrap();
        bot.initialize_grid();

        let current_price = 150.0;
        let orders = bot.get_orders_to_place(current_price);

        // Должны быть buy ордера ниже и sell ордера выше
        let buy_orders: Vec<_> = orders.iter().filter(|(side, _, _)| *side == Side::Buy).collect();
        let sell_orders: Vec<_> = orders.iter().filter(|(side, _, _)| *side == Side::Sell).collect();

        assert!(!buy_orders.is_empty());
        assert!(!sell_orders.is_empty());

        // Все buy ордера должны быть ниже текущей цены
        for (_, price, _) in buy_orders {
            assert!(*price < current_price);
        }

        // Все sell ордера должны быть выше текущей цены
        for (_, price, _) in sell_orders {
            assert!(*price > current_price);
        }
    }

    #[test]
    fn test_order_fill() {
        let config = GridBotConfig {
            symbol: "BTCUSD".to_string(),
            grid_type: GridType::Arithmetic,
            lower_price: 100.0,
            upper_price: 200.0,
            num_grids: 5,
            order_size: 1.0,
            max_inventory: 5.0,
        };

        let mut bot = GridBot::new(config).unwrap();
        bot.initialize_grid();

        assert_eq!(bot.current_inventory, 0.0);

        bot.on_order_filled("ORD-1", Side::Buy, 110.0, 1.0);
        assert_eq!(bot.current_inventory, 1.0);

        bot.on_order_filled("ORD-2", Side::Sell, 120.0, 1.0);
        assert_eq!(bot.current_inventory, 0.0);
        assert!(bot.total_profit > 0.0);  // Заработали на спреде
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Реализовать Grid Trading стратегию для крипто-рынков
- Создавать arithmetic и geometric сетки
- Управлять множеством одновременных ордеров
- Отслеживать инвентарь и прибыль
- Проводить backtest и оптимизацию параметров

Практические навыки:
- Реализация алгоритмических торговых стратегий
- Управление сложным состоянием с множеством ордеров
- Проведение backtesting на исторических данных
- Оптимизация параметров через grid search
- Разработка стратегий для волатильных рынков
