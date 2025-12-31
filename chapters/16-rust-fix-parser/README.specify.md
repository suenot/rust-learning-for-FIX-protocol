# Глава 16: Rust FIX Parser — парсер сообщений

## Цель главы
Создать высокопроизводительный парсер FIX сообщений на Rust.

## Темы для освещения

### 16.1 Требования к парсеру
- Скорость: миллионы сообщений в секунду
- Zero-copy где возможно
- Валидация на лету
- Обработка ошибок

### 16.2 Стратегии парсинга
1. **Eager parsing** — парсим всё сразу
2. **Lazy parsing** — парсим по требованию
3. **Zero-copy** — работаем со ссылками

### 16.3 Алгоритм парсинга
```
1. Найти BeginString (8=)
2. Извлечь BodyLength (9=)
3. Валидировать длину
4. Разбить на поля по SOH
5. Вычислить и проверить CheckSum
6. Вернуть структуру
```

### 16.4 Zero-copy подход
```rust
pub struct ZeroCopyMessage<'a> {
    raw: &'a [u8],
    fields: Vec<(u32, &'a str)>,
}
```

### 16.5 Обработка ошибок
```rust
pub enum ParseError {
    InvalidFormat,
    InvalidTag(String),
    MissingField(u32),
    InvalidChecksum { expected: String, actual: String },
    InvalidBodyLength { expected: usize, actual: usize },
    IncompleteMessage,
}
```

### 16.6 Инкрементальный парсинг
- Для потоковых данных
- Буферизация неполных сообщений
- Определение границ сообщений

## Практические задания
1. Реализовать базовый парсер
2. Добавить zero-copy версию
3. Реализовать инкрементальный парсер
4. Бенчмарк производительности
5. Fuzz-тестирование

## Код для главы
```rust
const SOH: u8 = 0x01;

pub struct FixParser;

impl FixParser {
    /// Быстрый парсинг с аллокациями
    pub fn parse(data: &[u8]) -> Result<FixMessage, ParseError> {
        // Проверяем минимальную длину
        if data.len() < 20 {
            return Err(ParseError::IncompleteMessage);
        }

        // Ищем 8=FIX
        if !data.starts_with(b"8=FIX") {
            return Err(ParseError::InvalidFormat);
        }

        // Парсим поля
        let mut fields = Vec::with_capacity(32);
        let mut pos = 0;

        while pos < data.len() {
            // Ищем =
            let eq_pos = data[pos..].iter()
                .position(|&b| b == b'=')
                .ok_or(ParseError::InvalidFormat)?;

            let tag_bytes = &data[pos..pos + eq_pos];
            let tag: u32 = std::str::from_utf8(tag_bytes)
                .map_err(|_| ParseError::InvalidFormat)?
                .parse()
                .map_err(|_| ParseError::InvalidTag(
                    String::from_utf8_lossy(tag_bytes).to_string()
                ))?;

            pos += eq_pos + 1;

            // Ищем SOH
            let soh_pos = data[pos..].iter()
                .position(|&b| b == SOH)
                .ok_or(ParseError::IncompleteMessage)?;

            let value = std::str::from_utf8(&data[pos..pos + soh_pos])
                .map_err(|_| ParseError::InvalidFormat)?;

            fields.push((tag, value.to_string()));
            pos += soh_pos + 1;

            // Если это CheckSum, заканчиваем
            if tag == 10 {
                break;
            }
        }

        // Валидируем CheckSum
        Self::validate_checksum(data, &fields)?;

        // Строим сообщение
        FixMessage::from_fields(fields)
    }

    fn validate_checksum(data: &[u8], fields: &[(u32, String)]) -> Result<(), ParseError> {
        let received = fields.iter()
            .find(|(tag, _)| *tag == 10)
            .map(|(_, v)| v.as_str())
            .ok_or(ParseError::MissingField(10))?;

        // Находим позицию 10=
        let checksum_pos = data.windows(3)
            .position(|w| w == b"10=")
            .ok_or(ParseError::MissingField(10))?;

        let sum: u32 = data[..checksum_pos + 1].iter()
            .map(|&b| b as u32)
            .sum();

        let expected = format!("{:03}", sum % 256);

        if expected != received {
            return Err(ParseError::InvalidChecksum { expected, actual: received.to_string() });
        }

        Ok(())
    }
}

/// Zero-copy версия для максимальной производительности
pub struct ZeroCopyParser;

impl ZeroCopyParser {
    pub fn parse(data: &[u8]) -> Result<ZeroCopyMessage<'_>, ParseError> {
        let mut fields = Vec::with_capacity(32);
        let mut pos = 0;

        while pos < data.len() {
            let eq_pos = memchr::memchr(b'=', &data[pos..])
                .ok_or(ParseError::InvalidFormat)?;

            let tag: u32 = std::str::from_utf8(&data[pos..pos + eq_pos])
                .map_err(|_| ParseError::InvalidFormat)?
                .parse()
                .map_err(|_| ParseError::InvalidFormat)?;

            pos += eq_pos + 1;

            let soh_pos = memchr::memchr(SOH, &data[pos..])
                .ok_or(ParseError::IncompleteMessage)?;

            let value = std::str::from_utf8(&data[pos..pos + soh_pos])
                .map_err(|_| ParseError::InvalidFormat)?;

            fields.push((tag, value));
            pos += soh_pos + 1;

            if tag == 10 {
                break;
            }
        }

        Ok(ZeroCopyMessage { raw: data, fields })
    }
}

pub struct ZeroCopyMessage<'a> {
    raw: &'a [u8],
    fields: Vec<(u32, &'a str)>,
}

impl<'a> ZeroCopyMessage<'a> {
    pub fn get_field(&self, tag: u32) -> Option<&str> {
        self.fields.iter()
            .find(|(t, _)| *t == tag)
            .map(|(_, v)| *v)
    }

    pub fn msg_type(&self) -> Option<&str> {
        self.get_field(35)
    }
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Реализовать быстрый FIX парсер
- Использовать zero-copy техники
- Обрабатывать ошибки парсинга
- Валидировать CheckSum и BodyLength
- Оптимизировать производительность
