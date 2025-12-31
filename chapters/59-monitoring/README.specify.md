# Глава 59: Мониторинг и метрики (Prometheus, Grafana)

## Цель главы
Научиться реализовывать комплексную систему мониторинга и сбора метрик для FIX-приложений с использованием Prometheus и Grafana, обеспечивающую visibility в работу системы, раннее обнаружение проблем и производительность в реальном времени.

## Темы для освещения

### 59.1 Основы мониторинга торговых систем
- Key Performance Indicators (KPIs) для trading systems
- SLI/SLO/SLA метрики
- RED методология (Rate, Errors, Duration)
- USE методология (Utilization, Saturation, Errors)

### 59.2 Prometheus архитектура и интеграция
- Pull-based model
- Metrics types: Counter, Gauge, Histogram, Summary
- Labels и cardinality
- Service discovery и scraping

### 59.3 Метрики для FIX протокола
- Message rate metrics (inbound/outbound)
- Latency measurements (одностороняя, round-trip)
- Session health metrics
- Queue depths и backpressure
- Error rates и reject reasons

### 59.4 Business метрики
- Order flow metrics
- Fill rates и execution quality
- PnL tracking
- Risk metrics exposure
- Market data latency

### 59.5 Grafana dashboards
- Dashboard design principles
- Real-time monitoring views
- Historical analysis panels
- Alerting rules
- Annotations для events

### 59.6 Алертинг и incident response
- Alert definition и thresholds
- Escalation policies
- Integration с PagerDuty/OpsGenie
- Runbook automation

## Практические задания

1. **Реализовать metrics collection**
   - Integration с prometheus-client
   - Custom metrics для FIX engine
   - Business metrics tracking
   - Low-overhead instrumentation

2. **Создать FIX-specific metrics**
   - Message latency histograms
   - Session state gauges
   - Order lifecycle counters
   - Error rate tracking

3. **Настроить Prometheus сервер**
   - Configuration для scraping
   - Recording rules
   - Federation setup (если нужно)
   - Data retention policies

4. **Разработать Grafana dashboards**
   - Real-time operations dashboard
   - Latency analysis dashboard
   - Business metrics dashboard
   - Alert overview dashboard

5. **Настроить алертинг**
   - Critical alerts (downtime, errors)
   - Warning alerts (performance degradation)
   - Notification channels
   - Alert fatigue prevention

## Код для главы

