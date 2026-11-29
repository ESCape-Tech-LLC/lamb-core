# Redis Configuration

Lamb supports multiple Redis/Valkey instances for different purposes (cache, broker, throttling, sessions) with support for standalone, Sentinel, and Cluster modes.

---

## Configuration

```python
# settings.py
from lamb.service.redis.config import RedisConfig, Mode

LAMB_REDIS_CONFIG = {
    # Cache - Generic standalone Redis/Valkey
    "cache": RedisConfig(
        host="redis.local",
        port=6379,
        mode=Mode.GENERIC,
        username=None,
        password="cache_pass",
        default_db=0,
    ),
    # Broker - Redis Sentinel for high availability
    "broker": RedisConfig(
        host="sentinel1,sentinel2,sentinel3",
        port=26379,
        mode=Mode.SENTINEL,
        password="sentinel_pass",
        sentinel_service_name="mymaster",
        default_db=1,
    ),
    # Throttling - Redis Cluster for distributed rate limiting
    "throttling": RedisConfig(
        host="node1,node2,node3",
        port=[6379, 6379, 6379],
        mode=Mode.CLUSTER_101,
        username=None,
        password="cluster_pass",
    ),
    # Session - Standalone instance for sessions
    "session": RedisConfig(
        host="session-redis.local",
        port=6379,
        mode=Mode.GENERIC,
        password="session_pass",
        default_db=2,
    ),
}
```

---

## Configuration Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `host` | `str` or `list[str]` | Required | Redis host(s). Comma-separated for Sentinel/Cluster |
| `port` | `int` or `list[int]` | `6379` | Redis port(s). Must match `host` count |
| `username` | `str` or `None` | `None` | Username for ACL authentication |
| `password` | `str` or `None` | `None` | Password for authentication |
| `default_db` | `int` | `0` | Default database number (0-15) |
| `mode` | `Mode` | `Mode.GENERIC` | Connection mode: `GENERIC`, `SENTINEL`, `CLUSTER_101` |
| `sentinel_service_name` | `str` or `None` | `None` | Sentinel master name (required for SENTINEL mode) |
| `sentinel_password` | `str` or `None` | `auto` | Sentinel authentication (defaults to `password`) |

> ⚠️ **Important:** `host` and `port` must have the same length when using lists. For `Mode.GENERIC`, only one host/port is allowed.

---

## Supported Modes

| Mode | Description | Use Case | Multi-Host |
|------|-------------|----------|------------|
| `Mode.GENERIC` | Standalone Redis/Valkey | Cache, sessions, general purpose | ❌ Single host only |
| `Mode.SENTINEL` | Redis Sentinel | High availability broker with failover | ✅ Yes (sentinel nodes) |
| `Mode.CLUSTER_101` | Redis Cluster | Distributed throttling, sharding | ✅ Yes (cluster nodes) |

---

## Mode-Specific Configuration

### GENERIC (Standalone)

```python
from lamb.service.redis.config import RedisConfig, Mode

LAMB_REDIS_CONFIG = {
    "cache": RedisConfig(
        host="redis.local",  # Single host
        port=6379,  # Single port
        mode=Mode.GENERIC,
        username=None,
        password="cache_pass",
        default_db=0,
    ),
}
```

**Features:**
- ✅ Simple single-node setup
- ✅ Lowest latency
- ❌ No automatic failover
- ❌ Limited to single node capacity

---

### SENTINEL (High Availability)

```python
LAMB_REDIS_CONFIG = {
    "broker": RedisConfig(
        host="sentinel1,sentinel2,sentinel3",  # Sentinel nodes
        port=26379,  # Sentinel port
        mode=Mode.SENTINEL,
        password="sentinel_pass",
        sentinel_service_name="mymaster",  # Master name
        default_db=1,
        sentinel_password="sentinel_pass",  # Sentinel auth (auto from password)
    ),
}
```

**Features:**
- ✅ Automatic failover on master failure
- ✅ Master/slave separation
- ✅ Read scaling with slaves
- ⚠️ Requires separate Sentinel processes

**Usage:**
```python
# Master (read-write)
redis_master = LAMB_REDIS_CONFIG["broker"].redis()
redis_master.set("key", "value")

# Slave (read-only)
redis_slave = LAMB_REDIS_CONFIG["broker"].redis(sentinel_slave=True)
value = redis_slave.get("key")
```

---

### CLUSTER_101 (Redis Cluster)

```python
LAMB_REDIS_CONFIG = {
    "throttling": RedisConfig(
        host="node1,node2,node3",  # Cluster nodes
        port=[6379, 6379, 6379],  # Port for each node
        mode=Mode.CLUSTER_101,
        username=None,
        password="cluster_pass",
        # default_db must be 0 (cluster limitation)
    ),
}
```

**Features:**
- ✅ Horizontal sharding across nodes
- ✅ High availability with replicas
- ✅ No single point of failure
- ⚠️ `default_db` must be `0` (cluster limitation)
- ⚠️ Multi-key operations limited to same slot

---

## Usage

### Sync Client

