# Глава 11: Тестирование FIX приложений

## Цель главы
Обеспечить полное покрытие FIX приложений тестами на всех уровнях.

## Темы для освещения

### 11.1 Стратегия тестирования FIX
- Пирамида тестирования
- Unit vs Integration vs E2E
- Тестирование протокола
- Тестирование бизнес-логики

### 11.2 Unit Testing
- Тестирование парсера сообщений
- Тестирование сериализации
- Тестирование валидации
- Тестирование state machine
- Mock объекты

### 11.3 Integration Testing
- Тестирование сессии
- Тестирование reconnection
- Тестирование error recovery
- Test fixtures

### 11.4 FIX Simulator
- Создание mock FIX server
- Создание mock FIX client
- Сценарии тестирования
- Configurable responses

### 11.5 Certification Testing
- FIX Certification процесс
- Стандартные тест-кейсы
- Логирование для сертификации
- Автоматизация сертификации

### 11.6 Performance Testing
- Latency измерения
- Throughput тестирование
- Load testing
- Stress testing
- Benchmarking с criterion

### 11.7 Conformance Testing
- FIX Orchestra
- Data Dictionary validation
- Message validation
- Workflow validation

### 11.8 Property-Based Testing
- proptest для FIX
- Генерация случайных сообщений
- Fuzzing
- Edge cases

### 11.9 Regression Testing
- Тест-кейсы из production issues
- Replay production scenarios
- Automated regression suite
- CI/CD integration

### 11.10 Тестирование в Rust
- #[test] атрибут
- tokio::test для async
- test fixtures
- Mocking with mockall

## Практические задания
1. Unit тесты для парсера
2. Mock FIX server
3. Integration тест сессии
4. Performance benchmark
5. Property-based тесты

## Код для главы
```rust
#[cfg(test)]
mod tests {
    use super::*;
    use tokio_test;

    #[test]
    fn test_parse_new_order_single() {
        let raw = "8=FIX.4.4|9=...|35=D|...";
        let msg = parse_message(raw).unwrap();
        assert_eq!(msg.msg_type(), "D");
    }

    #[tokio::test]
    async fn test_logon_sequence() {
        let mock_server = MockFixServer::new();
        let client = FixClient::new(config);

        client.connect().await.unwrap();
        client.logon().await.unwrap();

        assert!(client.is_logged_in());
    }
}

pub struct MockFixServer {
    responses: HashMap<String, FixMessage>,
}

impl MockFixServer {
    pub fn expect_logon(&mut self) -> &mut Self;
    pub fn respond_with(&mut self, msg_type: &str, response: FixMessage);
    pub async fn run(&self, addr: SocketAddr);
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Разрабатывать стратегию тестирования FIX
- Писать unit и integration тесты
- Создавать mock серверы и клиенты
- Проводить performance тестирование
- Автоматизировать тестирование в CI/CD
- Применять property-based тестирование
