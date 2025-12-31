# Глава 62: Production Deployment (Docker, K8s, VPS)

## Цель главы
Научиться разворачивать FIX-приложения в production среде с использованием современных инструментов контейнеризации и оркестрации. Освоить best practices для надежного и масштабируемого deployment торговых систем на различных платформах: Docker, Kubernetes и VPS.

## Темы для освещения

### 62.1 Production readiness checklist
- Configuration management
- Secrets management
- Health checks и readiness probes
- Graceful shutdown
- Resource limits
- Logging и monitoring integration

### 62.2 Docker контейнеризация
- Multi-stage builds для Rust
- Оптимизация образов
- Docker Compose для локального развертывания
- Volume management для данных
- Network configuration

### 62.3 Kubernetes deployment
- Deployment manifests
- StatefulSets для stateful applications
- ConfigMaps и Secrets
- Services и Ingress
- Horizontal Pod Autoscaling
- Resource quotas

### 62.4 VPS deployment
- Systemd services
- Процесс мониторинга
- Automated deployments
- Backup strategies
- Security hardening

### 62.5 High availability и fault tolerance
- Replica sets
- Load balancing
- Session persistence
- Failover strategies
- Disaster recovery

### 62.6 CI/CD pipelines
- Automated testing
- Docker image building
- Deployment automation
- Rolling updates
- Rollback procedures

### 62.7 Security в production
- TLS/SSL configuration
- Firewall rules
- Network policies
- Secret rotation
- Security scanning

### 62.8 Мониторинг и observability
- Prometheus integration
- Grafana dashboards
- Log aggregation (ELK/Loki)
- Distributed tracing
- Alerting setup

## Практические задания

1. **Создать Docker образ для FIX engine**
   - Multi-stage Dockerfile
   - Оптимизированный build
   - Health check endpoint
   - Configuration через environment

2. **Настроить Docker Compose**
   - FIX engine service
   - Prometheus monitoring
   - Grafana visualization
   - Log aggregation

3. **Создать Kubernetes manifests**
   - Deployment configuration
   - Service definitions
   - ConfigMaps для настроек
   - Secrets для credentials

4. **Реализовать systemd service для VPS**
   - Service unit file
   - Auto-restart configuration
   - Log management
   - Resource limits

5. **Настроить CI/CD pipeline**
   - GitHub Actions workflow
   - Automated testing
   - Docker build и push
   - Deployment automation

6. **Реализовать monitoring stack**
   - Prometheus configuration
   - Grafana dashboards
   - Alert rules
   - Log forwarding

## Код для главы

### Dockerfile (multi-stage)

```dockerfile
# Build stage
FROM rust:1.75-slim as builder

WORKDIR /app

# Install dependencies
RUN apt-get update && \
    apt-get install -y pkg-config libssl-dev && \
    rm -rf /var/lib/apt/lists/*

# Copy manifests
COPY Cargo.toml Cargo.lock ./

# Copy source code
COPY src ./src

# Build release binary
RUN cargo build --release

# Runtime stage
FROM debian:bookworm-slim

# Install runtime dependencies
RUN apt-get update && \
    apt-get install -y ca-certificates libssl3 && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 fixuser

WORKDIR /app

# Copy binary from builder
COPY --from=builder /app/target/release/fix-engine /app/fix-engine

# Copy configuration files
COPY configs /app/configs

# Set ownership
RUN chown -R fixuser:fixuser /app

USER fixuser

# Expose ports
EXPOSE 9878 9090

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/app/fix-engine", "health-check"]

# Run the binary
CMD ["/app/fix-engine"]
```

### docker-compose.yml

```yaml
version: '3.8'

services:
  fix-engine:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: fix-engine
    restart: unless-stopped
    ports:
      - "9878:9878"
      - "9090:9090"
    environment:
      - RUST_LOG=info
      - FIX_CONFIG_PATH=/app/configs/fix.toml
      - DATABASE_URL=postgres://user:pass@postgres:5432/fixdb
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    networks:
      - fix-network
    depends_on:
      - postgres
      - prometheus
    healthcheck:
      test: ["CMD", "/app/fix-engine", "health-check"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  postgres:
    image: postgres:15-alpine
    container_name: fix-postgres
    restart: unless-stopped
    environment:
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass
      - POSTGRES_DB=fixdb
    volumes:
      - postgres-data:/var/lib/postgresql/data
    networks:
      - fix-network

  prometheus:
    image: prom/prometheus:latest
    container_name: fix-prometheus
    restart: unless-stopped
    ports:
      - "9091:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus-data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
    networks:
      - fix-network

  grafana:
    image: grafana/grafana:latest
    container_name: fix-grafana
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana-data:/var/lib/grafana
      - ./grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./grafana/datasources:/etc/grafana/provisioning/datasources
    networks:
      - fix-network
    depends_on:
      - prometheus

volumes:
  postgres-data:
  prometheus-data:
  grafana-data:

networks:
  fix-network:
    driver: bridge
```

