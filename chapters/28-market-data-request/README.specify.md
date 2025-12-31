# Глава 28: Подписка на Market Data

## Цель главы
Изучить механизм подписки на рыночные данные через FIX протокол, научиться формировать запросы MarketDataRequest (MsgType=V) и управлять подписками на различные инструменты и типы данных.

## Темы для освещения

### 28.1 Структура сообщения MarketDataRequest
- MsgType=V - идентификатор типа сообщения
- MDReqID (262) - уникальный идентификатор запроса
- SubscriptionRequestType (263): 0=Snapshot, 1=Subscribe, 2=Unsubscribe
- MarketDepth (264): 0=Full Book, 1=Top of Book, N=N levels
- MDUpdateType (265): 0=Full Refresh, 1=Incremental Refresh

### 28.2 Группы NoMDEntryTypes и NoRelatedSym
- NoMDEntryTypes (267) - количество типов данных в запросе
- MDEntryType (269): 0=Bid, 1=Offer, 2=Trade
- NoRelatedSym (146) - количество инструментов в подписке
- Symbol (55) - идентификатор инструмента

### 28.3 Типы подписок
- Snapshot - однократный снимок данных
- Subscribe - постоянная подписка с обновлениями
- Unsubscribe - отмена подписки
- Snapshot + Updates - комбинированный режим

### 28.4 Управление жизненным циклом подписок
- Хранение активных подписок
- Обработка повторных запросов
- Автоматическая переподписка при разрыве соединения
- Очистка ресурсов при отписке

## Практические задания

1. Реализовать структуру MarketDataRequest с поддержкой всех основных полей
2. Создать билдер для формирования запросов различных типов
3. Реализовать менеджер подписок с хранением активных запросов
4. Добавить валидацию параметров запроса перед отправкой
5. Реализовать автоматическую переподписку при реконнекте

## Код для главы

