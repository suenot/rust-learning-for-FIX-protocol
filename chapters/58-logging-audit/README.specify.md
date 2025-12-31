# Глава 58: Логирование и аудит сделок

## Цель главы
Научиться реализовывать комплексную систему логирования и аудита для FIX-приложений, обеспечивающую полную трассируемость всех торговых операций, соответствие регуляторным требованиям и возможность расследования инцидентов.

## Темы для освещения

### 58.1 Требования к логированию в финансовых системах
- Регуляторные требования (MiFID II, EMIR, Dodd-Frank)
- Audit trail и полная трассируемость
- Clock synchronization и timestamp accuracy
- Data retention policies

### 58.2 Структурированное логирование
- Structured logging с tracing и log crates
- Correlation IDs и request tracking
- Log levels и их использование
- Context propagation в async системах

### 58.3 Логирование FIX сообщений
- Full message logging (входящие/исходящие)
- Binary и text форматы логов
- Performance considerations
- Log rotation и compression

### 58.4 Audit trail для торговых операций
- Order lifecycle tracking
- State transitions logging
- User actions и authorization logs
- Compliance events

### 58.5 Централизованное хранение логов
- Integration с ELK stack (Elasticsearch, Logstash, Kibana)
- Structured log shipping
- Log indexing и search
- Long-term archival

### 58.6 Анализ и визуализация логов
- Query patterns для расследований
- Dashboard для audit trail
- Alerting на suspicious activities
- Compliance reporting

## Практические задания

1. **Реализовать структурированное логирование**
   - Integration с tracing crate
   - Structured fields для FIX messages
   - Correlation ID через все компоненты
   - Async-safe logging

2. **Создать FIX message logger**
   - Полное логирование всех FIX сообщений
   - Separate logs для admin/app messages
   - Performance-efficient logging
   - Log rotation policy

3. **Реализовать audit trail**
   - Order lifecycle tracking
   - State change events
   - User action logging
   - Regulatory compliance events

4. **Настроить централизованное хранилище**
   - JSON structured logs
   - Integration с Elasticsearch
   - Search и query capabilities
   - Retention management

## Код для главы