```rust
use prometheus::{
    Counter, CounterVec, Gauge, GaugeVec, Histogram, HistogramOpts, HistogramVec, IntCounter,
    IntCounterVec, IntGauge, IntGaugeVec, Opts, Registry,
};
use std::sync::Arc;
use std::time::Instant;

/// FIX Engine Metrics Collector
pub struct FIXMetrics {
    // Message counters
    messages_sent: IntCounterVec,
    messages_received: IntCounterVec,
    messages_rejected: IntCounterVec,

    // Latency metrics
    message_latency: HistogramVec,
    order_ack_latency: Histogram,
    fill_latency: Histogram,

    // Session metrics
    active_sessions: IntGauge,
    session_state: IntGaugeVec,
    heartbeat_intervals: Histogram,

    // Order metrics
    orders_submitted: IntCounterVec,
    orders_filled: IntCounterVec,
    orders_cancelled: IntCounterVec,
    orders_rejected: IntCounterVec,

    // Business metrics
    total_volume: CounterVec,
    total_notional: CounterVec,
    active_orders: IntGaugeVec,
    position_exposure: GaugeVec,

    // Error metrics
    errors_total: IntCounterVec,
    sequence_gaps: IntCounter,
    timeouts: IntCounterVec,

    // Performance metrics
    message_queue_depth: IntGaugeVec,
    processing_duration: HistogramVec,

    registry: Registry,
}

impl FIXMetrics {
    pub fn new() -> Result<Self, Box<dyn std::error::Error>> {
        let registry = Registry::new();

        // Initialize message counters
        let messages_sent = IntCounterVec::new(
            Opts::new("fix_messages_sent_total", "Total FIX messages sent"),
            &["msg_type", "session_id"],
        )?;

        let messages_received = IntCounterVec::new(
            Opts::new("fix_messages_received_total", "Total FIX messages received"),
            &["msg_type", "session_id"],
        )?;

        let messages_rejected = IntCounterVec::new(
            Opts::new("fix_messages_rejected_total", "Total FIX messages rejected"),
            &["msg_type", "session_id", "reason"],
        )?;

        // Latency histograms
        let message_latency = HistogramVec::new(
            HistogramOpts::new(
                "fix_message_latency_seconds",
                "FIX message processing latency",
            )
            .buckets(vec![
                0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0,
            ]),
            &["msg_type", "direction"],
        )?;

        let order_ack_latency = Histogram::with_opts(
            HistogramOpts::new(
                "fix_order_ack_latency_seconds",
                "Order acknowledgment latency",
            )
            .buckets(vec![0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0]),
        )?;

        let fill_latency = Histogram::with_opts(
            HistogramOpts::new("fix_fill_latency_seconds", "Order fill latency")
                .buckets(vec![0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0, 30.0]),
        )?;

        // Session metrics
        let active_sessions = IntGauge::new("fix_active_sessions", "Number of active FIX sessions")?;

        let session_state = IntGaugeVec::new(
            Opts::new("fix_session_state", "FIX session state (1=connected, 0=disconnected)"),
            &["session_id"],
        )?;

        let heartbeat_intervals = Histogram::with_opts(
            HistogramOpts::new(
                "fix_heartbeat_interval_seconds",
                "Time between heartbeats",
            )
            .buckets(vec![1.0, 5.0, 10.0, 30.0, 60.0, 120.0]),
        )?;

        // Order metrics
        let orders_submitted = IntCounterVec::new(
            Opts::new("fix_orders_submitted_total", "Total orders submitted"),
            &["symbol", "side", "order_type"],
        )?;

        let orders_filled = IntCounterVec::new(
            Opts::new("fix_orders_filled_total", "Total orders filled"),
            &["symbol", "side"],
        )?;

        let orders_cancelled = IntCounterVec::new(
            Opts::new("fix_orders_cancelled_total", "Total orders cancelled"),
            &["symbol", "reason"],
        )?;

        let orders_rejected = IntCounterVec::new(
            Opts::new("fix_orders_rejected_total", "Total orders rejected"),
            &["symbol", "reason"],
        )?;

        // Business metrics
        let total_volume = CounterVec::new(
            Opts::new("fix_trading_volume_total", "Total trading volume"),
            &["symbol", "side"],
        )?;

        let total_notional = CounterVec::new(
            Opts::new("fix_trading_notional_total", "Total trading notional value"),
            &["symbol", "side"],
        )?;

        let active_orders = IntGaugeVec::new(
            Opts::new("fix_active_orders", "Number of active orders"),
            &["symbol"],
        )?;

        let position_exposure = GaugeVec::new(
            Opts::new("fix_position_exposure", "Current position exposure"),
            &["symbol"],
        )?;

        // Error metrics
        let errors_total = IntCounterVec::new(
            Opts::new("fix_errors_total", "Total FIX errors"),
            &["error_type", "session_id"],
        )?;

        let sequence_gaps = IntCounter::new(
            "fix_sequence_gaps_total",
            "Total sequence number gaps detected",
        )?;

        let timeouts = IntCounterVec::new(
            Opts::new("fix_timeouts_total", "Total timeouts"),
            &["timeout_type", "session_id"],
        )?;

        // Performance metrics
        let message_queue_depth = IntGaugeVec::new(
            Opts::new("fix_message_queue_depth", "Message queue depth"),
            &["queue_type"],
        )?;

        let processing_duration = HistogramVec::new(
            HistogramOpts::new(
                "fix_processing_duration_seconds",
                "Message processing duration",
            )
            .buckets(vec![0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1]),
            &["operation"],
        )?;

        // Register all metrics
        registry.register(Box::new(messages_sent.clone()))?;
        registry.register(Box::new(messages_received.clone()))?;
        registry.register(Box::new(messages_rejected.clone()))?;
        registry.register(Box::new(message_latency.clone()))?;
        registry.register(Box::new(order_ack_latency.clone()))?;
        registry.register(Box::new(fill_latency.clone()))?;
        registry.register(Box::new(active_sessions.clone()))?;
        registry.register(Box::new(session_state.clone()))?;
        registry.register(Box::new(heartbeat_intervals.clone()))?;
        registry.register(Box::new(orders_submitted.clone()))?;
        registry.register(Box::new(orders_filled.clone()))?;
        registry.register(Box::new(orders_cancelled.clone()))?;
        registry.register(Box::new(orders_rejected.clone()))?;
        registry.register(Box::new(total_volume.clone()))?;
        registry.register(Box::new(total_notional.clone()))?;
        registry.register(Box::new(active_orders.clone()))?;
        registry.register(Box::new(position_exposure.clone()))?;
        registry.register(Box::new(errors_total.clone()))?;
        registry.register(Box::new(sequence_gaps.clone()))?;
        registry.register(Box::new(timeouts.clone()))?;
        registry.register(Box::new(message_queue_depth.clone()))?;
        registry.register(Box::new(processing_duration.clone()))?;

        Ok(Self {
            messages_sent,
            messages_received,
            messages_rejected,
            message_latency,
            order_ack_latency,
            fill_latency,
            active_sessions,
            session_state,
            heartbeat_intervals,
            orders_submitted,
            orders_filled,
            orders_cancelled,
            orders_rejected,
            total_volume,
            total_notional,
            active_orders,
            position_exposure,
            errors_total,
            sequence_gaps,
            timeouts,
            message_queue_depth,
            processing_duration,
            registry,
        })
    }

    /// Record outgoing message
    pub fn record_message_sent(&self, msg_type: &str, session_id: &str) {
        self.messages_sent
            .with_label_values(&[msg_type, session_id])
            .inc();
    }

    /// Record incoming message
    pub fn record_message_received(&self, msg_type: &str, session_id: &str) {
        self.messages_received
            .with_label_values(&[msg_type, session_id])
            .inc();
    }

    /// Record message rejection
    pub fn record_message_rejected(&self, msg_type: &str, session_id: &str, reason: &str) {
        self.messages_rejected
            .with_label_values(&[msg_type, session_id, reason])
            .inc();
    }

    /// Record message latency
    pub fn record_message_latency(&self, msg_type: &str, direction: &str, duration_secs: f64) {
        self.message_latency
            .with_label_values(&[msg_type, direction])
            .observe(duration_secs);
    }

    /// Record order acknowledgment latency
    pub fn record_order_ack_latency(&self, duration_secs: f64) {
        self.order_ack_latency.observe(duration_secs);
    }

    /// Record order fill latency
    pub fn record_fill_latency(&self, duration_secs: f64) {
        self.fill_latency.observe(duration_secs);
    }

    /// Update session state
    pub fn update_session_state(&self, session_id: &str, connected: bool) {
        let value = if connected { 1 } else { 0 };
        self.session_state
            .with_label_values(&[session_id])
            .set(value);

        if connected {
            self.active_sessions.inc();
        } else {
            self.active_sessions.dec();
        }
    }

    /// Record heartbeat interval
    pub fn record_heartbeat_interval(&self, interval_secs: f64) {
        self.heartbeat_intervals.observe(interval_secs);
    }

    /// Record order submission
    pub fn record_order_submitted(&self, symbol: &str, side: &str, order_type: &str) {
        self.orders_submitted
            .with_label_values(&[symbol, side, order_type])
            .inc();
    }

    /// Record order fill
    pub fn record_order_filled(&self, symbol: &str, side: &str, quantity: f64, price: f64) {
        self.orders_filled
            .with_label_values(&[symbol, side])
            .inc();

        self.total_volume
            .with_label_values(&[symbol, side])
            .inc_by(quantity);

        self.total_notional
            .with_label_values(&[symbol, side])
            .inc_by(quantity * price);
    }

    /// Record order cancellation
    pub fn record_order_cancelled(&self, symbol: &str, reason: &str) {
        self.orders_cancelled
            .with_label_values(&[symbol, reason])
            .inc();
    }

    /// Record order rejection
    pub fn record_order_rejected(&self, symbol: &str, reason: &str) {
        self.orders_rejected
            .with_label_values(&[symbol, reason])
            .inc();
    }

    /// Update active orders count
    pub fn update_active_orders(&self, symbol: &str, count: i64) {
        self.active_orders.with_label_values(&[symbol]).set(count);
    }

    /// Update position exposure
    pub fn update_position_exposure(&self, symbol: &str, exposure: f64) {
        self.position_exposure
            .with_label_values(&[symbol])
            .set(exposure);
    }

    /// Record error
    pub fn record_error(&self, error_type: &str, session_id: &str) {
        self.errors_total
            .with_label_values(&[error_type, session_id])
            .inc();
    }

    /// Record sequence gap
    pub fn record_sequence_gap(&self) {
        self.sequence_gaps.inc();
    }

    /// Record timeout
    pub fn record_timeout(&self, timeout_type: &str, session_id: &str) {
        self.timeouts
            .with_label_values(&[timeout_type, session_id])
            .inc();
    }

    /// Update queue depth
    pub fn update_queue_depth(&self, queue_type: &str, depth: i64) {
        self.message_queue_depth
            .with_label_values(&[queue_type])
            .set(depth);
    }

    /// Record processing duration
    pub fn record_processing_duration(&self, operation: &str, duration_secs: f64) {
        self.processing_duration
            .with_label_values(&[operation])
            .observe(duration_secs);
    }

    /// Get registry for Prometheus exporter
    pub fn registry(&self) -> &Registry {
        &self.registry
    }
}

/// Metrics instrumentation wrapper
pub struct MetricsTimer {
    start: Instant,
    metrics: Arc<FIXMetrics>,
    operation: String,
}

impl MetricsTimer {
    pub fn new(metrics: Arc<FIXMetrics>, operation: String) -> Self {
        Self {
            start: Instant::now(),
            metrics,
            operation,
        }
    }

    pub fn finish(self) {
        let duration = self.start.elapsed().as_secs_f64();
        self.metrics
            .record_processing_duration(&self.operation, duration);
    }
}

/// HTTP endpoint для Prometheus scraping
pub async fn metrics_handler(
    metrics: Arc<FIXMetrics>,
) -> Result<String, Box<dyn std::error::Error>> {
    use prometheus::Encoder;

    let encoder = prometheus::TextEncoder::new();
    let metric_families = metrics.registry().gather();
    let mut buffer = Vec::new();
    encoder.encode(&metric_families, &mut buffer)?;

    Ok(String::from_utf8(buffer)?)
}

/// Example integration с FIX Engine
pub struct InstrumentedFIXEngine {
    metrics: Arc<FIXMetrics>,
}

impl InstrumentedFIXEngine {
    pub fn new(metrics: Arc<FIXMetrics>) -> Self {
        Self { metrics }
    }

    pub async fn send_new_order(
        &self,
        session_id: &str,
        symbol: &str,
        side: &str,
        quantity: f64,
        price: f64,
    ) -> Result<(), String> {
        let timer = MetricsTimer::new(
            self.metrics.clone(),
            "send_new_order".to_string(),
        );

        // Simulate sending order
        self.metrics.record_order_submitted(symbol, side, "LIMIT");
        self.metrics.record_message_sent("NewOrderSingle", session_id);
        self.metrics.update_active_orders(symbol, 1);

        timer.finish();
        Ok(())
    }

    pub async fn handle_execution_report(
        &self,
        session_id: &str,
        symbol: &str,
        side: &str,
        fill_qty: f64,
        fill_price: f64,
        latency_ms: f64,
    ) -> Result<(), String> {
        let timer = MetricsTimer::new(
            self.metrics.clone(),
            "handle_execution_report".to_string(),
        );

        self.metrics.record_message_received("ExecutionReport", session_id);

        if fill_qty > 0.0 {
            self.metrics.record_order_filled(symbol, side, fill_qty, fill_price);
            self.metrics.record_fill_latency(latency_ms / 1000.0);
        }

        self.metrics.record_message_latency("ExecutionReport", "inbound", latency_ms / 1000.0);

        timer.finish();
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_metrics_creation() {
        let metrics = FIXMetrics::new().unwrap();
        metrics.record_message_sent("NewOrderSingle", "session1");
        metrics.record_order_submitted("AAPL", "BUY", "LIMIT");

        // Verify metrics were recorded
        let metric_families = metrics.registry().gather();
        assert!(metric_families.len() > 0);
    }

    #[tokio::test]
    async fn test_instrumented_engine() {
        let metrics = Arc::new(FIXMetrics::new().unwrap());
        let engine = InstrumentedFIXEngine::new(metrics.clone());

        engine
            .send_new_order("session1", "AAPL", "BUY", 100.0, 150.0)
            .await
            .unwrap();

        engine
            .handle_execution_report("session1", "AAPL", "BUY", 100.0, 150.5, 10.0)
            .await
            .unwrap();

        // Check that metrics were recorded
        let metric_families = metrics.registry().gather();
        assert!(metric_families.len() > 0);
    }
}
```