### Kubernetes Deployment

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fix-engine
  namespace: trading
  labels:
    app: fix-engine
    version: v1
spec:
  replicas: 3
  selector:
    matchLabels:
      app: fix-engine
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: fix-engine
        version: v1
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "9090"
        prometheus.io/path: "/metrics"
    spec:
      serviceAccountName: fix-engine
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000

      containers:
      - name: fix-engine
        image: myregistry/fix-engine:v1.0.0
        imagePullPolicy: Always

        ports:
        - name: fix
          containerPort: 9878
          protocol: TCP
        - name: metrics
          containerPort: 9090
          protocol: TCP

        env:
        - name: RUST_LOG
          value: "info"
        - name: FIX_CONFIG_PATH
          value: "/etc/fix/config.toml"
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: fix-secrets
              key: database-url

        resources:
          requests:
            cpu: "500m"
            memory: "512Mi"
          limits:
            cpu: "2000m"
            memory: "2Gi"

        livenessProbe:
          httpGet:
            path: /health
            port: 9090
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3

        readinessProbe:
          httpGet:
            path: /ready
            port: 9090
          initialDelaySeconds: 10
          periodSeconds: 5
          timeoutSeconds: 3
          failureThreshold: 3

        volumeMounts:
        - name: config
          mountPath: /etc/fix
          readOnly: true
        - name: data
          mountPath: /app/data

      volumes:
      - name: config
        configMap:
          name: fix-config
      - name: data
        persistentVolumeClaim:
          claimName: fix-data-pvc

---
apiVersion: v1
kind: Service
metadata:
  name: fix-engine
  namespace: trading
  labels:
    app: fix-engine
spec:
  type: ClusterIP
  ports:
  - name: fix
    port: 9878
    targetPort: 9878
    protocol: TCP
  - name: metrics
    port: 9090
    targetPort: 9090
    protocol: TCP
  selector:
    app: fix-engine

---
apiVersion: v1
kind: ConfigMap
metadata:
  name: fix-config
  namespace: trading
data:
  config.toml: |
    [fix]
    begin_string = "FIX.4.4"
    sender_comp_id = "SENDER"
    target_comp_id = "TARGET"

    [server]
    host = "0.0.0.0"
    port = 9878

    [monitoring]
    metrics_port = 9090

---
apiVersion: v1
kind: Secret
metadata:
  name: fix-secrets
  namespace: trading
type: Opaque
stringData:
  database-url: "postgres://user:password@postgres:5432/fixdb"

---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: fix-data-pvc
  namespace: trading
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
  storageClassName: standard

---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: fix-engine-hpa
  namespace: trading
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: fix-engine
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

### Systemd Service (для VPS)

```ini
# /etc/systemd/system/fix-engine.service
[Unit]
Description=FIX Protocol Trading Engine
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=fixuser
Group=fixuser
WorkingDirectory=/opt/fix-engine

# Environment
Environment="RUST_LOG=info"
Environment="FIX_CONFIG_PATH=/etc/fix-engine/config.toml"
EnvironmentFile=/etc/fix-engine/environment

# Executable
ExecStart=/opt/fix-engine/fix-engine
ExecReload=/bin/kill -HUP $MAINPID

# Restart policy
Restart=always
RestartSec=10s

# Resource limits
LimitNOFILE=65536
LimitNPROC=4096
MemoryLimit=2G
CPUQuota=200%

# Security
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/fix-engine /var/log/fix-engine

# Logging
StandardOutput=journal
StandardError=journal
SyslogIdentifier=fix-engine

[Install]
WantedBy=multi-user.target
```

### GitHub Actions CI/CD

