# Middleware

Lamb provides several middleware classes for common functionality.

---

## Available Middleware

| Middleware | Purpose |
|------------|---------|
| `LambCorsMiddleware` | CORS headers (dev-only) |
| `LambXRayMiddleware` | Request tracing with `xray` and `xline` UUIDs |
| `LambGRequestMiddleware` | Global request access via context variable |
| `LambDeviceInfoMiddleware` | Parse device info from headers |
| `LambExecutionTimeMiddleware` | Collect execution time metrics |
| `LambSQLAlchemyMiddleware` | Inject `request.lamb_db_session` |
| `LambRestApiJsonMiddleware` | Auto-serialize responses to JSON |

---

## Configuration

Add to `MIDDLEWARE` in `settings.py`:

```python
MIDDLEWARE = [
    "lamb.middleware.grequest.LambGRequestMiddleware",
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    "lamb.middleware.device_info.LambDeviceInfoMiddleware",
    "django_asgi_lifespan.middleware.LifespanStateMiddleware",
    "lamb.middleware.xray.LambXRayMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "myproject.role.middleware.AuthenticationMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
]
```

### Middleware Order

**Order matters!** Middleware executes in two phases:

1. **Request phase** (top-to-bottom): Process incoming request
2. **Response phase** (bottom-to-top): Process outgoing response

```
Request:  CORS → GRequest → ExecTime → DeviceInfo → XRay → DB → JSON → View
Response: View → JSON → DB → XRay → DeviceInfo → ExecTime → GRequest → CORS
```

**Why this order:**

| Position | Middleware | Reason |
|----------|------------|--------|
| **Top** | `LambCorsMiddleware` | CORS headers must be set early for preflight requests |
| **Top** | `LambGRequestMiddleware` | Makes request available globally for all downstream code |
| **Top** | `LambExecutionTimeMiddleware` | Starts timing before any processing |
| **Top** | `LambDeviceInfoMiddleware` | Device info needed for analytics and logging |
| **Middle** | `LambXRayMiddleware` | Tracing IDs attached before DB/logging operations |
| **Middle** | `LambSQLAlchemyMiddleware` | DB sessions available for views, but after tracing |
| **Bottom** | `LambRestApiJsonMiddleware` | Serializes response after all processing complete |

---

## Middleware Details

### LambCorsMiddleware

**Location:** `lamb.middleware.cors.LambCorsMiddleware`

Adds CORS headers to responses. **Intended for local development only.**

> **Production Note:** In production environments, CORS should be handled by:
> - Load balancers (nginx, HAProxy, ALB)
> - API gateways
> - CDN/edge services
>
> This middleware is for local development convenience only.

**Configuration:**

```python
# settings.py
LAMB_ADD_CORS_ENABLED = True  # Enable CORS (dev only)
LAMB_ADD_CORS_ORIGIN = "*"
LAMB_ADD_CORS_METHODS = "GET,POST,OPTIONS,DELETE,PATCH"
LAMB_ADD_CORS_CREDENTIALS = "true"
LAMB_ADD_CORS_HEADERS = [
    "User-Agent",
    "Keep-Alive",
    "Content-Type",
    "Content-Disposition",
    "Origin",
    "Referer",
    "Content-Length",
    "Connection",
    "Accept-Encoding",
    "Accept",
    "If-Modified-Since",
    "Cache-Control",
    "X-Lamb-Auth-Token",
    "X-Lamb-Device-Family",
    "X-Lamb-Device-Platform",
    "X-Lamb-Device-OS-Version",
    "X-Lamb-Device-Locale",
    "X-Lamb-App-Version",
    "X-Lamb-App-Build",
    "X-Lamb-App-Id",
    "X-Lamb-Logging-Xray",
    "X-Lamb-Logging-Tracking-Id",
]
```

**Usage:**

```python
# settings.py (development only)
if DEBUG:
    LAMB_ADD_CORS_ENABLED = True
    LAMB_ADD_CORS_ORIGIN = "*"
```

---

### LambXRayMiddleware

**Location:** `lamb.middleware.xray.LambXRayMiddleware`

Generates tracing UUIDs for request correlation and distributed tracing:

- **`request.xray`** — Unique request ID (from `X-LAMB-XRAY` header or random UUID)
- **`request.xline`** — Logical grouping ID (from `X-LAMB-XLINE` header or random UUID)

```python
# Usage in views or logging
xray_id = request.xray  # e.g., "550e8400-e29b-41d4-a716-446655440000"
xline_id = request.xline
```

**Logging Integration:**

The `xray` and `xline` fields are automatically injected into all log records, enabling request-level log filtering:

```
[2026-11-28T10:30:45.123456, xray=550e8400-e29b-41d4-a716-446655440000, user_id=abc123:      INFO] User authenticated
```

