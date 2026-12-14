# Logging

Lamb provides structured logging with support for both plain text and JSON formats, distributed tracing integration, and SQLAlchemy query logging.

---

## Architecture

### Log Record Factory

Lamb injects a custom log record factory via `inject_logging_factory()` to automatically attach request context to all log records:

```python
# settings.py
from lamb.log.utils import inject_logging_factory

inject_logging_factory()  # Call before logging.config.dictConfig()
```

**What it does:**

1. **Wraps the default factory** — Preserves original `logging.getLogRecordFactory()`
2. **Attaches request attributes** — Automatically adds to every log record:
   - `app_user_id` — User ID from current request
   - `xray` — Distributed tracing ID
3. **Sets default prefix** — Adds `prefixno = 1` for log prefix numbering
4. **Logs initialization** — Emits "Lamb logging factory injected" message

**Injected fields:**

| Field | Source | Description |
|-------|--------|-------------|
| `app_user_id` | `request.app_user_id` | Authenticated user ID |
| `xray` | `request.xray` | Distributed tracing ID |
| `prefixno` | Default: `1` | Log prefix number |

**How it works:**

```python
# Internal implementation
def inject_logging_factory():
    old_factory = logging.getLogRecordFactory()

    def _logging_factory(*args, **kwargs):
        from lamb.utils import get_current_request

        record = old_factory(*args, **kwargs)

        # Attach request attributes
        r = get_current_request()
        for field in ["app_user_id", "xray"]:
            try:
                setattr(record, field, getattr(r, field))
            except Exception:
                setattr(record, field, None)

        # Attach default prefix number
        record.prefixno = 1

        return record

    logging.setLogRecordFactory(_logging_factory)
```

**Usage in settings:**

```python
# settings.py
import logging.config
from lamb.log.utils import inject_logging_factory

# Option 1: Explicit call (recommended if logging during settings load)
inject_logging_factory()
logging.config.dictConfig(LOGGING)

# Option 2: Direct dictConfig (if no logging during settings load)
# logging.config.dictConfig(LOGGING)
```

> ⚠️ **Important:** Call `inject_logging_factory()` **before** `logging.config.dictConfig()` to ensure the factory is applied to all loggers.

---

### Formatters

Lamb provides several log formatters in `lamb.log.formatters`:

| Formatter | Purpose |
|-----------|---------|
| `MultilineFormatter` | Plain text with multi-line support |
| `RequestJsonFormatter` | JSON format with request context |
| `CeleryMultilineFormatter` | Plain text for Celery workers |
| `CeleryJsonFormatter` | JSON format for Celery workers |

### Log Format Strings

Predefined formats in `lamb.log.constants`:

```python
# API (default)
LAMB_LOG_FORMAT_SIMPLE = "[%(asctime)s, xray=%(xray)s, user_id=%(app_user_id)s: %(levelname)9s] %(message)s"
LAMB_LOG_FORMAT_VERBOSE = "[%(asctime)s, xray=%(xray)s, user_id=%(app_user_id)s: %(levelname)9s, %(name)s:%(filename)s:%(lineno)4d] %(message)s"
LAMB_LOG_FORMAT_PREFIXNO = (
    "[%(asctime)s, xray=%(xray)s, user_id=%(app_user_id)s: %(levelname)9s, %(prefix_lineno)5s] %(message)s"
)

# Gunicorn
LAMB_LOG_FORMAT_GUNICORN_SIMPLE = "[%(asctime)s, xray=None, user_id=None: %(levelname)9s] %(message)s"
LAMB_LOG_FORMAT_GUNICORN_ACCESS = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'
LAMB_LOG_FORMAT_GUNICORN_ERROR = "[%(asctime)s, xray=None, user_id=None: %(levelname)9s] %(message)s"

# Celery
LAMB_LOG_FORMAT_CELERY_TASK_SIMPLE = (
    "[%(asctime)s: %(levelname)9s/%(processName)s] Task %(task_name)s[%(task_id)s] %(message)s"
)
LAMB_LOG_FORMAT_CELERY_MAIN_SIMPLE = "[%(asctime)s: %(levelname)9s/%(processName)s] %(message)s"
```

---

## Configuration Example


