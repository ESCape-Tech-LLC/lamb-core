# Kafka Configuration

Lamb supports Apache Kafka for event streaming and messaging with multiple security protocols and SASL authentication mechanisms.

## Engine Support

Lamb integrates with Kafka through the `faststream` library, which supports two Kafka client implementations. Both are production-ready with different trade-offs:

| Engine | Package | Use Case |
|--------|---------|----------|
| **Confluent Kafka** | `faststream[confluent]` | Production (librdkafka C library, best performance, full feature set) |
| **AIOKafka** | `faststream[kafka]` | Production/Development (pure Python, easier deployment, async-native) |

**Install dependencies:**

```bash
# For Confluent Kafka (recommended for high-load production)
pip install faststream[confluent]

# For AIOKafka (pure Python, easier CI/CD)
pip install faststream[kafka]
```

**Select engine in settings:**

```python
# settings.py
ESI_B_FASTSTREAM_DIALECT = "confluent"  # or "aiokafka"
```

### Engine Comparison

**Confluent Kafka (`faststream[confluent]`):**

✅ **Advantages:**
- Based on **librdkafka** C library — battle-tested in production at scale
- Best performance and throughput
- Full Kafka feature support (transactions, idempotent producers, etc.)
- Better compression algorithms
- More mature error handling and retry logic

❌ **Trade-offs:**
- Requires compilation of C extensions during installation
- Larger deployment footprint (librdkafka dependency)
- More complex CI/CD setup

**Recommended for:**
- High-throughput production systems
- Complex Kafka topologies with transactions
- Environments where performance is critical

---

**AIOKafka (`faststream[kafka]`):**

✅ **Advantages:**
- **Pure Python** — no compilation required, easier deployment
- **Async-native** — built on asyncio, better integration with async code
- Simpler CI/CD pipeline (no native dependencies)
- Easier to debug and extend

❌ **Trade-offs:**
- Slightly lower throughput compared to librdkafka
- Some advanced Kafka features may have limited support
- Compression algorithms implemented in Python

**Recommended for:**
- Development and testing environments
- Medium-load production systems
- Teams prioritizing deployment simplicity
- Pure Python deployment requirements (e.g., serverless, containers)

---

### When to Choose Which

| Scenario | Recommended Engine |
|----------|-------------------|
| **High-throughput production** (>10K msg/sec) | Confluent Kafka |
| **Standard production** (<10K msg/sec) | Either (AIOKafka for simplicity) |
| **Development/Testing** | AIOKafka (easier setup) |
| **Kafka transactions required** | Confluent Kafka |
| **Pure Python deployment** | AIOKafka |
| **Complex compression needs** | Confluent Kafka |
| **Async-first architecture** | AIOKafka (native async) |

---

## Configuration Structure

Lamb supports multiple named Kafka configurations for different purposes. Each configuration is an instance of `KafkaConfig`:

```python
# settings.py
from lamb.service.kafka.config import KafkaConfig

LAMB_KAFKA_CONFIG = {
    # Web events - Production Kafka with SASL_SSL
    "web-event": KafkaConfig(
        bootstrap_servers=["kafka1.prod.local:9093", "kafka2.prod.local:9093"],
        security_protocol="SASL_SSL",
        sasl_mechanism="SCRAM-SHA-256",
        sasl_plain_username="web_events_user",
        sasl_plain_password="secure_password",
    ),
    # PCR events - Separate Kafka cluster
    "pcr": KafkaConfig(
        bootstrap_servers=["pcr-kafka1.local:9092", "pcr-kafka2.local:9092"],
        security_protocol="SASL_PLAINTEXT",
        sasl_mechanism="PLAIN",
        sasl_plain_username="pcr_user",
        sasl_plain_password="pcr_password",
    ),
    # Development - Local plaintext Kafka
    "dev": KafkaConfig(
        bootstrap_servers=["localhost:9092"],
        security_protocol="PLAINTEXT",
    ),
}
```

> ⚠️ **Important:** Unlike Redis and Database configurations, Kafka uses a dictionary of named configurations rather than a single configuration object.

### Bootstrap Servers Format

The `bootstrap_servers` parameter accepts both string and list formats:

```python
# String format (comma-separated)
KafkaConfig(
    bootstrap_servers="kafka1:9092,kafka2:9092,kafka3:9092",
    # ...
)

# List format
KafkaConfig(
    bootstrap_servers=["kafka1:9092", "kafka2:9092", "kafka3:9092"],
    # ...
)
```

