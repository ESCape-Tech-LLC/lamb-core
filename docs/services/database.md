# Database Configuration

Lamb uses SQLAlchemy 2.0+ for database access with async-first design, multiple database support, and intelligent connection pooling.

---

## Configuration Structure

Lamb **does not support** simple `url`-based configuration. All database configurations must use explicit field-based format:

```python
# settings.py
LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",  # Sync driver
        "async_driver": "postgresql+psycopg",  # Async driver
        "host": "localhost",
        "port": 5432,
        "db_name": "app_db",
        "username": "app_user",
        "password": "secure_password",
    }
}
```

> ⚠️ **Important:** The `url` field is **not supported**. Use explicit `driver`, `host`, `port`, `db_name`, `username`, `password` fields.

---

## Basic Configuration

### Minimal Setup

```python
# settings.py
import os

LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "db_name": os.getenv("DB_NAME", "app_db"),
        "username": os.getenv("DB_USER", "app_user"),
        "password": os.getenv("DB_PASSWORD", ""),
    }
}
```

### With Connection Options

```python
# settings.py
from functools import partial


def _connect_options(cfg, sync: bool, pooled: bool, target_session_attrs: str | None = None):
    """Configure connection options based on session type."""
    if cfg.get("multi_host") and target_session_attrs is not None:
        return {"target_session_attrs": target_session_attrs}
    return {}


LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "db_name": os.getenv("DB_NAME", "app_db"),
        "username": os.getenv("DB_USER", "app_user"),
        "password": os.getenv("DB_PASSWORD", ""),
        "connect_options": partial(_connect_options, target_session_attrs="read-write"),
        "aconnect_options": partial(_connect_options, target_session_attrs="read-write"),
    },
}
```

---

## Multi-Host Support (Replication & Failover)

Lamb supports multiple hosts for PostgreSQL replication and automatic failover.

### Configuration

```python
# settings.py
LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        # Multiple hosts for failover
        "host": "master.local,replica1.local,replica2.local",
        "port": "5432,5432,5432",
        "db_name": "app_db",
        "username": "app_user",
        "password": "secure_password",
        # Connection options for multi-host
        "connect_options": {"target_session_attrs": "read-write"},
        "aconnect_options": {"target_session_attrs": "read-write"},
    },
    "replica": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": "replica1.local,replica2.local",
        "port": "5432,5432",
        "db_name": "app_db",
        "username": "app_user_ro",
        "password": "secure_password_ro",
        "connect_options": {"target_session_attrs": "prefer-standby"},
        "aconnect_options": {"target_session_attrs": "prefer-standby"},
    },
}
```

### Driver-Specific Behavior

#### **psycopg / psycopg2 (Sync)**

Uses `libpq` under the hood, which provides **automatic failover**:

- ✅ Automatically tries next host on connection failure
- ✅ Re-connects to standby if master fails (with proper `target_session_attrs`)
- ✅ Load balances read-only connections across standbys
- ✅ Uses `target_session_attrs` for connection routing

```python
# psycopg automatically handles failover
"host": "master,replica1,replica2",
"connect_options": {"target_session_attrs": "read-write"},  # Only write-capable
```

#### **asyncpg (Async)**

Uses connection information **only at startup**:

- ❌ **No automatic failover** after initial connection
- ⚠️ Selects one host from the list at startup
- ⚠️ Does not re-evaluate host list on reconnection
- ✅ Use `pool_pre_ping=True` (default) to detect stale connections

```python
# asyncpg - hosts used only for initial selection
"async_driver": "postgresql+asyncpg",
"host": "master,replica1,replica2",
# ⚠️ Only first reachable host is used
```

> **Recommendation:** For production async deployments, use **psycopg** in async mode (`postgresql+psycopg`) instead of `asyncpg` when multi-host failover is required.

### Supported Dialects

| Dialect | Multi-Host | Failover | Notes |
|---------|------------|----------|-------|
| `postgresql+psycopg` | ✅ Yes | ✅ Automatic (libpq) | Recommended |
| `postgresql+psycopg2` | ✅ Yes | ✅ Automatic (libpq) | Legacy |
| `postgresql+asyncpg` | ⚠️ Limited | ❌ Startup only | Use psycopg for HA |
| `sqlite+*` | ❌ No | N/A | Single-file only |
| `mysql+*` | ⚠️ Limited | ❌ Driver-dependent | Not recommended |

---

## Connection Pooling

### Default Pool Settings

Lamb automatically configures connection pools with sensible defaults:

