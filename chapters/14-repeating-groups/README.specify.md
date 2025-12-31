# Глава 14: Repeating Groups — повторяющиеся группы

## Цель главы
Освоить работу с repeating groups — ключевой концепцией FIX.

## Темы для освещения

### 14.1 Что такое Repeating Groups
- Механизм для передачи списков
- Счётчик NoXXX указывает количество
- За ним следуют группы полей
- Первое поле группы — delimiter

### 14.2 Пример: несколько Legs в заявке
```
# NoLegs=2, каждая leg имеет Symbol и Side
555=2|600=BTCUSDT|624=1|600=ETHUSDT|624=2|
      └─ Leg 1 ───┘   └─ Leg 2 ────┘
```

### 14.3 Структура группы
```
NoXXX=N|DelimTag=V1|Field2=V2|...|DelimTag=V1|Field2=V2|...
        └───── Group 1 ─────┘   └───── Group 2 ─────┘
```

- `NoXXX` — счётчик (например, NoLegs=555)
- `DelimTag` — первое поле каждой группы (определяет границу)
- Остальные поля группы следуют за delimiter

### 14.4 Частые группы в Order Management

| NoXXX Tag | Название | Delimiter | Использование |
|-----------|----------|-----------|---------------|
| 453 | NoPartyIDs | 448 (PartyID) | Участники сделки |
| 555 | NoLegs | 600 (LegSymbol) | Multi-leg orders |
| 78 | NoAllocs | 79 (AllocAccount) | Аллокации |
| 382 | NoContraBrokers | 337 | Контрагенты |

### 14.5 Группы в Market Data

| NoXXX Tag | Название | Delimiter | Использование |
|-----------|----------|-----------|---------------|
| 268 | NoMDEntries | 269 (MDEntryType) | MD записи |
| 146 | NoRelatedSym | 55 (Symbol) | Список символов |

### 14.6 Вложенные группы
Группы могут содержать другие группы:
```
NoLegs=1|600=BTCUSDT|...|539=2|524=Party1|525=D|524=Party2|525=C|
                        └── Вложенная группа NoNestedPartyIDs ──┘
```

### 14.7 Парсинг групп
Алгоритм:
1. Найти NoXXX тег
2. Прочитать количество N
3. Найти delimiter tag
4. Читать поля до следующего delimiter или конца

## Практические задания
1. Парсить простую группу NoMDEntries
2. Парсить группу NoPartyIDs
3. Реализовать вложенные группы
4. Сериализовать группы обратно
5. Валидировать количество в группе

## Код для главы
```rust
use std::collections::HashMap;

#[derive(Debug, Clone)]
pub struct RepeatingGroup {
    pub count_tag: u32,
    pub delimiter_tag: u32,
    pub entries: Vec<GroupEntry>,
}

#[derive(Debug, Clone)]
pub struct GroupEntry {
    pub fields: HashMap<u32, String>,
    pub nested_groups: Vec<RepeatingGroup>,
}

pub struct GroupParser {
    group_definitions: HashMap<u32, GroupDef>,
}

#[derive(Clone)]
pub struct GroupDef {
    pub count_tag: u32,
    pub delimiter_tag: u32,
    pub member_tags: Vec<u32>,
    pub nested_groups: Vec<GroupDef>,
}

impl GroupParser {
    pub fn new() -> Self {
        let mut defs = HashMap::new();

        // NoMDEntries (268), delimiter MDEntryType (269)
        defs.insert(268, GroupDef {
            count_tag: 268,
            delimiter_tag: 269,
            member_tags: vec![269, 270, 271, 272, 273, 274, 275],
            nested_groups: vec![],
        });

        // NoPartyIDs (453), delimiter PartyID (448)
        defs.insert(453, GroupDef {
            count_tag: 453,
            delimiter_tag: 448,
            member_tags: vec![448, 447, 452],
            nested_groups: vec![],
        });

        Self { group_definitions: defs }
    }

    pub fn parse_group(
        &self,
        fields: &[(u32, String)],
        start_index: usize,
        group_def: &GroupDef,
    ) -> Result<(RepeatingGroup, usize), ParseError> {
        let count: usize = fields[start_index].1.parse()?;
        let mut entries = Vec::with_capacity(count);
        let mut idx = start_index + 1;

        for _ in 0..count {
            // Проверяем delimiter
            if fields[idx].0 != group_def.delimiter_tag {
                return Err(ParseError::InvalidGroupDelimiter);
            }

            let mut entry = GroupEntry {
                fields: HashMap::new(),
                nested_groups: vec![],
            };

            // Читаем поля группы
            while idx < fields.len() {
                let (tag, value) = &fields[idx];

                if group_def.member_tags.contains(tag) {
                    entry.fields.insert(*tag, value.clone());
                    idx += 1;
                } else if *tag == group_def.delimiter_tag && !entry.fields.is_empty() {
                    // Начало следующей группы
                    break;
                } else {
                    // Конец группы
                    break;
                }
            }

            entries.push(entry);
        }

        Ok((
            RepeatingGroup {
                count_tag: group_def.count_tag,
                delimiter_tag: group_def.delimiter_tag,
                entries,
            },
            idx,
        ))
    }
}

// Пример использования
pub fn parse_md_entries(msg: &FixMessage) -> Vec<MDEntry> {
    let mut entries = Vec::new();

    if let Some(group) = msg.get_group(268) {
        for entry in &group.entries {
            entries.push(MDEntry {
                entry_type: entry.get_char(269).unwrap_or('0'),
                price: entry.get_decimal(270),
                size: entry.get_decimal(271),
                time: entry.get_string(273),
            });
        }
    }

    entries
}

#[derive(Debug)]
pub struct MDEntry {
    pub entry_type: char,
    pub price: Option<Decimal>,
    pub size: Option<Decimal>,
    pub time: Option<String>,
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать концепцию repeating groups
- Парсить группы любой сложности
- Обрабатывать вложенные группы
- Сериализовать группы
- Валидировать структуру групп