```python
# settings.py
import logging.config
import sys

from lamb.json.encoder import JsonEncoder
from lamb.log.utils import inject_logging_factory

# JSON or plain text
LAMB_LOG_JSON_ENABLE = False  # Set True for JSON logs

# Format selection (use RequestJsonFormatter for JSON, MultilineFormatter for plain text)
_log_fmt_cls = (
    "lamb.log.formatters.RequestJsonFormatter" if LAMB_LOG_JSON_ENABLE else "lamb.log.formatters.MultilineFormatter"
)
_log_fmt = LAMB_LOG_FORMAT_SIMPLE if sys.platform == "darwin" else LAMB_LOG_FORMAT_PREFIXNO

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "generic": {
            "format": _log_fmt,
            "class": _log_fmt_cls,
        },
    },
    "handlers": {
        "console": {
            "level": "DEBUG",
            "class": "logging.StreamHandler",
            "formatter": "generic",
        }
    },
    "loggers": {
        # Frameworks
        "django": {
            "handlers": ["console"],
            "propagate": True,
            "level": "WARNING",
        },
        "lamb": {
            "handlers": ["console"],
            "propagate": True,
            "level": "INFO",
        },
        "py.warnings": {
            "handlers": ["console"],
            "propagate": True,
            "level": "WARNING",
        },
        "aioapns": {
            "handlers": ["console"],
            "propagate": True,
            "level": "ERROR",
        },
        # Application modules
        "modules.core": {
            "handlers": ["console"],
            "propagate": False,
            "level": "DEBUG",
        },
        "modules.media": {
            "handlers": ["console"],
            "propagate": False,
            "level": "DEBUG",
        },
        "modules.auth": {
            "handlers": ["console"],
            "propagate": False,
            "level": "DEBUG",
        },
        "modules": {
            "handlers": ["console"],
            "propagate": True,
            "level": "DEBUG",
        },
    },
}

# Apply configuration
# Option 1: Explicit call (recommended for log messages within settings file)
inject_logging_factory()  # Injects formatter classes before dictConfig
logging.config.dictConfig(LOGGING)

# Option 2: Direct dictConfig (if no log messages during settings load)
# logging.config.dictConfig(LOGGING)
```

---

## Usage

### Basic Logging

```python
import logging

logger = logging.getLogger(__name__)

# Standard logging
logger.debug("Debug message")
logger.info("User logged in: %s", user_id)
logger.warning("Deprecated method called")
logger.error("Database connection failed", exc_info=True)
logger.critical("System shutdown initiated")
```

### With Extra Context

```python
# Add contextual fields
logger.info(
    "Payment processed",
    extra={
        "payment_id": payment.payment_id,
        "amount": payment.amount,
        "currency": payment.currency,
        "user_id": user.user_id,
        "ip_address": request.META.get("REMOTE_ADDR"),
    },
)

# Add performance metrics
logger.warning(
    "Slow database query detected",
    extra={
        "query_time_ms": 1560,
        "table_name": "user_profiles",
        "query_type": "SELECT",
        "endpoint": request.path,
    },
)

# Add business context
logger.error(
    "Failed to process order",
    extra={
        "order_id": order.order_id,
        "customer_id": order.customer_id,
        "product_ids": [item.product_id for item in order.items],
        "total_amount": order.total_amount,
        "retry_count": 3,
    },
)
```

### JSON Logging

Enable JSON format for log aggregation systems (ELK, Datadog, etc.):

```python
# settings.py
LAMB_LOG_JSON_ENABLE = True
LAMB_LOG_JSON_HIDE = ["password", "token", "secret"]  # Fields to hide
LAMB_LOG_JSON_EXTRA_MASKING = ["pass", "password", "token", "accessToken"]
```

**Output:**
```json
{
  "ts": "2026-11-28T10:30:45.123456",
  "level": "INFO",
  "level_value": 6,
  "pid": 12345,
  "msg": "User authenticated",
  "line_no": 42,
  "file_name": "/app/modules/auth/views.py",
  "logger_name": "modules.auth",
  "extra": {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "xray": "550e8400-e29b-41d4-a716-446655440000",
    "status_code": 200
  }
}
```

---

## Distributed Tracing (X-Ray)

The `LambXRayMiddleware` automatically injects tracing fields into all log records:

- **`xray`** — Unique request ID (from `X-LAMB-XRAY` header or random UUID)
- **`xline`** — Logical grouping ID for related requests

These fields are automatically extracted and added to JSON logs or included in plain text format:

```
[2026-11-28T10:30:45.123456, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:      INFO] User authenticated
```

**Filtering logs by request:**
```bash
# Grep by xray ID
grep "xray=550e8400-e29b-41d4-a716-446655440000" app.log

# Filter in Datadog/ELK
xray:550e8400-e29b-41d4-a716-446655440000
```



---

## SQLAlchemy Query Logging

Lamb provides SQLAlchemy query logging via `lamb.db.log.sql_logging_enable()`. This uses **print-based output** (not Python logging) to avoid circular import issues.

### Enable in App Config

