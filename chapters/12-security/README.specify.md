# Глава 12: Безопасность и шифрование

## Цель главы
Обеспечить безопасность FIX соединений и защиту конфиденциальных данных.

## Темы для освещения

### 12.1 Угрозы безопасности FIX
- Man-in-the-middle атаки
- Replay атаки
- Message tampering
- Credential theft
- DDoS атаки
- Insider threats

### 12.2 TLS/SSL шифрование
- TLS 1.2 vs TLS 1.3
- Certificate management
- rustls vs native-tls
- Mutual TLS (mTLS)
- Certificate pinning
- Cipher suites выбор

### 12.3 Аутентификация
- Username/Password в Logon
- Password hashing
- Two-factor authentication
- Token-based authentication
- IP-based restrictions
- Session tokens

### 12.4 FIX Message Signing
- Signature (89) поле
- SignatureLength (93)
- SecureData (91)
- HMAC подписи
- Digital signatures

### 12.5 Encryption в FIX
- SecureDataLen (90)
- SecureData (91)
- EncryptMethod (98)
- End-to-end encryption
- Field-level encryption

### 12.6 Secure Key Management
- Key storage
- Key rotation
- HSM integration
- Secrets management (Vault)
- Environment variables security

### 12.7 Audit Logging
- Immutable audit trail
- Что логировать
- PII data handling
- Log encryption
- Tamper detection

### 12.8 Compliance
- SOX requirements
- MiFID II
- SEC Rule 17a-4
- GDPR considerations
- Data retention policies

### 12.9 Security Best Practices
- Defense in depth
- Principle of least privilege
- Security testing
- Penetration testing
- Security code review

### 12.10 Incident Response
- Detection mechanisms
- Response procedures
- Forensics
- Recovery
- Post-mortem

## Практические задания
1. Настройка TLS для FIX клиента
2. Реализация mTLS
3. Message signing
4. Secure configuration management
5. Audit logging implementation

## Код для главы
```rust
use rustls::{ClientConfig, ServerConfig};

pub struct TlsConfig {
    cert_path: PathBuf,
    key_path: PathBuf,
    ca_path: Option<PathBuf>,
    verify_peer: bool,
}

impl TlsConfig {
    pub fn build_client_config(&self) -> Result<ClientConfig, TlsError> {
        // Load certificates
        // Configure TLS
    }

    pub fn build_server_config(&self) -> Result<ServerConfig, TlsError> {
        // Load certificates
        // Configure mTLS if needed
    }
}

pub struct MessageSigner {
    key: HmacKey,
}

impl MessageSigner {
    pub fn sign(&self, message: &mut FixMessage) {
        let signature = self.compute_signature(message);
        message.set_field(93, signature.len().to_string());
        message.set_field(89, base64::encode(&signature));
    }

    pub fn verify(&self, message: &FixMessage) -> Result<(), SecurityError>;
}
```

## Ожидаемый результат
После изучения главы читатель должен:
- Понимать угрозы безопасности FIX
- Настраивать TLS/mTLS
- Реализовывать аутентификацию
- Подписывать FIX сообщения
- Управлять ключами безопасно
- Соответствовать compliance требованиям
- Вести аудит логи
