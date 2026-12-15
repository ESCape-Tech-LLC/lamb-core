# Execution Time Tracking

Lamb provides comprehensive execution time tracking for requests with automatic logging, database storage, and programmatic access via `ExecutionTimeMeter`.

## Overview

Execution time tracking operates at two levels:

1. **Automatic** — `LambExecutionTimeMiddleware` tracks all requests
2. **Manual** — `ExecutionTimeMeter` for custom code sections

---

## Automatic Tracking (Middleware)

### Configuration

For complete middleware configuration and ordering, see [Middleware Configuration](../core/middleware.md#configuration).

```python
# settings.py
MIDDLEWARE = [
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    # ... other middleware ...
]

# Logging settings
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO  # Log level for total time
LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL = None  # Log level for individual markers

# Database storage
LAMB_EXECUTION_TIME_STORE = True  # Enable DB storage
LAMB_EXECUTION_TIME_STORE_RATES = {
    ("api", "user_create"): 1.0,  # Store 100% of requests
    ("api", "health_check"): 0.1,  # Store 10% of requests
}
```

> **Note:** All `LAMB_EXECUTION_TIME_*` settings are memoized at middleware initialization — changing
> them at runtime requires a process restart. `LAMB_EXECUTION_TIME_STORE_RATES` is parsed but **not yet
> applied** to storage decisions (see [Known Limitations](#known-limitations)).

### Request Log Output

Every request is automatically logged:

```
[2026-12-02T10:30:45.123456, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:      INFO] GET /api/users/123/ 0.045231 sec. 200 1024
```

**Format:**
```
{METHOD} {PATH} {EXECUTION_TIME} sec. {STATUS_CODE} {RESPONSE_SIZE}
```

### Log Levels

| Setting | Purpose | Default |
|---------|---------|---------|
| `LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL` | Log level for total execution time | `logging.INFO` |
| `LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL` | Log level for individual markers | `None` (disabled) |

**Example with markers enabled:**
```python
LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL = logging.DEBUG
```

**Output:**
```
[DEBUG] GET /api/users/123/ — Total: 0.045231 sec.
  - authentication: 0.005123 sec. (11.3%)
  - database_query: 0.032456 sec. (71.8%)
  - serialization: 0.007652 sec. (16.9%)
```

---

## Manual Tracking (ExecutionTimeMeter)

### Basic Usage in Views

```python
from lamb.execution_time.meter import ExecutionTimeMeter
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET"])
class UserView(RestView):
    async def get(self, request, user_id):
        # Create meter
        meter = ExecutionTimeMeter()
        
        # Attach to request for middleware access
        request.lamb_execution_meter = meter
        
        # Mark: authentication
        meter.append_marker("authentication")
        user = await self._authenticate(request)
        
        # Mark: database query
        meter.append_marker("database_query")
        db_session = request.lamb_db_session
        result = await db_session.execute(select(User).where(User.user_id == user_id))
        user = result.scalar_one_or_none()
        
        # Mark: serialization
        meter.append_marker("serialization")
        
        # Mark: complete
        meter.append_marker("complete")
        
        # Log measurements
        logger.info(f"User lookup: {meter.get_total_time():.6f} sec.")
        
        return user
```

### Get Measurements

```python
meter = ExecutionTimeMeter()

# ... some code ...
meter.append_marker("step_1")

# ... more code ...
meter.append_marker("step_2")

# Get measurements
measurements = meter.get_measurements()
# Returns: [(message, absolute_time, relative_time, percentage), ...]

for message, absolute, relative, percentage in measurements:
    logger.info(f"{message}: {relative:.6f} sec. ({percentage:.1f}%)")
```

**Output:**
```
step_1: 0.012345 sec. (27.3%)
step_2: 0.032876 sec. (72.7%)
```

### Get Log List

```python
log_entries = meter.get_log_list()
# Returns: [{"title": str, "elapsed": str, "total": str, "share": str}, ...]

for entry in log_entries:
    logger.debug(f"{entry['title']}: {entry['elapsed']} sec. ({entry['share']})")
```

**Output:**
```
authentication: 0.005123 sec. (11.3%)
database_query: 0.032456 sec. (71.8%)
serialization: 0.007652 sec. (16.9%)
```

### Get Formatted Messages

```python
# Get formatted log messages
messages = meter.get_log_messages(header="User lookup")
logger.info(messages)
```

**Output:**
```
User lookup measures: Total time: 0.045231 sec.
  - authentication: 0.005123 sec.
  - database_query: 0.032456 sec.
  - serialization: 0.007652 sec.
```

---

## Database Storage

### Configuration

```python
# settings.py
LAMB_EXECUTION_TIME_STORE = True  # Enable DB storage
LAMB_EXECUTION_TIME_STORE_RATES = {
    # Store 100% of requests to these endpoints
    ("api", "user_create"): 1.0,
    ("api", "user_update"): 1.0,
    # Store 10% of other requests
    "default": 0.1,
}

# TimescaleDB support (optional)
LAMB_EXECUTION_TIME_TIMESCALE = False
LAMB_EXECUTION_TIME_TIMESCALE_CHUNK_INTERVAL = "7 days"
LAMB_EXECUTION_TIME_TIMESCALE_RETENTION_INTERVAL = "180 days"
LAMB_EXECUTION_TIME_TIMESCALE_COMPRESS_AFTER = "60 days"
```

### When Metrics Are Stored

A request metric is stored only when **both** conditions hold:

1. `LAMB_EXECUTION_TIME_STORE` is truthy;
2. The request HTTP method is **not** in `LAMB_EXECUTION_TIME_SKIP_METHODS` (default: `"OPTIONS"`).

This gate is symmetric across sync and async execution paths — both skip storage under the same
conditions. Note that `LAMB_EXECUTION_TIME_SKIP_URLS` affects **logging only** (the total-time log
line) and never disables storage.

The storage path depends on the execution mode:

| Mode | Storage behavior |
|------|------------------|
| Sync | Written inline within the request via `lamb_db_context(pooled=settings.LAMB_DB_CONTEXT_POOLED_METRICS)` (setting read per request) |
| Async | Enqueued to a module-level background writer; flushed to the DB after the response (see [Async Background Worker](#async-background-worker)) |

### Stored Data

Metrics are stored in `lamb_execution_time_metric` table:

| Column | Type | Description |
|--------|------|-------------|
| `id` | Integer | Primary key |
| `endpoint` | String | View name (e.g., "api:user_create") |
| `method` | String | HTTP method |
| `status_code` | Integer | Response status code |
| `elapsed_time` | Float | Total execution time (seconds) |
| `user_id` | String | User ID (if authenticated) |
| `xray` | UUID | Distributed tracing ID |
| `xline` | UUID | Distributed tracing line |
| `time_created` | DateTime | Timestamp |

### Query Metrics

```python
from sqlalchemy import select, func
from lamb.execution_time.model import LambExecutionTimeMetric


# Get average execution time for endpoint
stmt = select(func.avg(LambExecutionTimeMetric.elapsed_time)).where(
    LambExecutionTimeMetric.endpoint == "api:user_create"
)
result = await db_session.execute(stmt)
avg_time = result.scalar()

# Get slow requests (> 1 second)
stmt = (
    select(LambExecutionTimeMetric)
    .where(LambExecutionTimeMetric.elapsed_time > 1.0)
    .order_by(LambExecutionTimeMetric.elapsed_time.desc())
)
slow_requests = await db_session.scalars(stmt).all()
```

---

## Async Background Worker

In async mode, metrics are stored via a single module-level background writer per process:

**Features:**
- **Queue** — One shared `asyncio.Queue`; metrics are enqueued non-blocking after the response
- **Batching** — The worker collects up to 500 metrics per batch and commits them in one session
- **Single connection** — The worker writes with `pooled=False` by design: a sole worker does not need a connection pool
- **Auto-restart** — If the worker task has ended, the next stored metric restarts it
- **Graceful shutdown** — Handles cancellation properly

**Data-loss caveats:**
- Metrics remaining in the queue when the process restarts are **lost** (they are not persisted before the flush)
- If a batch write fails (e.g., the database is unavailable), the worker logs the error, pauses, and continues; the failed batch's metrics may be lost

**Internal implementation (auto-managed):**
```python
async def async_db_writer_worker():
    while True:
        # Collect batch of up to 500 items from the queue
        batch = await collect_batch()
        
        # Store in database (single connection, no pool)
        async with lamb_db_context(pooled=False) as db_session:
            db_session.add_all(batch)
            await db_session.commit()
```

---

## Advanced Usage

### Custom Markers with Context

```python
from lamb.execution_time.meter import ExecutionTimeMeter


class DataExportView(RestView):
    async def get(self, request):
        meter = ExecutionTimeMeter()
        meter.context = {"export_type": "csv", "user_id": request.user_id}
        request.lamb_execution_meter = meter

        # Mark: data fetch
        meter.append_marker("fetch_data")
        data = await self._fetch_data(request)

        # Mark: transformation
        meter.append_marker("transform_data")
        transformed = self._transform(data)

        # Mark: file generation
        meter.append_marker("generate_file")
        file_path = self._generate_csv(transformed)

        # Mark: upload
        meter.append_marker("upload_to_s3")
        await self._upload(file_path)

        # Log with context
        logger.info(f"Export completed: {meter.get_total_time():.3f} sec.", extra={"context": meter.context})

        return {"file_path": file_path}
```

### Batch Processing

```python
from lamb.execution_time.meter import ExecutionTimeMeter


class BatchImportView(RestView):
    async def post(self, request):
        meter = ExecutionTimeMeter()
        request.lamb_execution_meter = meter

        # Parse input
        meter.append_marker("parse_input")
        items = self._parse_csv(request)

        # Process in batches
        meter.append_marker("start_batch_processing")
        for i, batch in enumerate(self._chunk(items, 100)):
            meter.append_marker(f"batch_{i + 1}")
            await self._process_batch(batch)

        meter.append_marker("complete")

        # Log batch details
        for entry in meter.get_log_list():
            if entry["title"].startswith("batch_"):
                logger.debug(f"Batch {entry['title']}: {entry['elapsed']} sec.")

        return {"processed": len(items)}
```

### Conditional Markers

```python
meter = ExecutionTimeMeter()

meter.append_marker("start")

# Conditional marker
if cache_enabled:
    meter.append_marker("cache_lookup")
    data = await self._get_from_cache()
    if data is None:
        meter.append_marker("cache_miss")
        data = await self._get_from_db()
else:
    data = await self._get_from_db()

meter.append_marker("complete")
```

---

## Skip Configuration

Skip tracking for specific methods or URLs:

```python
# settings.py
LAMB_EXECUTION_TIME_SKIP_METHODS = "OPTIONS,HEAD"  # Skip OPTIONS and HEAD requests (storage gate)
LAMB_EXECUTION_TIME_SKIP_URLS = ["api:health_check", "api:metrics"]  # Skip logging for these URLs
```

- `LAMB_EXECUTION_TIME_SKIP_METHODS` — excluded from **metric storage** (sync and async alike)
- `LAMB_EXECUTION_TIME_SKIP_URLS` — matched against the URL full name (`app_name:url_name`) and
  suppresses the **total-time log line only**; storage is not affected

---

## Best Practices

### 1. Attach Meter to Request

Always attach meter to request for middleware integration:

```python
# ✅ Good
meter = ExecutionTimeMeter()
request.lamb_execution_meter = meter

# ❌ Bad
meter = ExecutionTimeMeter()  # Not attached
```

### 2. Use Descriptive Marker Names

```python
# ✅ Good
meter.append_marker("database_query")
meter.append_marker("cache_lookup")
meter.append_marker("external_api_call")

# ❌ Bad
meter.append_marker("step1")
meter.append_marker("step2")
```

### 3. Log at Appropriate Level

```python
# Total time - INFO
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO

# Markers - DEBUG (verbose)
LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL = logging.DEBUG
```

### 4. Sample Storage for High-Traffic Endpoints

```python
LAMB_EXECUTION_TIME_STORE_RATES = {
    ("api", "health_check"): 0.01,  # Store 1% only
    ("api", "user_create"): 1.0,  # Store 100%
    "default": 0.1,  # Store 10% of others
}
```

> **Note:** `LAMB_EXECUTION_TIME_STORE_RATES` is not yet applied to storage decisions — reserved for
> future sampling support (see [Known Limitations](#known-limitations)).

### 5. Use Context for Filtering

```python
meter.context = {"export_type": "csv", "user_id": user_id, "batch_size": 1000}
```

---

## Troubleshooting

### Issue: No execution time in logs

**Cause:** Middleware not loaded or log level too high

**Solution:**
```python
# Ensure middleware is loaded
MIDDLEWARE = [
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    # ...
]

# Set appropriate log level
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO
```

---

### Issue: Markers not logged

**Cause:** Marker log level is None (disabled)

**Solution:**
```python
LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL = logging.DEBUG
```

---

### Issue: Metrics not stored in database

**Cause:** DB storage not enabled, or the request method is skipped

**Solution:**
```python
LAMB_EXECUTION_TIME_STORE = True
LAMB_EXECUTION_TIME_SKIP_METHODS = "OPTIONS"  # ensure the request method is not listed here
```

Metrics are stored only when `LAMB_EXECUTION_TIME_STORE` is truthy and the method is not in
`LAMB_EXECUTION_TIME_SKIP_METHODS` — see [When Metrics Are Stored](#when-metrics-are-stored).

---

### Issue: High database load from metrics

**Cause:** Storing 100% of requests

**Solution:** Reduce the stored set — add high-volume methods to `LAMB_EXECUTION_TIME_SKIP_METHODS`
or disable storage entirely (`LAMB_EXECUTION_TIME_STORE = False`). Note that
`LAMB_EXECUTION_TIME_STORE_RATES` sampling is not yet applied to storage decisions (see
[Known Limitations](#known-limitations)).

---

## Known Limitations

- **`LAMB_EXECUTION_TIME_STORE_RATES` is not yet applied** — the setting is parsed but percent-based
  sampling does not affect storage decisions yet; all non-skipped requests are stored when
  `LAMB_EXECUTION_TIME_STORE` is enabled
- **Async queue loss on restart** — metrics enqueued but not yet flushed are lost when the process restarts
- **Batch loss on DB failure** — if a batch write fails, the worker pauses and retries; the failed
  batch's metrics may be lost
- **Settings memoization** — `LAMB_EXECUTION_TIME_*` settings are read at middleware initialization;
  runtime changes require a process restart

---

## Related Documentation

- [Middleware](../core/middleware.md) — LambExecutionTimeMiddleware
- [Logging](../core/logging.md) — Structured logging configuration
- [Views](../core/views.md) — Using execution time in views
- [Settings](../reference/settings.md) — Execution time settings reference