```python
# modules/core/apps.py
from django.apps import AppConfig
from lamb.db.log import sql_logging_enable


class CoreConfig(AppConfig):
    name = "modules.core"

    def ready(self):
        sql_logging_enable()  # Enable SQL logging
```

### Configuration

```python
# settings.py
LAMB_LOG_SQL_VERBOSE = True  # Enable SQL logging
LAMB_LOG_SQL_VERBOSE_THRESHOLD = None  # Log all queries

# Or log only slow queries (in seconds)
LAMB_LOG_SQL_VERBOSE_THRESHOLD = 0.1  # Log queries > 100ms
```

### Output Format

**All queries:**
```
Start query: [mode=single] -> SELECT * FROM users WHERE user_id = %s, (123,)
Total time: 0.0023 sec.
```

**Slow queries only (with threshold):**
```
Total time: 0.156 sec.
Start query: [mode=single] -> SELECT * FROM large_table WHERE ..., (params,)
```

### Why Print-Based?

SQLAlchemy logging uses `print()` instead of Python's `logging` module due to **circular import issues**:

- SQLAlchemy events fire during module initialization
- Logger initialization requires Django settings
- Settings import may trigger SQLAlchemy models
- This creates a circular dependency

**Trade-offs:**
- ✅ Works reliably during initialization
- ✅ No circular import issues
- ❌ Cannot filter by log level
- ❌ Cannot redirect to file separately
- ❌ No JSON formatting

---

## Execution Time Logging

The `LambExecutionTimeMiddleware` automatically logs request execution time:

```python
# settings.py
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO  # Log level for total time
LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL = None  # Log level for individual markers
```

**Output:**
```
[2026-11-28T10:30:45.123456, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:      INFO] GET /api/users/123/ 0.045231 sec. 200 1024
```





---

## Log Examples

### Plain Text (Development)

```
[2026-11-28T10:30:45.123456, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:      INFO] User authenticated
[2026-11-28T10:30:45.234567, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:     DEBUG] Database query executed: 0.023s
[2026-11-28T10:30:45.345678, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:   WARNING] Deprecated API endpoint called
[2026-11-28T10:30:45.456789, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:     ERROR] External service timeout
Traceback (most recent call last):
  File "/app/modules/external.py", line 42, in fetch_data
    response = await client.get(url, timeout=5)
TimeoutError: Connection timed out
```

### JSON (Production)

```json
{"ts":"2026-11-28T10:30:45.123456","level":"INFO","level_value":6,"pid":12345,"msg":"User authenticated","logger_name":"modules.auth","extra":{"user_id":"abc123","xray":"550e8400-e29b-41d4-a716-446655440000","status_code":200}}
{"ts":"2026-11-28T10:30:45.234567","level":"ERROR","level_value":3,"pid":12345,"msg":"External service timeout","logger_name":"modules.external","extra":{"xray":"550e8400-e29b-41d4-a716-446655440000","url":"https://api.example.com/data","timeout":5},"stack_trace":"Traceback (most recent call last):\n  ..."}
```

### SQLAlchemy (Print Output)

```
Start query: [mode=single] -> SELECT * FROM users WHERE user_id = %s, (123,)
Total time: 0.0023 sec.
Start query: [mode=single] -> INSERT INTO sessions (user_id, token) VALUES (%s, %s), (123, 'abc...')
Total time: 0.0045 sec.
```

---

## Settings Reference

| Setting | Default | Description |
|---------|---------|-------------|
| `LAMB_LOG_JSON_ENABLE` | `False` | Enable JSON log format |
| `LAMB_LOG_JSON_HIDE` | `[]` | Fields to hide in JSON logs |
| `LAMB_LOG_JSON_EXTRA_MASKING` | `["pass", "password", "token"]` | Field names to mask |
| `LAMB_LOG_FORMAT_TIME_SEP` | `"T"` | ISO datetime separator |
| `LAMB_LOG_FORMAT_TIME_SPEC` | `"auto"` | Datetime precision |
| `LAMB_LOG_FORMAT_TIME_ZONE` | `None` | Timezone for logs |
| `LAMB_LOG_LEVEL_SEVERITY` | `{...}` | Log level to severity mapping |
| `LAMB_LOG_HEADER_XRAY` | `"HTTP_X_LAMB_XRAY"` | Header name for xray ID |
| `LAMB_LOG_HEADER_XLINE` | `"HTTP_X_LAMB_XLINE"` | Header name for xline ID |
| `LAMB_LOG_SQL_VERBOSE` | `False` | Enable SQLAlchemy query logging |
| `LAMB_LOG_SQL_VERBOSE_THRESHOLD` | `None` | Threshold for slow query logging (seconds) |



---