```yaml
# .github/workflows/deploy.yml
name: Build and Deploy

on:
  push:
    branches: [main]
    tags: ['v*']
  pull_request:
    branches: [main]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Install Rust
        uses: actions-rs/toolchain@v1
        with:
          toolchain: stable
          components: rustfmt, clippy

      - name: Cache cargo
        uses: actions/cache@v3
        with:
          path: |
            ~/.cargo/bin/
            ~/.cargo/registry/index/
            ~/.cargo/registry/cache/
            ~/.cargo/git/db/
            target/
          key: ${{ runner.os }}-cargo-${{ hashFiles('**/Cargo.lock') }}

      - name: Run tests
        run: cargo test --verbose

      - name: Check formatting
        run: cargo fmt -- --check

      - name: Run clippy
        run: cargo clippy -- -D warnings

  build-and-push:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    steps:
      - uses: actions/checkout@v3

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v2

      - name: Log in to Container Registry
        uses: docker/login-action@v2
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v4
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
          tags: |
            type=ref,event=branch
            type=ref,event=pr
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}
            type=sha

      - name: Build and push Docker image
        uses: docker/build-push-action@v4
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  deploy-k8s:
    needs: build-and-push
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'

    steps:
      - uses: actions/checkout@v3

      - name: Configure kubectl
        uses: azure/k8s-set-context@v3
        with:
          method: kubeconfig
          kubeconfig: ${{ secrets.KUBE_CONFIG }}

      - name: Deploy to Kubernetes
        run: |
          kubectl apply -f k8s/namespace.yaml
          kubectl apply -f k8s/configmap.yaml
          kubectl apply -f k8s/secrets.yaml
          kubectl apply -f k8s/deployment.yaml
          kubectl rollout status deployment/fix-engine -n trading

      - name: Verify deployment
        run: |
          kubectl get pods -n trading
          kubectl get services -n trading
```

### Health Check Implementation (Rust)

```rust
use axum::{
    extract::State,
    http::StatusCode,
    response::Json,
    routing::get,
    Router,
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use tokio::sync::RwLock;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HealthStatus {
    pub status: String,
    pub version: String,
    pub uptime_seconds: u64,
    pub fix_sessions: Vec<SessionHealth>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SessionHealth {
    pub session_id: String,
    pub connected: bool,
    pub last_heartbeat: Option<String>,
}

#[derive(Clone)]
pub struct AppState {
    pub start_time: std::time::Instant,
    pub sessions: Arc<RwLock<Vec<SessionHealth>>>,
}

pub fn create_health_router(state: AppState) -> Router {
    Router::new()
        .route("/health", get(health_check))
        .route("/ready", get(readiness_check))
        .route("/metrics", get(prometheus_metrics))
        .with_state(state)
}

async fn health_check(State(state): State<AppState>) -> (StatusCode, Json<HealthStatus>) {
    let uptime = state.start_time.elapsed().as_secs();
    let sessions = state.sessions.read().await.clone();

    let status = HealthStatus {
        status: "healthy".to_string(),
        version: env!("CARGO_PKG_VERSION").to_string(),
        uptime_seconds: uptime,
        fix_sessions: sessions,
    };

    (StatusCode::OK, Json(status))
}

async fn readiness_check(State(state): State<AppState>) -> StatusCode {
    let sessions = state.sessions.read().await;

    // Check if at least one session is connected
    let has_active_session = sessions.iter().any(|s| s.connected);

    if has_active_session {
        StatusCode::OK
    } else {
        StatusCode::SERVICE_UNAVAILABLE
    }
}

async fn prometheus_metrics() -> String {
    // Return Prometheus metrics
    // This would integrate with your metrics collector
    "# HELP fix_engine_up FIX engine status\n\
     # TYPE fix_engine_up gauge\n\
     fix_engine_up 1\n".to_string()
}

// Graceful shutdown handler
pub async fn shutdown_signal() {
    use tokio::signal;

    let ctrl_c = async {
        signal::ctrl_c()
            .await
            .expect("failed to install Ctrl+C handler");
    };

    #[cfg(unix)]
    let terminate = async {
        signal::unix::signal(signal::unix::SignalKind::terminate())
            .expect("failed to install signal handler")
            .recv()
            .await;
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }

    println!("Shutdown signal received, starting graceful shutdown...");
}

#[tokio::main]
async fn main() {
    let state = AppState {
        start_time: std::time::Instant::now(),
        sessions: Arc::new(RwLock::new(Vec::new())),
    };

    let app = create_health_router(state);

    let listener = tokio::net::TcpListener::bind("0.0.0.0:9090")
        .await
        .unwrap();

    println!("Health check server listening on :9090");

    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal())
        .await
        .unwrap();
}
```

## Ожидаемый результат

После завершения главы вы сможете:

1. **Контейнеризировать FIX приложения**
   - Оптимизированные Docker образы
   - Multi-stage builds
   - Docker Compose для локальной разработки
   - Health checks и resource limits

2. **Развертывать в Kubernetes**
   - Deployment manifests
   - ConfigMaps и Secrets
   - Service discovery
   - Auto-scaling

3. **Настраивать VPS deployment**
   - Systemd services
   - Process monitoring
   - Automated deployments
   - Security hardening

4. **Реализовывать CI/CD**
   - Automated testing
   - Docker builds
   - Deployment automation
   - Rollback capabilities

5. **Обеспечивать production readiness**
   - Health checks
   - Graceful shutdown
   - Monitoring integration
   - High availability

Результатом будет полностью готовая к production среда для развертывания FIX-приложений с использованием современных инструментов контейнеризации, оркестрации и CI/CD, обеспечивающая надежность, масштабируемость и простоту управления.
