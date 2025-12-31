# Глава 15: FIX Dictionary — словари и кастомизация

## Цель главы
Научиться работать с FIX словарями для валидации и расширения протокола.

## Темы для освещения

### 15.1 Что такое FIX Dictionary
- Формальное описание версии FIX
- XML формат
- Определяет сообщения, поля, типы
- Основа для валидации

### 15.2 Структура словаря
```xml
<fix major="4" minor="4">
  <header>...</header>
  <trailer>...</trailer>
  <messages>...</messages>
  <components>...</components>
  <fields>...</fields>
</fix>
```

### 15.3 Определение полей
```xml
<fields>
  <field number="11" name="ClOrdID" type="STRING"/>
  <field number="54" name="Side" type="CHAR">
    <value enum="1" description="BUY"/>
    <value enum="2" description="SELL"/>
  </field>
  <field number="44" name="Price" type="PRICE"/>
</fields>
```

### 15.4 Определение сообщений
```xml
<messages>
  <message name="NewOrderSingle" msgtype="D" msgcat="app">
    <field name="ClOrdID" required="Y"/>
    <field name="Symbol" required="Y"/>
    <field name="Side" required="Y"/>
    <field name="OrderQty" required="Y"/>
    <field name="OrdType" required="Y"/>
    <field name="Price" required="N"/>
    <component name="Parties" required="N"/>
  </message>
</messages>
```

### 15.5 Компоненты
```xml
<components>
  <component name="Parties">
    <group name="NoPartyIDs" required="N">
      <field name="PartyID" required="Y"/>
      <field name="PartyIDSource" required="N"/>
      <field name="PartyRole" required="N"/>
    </group>
  </component>
</components>
```

### 15.6 Кастомные теги
- Теги 5000+ зарезервированы для кастомизации
- Биржи добавляют свои поля
- Нужно расширять словарь

```xml
<!-- Binance custom fields -->
<field number="5001" name="Leverage" type="INT"/>
<field number="5002" name="MarginType" type="STRING"/>
```

### 15.7 Загрузка и использование словаря
```rust
let dictionary = FixDictionary::load("FIX44.xml")?;
let validator = MessageValidator::new(dictionary);

// Валидация сообщения
validator.validate(&message)?;
```

### 15.8 FIX Repository
- Официальный источник спецификаций
- fixtrading.org/standards
- Разные версии и расширения
- FIX Orchestra — современный формат

## Практические задания
1. Загрузить FIX44 словарь
2. Парсить XML в Rust структуры
3. Валидировать сообщения по словарю
4. Добавить кастомные теги для крипто
5. Генерировать код из словаря

## Код для главы
```rust
use quick_xml::Reader;
use std::collections::HashMap;

#[derive(Debug)]
pub struct FixDictionary {
    pub version: String,
    pub fields: HashMap<u32, FieldDef>,
    pub messages: HashMap<String, MessageDef>,
    pub components: HashMap<String, ComponentDef>,
}

#[derive(Debug)]
pub struct FieldDef {
    pub tag: u32,
    pub name: String,
    pub field_type: FieldType,
    pub values: Option<HashMap<String, String>>,
}

#[derive(Debug)]
pub struct MessageDef {
    pub name: String,
    pub msg_type: String,
    pub category: MessageCategory,
    pub fields: Vec<MessageFieldDef>,
}

#[derive(Debug)]
pub struct MessageFieldDef {
    pub name: String,
    pub required: bool,
    pub is_group: bool,
    pub group_delimiter: Option<u32>,
}

#[derive(Debug)]
pub enum FieldType {
    Int,
    Float,
    Char,
    String,
    Boolean,
    Timestamp,
    Date,
    Time,
    Data,
    Price,
    Qty,
    Amt,
}

impl FixDictionary {
    pub fn load(path: &str) -> Result<Self, DictionaryError> {
        let content = std::fs::read_to_string(path)?;
        Self::parse(&content)
    }

    pub fn parse(xml: &str) -> Result<Self, DictionaryError> {
        // Парсинг XML
        todo!()
    }

    pub fn get_field(&self, tag: u32) -> Option<&FieldDef> {
        self.fields.get(&tag)
    }

    pub fn get_message(&self, msg_type: &str) -> Option<&MessageDef> {
        self.messages.get(msg_type)
    }

    pub fn validate_field(&self, tag: u32, value: &str) -> Result<(), ValidationError> {
        let field_def = self.get_field(tag)
            .ok_or(ValidationError::UnknownField(tag))?;

        // Проверяем тип
        match field_def.field_type {
            FieldType::Int => {
                value.parse::<i64>()
                    .map_err(|_| ValidationError::InvalidType(tag))?;
            }
            FieldType::Char => {
                if value.len() != 1 {
                    return Err(ValidationError::InvalidType(tag));
                }
            }
            // ... другие типы
            _ => {}
        }

        // Проверяем допустимые значения
        if let Some(ref valid_values) = field_def.values {
            if !valid_values.contains_key(value) {
                return Err(ValidationError::InvalidValue(tag, value.to_string()));
            }
        }

        Ok(())
    }
}

// Кастомизация для крипто
pub fn crypto_extensions() -> Vec<FieldDef> {
    vec![
        FieldDef {
            tag: 5001,
            name: "Leverage".to_string(),
            field_type: FieldType::Int,
            values: None,
        },
        FieldDef {
            tag: 5002,
            name: "MarginType".to_string(),
            field_type: FieldType::String,
            values: Some(HashMap::from([
                ("CROSSED".to_string(), "Cross Margin".to_string()),
                ("ISOLATED".to_string(), "Isolated Margin".to_string()),
            ])),
        },
        FieldDef {
            tag: 5003,
            name: "ReduceOnly".to_string(),
            field_type: FieldType::Boolean,
            values: None,
        },
    ]
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать структуру FIX Dictionary
- Загружать и парсить словари
- Валидировать сообщения по словарю
- Добавлять кастомные расширения
- Генерировать типы из словаря