Both formats are automatically normalized to a list of strings.

---

## Configuration Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `bootstrap_servers` | `list[str]` | Required | Kafka broker addresses |
| `security_protocol` | `str` or `None` | `None` | Security protocol: `PLAINTEXT`, `SSL`, `SASL_PLAINTEXT`, `SASL_SSL` |
| `sasl_mechanism` | `str` or `None` | `None` | SASL mechanism: `PLAIN`, `SCRAM-SHA-256`, `SCRAM-SHA-512` |
| `sasl_plain_username` | `str` or `None` | `None` | Username for SASL authentication |
| `sasl_plain_password` | `str` or `None` | `None` | Password for SASL authentication |

> ⚠️ **Important:** `bootstrap_servers` is automatically normalized from string or list format.

---

## Security Protocols

### PLAINTEXT (Development)

No encryption or authentication. Suitable for local development only.

```python
LAMB_KAFKA_CONFIG = {
    "dev": KafkaConfig(
        bootstrap_servers=["localhost:9092"],
        security_protocol="PLAINTEXT",
    ),
}
```

**Features:**
- ✅ Simple setup for development
- ❌ No encryption
- ❌ No authentication
- ❌ Not suitable for production

---

### SSL (Encryption Only)

Encrypted communication without authentication.

```python
LAMB_KAFKA_CONFIG = {
    "encrypted": KafkaConfig(
        bootstrap_servers=["kafka.example.com:9093"],
        security_protocol="SSL",
    ),
}
```

**Features:**
- ✅ Encrypted traffic
- ❌ No client authentication
- ⚠️ Requires valid certificates

---

### SASL_PLAINTEXT (Authentication)

Plain authentication without encryption. Traffic is unencrypted.

```python
LAMB_KAFKA_CONFIG = {
    "auth": KafkaConfig(
        bootstrap_servers=["kafka.example.com:9092"],
        security_protocol="SASL_PLAINTEXT",
        sasl_mechanism="PLAIN",
        sasl_plain_username="kafka_user",
        sasl_plain_password="kafka_password",
    ),
}
```

**Features:**
- ✅ Client authentication
- ❌ No encryption (credentials sent in plaintext)
- ⚠️ Only use within secure networks

---

### SASL_SSL (Authentication + Encryption)

Production-ready configuration with both encryption and authentication.

```python
LAMB_KAFKA_CONFIG = {
    "production": KafkaConfig(
        bootstrap_servers=["kafka1.prod.example.com:9093", "kafka2.prod.example.com:9093"],
        security_protocol="SASL_SSL",
        sasl_mechanism="SCRAM-SHA-256",
        sasl_plain_username="kafka_user",
        sasl_plain_password="kafka_password",
    ),
}
```

**Features:**
- ✅ Encrypted traffic
- ✅ Strong client authentication
- ✅ Suitable for production
- ⚠️ Requires valid certificates

---

## SASL Mechanisms

| Mechanism | Security Level | Description |
|-----------|----------------|-------------|
| `PLAIN` | Low | Sends credentials in plaintext (use only with SSL) |
| `SCRAM-SHA-256` | High | Salted challenge-response with SHA-256 |
| `SCRAM-SHA-512` | Highest | Salted challenge-response with SHA-512 |

---

## Multi-Broker Support

Kafka supports multiple bootstrap servers for high availability. The client will connect to any available broker from the list:

```python
LAMB_KAFKA_CONFIG = {
    "ha-cluster": KafkaConfig(
        # Multiple brokers for HA
        bootstrap_servers=[
            "kafka1.example.com:9092",
            "kafka2.example.com:9092",
            "kafka3.example.com:9092",
        ],
        security_protocol="SASL_SSL",
        sasl_mechanism="SCRAM-SHA-256",
        sasl_plain_username="kafka_user",
        sasl_plain_password="kafka_password",
    ),
}
```

**Client Behavior:**
- ✅ Client initially connects to any available broker from the list
- ✅ Automatically discovers full cluster topology through metadata exchange
- ✅ Transparently reconnects to different brokers on failure
- ✅ Distributes connections across available brokers