| Parameter | SYNC (psycopg) | ASYNC (psycopg/asyncpg) | Description |
|-----------|----------------|-------------------------|-------------|
| `pool_size` | 10 | 100 | Base pool size |
| `max_overflow` | 10 | 100 | Extra connections under load |
| `pool_timeout` | 15 | 15 | Wait time for connection |
| `pool_recycle` | 1800 (30min) | 1800 (30min) | Connection lifetime |
| `pool_pre_ping` | ✅ True | ✅ True | Health check before use |
| `connect_timeout` | 5 | 5 | Connection timeout (sec) |

### WSGI vs ASGI Considerations

#### **WSGI (Gunicorn, uWSGI)**

- Each worker process has **its own pool**
- Total connections = `workers × pool_size`
- Example: 4 workers × 10 = **40 max connections**

```python
# Gunicorn: 4 workers
# Total DB connections: 4 × 10 = 40 (base) + 4 × 10 = 80 (max with overflow)
LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        # ... other settings
    }
}

# gunicorn.conf.py
workers = 4  # Adjust based on DB capacity
```

#### **ASGI (Uvicorn, Daphne, Hypercorn)**

- Each worker process has **its own pool**
- Async workers handle many requests per connection
- Higher `pool_size` is safe due to async efficiency
- Example: 4 workers × 100 = **400 max connections**

```python
# Uvicorn: 4 workers
# Total DB connections: 4 × 100 = 400 (base) + 4 × 100 = 800 (max with overflow)
# But async workers use connections efficiently, so actual usage is lower
LAMB_DB_CONFIG = {
    "default": {
        "async_driver": "postgresql+psycopg",
        # ... other settings
    }
}

# uvicorn --workers 4
```

#### **Celery Workers**

Celery workers have **separate pools** independent of web workers:

```python
# Celery worker pool (separate from web app)
# Each celery worker: pool_size=10 (sync) or 100 (async)
# Total: celery_workers × pool_size

# celery.py
app.conf.update(
    worker_prefetch_multiplier=1,
    worker_concurrency=4,  # Tasks per worker
)

# Each worker process creates its own DB connections
```

> ⚠️ **Important:** Total DB connections = `(web_workers + celery_workers) × pool_size`. Monitor PostgreSQL `max_connections`!

### Custom Pool Configuration

Override defaults via `engine_options`:

```python
# settings.py
def _engine_options(cfg, sync: bool, pooled: bool):
    """Custom pool settings."""
    if not pooled:
        return {}

    return {
        "pool_size": 20 if sync else 50,
        "max_overflow": 5 if sync else 25,
        "pool_timeout": 10,
        "pool_recycle": 3600,  # 1 hour
        "pool_pre_ping": True,
    }


LAMB_DB_CONFIG = {
    "default": {
        # ... other settings
        "engine_options": _engine_options,
        "aengine_options": _engine_options,
    }
}
```

---

## Multiple Databases

### Configuration

```python
# settings.py
LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "db_name": os.getenv("DB_NAME", "app_db"),
        "username": os.getenv("DB_USER", "app_user"),
        "password": os.getenv("DB_PASSWORD", ""),
    },
    "replica": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_REPLICA_HOST", os.getenv("DB_HOST")),
        "port": int(os.getenv("DB_REPLICA_PORT", "5432")),
        "db_name": os.getenv("DB_NAME", "app_db"),
        "username": os.getenv("DB_REPLICA_USER", os.getenv("DB_USER")),
        "password": os.getenv("DB_REPLICA_PASSWORD", os.getenv("DB_PASSWORD")),
        "connect_options": {"target_session_attrs": "prefer-standby"},
        "aconnect_options": {"target_session_attrs": "prefer-standby"},
    },
    "analytics": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("ANALYTICS_DB_HOST"),
        "port": int(os.getenv("ANALYTICS_DB_PORT", "5432")),
        "db_name": os.getenv("ANALYTICS_DB_NAME"),
        "username": os.getenv("ANALYTICS_DB_USER"),
        "password": os.getenv("ANALYTICS_DB_PASSWORD"),
    },
}
```

### Usage in Views

```python
from lamb.utils import LambRequest


class UserView(RestView):
    async def get(self, request: LambRequest, user_id: int):
        # Default database (write)
        default_session = request.lamb_db_session

        # Or access all configured databases
        replica_session = request.lamb_db_session_map["replica"]
        analytics_session = request.lamb_db_session_map["analytics"]

        # Read from replica
        result = await replica_session.execute(select(User).where(User.user_id == user_id))
        user = result.scalar_one_or_none()

        # Write to default
        await default_session.execute(update(User).where(User.user_id == user_id).values(last_seen=now()))
        await default_session.commit()

        # Analytics write
        await analytics_session.execute(insert(UserActivity).values(user_id=user_id, action="view"))
        await analytics_session.commit()

        return user
```