```rust
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use tokio::sync::RwLock;
use tracing::{debug, error, info, warn, span, Level, Span};
use uuid::Uuid;

/// Correlation ID для трассировки запросов
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CorrelationId(String);

impl CorrelationId {
    pub fn new() -> Self {
        Self(Uuid::new_v4().to_string())
    }

    pub fn from_string(id: String) -> Self {
        Self(id)
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

/// Уровни аудита для разных типов событий
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum AuditLevel {
    Info,
    Warning,
    Critical,
    Regulatory, // События, требуемые регуляторами
}

/// Категории аудит событий
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum AuditCategory {
    OrderLifecycle,
    UserAction,
    SystemEvent,
    ComplianceEvent,
    SecurityEvent,
    RiskEvent,
}

/// Структура аудит события
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuditEvent {
    pub event_id: String,
    pub correlation_id: String,
    pub timestamp: DateTime<Utc>,
    pub category: AuditCategory,
    pub level: AuditLevel,
    pub user_id: Option<String>,
    pub session_id: Option<String>,
    pub event_type: String,
    pub description: String,
    pub metadata: serde_json::Value,
}

impl AuditEvent {
    pub fn new(
        correlation_id: CorrelationId,
        category: AuditCategory,
        level: AuditLevel,
        event_type: String,
        description: String,
    ) -> Self {
        Self {
            event_id: Uuid::new_v4().to_string(),
            correlation_id: correlation_id.as_str().to_string(),
            timestamp: Utc::now(),
            category,
            level,
            user_id: None,
            session_id: None,
            event_type,
            description,
            metadata: serde_json::json!({}),
        }
    }

    pub fn with_user(mut self, user_id: String) -> Self {
        self.user_id = Some(user_id);
        self
    }

    pub fn with_session(mut self, session_id: String) -> Self {
        self.session_id = Some(session_id);
        self
    }

    pub fn with_metadata(mut self, metadata: serde_json::Value) -> Self {
        self.metadata = metadata;
        self
    }
}

/// FIX Message Log Entry
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FIXMessageLog {
    pub log_id: String,
    pub correlation_id: String,
    pub timestamp: DateTime<Utc>,
    pub direction: MessageDirection,
    pub session_id: String,
    pub msg_type: String,
    pub msg_seq_num: u64,
    pub raw_message: String,
    pub parsed_fields: serde_json::Value,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum MessageDirection {
    Inbound,
    Outbound,
}

/// Audit Logger - основной интерфейс для логирования
pub struct AuditLogger {
    storage: Arc<dyn AuditStorage>,
    fix_message_storage: Arc<dyn FIXMessageStorage>,
}

impl AuditLogger {
    pub fn new(
        storage: Arc<dyn AuditStorage>,
        fix_message_storage: Arc<dyn FIXMessageStorage>,
    ) -> Self {
        Self {
            storage,
            fix_message_storage,
        }
    }

    /// Логировать аудит событие
    pub async fn log_event(&self, event: AuditEvent) -> Result<(), String> {
        // Структурированное логирование с tracing
        match event.level {
            AuditLevel::Critical | AuditLevel::Regulatory => {
                error!(
                    event_id = %event.event_id,
                    correlation_id = %event.correlation_id,
                    category = ?event.category,
                    event_type = %event.event_type,
                    user_id = ?event.user_id,
                    "AUDIT: {}",
                    event.description
                );
            }
            AuditLevel::Warning => {
                warn!(
                    event_id = %event.event_id,
                    correlation_id = %event.correlation_id,
                    category = ?event.category,
                    event_type = %event.event_type,
                    "AUDIT: {}",
                    event.description
                );
            }
            AuditLevel::Info => {
                info!(
                    event_id = %event.event_id,
                    correlation_id = %event.correlation_id,
                    category = ?event.category,
                    event_type = %event.event_type,
                    "AUDIT: {}",
                    event.description
                );
            }
        }

        // Сохранить в хранилище
        self.storage.store_event(event).await
    }

    /// Логировать FIX сообщение
    pub async fn log_fix_message(
        &self,
        correlation_id: CorrelationId,
        direction: MessageDirection,
        session_id: String,
        msg_type: String,
        msg_seq_num: u64,
        raw_message: String,
        parsed_fields: serde_json::Value,
    ) -> Result<(), String> {
        let log_entry = FIXMessageLog {
            log_id: Uuid::new_v4().to_string(),
            correlation_id: correlation_id.as_str().to_string(),
            timestamp: Utc::now(),
            direction,
            session_id: session_id.clone(),
            msg_type: msg_type.clone(),
            msg_seq_num,
            raw_message: raw_message.clone(),
            parsed_fields,
        };

        // Tracing log
        debug!(
            log_id = %log_entry.log_id,
            correlation_id = %log_entry.correlation_id,
            direction = ?log_entry.direction,
            session_id = %session_id,
            msg_type = %msg_type,
            msg_seq_num = msg_seq_num,
            "FIX_MSG: {}",
            raw_message
        );

        self.fix_message_storage.store_message(log_entry).await
    }

    /// Поиск событий по correlation ID
    pub async fn find_events_by_correlation(
        &self,
        correlation_id: &str,
    ) -> Result<Vec<AuditEvent>, String> {
        self.storage.find_by_correlation(correlation_id).await
    }

    /// Поиск событий по пользователю
    pub async fn find_events_by_user(
        &self,
        user_id: &str,
        from: DateTime<Utc>,
        to: DateTime<Utc>,
    ) -> Result<Vec<AuditEvent>, String> {
        self.storage.find_by_user(user_id, from, to).await
    }
}

/// Trait для хранилища аудит событий
#[async_trait::async_trait]
pub trait AuditStorage: Send + Sync {
    async fn store_event(&self, event: AuditEvent) -> Result<(), String>;
    async fn find_by_correlation(&self, correlation_id: &str) -> Result<Vec<AuditEvent>, String>;
    async fn find_by_user(
        &self,
        user_id: &str,
        from: DateTime<Utc>,
        to: DateTime<Utc>,
    ) -> Result<Vec<AuditEvent>, String>;
    async fn find_by_category(
        &self,
        category: AuditCategory,
        from: DateTime<Utc>,
        to: DateTime<Utc>,
    ) -> Result<Vec<AuditEvent>, String>;
}

/// Trait для хранилища FIX сообщений
#[async_trait::async_trait]
pub trait FIXMessageStorage: Send + Sync {
    async fn store_message(&self, log: FIXMessageLog) -> Result<(), String>;
    async fn find_by_session(
        &self,
        session_id: &str,
        from: DateTime<Utc>,
        to: DateTime<Utc>,
    ) -> Result<Vec<FIXMessageLog>, String>;
    async fn find_by_correlation(&self, correlation_id: &str) -> Result<Vec<FIXMessageLog>, String>;
}

/// In-Memory реализация для тестирования
pub struct InMemoryAuditStorage {
    events: Arc<RwLock<Vec<AuditEvent>>>,
}

impl InMemoryAuditStorage {
    pub fn new() -> Self {
        Self {
            events: Arc::new(RwLock::new(Vec::new())),
        }
    }
}

#[async_trait::async_trait]
impl AuditStorage for InMemoryAuditStorage {
    async fn store_event(&self, event: AuditEvent) -> Result<(), String> {
        let mut events = self.events.write().await;
        events.push(event);
        Ok(())
    }

    async fn find_by_correlation(&self, correlation_id: &str) -> Result<Vec<AuditEvent>, String> {
        let events = self.events.read().await;
        Ok(events
            .iter()
            .filter(|e| e.correlation_id == correlation_id)
            .cloned()
            .collect())
    }

    async fn find_by_user(
        &self,
        user_id: &str,
        from: DateTime<Utc>,
        to: DateTime<Utc>,
    ) -> Result<Vec<AuditEvent>, String> {
        let events = self.events.read().await;
        Ok(events
            .iter()
            .filter(|e| {
                e.user_id.as_deref() == Some(user_id)
                    && e.timestamp >= from
                    && e.timestamp <= to
            })
            .cloned()
            .collect())
    }

    async fn find_by_category(
        &self,
        category: AuditCategory,
        from: DateTime<Utc>,
        to: DateTime<Utc>,
    ) -> Result<Vec<AuditEvent>, String> {
        let events = self.events.read().await;
        Ok(events
            .iter()
            .filter(|e| {
                matches!(&e.category, c if std::mem::discriminant(c) == std::mem::discriminant(&category))
                    && e.timestamp >= from
                    && e.timestamp <= to
            })
            .cloned()
            .collect())
    }
}

/// Order Lifecycle Tracker
pub struct OrderLifecycleTracker {
    audit_logger: Arc<AuditLogger>,
}

impl OrderLifecycleTracker {
    pub fn new(audit_logger: Arc<AuditLogger>) -> Self {
        Self { audit_logger }
    }

    /// Логировать создание нового ордера
    pub async fn log_order_created(
        &self,
        correlation_id: CorrelationId,
        user_id: String,
        order_id: String,
        symbol: String,
        quantity: f64,
        price: f64,
    ) -> Result<(), String> {
        let event = AuditEvent::new(
            correlation_id,
            AuditCategory::OrderLifecycle,
            AuditLevel::Regulatory,
            "ORDER_CREATED".to_string(),
            format!("Order {} created for {}", order_id, symbol),
        )
        .with_user(user_id)
        .with_metadata(serde_json::json!({
            "order_id": order_id,
            "symbol": symbol,
            "quantity": quantity,
            "price": price,
        }));

        self.audit_logger.log_event(event).await
    }

    /// Логировать исполнение ордера
    pub async fn log_order_filled(
        &self,
        correlation_id: CorrelationId,
        order_id: String,
        fill_qty: f64,
        fill_price: f64,
        exec_id: String,
    ) -> Result<(), String> {
        let event = AuditEvent::new(
            correlation_id,
            AuditCategory::OrderLifecycle,
            AuditLevel::Regulatory,
            "ORDER_FILLED".to_string(),
            format!("Order {} filled", order_id),
        )
        .with_metadata(serde_json::json!({
            "order_id": order_id,
            "fill_qty": fill_qty,
            "fill_price": fill_price,
            "exec_id": exec_id,
        }));

        self.audit_logger.log_event(event).await
    }

    /// Логировать отмену ордера
    pub async fn log_order_cancelled(
        &self,
        correlation_id: CorrelationId,
        user_id: String,
        order_id: String,
        reason: String,
    ) -> Result<(), String> {
        let event = AuditEvent::new(
            correlation_id,
            AuditCategory::OrderLifecycle,
            AuditLevel::Info,
            "ORDER_CANCELLED".to_string(),
            format!("Order {} cancelled: {}", order_id, reason),
        )
        .with_user(user_id)
        .with_metadata(serde_json::json!({
            "order_id": order_id,
            "reason": reason,
        }));

        self.audit_logger.log_event(event).await
    }

    /// Логировать отклонение ордера
    pub async fn log_order_rejected(
        &self,
        correlation_id: CorrelationId,
        user_id: String,
        order_id: String,
        reason: String,
    ) -> Result<(), String> {
        let event = AuditEvent::new(
            correlation_id,
            AuditCategory::OrderLifecycle,
            AuditLevel::Warning,
            "ORDER_REJECTED".to_string(),
            format!("Order {} rejected: {}", order_id, reason),
        )
        .with_user(user_id)
        .with_metadata(serde_json::json!({
            "order_id": order_id,
            "reason": reason,
        }));

        self.audit_logger.log_event(event).await
    }
}

/// Compliance Event Logger
pub struct ComplianceLogger {
    audit_logger: Arc<AuditLogger>,
}

impl ComplianceLogger {
    pub fn new(audit_logger: Arc<AuditLogger>) -> Self {
        Self { audit_logger }
    }

    /// Логировать превышение лимитов
    pub async fn log_limit_breach(
        &self,
        correlation_id: CorrelationId,
        user_id: String,
        limit_type: String,
        current_value: f64,
        limit_value: f64,
    ) -> Result<(), String> {
        let event = AuditEvent::new(
            correlation_id,
            AuditCategory::ComplianceEvent,
            AuditLevel::Critical,
            "LIMIT_BREACH".to_string(),
            format!("Limit breach: {} exceeded", limit_type),
        )
        .with_user(user_id)
        .with_metadata(serde_json::json!({
            "limit_type": limit_type,
            "current_value": current_value,
            "limit_value": limit_value,
        }));

        self.audit_logger.log_event(event).await
    }

    /// Логировать подозрительную активность
    pub async fn log_suspicious_activity(
        &self,
        correlation_id: CorrelationId,
        user_id: String,
        activity_type: String,
        details: String,
    ) -> Result<(), String> {
        let event = AuditEvent::new(
            correlation_id,
            AuditCategory::SecurityEvent,
            AuditLevel::Critical,
            "SUSPICIOUS_ACTIVITY".to_string(),
            format!("Suspicious activity detected: {}", activity_type),
        )
        .with_user(user_id)
        .with_metadata(serde_json::json!({
            "activity_type": activity_type,
            "details": details,
        }));

        self.audit_logger.log_event(event).await
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_audit_logging() {
        let storage = Arc::new(InMemoryAuditStorage::new());
        let fix_storage = Arc::new(InMemoryFIXStorage::new());
        let logger = Arc::new(AuditLogger::new(storage.clone(), fix_storage));

        let correlation_id = CorrelationId::new();
        let event = AuditEvent::new(
            correlation_id.clone(),
            AuditCategory::OrderLifecycle,
            AuditLevel::Info,
            "TEST_EVENT".to_string(),
            "Test event".to_string(),
        )
        .with_user("user123".to_string());

        logger.log_event(event).await.unwrap();

        let events = storage
            .find_by_correlation(correlation_id.as_str())
            .await
            .unwrap();

        assert_eq!(events.len(), 1);
        assert_eq!(events[0].user_id, Some("user123".to_string()));
    }

    #[tokio::test]
    async fn test_order_lifecycle_tracking() {
        let storage = Arc::new(InMemoryAuditStorage::new());
        let fix_storage = Arc::new(InMemoryFIXStorage::new());
        let logger = Arc::new(AuditLogger::new(storage.clone(), fix_storage));
        let tracker = OrderLifecycleTracker::new(logger);

        let correlation_id = CorrelationId::new();

        // Создание ордера
        tracker
            .log_order_created(
                correlation_id.clone(),
                "user123".to_string(),
                "ORD001".to_string(),
                "AAPL".to_string(),
                100.0,
                150.0,
            )
            .await
            .unwrap();

        // Исполнение ордера
        tracker
            .log_order_filled(
                correlation_id.clone(),
                "ORD001".to_string(),
                100.0,
                150.5,
                "EXEC001".to_string(),
            )
            .await
            .unwrap();

        let events = storage
            .find_by_correlation(correlation_id.as_str())
            .await
            .unwrap();

        assert_eq!(events.len(), 2);
        assert_eq!(events[0].event_type, "ORDER_CREATED");
        assert_eq!(events[1].event_type, "ORDER_FILLED");
    }

    pub struct InMemoryFIXStorage {
        messages: Arc<RwLock<Vec<FIXMessageLog>>>,
    }

    impl InMemoryFIXStorage {
        pub fn new() -> Self {
            Self {
                messages: Arc::new(RwLock::new(Vec::new())),
            }
        }
    }

    #[async_trait::async_trait]
    impl FIXMessageStorage for InMemoryFIXStorage {
        async fn store_message(&self, log: FIXMessageLog) -> Result<(), String> {
            let mut messages = self.messages.write().await;
            messages.push(log);
            Ok(())
        }

        async fn find_by_session(
            &self,
            session_id: &str,
            from: DateTime<Utc>,
            to: DateTime<Utc>,
        ) -> Result<Vec<FIXMessageLog>, String> {
            let messages = self.messages.read().await;
            Ok(messages
                .iter()
                .filter(|m| {
                    m.session_id == session_id && m.timestamp >= from && m.timestamp <= to
                })
                .cloned()
                .collect())
        }

        async fn find_by_correlation(
            &self,
            correlation_id: &str,
        ) -> Result<Vec<FIXMessageLog>, String> {
            let messages = self.messages.read().await;
            Ok(messages
                .iter()
                .filter(|m| m.correlation_id == correlation_id)
                .cloned()
                .collect())
        }
    }
}
```

## Ожидаемый результат

После завершения главы вы сможете:

1. **Реализовать комплексное логирование**
   - Структурированное логирование с tracing
   - Correlation IDs для трассировки запросов
   - Async-safe logging в многопоточной среде
   - Performance-efficient логирование

2. **Обеспечить audit trail**
   - Полная трассируемость жизненного цикла ордеров
   - Логирование всех FIX сообщений
   - User action tracking
   - Compliance event logging

3. **Соответствовать регуляторным требованиям**
   - MiFID II compliant logging
   - Accurate timestamps
   - Complete message history
   - Long-term data retention

4. **Анализировать логи**
   - Поиск по correlation ID
   - Query по пользователям и событиям
   - Расследование инцидентов
   - Compliance reporting

Результатом будет production-ready система логирования и аудита, соответствующая финансовым регуляторным требованиям и обеспечивающая полную трассируемость всех торговых операций.