**Best Practices:**
- Include at least 3 brokers for production high availability
- Distribute brokers across availability zones
- Use DNS names rather than IP addresses for easier maintenance
- Ensure all brokers are part of the same Kafka cluster

---

## Usage

This section demonstrates how to set up Kafka producers and consumers using the configured connections.

See [Engine Support](#engine-support) above for detailed comparison of Confluent Kafka vs AIOKafka.

### Producer Setup

```python
# producer.py
import logging
from faststream.kafka import KafkaBroker
from django.conf import settings
from lamb.service.kafka.config import KafkaConfig


def build_kafka_producer(config_name: str = "web-event") -> KafkaBroker:
    """Build a Kafka producer from named configuration"""
    # Get configuration
    kafka_config: KafkaConfig = settings.LAMB_KAFKA_CONFIG[config_name]

    # Map security settings
    security = None
    if kafka_config.security_protocol == "SSL":
        from faststream.security import BaseSecurity

        security = BaseSecurity(use_ssl=True)
    elif kafka_config.security_protocol == "SASL_PLAINTEXT":
        from faststream.security import SASLPlaintext

        security = SASLPlaintext(
            username=kafka_config.sasl_plain_username,
            password=kafka_config.sasl_plain_password,
            use_ssl=False,
        )
    elif kafka_config.security_protocol == "SASL_SSL":
        from faststream.security import SASLPlaintext

        security = SASLPlaintext(
            username=kafka_config.sasl_plain_username,
            password=kafka_config.sasl_plain_password,
            use_ssl=True,
        )

    # Create broker
    broker = KafkaBroker(
        bootstrap_servers=kafka_config.bootstrap_servers,
        security=security,
        logger=logging.getLogger("kafka.producer"),
    )

    return broker


# Usage example
async def send_user_event(user_id: int, action: str):
    broker = build_kafka_producer("web-event")
    await broker.connect()

    try:
        await broker.publish(
            {"user_id": user_id, "action": action},
            topic="user_events",
            key=f"user_{user_id}",
        )
    finally:
        await broker.close()
```

### Consumer Setup

```python
# consumer.py
import logging
from faststream import FastStream
from faststream.kafka import KafkaBroker
from django.conf import settings
from lamb.service.kafka.config import KafkaConfig


def build_kafka_consumer(config_name: str = "web-event") -> tuple[KafkaBroker, FastStream]:
    """Build a Kafka consumer from named configuration"""
    # Get configuration
    kafka_config: KafkaConfig = settings.LAMB_KAFKA_CONFIG[config_name]

    # Map security settings (similar to producer)
    security = None
    if kafka_config.security_protocol == "SSL":
        from faststream.security import BaseSecurity

        security = BaseSecurity(use_ssl=True)
    elif kafka_config.security_protocol == "SASL_PLAINTEXT":
        from faststream.security import SASLPlaintext

        security = SASLPlaintext(
            username=kafka_config.sasl_plain_username,
            password=kafka_config.sasl_plain_password,
            use_ssl=False,
        )
    elif kafka_config.security_protocol == "SASL_SSL":
        from faststream.security import SASLPlaintext

        security = SASLPlaintext(
            username=kafka_config.sasl_plain_username,
            password=kafka_config.sasl_plain_password,
            use_ssl=True,
        )

    # Create broker
    broker = KafkaBroker(
        bootstrap_servers=kafka_config.bootstrap_servers,
        security=security,
        logger=logging.getLogger("kafka.consumer"),
    )

    app = FastStream(broker)
    return broker, app


# Usage example
from faststream import Logger

broker, app = build_kafka_consumer("web-event")


@broker.subscriber("user_events")
async def handle_user_event(
    msg: dict,
    logger: Logger,
):
    logger.info(f"Processing user event: {msg}")
    # Process the event
    user_id = msg.get("user_id")
    action = msg.get("action")

    # Your business logic here
    print(f"User {user_id} performed action: {action}")


# Run the consumer
# if __name__ == "__main__":
#     app.run()
```

### Accessing Configurations

```python
from django.conf import settings
from lamb.service.kafka.config import KafkaConfig

# Access specific Kafka configuration
web_event_config: KafkaConfig = settings.LAMB_KAFKA_CONFIG["web-event"]
pcr_config: KafkaConfig = settings.LAMB_KAFKA_CONFIG["pcr"]

# Use configuration directly
print(f"Bootstrap servers: {web_event_config.bootstrap_servers}")
print(f"Security protocol: {web_event_config.security_protocol}")
```

---

## Settings Reference

| Setting | Description |
|---------|-------------|
| `LAMB_KAFKA_CONFIG` | Dictionary of named Kafka configurations |

---

## Real-World Examples

### Example 1: Multiple Kafka Clusters for Different Services

```python
# settings.py
import os
from lamb.service.kafka.config import KafkaConfig


def parse_bootstrap_servers(servers_str: str) -> list[str]:
    """Parse comma-separated bootstrap servers string into list"""
    if not servers_str:
        return []
    return [server.strip() for server in servers_str.split(",")]


LAMB_KAFKA_CONFIG = {
    # Web frontend events
    "web-event": KafkaConfig(
        bootstrap_servers=parse_bootstrap_servers(os.getenv("WEB_EVENT_KAFKA_SERVERS")),
        security_protocol=os.getenv("WEB_EVENT_KAFKA_SECURITY_PROTOCOL"),
        sasl_mechanism=os.getenv("WEB_EVENT_KAFKA_SASL_MECHANISM"),
        sasl_plain_username=os.getenv("WEB_EVENT_KAFKA_SASL_USERNAME"),
        sasl_plain_password=os.getenv("WEB_EVENT_KAFKA_SASL_PASSWORD"),
    ),
    # Backend processing events
    "processing": KafkaConfig(
        bootstrap_servers=parse_bootstrap_servers(os.getenv("PROCESSING_KAFKA_SERVERS")),
        security_protocol=os.getenv("PROCESSING_KAFKA_SECURITY_PROTOCOL"),
        sasl_mechanism=os.getenv("PROCESSING_KAFKA_SASL_MECHANISM"),
        sasl_plain_username=os.getenv("PROCESSING_KAFKA_SASL_USERNAME"),
        sasl_plain_password=os.getenv("PROCESSING_KAFKA_SASL_PASSWORD"),
    ),
}
```

### Example 2: Complete Producer Service

```python
# kafka_producer_service.py
import logging
from typing import Dict, Any
from faststream.kafka import KafkaBroker
from django.conf import settings
from lamb.service.kafka.config import KafkaConfig


class KafkaProducerService:
    """Service for sending messages to Kafka topics"""

    def __init__(self, config_name: str = "web-event"):
        self.config_name = config_name
        self.broker = None
        self.logger = logging.getLogger(__name__)

    async def connect(self):
        """Initialize Kafka broker connection"""
        # Get configuration
        kafka_config: KafkaConfig = settings.LAMB_KAFKA_CONFIG[self.config_name]

        # Map security settings
        security = self._map_security_settings(kafka_config)

        # Create broker
        self.broker = KafkaBroker(
            bootstrap_servers=kafka_config.bootstrap_servers,
            security=security,
            logger=self.logger,
        )

        await self.broker.connect()
        self.logger.info(f"Connected to Kafka with config: {self.config_name}")

    def _map_security_settings(self, kafka_config: KafkaConfig):
        """Map Lamb KafkaConfig to FastStream security settings"""
        if kafka_config.security_protocol == "SSL":
            from faststream.security import BaseSecurity

            return BaseSecurity(use_ssl=True)
        elif kafka_config.security_protocol == "SASL_PLAINTEXT":
            from faststream.security import SASLPlaintext

            return SASLPlaintext(
                username=kafka_config.sasl_plain_username,
                password=kafka_config.sasl_plain_password,
                use_ssl=False,
            )
        elif kafka_config.security_protocol == "SASL_SSL":
            from faststream.security import SASLPlaintext

            return SASLPlaintext(
                username=kafka_config.sasl_plain_username,
                password=kafka_config.sasl_plain_password,
                use_ssl=True,
            )
        return None

    async def send_message(self, topic: str, message: Dict[str, Any], key: str = None, headers: Dict[str, str] = None):
        """Send a message to a Kafka topic"""
        if not self.broker:
            raise RuntimeError("Producer not connected. Call connect() first.")

        await self.broker.publish(
            message,
            topic=topic,
            key=key,
            headers=headers,
        )
        self.logger.debug(f"Sent message to topic '{topic}': {message}")

    async def disconnect(self):
        """Close Kafka broker connection"""
        if self.broker:
            await self.broker.close()
            self.logger.info("Disconnected from Kafka")


# Usage example
# producer = KafkaProducerService("web-event")
# await producer.connect()
# await producer.send_message(
#     topic="user_events",
#     message={"user_id": 123, "action": "login"},
#     key="user_123"
# )
# await producer.disconnect()
```

### Example 3: Complete Consumer Service

```python
# kafka_consumer_service.py
import logging
from faststream import FastStream
from faststream.kafka import KafkaBroker
from django.conf import settings
from lamb.service.kafka.config import KafkaConfig


def create_kafka_consumer(config_name: str = "web-event") -> tuple[KafkaBroker, FastStream]:
    """Create a Kafka consumer with proper configuration"""
    # Get configuration
    kafka_config: KafkaConfig = settings.LAMB_KAFKA_CONFIG[config_name]

    # Map security settings
    security = None
    if kafka_config.security_protocol == "SSL":
        from faststream.security import BaseSecurity

        security = BaseSecurity(use_ssl=True)
    elif kafka_config.security_protocol == "SASL_PLAINTEXT":
        from faststream.security import SASLPlaintext

        security = SASLPlaintext(
            username=kafka_config.sasl_plain_username,
            password=kafka_config.sasl_plain_password,
            use_ssl=False,
        )
    elif kafka_config.security_protocol == "SASL_SSL":
        from faststream.security import SASLPlaintext

        security = SASLPlaintext(
            username=kafka_config.sasl_plain_username,
            password=kafka_config.sasl_plain_password,
            use_ssl=True,
        )

    # Create broker
    broker = KafkaBroker(
        bootstrap_servers=kafka_config.bootstrap_servers,
        security=security,
        logger=logging.getLogger("kafka.consumer"),
    )

    app = FastStream(broker)
    return broker, app


# Define your consumer handlers
from faststream import Logger

broker, app = create_kafka_consumer("web-event")


@broker.subscriber("user_events")
async def process_user_event(msg: dict, logger: Logger):
    """Process user events from Kafka"""
    logger.info(f"Processing user event: {msg}")
    # Add your business logic here
    user_id = msg.get("user_id")
    action = msg.get("action")

    # Example processing
    if action == "login":
        # Handle login
        pass
    elif action == "logout":
        # Handle logout
        pass


# Run with: python kafka_consumer_service.py
# if __name__ == "__main__":
#     app.run()
```

---

## Production Checklist

### Security Configuration

- [ ] Use `SASL_SSL` for production environments
- [ ] Use strong SASL mechanisms (`SCRAM-SHA-256` or `SCRAM-SHA-512`)
- [ ] Never hardcode passwords in settings
- [ ] Use environment variables or secret management systems
- [ ] Restrict network access with firewalls/security groups
- [ ] Enable SSL certificate validation in production

### Connection Management

- [ ] Configure multiple bootstrap servers for high availability
- [ ] Monitor connection health and broker availability
- [ ] Set appropriate timeouts for your application SLA
- [ ] Implement proper error handling for connection failures
- [ ] Use connection pooling appropriately for producers
- [ ] Configure appropriate retry policies for transient failures

### Monitoring

- [ ] Monitor producer success/failure rates
- [ ] Monitor consumer lag
- [ ] Set up alerts for connection issues
- [ ] Track message throughput and latency
- [ ] Monitor partition distribution and rebalancing events
- [ ] Track message processing time and error rates

### Performance Tuning

- [ ] Tune batch size and linger.ms for producers based on latency requirements
- [ ] Configure appropriate buffer memory settings
- [ ] Optimize compression settings (snappy, gzip, lz4)
- [ ] Configure appropriate fetch size for consumers
- [ ] Use keyed messages for maintaining message ordering when needed

### Consumer Configuration

- [ ] Set appropriate `group.id` for consumer groups
- [ ] Configure `enable.auto.commit` based on processing guarantees needed
- [ ] Set appropriate `auto.offset.reset` policy
- [ ] Configure `max.poll.records` to control batch sizes
- [ ] Implement proper shutdown hooks for graceful consumer termination

### Credentials Management

- [ ] Use `_FILE` pattern for passwords: `KAFKA_PASSWORD_FILE=/run/secrets/kafka_pass`
- [ ] Rotate credentials regularly
- [ ] Use different users for different services
- [ ] Apply principle of least privilege
- [ ] Audit access logs regularly

---