```python
from lamb.service.redis.config import LAMB_REDIS_CONFIG

# Generic (cache)
redis_client = LAMB_REDIS_CONFIG["cache"].redis()
redis_client.set("cache_key", 100)
value = redis_client.get("cache_key")

# Sentinel master
redis_master = LAMB_REDIS_CONFIG["broker"].redis()
redis_master.set("broker_key", 100)

# Sentinel slave (read-only)
redis_slave = LAMB_REDIS_CONFIG["broker"].redis(sentinel_slave=True)
value = redis_slave.get("broker_key")

# Cluster
redis_cluster = LAMB_REDIS_CONFIG["throttling"].redis()
redis_cluster.set("throttle_key", 1000)
```

### Async Client

```python
import asyncio
from lamb.service.redis.config import LAMB_REDIS_CONFIG


async def example():
    # Generic (async)
    redis_async = await LAMB_REDIS_CONFIG["cache"].aredis()
    await redis_async.set("async_key", "value")
    value = await redis_async.get("async_key")

    # Sentinel (async)
    sentinel_async = await LAMB_REDIS_CONFIG["broker"].aredis()
    await sentinel_async.set("broker_key", "value")

    # Note: Cluster async not yet implemented (TODO in config.py)
```

---

## SSL/TLS Connections

For SSL connections, use `rediss` scheme:

```python
LAMB_REDIS_CONFIG = {
    "cache_ssl": RedisConfig(
        host="redis-ssl.example.com",
        port=6380,  # SSL port
        mode=Mode.GENERIC,
        password="secure_password",
        default_db=0,
        # URL will be: rediss://redis-ssl.example.com:6380/0
    ),
}
```

---

## Celery Integration

### Broker URL (Sentinel)

```python
# settings.py
LAMB_BROKER_URL = LAMB_REDIS_CONFIG["broker"].broker_url
LAMB_BROKER_RESULT_URL = LAMB_REDIS_CONFIG["result"].url

# Celery configuration
CELERY_BROKER_URL = LAMB_BROKER_URL
CELERY_RESULT_BACKEND = LAMB_BROKER_RESULT_URL

# For Sentinel, also set transport options
CELERY_BROKER_TRANSPORT_OPTIONS = LAMB_REDIS_CONFIG["broker"].broker_transport_options
```

**Example:**
```python
# Sentinel broker URL format:
# sentinel://sentinel1:26379;sentinel2:26379;sentinel3:26379/1

# Transport options:
{
    "master_name": "mymaster",
    "sentinel_kwargs": {"password": "sentinel_pass"},
}
```

---



---

## Real-World Examples


### Example 1: Redis Sentinel for High Availability

```python
# settings.py
from lamb.service.redis.config import RedisConfig, Mode

LAMB_REDIS_CONFIG = {
    "cache": RedisConfig(
        host="sentinel1.redis.local,sentinel2.redis.local,sentinel3.redis.local",
        port="26379,26379,26379",
        mode=Mode.SENTINEL,
        sentinel_service_name="mymaster",
        sentinel_password="sentinel_password",
        password="redis_password",
        default_db=0,
    ),
    "broker": RedisConfig(
        host="sentinel1.redis.local,sentinel2.redis.local,sentinel3.redis.local",
        port="26379,26379,26379",
        mode=Mode.SENTINEL,
        sentinel_service_name="mymaster",
        sentinel_password="sentinel_password",
        password="redis_password",
        default_db=1,
    ),
}
```

**Celery with Sentinel:**
```python
# Celery automatically uses Sentinel transport
CELERY_BROKER_URL = LAMB_REDIS_CONFIG["broker"].broker_url
# sentinel://sentinel1:26379;sentinel2:26379;sentinel3:26379/1

CELERY_BROKER_TRANSPORT_OPTIONS = LAMB_REDIS_CONFIG["broker"].broker_transport_options
# {
#     "master_name": "mymaster",
#     "sentinel_kwargs": {"password": "sentinel_password"},
# }
```

---

## Production Checklist

### Redis Configuration

- [ ] Use separate DB numbers for different purposes (cache, throttling, broker, etc.)
- [ ] Set passwords for all Redis instances
- [ ] Use Sentinel mode for production HA
- [ ] Configure appropriate timeouts

### DB Number Allocation

| DB | Purpose | Example Keys |
|----|---------|--------------|
| 0 | Cache | `cache:user:123`, `cache:config` |
| 1 | Throttling | `throttle:user:123`, `rate:api` |
| 2 | Broker | `celery`, `celery.*` |
| 3 | Result backend | `celery-task-meta-*` |
| 4 | Locks | `lock:resource:123` |
| 5-9 | App-specific | Custom per project |
| 10+ | WebSocket | `ws:channel:*`, `ws:user:*` |

### Monitoring

- [ ] Monitor memory usage per DB
- [ ] Track connection pool saturation
- [ ] Alert on high latency (>10ms)
- [ ] Monitor key eviction rates

### Security

- [ ] Use AUTH password
- [ ] Restrict network access (VPC, security groups)
- [ ] Enable TLS for cross-datacenter connections
- [ ] Use `_FILE` pattern for passwords: `REDIS_PASSWORD_FILE=/run/secrets/redis_pass`

---