**Filter logs by request:**
```bash
grep "xray=550e8400-e29b-41d4-a716-446655440000" app.log
```

> **See also:** [Logging — Distributed Tracing](logging.md#distributed-tracing-x-ray)

---

### LambGRequestMiddleware

**Location:** `lamb.middleware.grequest.LambGRequestMiddleware`

Provides global access to current request via context variable:

```python
from lamb.middleware.grequest import get_request


def some_function():
    request = get_request()  # Access request anywhere
    user_agent = request.META.get("HTTP_USER_AGENT")
```

**Use cases:**
- Utility functions that need request context
- Logging helpers
- Audit trail functions

---

### LambDeviceInfoMiddleware

**Location:** `lamb.middleware.device_info.LambDeviceInfoMiddleware`

Parses device info from headers into `request.lamb_device_info`:

```python
# Headers:
# X-LAMB-DEVICE-FAMILY: iPhone
# X-LAMB-DEVICE-PLATFORM: iOS
# X-LAMB-DEVICE-OS: 17.0
# X-LAMB-DEVICE-LOCALE: en_US
# X-LAMB-DEVICE-APP-VERSION: 2.1.0


async def get(self, request):
    device_info = request.lamb_device_info
    platform = device_info.platform  # "iOS"
    app_version = device_info.app_version  # "2.1.0"
    locale = device_info.locale  # "en_US"
```

#### Device Info Headers

Lamb supports passing device information via HTTP headers. These headers are parsed by `LambDeviceInfoMiddleware` and attached to `request.lamb_device_info`.

| Header Name | Description | Example Value |
|-------------|-------------|---------------|
| `X-LAMB-DEVICE-FAMILY` | Device family/type | `iPhone`, `Android`, `Web` |
| `X-LAMB-DEVICE-PLATFORM` | Operating system | `iOS`, `Android`, `Windows` |
| `X-LAMB-DEVICE-OS-VERSION` | OS version | `14.4`, `11`, `10.0.19042` |
| `X-LAMB-DEVICE-LOCALE` | Device locale | `en_US`, `ru_RU` |
| `X-LAMB-APP-VERSION` | Application version | `2.1.0`, `1.0.45` |
| `X-LAMB-APP-BUILD` | Application build number | `42`, `105` |
| `X-LAMB-APP-ID` | Application identifier | `com.example.app` |

These headers can be used for:
- Analytics and usage tracking
- Feature flags based on device/platform
- Localization
- Debugging and troubleshooting

The middleware parses these headers and makes them available as attributes of `request.lamb_device_info`:

```python
async def get(self, request):
    device_info = request.lamb_device_info

    # Device information
    family = device_info.family  # e.g., "iPhone"
    platform = device_info.platform  # e.g., "iOS"
    os_version = device_info.os  # e.g., "17.0"

    # Application information
    app_version = device_info.app_version  # e.g., "2.1.0"
    app_build = device_info.app_build  # e.g., "42"
    app_id = device_info.app_id  # e.g., "com.example.app"

    # Localization
    locale = device_info.locale  # e.g., "en_US"

    # Network information (when enabled)
    ip_address = device_info.ip_address  # e.g., "192.168.1.100"
    geo_data = device_info.geo  # Geolocation data (if enabled)
```

To customize the header names, you can modify the corresponding settings in your `settings.py`:

```python
LAMB_DEVICE_INFO_HEADER_FAMILY = "HTTP_X_MYAPP_DEVICE_FAMILY"
LAMB_DEVICE_INFO_HEADER_PLATFORM = "HTTP_X_MYAPP_DEVICE_PLATFORM"
LAMB_DEVICE_INFO_HEADER_OS_VERSION = "HTTP_X_MYAPP_DEVICE_OS_VERSION"
LAMB_DEVICE_INFO_HEADER_LOCALE = "HTTP_X_MYAPP_DEVICE_LOCALE"
LAMB_DEVICE_INFO_HEADER_APP_VERSION = "HTTP_X_MYAPP_APP_VERSION"
LAMB_DEVICE_INFO_HEADER_APP_BUILD = "HTTP_X_MYAPP_APP_BUILD"
LAMB_DEVICE_INFO_HEADER_APP_ID = "HTTP_X_MYAPP_APP_ID"
```

---

### LambExecutionTimeMiddleware

**Location:** `lamb.middleware.execution_time.LambExecutionTimeMiddleware`

Collects and logs request execution time metrics with optional database storage.

**Features:**
- Automatic timing of entire request lifecycle
- Optional markers for individual steps
- Async background worker for efficient DB storage
- Configurable logging levels

**Logging:**

```python
# settings.py
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO  # Log total time
LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL = None  # Log individual markers
```

**Output:**
```
[INFO] GET /api/users/123/ 0.045231 sec. 200 1024
```

**Database Storage:**

Metrics are automatically stored in the database when enabled:

```python
# settings.py
LAMB_EXECUTION_TIME_STORE = True  # Enable DB storage
LAMB_EXECUTION_TIME_STORE_RATES = {
    # Store 100% of requests to these endpoints
    ("api", "user_create"): 1.0,
    # Store 10% of requests to other endpoints
    ("api", "health_check"): 0.1,
}
```

**Async Background Worker:**

In async mode, DB storage uses an efficient background worker with batch processing:

- **Batching:** Collects up to 500 metrics per batch
- **Async Queue:** Non-blocking queue for metrics
- **Auto-restart:** Worker restarts on failure
- **Graceful shutdown:** Handles cancellation properly

```python
# Internal implementation (auto-managed)
async def async_db_writer_worker():
    while True:
        # Collect batch of up to 500 items
        batch = await collect_batch()
        
        # Store in database
        async with db_session:
            db_session.add_all(batch)
            await db_session.commit()
```

**Manual Markers:**

Add custom timing markers in views:

```python
from lamb.middleware.execution_time import LambExecutionTimeMiddleware


async def get(self, request):
    # Add custom marker
    LambExecutionTimeMiddleware.append_mark(request, "cache_lookup")

    data = await self._get_from_cache()

    LambExecutionTimeMiddleware.append_mark(request, "db_query")
    # ...
```

> **See also:** [Logging — Execution Time Logging](logging.md#execution-time-logging)

---

### LambSQLAlchemyMiddleware

**Location:** `lamb.middleware.db.LambSQLAlchemyMiddleware`

Injects SQLAlchemy sessions into request for database access.

**Single Database:**

```python
async def get(self, request):
    db_session = request.lamb_db_session  # Default database
    result = await db_session.execute(select(User))
```

**Multiple Databases:**

Automatically creates sessions for all databases in `LAMB_DB_CONFIG`:

```python
async def get(self, request):
    # Access all configured databases
    default_session = request.lamb_db_session_map["default"]
    replica_session = request.lamb_db_session_map["replica"]
    
    # Read from replica
    result = await replica_session.execute(select(User))
    
    # Write to default
    await default_session.execute(update(...))
    await default_session.commit()
```

> **Note:** Session is **not auto-committed**. You must explicitly commit:
> ```python
> await request.lamb_db_session.commit()
> ```

> **See also:** [Database Configuration](../services/database.md)

---

### LambRestApiJsonMiddleware

**Location:** `lamb.middleware.rest.LambRestApiJsonMiddleware`

Automatically serializes responses to JSON and handles exceptions.

**Basic Usage:**

```python
async def get(self, request):
    return {"key": "value"}  # Auto-serialized to JSON
```

**Custom Error Serializer:**

```python
# settings.py
def custom_error_serializer(error, request=None):
    return {
        "errorCode": error.app_error_code,
        "errorMessage": error.message,
        "errorDetails": error.error_details,
    }


LAMB_RESPONSE_EXCEPTION_SERIALIZER = custom_error_serializer
```

**Default Error Format:**

```json
{
  "error_code": 10,
  "error_message": "Object not exist",
  "error_details": {"object_id": 123}
}
```

> **See also:** [Exceptions](exceptions.md)

---

## Complete Example

```python
# settings.py
MIDDLEWARE = [
    "lamb.middleware.grequest.LambGRequestMiddleware",
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    "lamb.middleware.device_info.LambDeviceInfoMiddleware",
    "django_asgi_lifespan.middleware.LifespanStateMiddleware",
    "lamb.middleware.xray.LambXRayMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "myproject.role.middleware.AuthenticationMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
]

# CORS (dev only)
if DEBUG:
    LAMB_ADD_CORS_ENABLED = True
    LAMB_ADD_CORS_ORIGIN = "*"

# Execution time
LAMB_EXECUTION_TIME_STORE = True
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO

# X-Ray headers
LAMB_LOG_HEADER_XRAY = "HTTP_X_LAMB_XRAY"
LAMB_LOG_HEADER_XLINE = "HTTP_X_LAMB_XLINE"
```

---

## Real-World Examples

### Example 1: Custom Middleware — Execution Time Storage

```python
# modules/core/middleware.py
import logging
import time
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)


class CustomExecutionTimeMiddleware(MiddlewareMixin):
    """Track request execution time and store in response headers"""

    def process_request(self, request):
        request._start_time = time.time()

    def process_response(self, request, response):
        if hasattr(request, "_start_time"):
            execution_time = time.time() - request._start_time
            execution_time_ms = int(execution_time * 1000)

            # Add to response header
            response["X-Execution-Time-Ms"] = str(execution_time_ms)

            # Store in DB if enabled
            if getattr(settings, "LAMB_EXECUTION_TIME_STORE", False):
                from modules.core.models import RequestLog

                RequestLog.objects.create(
                    path=request.path,
                    method=request.method,
                    execution_time_ms=execution_time_ms,
                    user_id=getattr(request, "user_id", None),
                )

            # Log slow requests
            log_level = self._get_log_level(execution_time_ms)
            logger.log(
                log_level,
                f"{request.method} {request.path} — {execution_time_ms}ms",
                extra={
                    "execution_time_ms": execution_time_ms,
                    "path": request.path,
                },
            )

        return response

    def _get_log_level(self, execution_time_ms: int) -> int:
        if execution_time_ms > 1000:
            return logging.WARNING
        elif execution_time_ms > 500:
            return logging.INFO
        else:
            return logging.DEBUG
```

**Settings:**
```python
LAMB_EXECUTION_TIME_STORE = True
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO
```

---

### Example 2: Custom Middleware — App Locale Detection

```python
# modules/core/middleware.py
from django.utils.deprecation import MiddlewareMixin


class AppLocaleMiddleware(MiddlewareMixin):
    """Detect app locale from request headers"""

    def process_request(self, request):
        # Get locale from header
        locale = request.META.get("HTTP_X_LAMB_APP_LOCALE", "en")

        # Validate locale
        if locale not in ["en", "es", "de", "fr", "ru"]:
            locale = "en"

        # Store in request
        request.app_locale = locale

        # Store in lifespan state for global access
        if hasattr(request, "state"):
            request.state["app_locale"] = locale
```

**Usage in views:**
```python
async def get(self, request):
    locale = getattr(request, "app_locale", "en")
    messages = get_localized_messages(locale)
    return {"messages": messages}
```

---

### Example 3: Custom Middleware — Execution Time Storage

```python
# modules/core/middleware.py
import logging
import time
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)


class MyProjectExecutionTimeMiddleware(MiddlewareMixin):
    """Track request execution time and store in response headers"""

    def process_request(self, request):
        request._start_time = time.time()

    def process_response(self, request, response):
        if hasattr(request, "_start_time"):
            execution_time = time.time() - request._start_time
            execution_time_ms = int(execution_time * 1000)

            # Add to response header
            response["X-Execution-Time-Ms"] = str(execution_time_ms)

            # Store in DB if enabled
            if getattr(settings, "LAMB_EXECUTION_TIME_STORE", False):
                from modules.core.models import RequestLog

                RequestLog.objects.create(
                    path=request.path,
                    method=request.method,
                    execution_time_ms=execution_time_ms,
                    user_id=getattr(request, "user_id", None),
                )

            # Log slow requests
            log_level = self._get_log_level(execution_time_ms)
            logger.log(
                log_level,
                f"{request.method} {request.path} — {execution_time_ms}ms",
                extra={
                    "execution_time_ms": execution_time_ms,
                    "path": request.path,
                },
            )

        return response

    def _get_log_level(self, execution_time_ms: int) -> int:
        if execution_time_ms > 1000:
            return logging.WARNING
        elif execution_time_ms > 500:
            return logging.INFO
        else:
            return logging.DEBUG
```

**Settings:**
```python
LAMB_EXECUTION_TIME_STORE = True
LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL = logging.INFO
```

---

### Example 4: Custom Middleware — App Locale Detection

```python
# modules/core/middleware.py
from django.utils.deprecation import MiddlewareMixin


class MyProjectAppLocaleMiddleware(MiddlewareMixin):
    """Detect app locale from request headers"""

    def process_request(self, request):
        # Get locale from header
        locale = request.META.get("HTTP_X_LAMB_APP_LOCALE", "en")

        # Validate locale
        if locale not in ["en", "es", "de", "fr", "ru"]:
            locale = "en"

        # Store in request
        request.app_locale = locale

        # Store in lifespan state for global access
        if hasattr(request, "state"):
            request.state["app_locale"] = locale
```

**Usage in views:**
```python
async def get(self, request):
    locale = getattr(request, "app_locale", "en")
    messages = get_localized_messages(locale)
    return {"messages": messages}
```

---





---

## Troubleshooting

### Issue: Response not JSON

**Cause:** `LambRestApiJsonMiddleware` not last or missing

**Solution:**
```python
# Ensure it's the LAST middleware
MIDDLEWARE = [
    # ... all others ...
    "lamb.middleware.rest.LambRestApiJsonMiddleware",  # LAST!
]
```

---

### Issue: No DB session in view

**Cause:** `LambSQLAlchemyMiddleware` not loaded or after auth

**Solution:**
```python
# Move DB middleware BEFORE auth
MIDDLEWARE = [
    # ...
    "lamb.middleware.db.LambSQLAlchemyMiddleware",  # Before auth
    "modules.auth.middleware.AuthMiddleware",
    # ...
]
```

---



---