```rust
use std::collections::HashMap;

// Тип подписки
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum SubscriptionRequestType {
    Snapshot = 0,
    Subscribe = 1,
    Unsubscribe = 2,
}

// Глубина рынка
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MarketDepth {
    FullBook = 0,
    TopOfBook = 1,
    Levels(u32),
}

// Тип обновления
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MDUpdateType {
    FullRefresh = 0,
    IncrementalRefresh = 1,
}

// Тип MD записи
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MDEntryType {
    Bid = 0,
    Offer = 1,
    Trade = 2,
}

// Структура запроса Market Data
#[derive(Debug, Clone)]
pub struct MarketDataRequest {
    pub md_req_id: String,
    pub subscription_request_type: SubscriptionRequestType,
    pub market_depth: MarketDepth,
    pub md_update_type: Option<MDUpdateType>,
    pub entry_types: Vec<MDEntryType>,
    pub symbols: Vec<String>,
}

// Билдер для MarketDataRequest
pub struct MarketDataRequestBuilder {
    md_req_id: Option<String>,
    subscription_request_type: Option<SubscriptionRequestType>,
    market_depth: MarketDepth,
    md_update_type: Option<MDUpdateType>,
    entry_types: Vec<MDEntryType>,
    symbols: Vec<String>,
}

impl MarketDataRequestBuilder {
    pub fn new() -> Self {
        Self {
            md_req_id: None,
            subscription_request_type: None,
            market_depth: MarketDepth::FullBook,
            md_update_type: None,
            entry_types: Vec::new(),
            symbols: Vec::new(),
        }
    }

    pub fn md_req_id(mut self, id: impl Into<String>) -> Self {
        self.md_req_id = Some(id.into());
        self
    }

    pub fn subscribe(mut self) -> Self {
        self.subscription_request_type = Some(SubscriptionRequestType::Subscribe);
        self
    }

    pub fn snapshot(mut self) -> Self {
        self.subscription_request_type = Some(SubscriptionRequestType::Snapshot);
        self
    }

    pub fn unsubscribe(mut self) -> Self {
        self.subscription_request_type = Some(SubscriptionRequestType::Unsubscribe);
        self
    }

    pub fn market_depth(mut self, depth: MarketDepth) -> Self {
        self.market_depth = depth;
        self
    }

    pub fn full_refresh(mut self) -> Self {
        self.md_update_type = Some(MDUpdateType::FullRefresh);
        self
    }

    pub fn incremental_refresh(mut self) -> Self {
        self.md_update_type = Some(MDUpdateType::IncrementalRefresh);
        self
    }

    pub fn entry_types(mut self, types: Vec<MDEntryType>) -> Self {
        self.entry_types = types;
        self
    }

    pub fn symbols(mut self, symbols: Vec<String>) -> Self {
        self.symbols = symbols;
        self
    }

    pub fn build(self) -> Result<MarketDataRequest, String> {
        let md_req_id = self.md_req_id
            .ok_or("MDReqID is required")?;
        let subscription_request_type = self.subscription_request_type
            .ok_or("SubscriptionRequestType is required")?;

        if self.entry_types.is_empty() {
            return Err("At least one MDEntryType is required".to_string());
        }

        if self.symbols.is_empty() {
            return Err("At least one symbol is required".to_string());
        }

        Ok(MarketDataRequest {
            md_req_id,
            subscription_request_type,
            market_depth: self.market_depth,
            md_update_type: self.md_update_type,
            entry_types: self.entry_types,
            symbols: self.symbols,
        })
    }
}

// Информация об активной подписке
#[derive(Debug, Clone)]
pub struct SubscriptionInfo {
    pub request: MarketDataRequest,
    pub created_at: std::time::Instant,
}

// Менеджер подписок
pub struct SubscriptionManager {
    subscriptions: HashMap<String, SubscriptionInfo>,
}

impl SubscriptionManager {
    pub fn new() -> Self {
        Self {
            subscriptions: HashMap::new(),
        }
    }

    pub fn add_subscription(&mut self, request: MarketDataRequest) {
        let info = SubscriptionInfo {
            request: request.clone(),
            created_at: std::time::Instant::now(),
        };
        self.subscriptions.insert(request.md_req_id.clone(), info);
    }

    pub fn remove_subscription(&mut self, md_req_id: &str) -> Option<SubscriptionInfo> {
        self.subscriptions.remove(md_req_id)
    }

    pub fn get_subscription(&self, md_req_id: &str) -> Option<&SubscriptionInfo> {
        self.subscriptions.get(md_req_id)
    }

    pub fn get_all_subscriptions(&self) -> Vec<&SubscriptionInfo> {
        self.subscriptions.values().collect()
    }

    pub fn clear(&mut self) {
        self.subscriptions.clear();
    }

    pub fn resubscribe_all(&self) -> Vec<MarketDataRequest> {
        self.subscriptions.values()
            .map(|info| info.request.clone())
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_build_subscribe_request() {
        let request = MarketDataRequestBuilder::new()
            .md_req_id("MD-001")
            .subscribe()
            .market_depth(MarketDepth::TopOfBook)
            .incremental_refresh()
            .entry_types(vec![MDEntryType::Bid, MDEntryType::Offer])
            .symbols(vec!["BTCUSD".to_string()])
            .build()
            .unwrap();

        assert_eq!(request.md_req_id, "MD-001");
        assert_eq!(request.subscription_request_type, SubscriptionRequestType::Subscribe);
        assert_eq!(request.market_depth, MarketDepth::TopOfBook);
        assert_eq!(request.entry_types.len(), 2);
        assert_eq!(request.symbols.len(), 1);
    }

    #[test]
    fn test_subscription_manager() {
        let mut manager = SubscriptionManager::new();

        let request = MarketDataRequestBuilder::new()
            .md_req_id("MD-001")
            .subscribe()
            .entry_types(vec![MDEntryType::Bid, MDEntryType::Offer])
            .symbols(vec!["BTCUSD".to_string()])
            .build()
            .unwrap();

        manager.add_subscription(request.clone());
        assert_eq!(manager.get_all_subscriptions().len(), 1);

        let info = manager.get_subscription("MD-001").unwrap();
        assert_eq!(info.request.md_req_id, "MD-001");

        manager.remove_subscription("MD-001");
        assert_eq!(manager.get_all_subscriptions().len(), 0);
    }
}
```

## Ожидаемый результат

После изучения главы вы сможете:
- Формировать корректные запросы MarketDataRequest для различных сценариев
- Управлять жизненным циклом подписок на рыночные данные
- Реализовать автоматическую переподписку при восстановлении соединения
- Валидировать параметры запросов перед отправкой
- Эффективно хранить информацию об активных подписках

Практические навыки:
- Использование билдер-паттерна для конструирования сложных сообщений
- Управление состоянием подписок в HashMap
- Реализация типобезопасных enum для FIX полей
- Написание юнит-тестов для бизнес-логики