> **Note:** Sessions are **not auto-committed**. You must explicitly call `await session.commit()` for write operations.

---

## Pool Metrics & Monitoring

Enable pool metrics tracking:

```python
# settings.py
LAMB_DB_CONTEXT_POOLED_METRICS = True  # Track pool usage
LAMB_DB_CONTEXT_POOLED_SETTINGS = True  # Use pooled sessions
```

Access metrics via `request.lamb_db_session.info["pool"]`:

```python
async def get(self, request):
    pool = request.lamb_db_session.info["pool"]
    
    metrics = {
        "pool_size": pool.size(),
        "checked_in": pool.checkedin(),
        "checked_out": pool.checkedout(),
        "overflow": pool.overflow(),
        "invalid": pool.invalid(),
    }
    
    return {"db_pool": metrics}
```

---

## Settings Reference

| Setting | Default | Description |
|---------|---------|-------------|
| `LAMB_DB_CONFIG` | `{}` | Database configurations dict |
| `LAMB_DB_CONTEXT_POOLED_METRICS` | `False` | Enable pool metrics tracking |
| `LAMB_DB_CONTEXT_POOLED_SETTINGS` | `False` | Use pooled sessions by default |

---

## Complete Example

```python
# settings.py
import os
from functools import partial


def _connect_options(cfg, sync: bool, pooled: bool, target_session_attrs: str | None = None):
    if cfg.multi_host and target_session_attrs:
        return {"target_session_attrs": target_session_attrs}
    return {}


def _engine_options(cfg, sync: bool, pooled: bool):
    if not pooled:
        return {}
    return {
        "pool_size": 20 if sync else 50,
        "max_overflow": 5 if sync else 25,
        "pool_timeout": 10,
        "pool_recycle": 3600,
        "pool_pre_ping": True,
    }


LAMB_DB_CONFIG = {
    # Primary (read-write)
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": "master.db.local,replica1.db.local",
        "port": "5432,5432",
        "db_name": "app_production",
        "username": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "connect_options": partial(_connect_options, target_session_attrs="read-write"),
        "aconnect_options": partial(_connect_options, target_session_attrs="read-write"),
        "engine_options": _engine_options,
        "aengine_options": _engine_options,
    },
    # Replica (read-only)
    "replica": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": "replica1.db.local,replica2.db.local",
        "port": "5432,5432",
        "db_name": "app_production",
        "username": os.getenv("DB_REPLICA_USER"),
        "password": os.getenv("DB_REPLICA_PASSWORD"),
        "connect_options": partial(_connect_options, target_session_attrs="prefer-standby"),
        "aconnect_options": partial(_connect_options, target_session_attrs="prefer-standby"),
        "engine_options": _engine_options,
        "aengine_options": _engine_options,
    },
}

LAMB_DB_CONTEXT_POOLED_METRICS = True
LAMB_DB_CONTEXT_POOLED_SETTINGS = True
```

---



---

## Production Checklist

### Database Configuration

- [ ] Use `psycopg` driver for automatic failover (libpq)
- [ ] Configure `connect_options` with `target_session_attrs`
- [ ] Set `async_driver` for async endpoints
- [ ] Use environment variables for credentials
- [ ] Configure pool settings per database workload

### Multi-Host Setup

- [ ] List hosts comma-separated: `"host1,host2,host3"`
- [ ] Match ports: `"5432,5432,5432"`
- [ ] Use `target_session_attrs="read-write"` for primary
- [ ] Use `target_session_attrs="prefer-standby"` for replicas

### Pool Monitoring

- [ ] Enable `LAMB_DB_CONTEXT_POOLED_METRICS = True`
- [ ] Enable `LAMB_DB_CONTEXT_POOLED_SETTINGS = True`
- [ ] Monitor `pool_size`, `checked_in`, `checked_out`
- [ ] Alert on high `pool_timeout` events

### Security

- [ ] Never hardcode passwords
- [ ] Use `_FILE` pattern for secrets: `DB_PASSWORD_FILE=/run/secrets/db_password`
- [ ] Restrict database user permissions (principle of least privilege)
- [ ] Use SSL/TLS for production connections

---