## Пример Prometheus конфигурации

```yaml
# prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: 'production'
    replica: '1'

scrape_configs:
  - job_name: 'fix-engine'
    static_configs:
      - targets: ['localhost:9090']
        labels:
          service: 'fix-engine'
          env: 'prod'

  - job_name: 'trading-gateway'
    static_configs:
      - targets: ['localhost:9091']
        labels:
          service: 'trading-gateway'
          env: 'prod'

rule_files:
  - 'alerts.yml'
  - 'recording_rules.yml'

alerting:
  alertmanagers:
    - static_configs:
        - targets: ['localhost:9093']
```

## Пример Alert Rules

```yaml
# alerts.yml
groups:
  - name: fix_engine_alerts
    interval: 30s
    rules:
      - alert: HighMessageLatency
        expr: histogram_quantile(0.99, fix_message_latency_seconds) > 0.1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High FIX message latency detected"
          description: "P99 latency is {{ $value }}s"

      - alert: SessionDisconnected
        expr: fix_session_state == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "FIX session disconnected"
          description: "Session {{ $labels.session_id }} is down"

      - alert: HighOrderRejectRate
        expr: rate(fix_orders_rejected_total[5m]) > 10
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High order rejection rate"
          description: "Reject rate is {{ $value }}/s"

      - alert: SequenceGapDetected
        expr: increase(fix_sequence_gaps_total[5m]) > 0
        labels:
          severity: critical
        annotations:
          summary: "Sequence gap detected"
          description: "Message sequence gap detected"
```

## Ожидаемый результат

После завершения главы вы сможете:

1. **Инструментировать FIX приложения**
   - Integration с Prometheus клиентом
   - Custom metrics для FIX протокола
   - Business metrics tracking
   - Low-overhead instrumentation

2. **Настроить полноценный мониторинг**
   - Prometheus scraping configuration
   - Grafana dashboards
   - Alert rules и notifications
   - Long-term metrics storage

3. **Отслеживать ключевые метрики**
   - Message rates и latency
   - Session health
   - Order flow и execution quality
   - Error rates и anomalies

4. **Реагировать на проблемы**
   - Real-time alerting
   - Incident detection
   - Performance degradation visibility
   - Capacity planning data

Результатом будет production-ready система мониторинга, обеспечивающая полную visibility в работу FIX-приложения, с dashboards для операционной команды и автоматическими алертами для критических событий.
