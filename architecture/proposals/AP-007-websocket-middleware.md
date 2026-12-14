# AP-007: WebSocket Middleware for Django Channels

> **Target Version: v3.8 / v4.0** — This proposal introduces new WebSocket middleware module with breaking changes to settings and module structure.
>
> **v3.8 (MINOR — Recommended):** Ship WebSocket middleware + breaking changes together. Breaking changes are **acceptable for v3.8** due to zero/minimal real-world usage (zero usage for deprecated settings, precedent exists for minor-version breaking changes in lamb repository).
>
> **v4.0 (MAJOR — Organizational preference):** Same scope as v3.8. Slower delivery for semantic versioning purity only.
>
> **Decision type:** **Organizational** (release timeline, versioning semantics) — **NOT technical** (both paths are technically acceptable).

## Table of Contents

- [A. Status & Annotation](#a-status--annotation)
- [B. Problem](#b-problem)
- [C. Implementation Requirements](#c-implementation-requirements)
- [D. Solution Overview](#d-solution-overview)
  - [D.1 Middleware Mapping](#d1-middleware-mapping)
  - [D.2 Naming Convention](#d2-naming-convention)
  - [D.3 Base Class: LambWebSocketMiddlewareMixin](#d3-base-class-lambwebsocketmiddlewaremixin)
  - [D.4 Module Structure](#d4-module-structure)
  - [D.5 ASGI Application Patterns](#d5-asgi-application-patterns)
  - [D.6 Individual Middleware Specifications](#d6-individual-middleware-specifications)
- [E. Benefits & Drawbacks](#e-benefits--drawbacks)
- [F. Decisions Required](#f-decisions-required)
- [G. Implementation & Release Strategy](#g-implementation--release-strategy)
- [H. Success Metrics](#h-success-metrics)
- [I. Decision Points Summary](#i-decision-points-summary)
- [J. Related Tasks](#j-related-tasks)
- [K. Owner & Dates](#k-owner--dates)
- [Appendix A: Code Drafts](#appendix-a-code-drafts)
- [Appendix B: Settings Reference](#appendix-b-settings-reference)
- [Appendix C: Usage Examples](#appendix-c-usage-examples)

---

## A. Status & Annotation

### A.1 Status
**Draft** — Initial proposal for brainstorming and stakeholder review

### A.2 Target Version

**Primary: lamb v4.0** (MAJOR release) — This proposal introduces new WebSocket middleware module with breaking changes to settings and module structure.

**Alternative: lamb v3.8** (MINOR release) — This proposal **may be considered for v3.8** with breaking changes included.

**Rationale for v4.0 (full scope):**
- **Breaking changes to settings** — Removal of deprecated v3.x settings (`LAMB_LOGGING_HEADER_XRAY`, `LAMB_EVENT_LOGGING_HEADER_TRACKID`)
- **Settings rename** — `LAMB_LOG_XHEADERS_NAMESPACE` → `LAMB_LOG_HEADER_XNAMESPACE`
- **Module structure refactoring** — HTTP middleware moved from `lamb/middleware/*.py` to `lamb/middleware/http/*.py`
- **New functionality** — WebSocket middleware module (`lamb/middleware/websocket/`)
- **Per semantic versioning:** MAJOR for breaking changes, MINOR for new features only

**Rationale for v3.8 (with breaking changes — acceptable due to zero usage):**
- **New functionality** — WebSocket middleware module (`lamb/middleware/websocket/`)
- **Breaking changes included** — Settings cleanup + module refactoring
- **Zero real-world impact** — All affected settings have zero/minimal usage in production
- **Precedent:** Breaking changes between minor versions have occurred before in lamb repository
- **Acceptable impact:** Middleware path changes are tolerable to adjust in projects (re-exports available)
- **Per semantic versioning:** MINOR for new features + low-impact breaking changes (acceptable per library precedent)

**Breaking Changes Impact Analysis:**

Based on production code analysis across 3 projects:

| Setting / Change | Usage | Impact | Mitigation |
|-----------------|-------|--------|------------|
| `LAMB_LOGGING_HEADER_XRAY` (removed) | **Zero** | None | Already deprecated in v3.x |
| `LAMB_EVENT_LOGGING_HEADER_TRACKID` (removed) | **Zero** | None | Already deprecated in v3.x |
| `LAMB_LOG_XHEADERS_NAMESPACE` (renamed) | **Rare** (custom X-Ray only) | Low | Simple search/replace |
| HTTP middleware paths (refactored) | **All projects** | Low | Re-exports preserve imports; direct imports need update |

**Impact assessment:**
- **Settings changes:** Zero impact (deprecated settings unused) + Low impact (one rename, rare usage)
- **Module structure:** Low impact (re-exports preserve backward compatibility; direct imports need update)
- **Overall:** Breaking changes are **acceptable for v3.8** due to zero/minimal real-world usage

**Recommended approach:**
- **v3.8:** Ship WebSocket middleware + breaking changes together (faster, zero real-world impact) — **RECOMMENDED**
- **v4.0:** Defer to MAJOR release for semantic versioning purity (slower, organizational preference only)

**Decision required:** Stakeholders to decide based on **organizational preferences** (release timeline, versioning semantics) rather than technical concerns. Both v3.8 and v4.0 are technically acceptable due to zero/minimal breaking changes impact.

**What is NOT breaking (applies to both v3.8 and v4.0):**
- Public API remains backward compatible (re-exports preserve imports)
- HTTP middleware functionality unchanged (only file location changes)
- Existing projects continue to work with minimal updates (settings search/replace, import path updates)

### A.3 Annotation
Proposal to add WebSocket middleware support for Django Channels, providing async-first middleware components consistent with existing HTTP middleware patterns. Introduces `LambWebSocketMiddlewareMixin` base class and 6 middleware: `Scope`, `SQLAlchemy`, `Json`, `ExecutionTime`, `XRay`, `DeviceInfo`. All middleware are **async-only** (ASGI specification requirement).

---

## B. Problem

### B.1 Current State

Lamb-based projects increasingly use Django Channels for WebSocket connections:

- **Project Databases**: `CHANNEL_LAYERS` configured for real-time notifications
- **Project Messenger**: Active WebSocket usage for chat/voice/video features
- **Project Special**: Commented `CHANNEL_LAYERS` — planned usage

**Problem:** Lamb provides middleware only for HTTP (Django request/response), not for WebSocket (ASGI scope/receive/send).

### B.2 Impact on Developers

Developers are forced to:
1. Write custom WebSocket middleware manually (code duplication)
2. Lack consistent API with HTTP middleware
3. No base class for wrapping receive/send
4. No exception handling integration

### B.3 Code References

**Existing HTTP middleware (lamb/middleware/http/):**
- `base.py:14` — `LambMiddlewareMixin` (sync/async support)
- `cors.py:15` — `LambCorsMiddleware` (CORS headers)
- `db.py:16` — `LambSQLAlchemyMiddleware` (DB sessions)
- `device_info.py:12` — `LambDeviceInfoMiddleware` (device detection)
- `execution_time.py:33` — `LambExecutionTimeMiddleware` (timing metrics)
- `grequest.py:18` — `LambGRequestMiddleware` (global request contextvars)
- `rest.py:36` — `LambRestApiJsonMiddleware` (JSON serialization + exception handling)
- `xray.py:16` — `LambXRayMiddleware` (X-Ray/X-Line tracing)

**Missing WebSocket middleware:**
- No ASGI WebSocket equivalent

### B.4 ASGI Specification Constraint

**WebSocket middleware in Django Channels are async-only:**

```python
# ASGI application signature (fundamentally async)
async def app(scope, receive, send) -> None
```

**Rationale:**
1. ASGI spec is fundamentally async (no sync support)
2. Django Channels middleware all async (no `sync_capable`)
3. No context switching overhead — WebSocket lives in async environment permanently

**Consequence:** `LambWebSocketMiddlewareMixin` does NOT support sync mode (unlike HTTP `LambMiddlewareMixin`).

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (HTTP middleware unchanged)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101` (@technical-writer task)
- @developer consultation for implementation feasibility
- @breaking-guard verification for compatibility
- Async-only implementation (ASGI specification requirement)

---

## D. Solution Overview

### D.1 Middleware Mapping

This proposal replicates proven HTTP middleware patterns for WebSocket:

| HTTP Middleware | WebSocket Analog | Purpose | Status |
|-----------------|------------------|---------|--------|
| `LambGRequestMiddleware` | `LambWebSocketScopeMiddleware` | Store scope in contextvars | ✅ Proposed |
| `LambSQLAlchemyMiddleware` | `LambWebSocketSQLAlchemyMiddleware` | DB session management | ✅ Proposed |
| `LambRestApiJsonMiddleware` | `LambWebSocketJsonMiddleware` | JSON serialization + exception handling | ✅ Proposed |
| `LambExecutionTimeMiddleware` | `LambWebSocketExecutionTimeMiddleware` | Timing metrics | ✅ Proposed |
| `LambXRayMiddleware` | `LambWebSocketXRayMiddleware` | X-Ray/X-Line tracing | ✅ Proposed |
| `LambDeviceInfoMiddleware` | `LambWebSocketDeviceInfoMiddleware` | Device info collection | ✅ Proposed |

**See [Appendix A](#appendix-a-code-drafts)** for full code implementations of all 6 middleware. **See [Appendix B](#appendix-b-settings-reference)** for settings reference.

### D.2 Naming Convention

**Approved naming pattern:** `LambWebSocket{Feature}Middleware`

| # | Middleware | Naming Pattern | Approved |
|---|------------|----------------|----------|
| **Base** | `LambWebSocketMiddlewareMixin` | `Lamb{Platform}MiddlewareMixin` | ✅ |
| **A.1** | `LambWebSocketMiddlewareMixin` | `LambWebSocketMiddlewareMixin` | ✅ |
| **A.2** | `LambWebSocketScopeMiddleware` | `LambWebSocketScopeMiddleware` | ✅ |
| **A.3** | `LambWebSocketSQLAlchemyMiddleware` | `LambWebSocketSQLAlchemyMiddleware` | ✅ |
| **A.4** | `LambWebSocketJsonMiddleware` | `LambWebSocketJsonMiddleware` | ✅ |
| **A.5** | `LambWebSocketExecutionTimeMiddleware` | `LambWebSocketExecutionTimeMiddleware` | ✅ |
| **A.6** | `LambWebSocketXRayMiddleware` | `LambWebSocketXRayMiddleware` | ✅ |
| **A.7** | `LambWebSocketDeviceInfoMiddleware` | `LambWebSocketDeviceInfoMiddleware` | ✅ |

**Rationale:** Synergy with HTTP middleware names (`LambSQLAlchemyMiddleware`, `LambExecutionTimeMiddleware`, etc.).

### D.3 Base Class: LambWebSocketMiddlewareMixin

**File:** `lamb/middleware/websocket/base.py`

**Purpose:**
- Validation `scope['type'] == 'websocket'`
- Store `app` reference for chaining
- Minimal abstraction (no hooks, no utilities)

**Design Decision: No Lifecycle Hooks**

Unlike HTTP `LambMiddlewareMixin` (which provides `before_request`/`after_response`), the WebSocket base class does **not** include lifecycle hooks (`on_connect`, `on_receive`, `on_send`, `on_disconnect`, `on_error`).

**Rationale:**
1. **Ecosystem consistency** — Django Channels middleware do not use hooks pattern
2. **Simplicity** — Less abstraction, easier to understand
3. **Flexibility** — Each middleware wraps receive/send directly as needed
4. **HTTP precedent** — Even `LambExecutionTimeMiddleware` ignores hooks, overrides `__call__` directly

**Contract:**
```python
class LambWebSocketMiddlewareMixin:
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        # Validate scope['type'] == 'websocket'
        # Call self.app(scope, receive, send)
```

**See [Appendix A.1](#a1-lambwebsocketmiddlewaremixin-base-class)** for full implementation.

### D.4 Module Structure

**Proposed layout:** Split HTTP and WebSocket middleware into separate subdirectories for clarity.

```
lamb/middleware/
├── __init__.py              # Re-exports all middleware (HTTP + WebSocket)
├── http/                    # HTTP middleware (existing)
│   ├── __init__.py          # Re-exports HTTP middleware
│   ├── base.py              # LambMiddlewareMixin
│   ├── cors.py              # LambCorsMiddleware
│   ├── db.py                # LambSQLAlchemyMiddleware
│   ├── device_info.py       # LambDeviceInfoMiddleware
│   ├── execution_time.py    # LambExecutionTimeMiddleware
│   ├── grequest.py          # LambGRequestMiddleware
│   ├── rest.py              # LambRestApiJsonMiddleware
│   └── xray.py              # LambXRayMiddleware
└── websocket/               # NEW: WebSocket middleware
    ├── __init__.py          # Re-exports WebSocket middleware
    ├── base.py              # LambWebSocketMiddlewareMixin
    ├── scope.py             # LambWebSocketScopeMiddleware
    ├── db.py                # LambWebSocketSQLAlchemyMiddleware
    ├── json.py              # LambWebSocketJsonMiddleware
    ├── timing.py            # LambWebSocketExecutionTimeMiddleware
    ├── xray.py              # LambWebSocketXRayMiddleware
    └── device_info.py       # LambWebSocketDeviceInfoMiddleware
```

**Public API exports (`lamb/middleware/__init__.py`):**
```python
# Re-export all HTTP middleware (backward compatible)
from lamb.middleware.http import (
    LambMiddlewareMixin,
    LambCorsMiddleware,
    LambSQLAlchemyMiddleware,
    LambDeviceInfoMiddleware,
    LambExecutionTimeMiddleware,
    LambGRequestMiddleware,
    LambRestApiJsonMiddleware,
    LambXRayMiddleware,
)

# Re-export all WebSocket middleware (new)
from lamb.middleware.websocket import (
    LambWebSocketMiddlewareMixin,
    LambWebSocketScopeMiddleware,
    LambWebSocketSQLAlchemyMiddleware,
    LambWebSocketJsonMiddleware,
    LambWebSocketExecutionTimeMiddleware,
    LambWebSocketXRayMiddleware,
    LambWebSocketDeviceInfoMiddleware,
)

__all__ = [
    # HTTP
    "LambMiddlewareMixin",
    "LambCorsMiddleware",
    "LambSQLAlchemyMiddleware",
    "LambDeviceInfoMiddleware",
    "LambExecutionTimeMiddleware",
    "LambGRequestMiddleware",
    "LambRestApiJsonMiddleware",
    "LambXRayMiddleware",
    # WebSocket
    "LambWebSocketMiddlewareMixin",
    "LambWebSocketScopeMiddleware",
    "LambWebSocketSQLAlchemyMiddleware",
    "LambWebSocketJsonMiddleware",
    "LambWebSocketExecutionTimeMiddleware",
    "LambWebSocketXRayMiddleware",
    "LambWebSocketDeviceInfoMiddleware",
]
```

**Rationale:**
- Clear separation between HTTP and WebSocket middleware
- Single import point (`lamb.middleware`) for convenience
- Backward compatible (existing imports continue to work)

### D.5 ASGI Application Patterns

#### D.5.1 Mixed HTTP + WebSocket Flow (Project Messenger Pattern)

All reference projects support **mixed HTTP + WebSocket** in single ASGI deployment:

**Key points:**
1. **Single entry point** — `application` function routes by `scope['type']`
2. **HTTP uses Django** — `get_asgi_application()` with full HTTP middleware stack
3. **WebSocket uses custom stack** — `build_websocket_stack()` with WebSocket middleware
4. **Middleware separation** — HTTP middleware in `MIDDLEWARE` setting, WebSocket middleware in `build_websocket_stack()`

#### D.5.2 Complete ASGI Application Example

```python
# myapp/asgi.py
"""
Complete ASGI application with mixed HTTP + WebSocket support.

This module demonstrates the recommended pattern for deploying
Lamb WebSocket middleware alongside standard Django HTTP handling.
"""

import os

from channels.routing import URLRouter
from django_asgi_lifespan.asgi import get_asgi_application

from lamb.middleware.websocket import (
    LambWebSocketScopeMiddleware,
    LambWebSocketExecutionTimeMiddleware,
    LambWebSocketXRayMiddleware,
    LambWebSocketSQLAlchemyMiddleware,
    LambWebSocketJsonMiddleware,
)

# Set Django settings module
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myapp.settings")

# HTTP application (uses MIDDLEWARE from settings.py)
django_application = get_asgi_application()

# WebSocket URL patterns (defined in modules/ws/routing.py)
from modules.ws.routing import ws_urlpatterns


# Build WebSocket middleware stack
def build_websocket_stack(app):
    """
    Build WebSocket middleware stack with full observability.

    Order (outermost to innermost):
    1. Scope — contextvars for entire session
    2. ExecutionTime — timing metrics (measures true latency)
    3. XRay — X-Ray/X-Line tracing
    4. SQLAlchemy — DB sessions per message
    5. Json — serialization + exception handling
    """
    return LambWebSocketScopeMiddleware(
        LambWebSocketExecutionTimeMiddleware(
            LambWebSocketXRayMiddleware(LambWebSocketSQLAlchemyMiddleware(LambWebSocketJsonMiddleware(app))),
            log_slow_threshold=1.0,
            log_session_summary=True,
        )
    )


# WebSocket application with middleware stack
ws_application = build_websocket_stack(URLRouter(ws_urlpatterns))


async def application(scope, receive, send):
    """
    ASGI application entry point.

    Routes requests based on scope type:
    - http/lifespan → Django application (with HTTP middleware)
    - websocket → WebSocket application (with WebSocket middleware)

    Args:
        scope: ASGI scope dict (type, path, headers, etc.)
        receive: ASGI receive callable
        send: ASGI send callable

    Raises:
        NotImplementedError: If scope type is not supported
    """
    if scope["type"] in {"http", "lifespan"}:
        await django_application(scope, receive, send)
    elif scope["type"] == "websocket":
        await ws_application(scope, receive, send)
    else:
        raise NotImplementedError(f"Unknown scope type {scope['type']}")
```

**File structure:**
```
myapp/
├── asgi.py              # This file (entry point)
├── settings.py          # Django settings (MIDDLEWARE for HTTP)
└── modules/
    └── ws/
        └── routing.py   # ws_urlpatterns definition
```

**HTTP Middleware (settings.py):**
```python
MIDDLEWARE = [
    "lamb.middleware.grequest.LambGRequestMiddleware",
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    "django.middleware.common.CommonMiddleware",
    "lamb.middleware.xray.LambXRayMiddleware",
    "lamb.middleware.device_info.LambDeviceInfoMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
]
```

**WebSocket Middleware (asgi.py):**
```python
# Defined in build_websocket_stack() function above
# Separate from HTTP MIDDLEWARE setting
```

#### D.5.2 WebSocket Stack Builder Functions

**Example 1: Minimal Stack (Project Special Pattern)**
```python
# myapp/asgi.py
from lamb.middleware.websocket import (
    LambWebSocketScopeMiddleware,
    LambWebSocketSQLAlchemyMiddleware,
    LambWebSocketJsonMiddleware,
)


def build_websocket_stack(app):
    """Minimal WebSocket stack (no observability)."""
    return LambWebSocketScopeMiddleware(LambWebSocketSQLAlchemyMiddleware(LambWebSocketJsonMiddleware(app)))
```

**Example 2: Full Observability Stack (Project Databases Pattern)**
```python
# myapp/asgi.py
from lamb.middleware.websocket import (
    LambWebSocketScopeMiddleware,
    LambWebSocketExecutionTimeMiddleware,
    LambWebSocketXRayMiddleware,
    LambWebSocketSQLAlchemyMiddleware,
    LambWebSocketJsonMiddleware,
)


def build_websocket_stack(app):
    """Full observability WebSocket stack."""
    return LambWebSocketScopeMiddleware(
        LambWebSocketExecutionTimeMiddleware(
            LambWebSocketXRayMiddleware(LambWebSocketSQLAlchemyMiddleware(LambWebSocketJsonMiddleware(app))),
            log_slow_threshold=1.0,
        )
    )
```

**Example 3: Project-Level Auth Stack (Project Messenger Pattern)**
```python
# myapp/asgi.py
from lamb.middleware.websocket import (
    LambWebSocketScopeMiddleware,
    LambWebSocketExecutionTimeMiddleware,
    LambWebSocketSQLAlchemyMiddleware,
    LambWebSocketJsonMiddleware,
)


# Project-specific authentication middleware (not in library)
class ProjectMessengerAuthMiddleware:
    """Project-specific authentication for WebSocket."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        token = scope.get("query_string", b"").decode()
        scope["user"] = await self.authenticate(token)
        await self.app(scope, receive, send)

    async def authenticate(self, token):
        # Project-specific auth logic
        pass


def build_websocket_stack(app):
    """WebSocket stack with project-specific auth."""
    return LambWebSocketScopeMiddleware(
        LambWebSocketExecutionTimeMiddleware(
            ProjectMessengerAuthMiddleware(LambWebSocketSQLAlchemyMiddleware(LambWebSocketJsonMiddleware(app)))
        )
    )
```

**See [Appendix C](#appendix-c-usage-examples)** for consumer examples.

### D.6 Individual Middleware Specifications

This section describes each middleware's purpose, analog, and key differences from HTTP version. Full code implementations are in [Appendix A](#appendix-a-code-drafts).

#### D.6.1 LambWebSocketScopeMiddleware

| Attribute | Value |
|-----------|-------|
| **Analog** | `LambGRequestMiddleware` |
| **File** | `lamb/middleware/websocket/scope.py` |
| **Appendix** | [A.2](#a2-lambwebsocketscopemiddleware) |

**Purpose:** Store WebSocket scope in contextvars for access from anywhere in code.

**Key Differences from HTTP:**
- HTTP: Stores `request` object (lives for single request/response cycle)
- WebSocket: Stores `scope` object (lives for entire WebSocket session — minutes/hours)
- Cleanup: HTTP clears after response; WebSocket clears on `disconnect`

**Provides:**
- `scope` in contextvars for WebSocket session lifetime
- Access via `LambWebSocketScopeMiddleware.get_scope()`
- Automatic cleanup on disconnect

---

#### D.6.2 LambWebSocketSQLAlchemyMiddleware

| Attribute | Value |
|-----------|-------|
| **Analog** | `LambSQLAlchemyMiddleware` |
| **File** | `lamb/middleware/websocket/db.py` |
| **Appendix** | [A.3](#a3-lambwebsocketsqlalchemymiddleware) |

**Purpose:** Manage DB sessions for WebSocket consumers.

**Mode:** `per_message` only (session opened/closed for each message)

**Key Differences from HTTP:**
- HTTP: Session per request (natural boundary)
- WebSocket: Session per message (explicit choice — see [F.1](#f1-db-middleware-mode))
- Rationale: Prevents connection pool exhaustion (10,000 concurrent WebSocket ≠ 10,000 DB connections)

**Provides:**
- `scope['lamb_db_session']` — default async DB session
- `scope['lamb_db_session_map']` — all async DB sessions (dict)

**Long-running sessions:** For advanced use cases requiring per-session DB connection (e.g., batch processing, long-lived WebSocket sessions), implement session management directly in consumer. **See [Appendix A.3.B](#a3b-consumer-level-per_session-db-connection)** for example pattern.

---

#### D.6.3 LambWebSocketJsonMiddleware

| Attribute | Value |
|-----------|-------|
| **Analog** | `LambRestApiJsonMiddleware` |
| **File** | `lamb/middleware/websocket/json.py` |
| **Appendix** | [A.4](#a4-lambwebsocketjsonmiddleware) |

**Purpose:** Automatic JSON serialization for WebSocket messages with exception handling.

**Key Differences from HTTP:**
- HTTP: Serializes `HttpResponse`, handles exceptions via `process_exception`
- WebSocket: Serializes `websocket.send` messages, handles exceptions via wrapper around `send`
- Both: Support `response_encode` protocol for custom serialization

**Functionality (aligned with HTTP `LambRestApiJsonMiddleware`):**

| Feature | HTTP Implementation | WebSocket Implementation |
|---------|--------------------|-------------------------|
| **Dict/list serialization** | `JsonResponse(data, request=request)` | `json.dumps(data, cls=JsonEncoder)` for `websocket.send` |
| **Custom serialization** | `response_encode()` method | `response_encode()` method (SQLAlchemy models, etc.) |
| **Exception handling** | `process_exception()` → `produce_error_response()` | Wrapper around `send` → `_format_error()` |
| **Error format** | `OrderedDict` with `error_code`, `error_message`, `error_details` | Same structure (unified error format) |
| **Exception serializer** | Configurable via `LAMB_RESPONSE_EXCEPTION_SERIALIZER` | Reuses HTTP serializer (same setting) |
| **Bytes handling** | N/A (HTTP responses are text/bytes) | Pass-through (no encoding — user understands why) |
| **Streaming** | `StreamingHttpResponse` supported | Not applicable (WebSocket messages are discrete) |
| **Content-Length** | Auto-appended for non-streaming | Not applicable (WebSocket framing) |

**Exception Handling Details:**
```python
# HTTP (LambRestApiJsonMiddleware)
def process_exception(self, request, exception):
    return self.produce_error_response(request=request, exception=exception)


# WebSocket (LambWebSocketJsonMiddleware)
async def wrapped_app(scope, receive, send):
    try:
        await self.app(scope, receive, send)
    except Exception as e:
        # Send error response (unified format)
        await send(
            {
                "type": "websocket.send",
                "text": json.dumps(self._format_error(e), cls=JsonEncoder),
            }
        )
```

**Error Format (unified):**
```python
{
    "error_code": "SERVER_ERROR",
    "error_message": "Internal server error",
    "error_details": None,
}
```

**Settings (reused from HTTP):**
- `LAMB_RESPONSE_APPLY_TO_APPS` — Which apps to apply JSON middleware to (default: `["*"]`)
- `LAMB_RESPONSE_EXCEPTION_SERIALIZER` — Custom exception serializer path (default: `None`)
- `LAMB_RESPONSE_ENCODER` — JSON encoder class (default: `"lamb.json.encoder.JsonEncoder"`)

---

#### D.6.4 LambWebSocketExecutionTimeMiddleware

| Attribute | Value |
|-----------|-------|
| **Analog** | `LambExecutionTimeMiddleware` |
| **File** | `lamb/middleware/websocket/timing.py` |
| **Appendix** | [A.5](#a5-lambwebsocketexecutiontimemiddleware) |

**Purpose:** Timing metrics for WebSocket sessions.

**Key Differences from HTTP:**
- HTTP: Metrics per request (single duration)
- WebSocket: Metrics per session (connect → disconnect) + per-message markers
- Session-level: `connect_time`, `disconnect_time`, `total_duration`, `message_count`
- Per-message: `message_id`, `direction` (receive/send), `elapsed_time`

**Full contract (like HTTP `ExecutionTimeMiddleware`):**
- Attach `ExecutionTimeMeter` to scope on connect
- Provide `append_mark(scope, message)` class method
- Provide `get_global_etm()` utility for manual access
- Auto markers: connect, receive, send, disconnect
- Log total + markers (config-based levels)
- Skip paths (config-based)
- Store to DB (optional, background writer job — future)

---

#### D.6.5 LambWebSocketXRayMiddleware

| Attribute | Value |
|-----------|-------|
| **Analog** | `LambXRayMiddleware` |
| **File** | `lamb/middleware/websocket/xray.py` |
| **Appendix** | [A.6](#a6-lambwebsocketxraymiddleware) |

**Purpose:** X-Ray/X-Line tracing for WebSocket sessions.

**Key Differences from HTTP:**
- HTTP: Extract from `request.META` headers per request
- WebSocket: Extract from `scope['headers']` on handshake, propagate through session
- **Decision Required:** Auto-generate `xline` on first connection if not present? (see [F.6](#f6-xray-xline-auto-generation))

**Settings (v4.0 Breaking Changes):**

| Setting | Status | Default | Description |
|---------|--------|---------|-------------|
| `LAMB_LOG_HEADER_XRAY` | **Reuse** | `"HTTP_X_LAMB_XRAY"` | Header name for X-Ray trace ID |
| `LAMB_LOG_HEADER_XLINE` | **Reuse** | `"HTTP_X_LAMB_XLINE"` | Header name for X-Line track ID |
| `LAMB_LOG_HEADER_XNAMESPACE` | **Renamed** | `uuid.NAMESPACE_OID` | UUID namespace for deterministic generation |

**Breaking Changes (v4.0):**
- **Removed:** `LAMB_LOGGING_HEADER_XRAY` (deprecated in v3.x, use `LAMB_LOG_HEADER_XRAY`)
- **Removed:** `LAMB_EVENT_LOGGING_HEADER_TRACKID` (deprecated in v3.x, use `LAMB_LOG_HEADER_XLINE`)
- **Renamed:** `LAMB_LOG_XHEADERS_NAMESPACE` → `LAMB_LOG_HEADER_XNAMESPACE` (consistent naming with `LAMB_LOG_HEADER_*` pattern)

**Behavior (same as HTTP):**
- `xray`: from header OR `uuid4()` if missing
- `xline`: from header OR `None` if missing (NO auto-generation)

---

#### D.6.6 LambWebSocketDeviceInfoMiddleware

| Attribute | Value |
|-----------|-------|
| **Analog** | `LambDeviceInfoMiddleware` |
| **File** | `lamb/middleware/websocket/device_info.py` |
| **Appendix** | [A.7](#a7-lambwebsocketdeviceinfomiddleware) |

**Purpose:** Collect device information from WebSocket handshake.

**Current HTTP Implementation:**
HTTP `LambDeviceInfoMiddleware` is tightly coupled to `request` object:
- Calls `device_info_factory(request)` which expects `LambRequest` instance
- Accesses `request.META` for headers
- Attaches to `request.lamb_device_info`
- Uses `get_client_ip(request)` for IP extraction
- Uses GeoIP2 database for geographic lookup (if `LAMB_DEVICE_INFO_COLLECT_GEO=True`)

**WebSocket Adaptation Analysis:**

| Field Category | HTTP Source | WebSocket Source | Unification Complexity |
|----------------|-------------|------------------|------------------------|
| **Basic headers** (device_family, platform, os, locale, app_*) | `request.META` | `scope['headers']` | **Low** — Same structure, direct mapping |
| **IP address** | `get_client_ip(request)` | `get_client_ip(scope)` | **Medium** — Requires adapter for `get_client_ip()` |
| **GeoIP2 lookup** | GeoIP2 database + IP | GeoIP2 database + IP | **High** — Requires research on GeoIP2 integration |

**Key Insight:** Basic device fields (8 out of 10) can be unified easily — only IP extraction and GeoIP2 lookup require special handling.

**Research Required:**
1. **IP extraction** — HTTP `get_client_ip(request)` accesses `request.META['REMOTE_ADDR']` and proxy headers. WebSocket equivalent needs to extract from `scope['client']` or `scope['headers']` (X-Forwarded-For).
2. **GeoIP2 integration** — HTTP version uses GeoIP2 database lookup by IP. WebSocket can reuse same logic if IP is extracted correctly.

**Proposed Approach:**
```python
# Step 1: Extract basic headers (unified logic)
headers_dict = {
    key.decode("utf-8").upper().replace("-", "_"): value.decode("utf-8") for key, value in scope.get("headers", [])
}

# Step 2: Extract IP (WebSocket-specific)
ip_address = scope.get("client", [None])[0]  # ASGI client address
# OR: X-Forwarded-For header if behind proxy

# Step 3: GeoIP2 lookup (reuse HTTP logic)
if LAMB_DEVICE_INFO_COLLECT_GEO:
    geoip2_info = lookup_geoip2(ip_address)  # Same function as HTTP

# Step 4: Build device info (unified logic)
device_info = {
    **basic_fields_from_headers,  # Unified with HTTP
    "ip_address": ip_address,
    "ip_routable": is_routable(ip_address),
    "geoip2_info": geoip2_info,
}
```

**Extracted Fields (reuse HTTP configuration):**
```python
{
    "device_family": str | None,  # From LAMB_DEVICE_INFO_HEADER_FAMILY
    "device_platform": str | None,  # From LAMB_DEVICE_INFO_HEADER_PLATFORM
    "device_os": str | None,  # From LAMB_DEVICE_INFO_HEADER_OS_VERSION
    "device_locale": LambLocale,  # From LAMB_DEVICE_INFO_HEADER_LOCALE
    "app_version": str | None,  # From LAMB_DEVICE_INFO_HEADER_APP_VERSION
    "app_build": int | None,  # From LAMB_DEVICE_INFO_HEADER_APP_BUILD
    "app_id": str | None,  # From LAMB_DEVICE_INFO_HEADER_APP_ID
    "ip_address": str | None,  # From get_client_ip() (if COLLECT_IP=True)
    "ip_routable": bool | None,  # From get_client_ip()
    "geoip2_info": dict | None,  # Country, city, ASN (if COLLECT_GEO=True)
}
```

**Settings:**

| Setting | Status | Default | Description |
|---------|--------|---------|-------------|
| `LAMB_DEVICE_INFO_HEADER_FAMILY` | **Reuse** | `"HTTP_X_DEVICE_FAMILY"` | Header for device family |
| `LAMB_DEVICE_INFO_HEADER_PLATFORM` | **Reuse** | `"HTTP_X_DEVICE_PLATFORM"` | Header for device platform |
| `LAMB_DEVICE_INFO_HEADER_OS_VERSION` | **Reuse** | `"HTTP_X_OS_VERSION"` | Header for OS version |
| `LAMB_DEVICE_INFO_HEADER_LOCALE` | **Reuse** | `"HTTP_X_LOCALE"` | Header for locale |
| `LAMB_DEVICE_INFO_HEADER_APP_VERSION` | **Reuse** | `"HTTP_X_APP_VERSION"` | Header for app version |
| `LAMB_DEVICE_INFO_HEADER_APP_BUILD` | **Reuse** | `"HTTP_X_APP_BUILD"` | Header for app build number |
| `LAMB_DEVICE_INFO_HEADER_APP_ID` | **Reuse** | `"HTTP_X_APP_ID"` | Header for app identifier |
| `LAMB_DEVICE_INFO_COLLECT_IP` | **Reuse** | `True` | Enable IP address collection |
| `LAMB_DEVICE_INFO_COLLECT_GEO` | **Reuse** | `True` | Enable GeoIP2 lookup |

**Attachment:** Device info attached to `scope['lamb_device_info']` on connect.

**Discussion Required:** See [F.7](#f7-deviceinfo-http-refactor) for HTTP `device_info_factory` refactor decision.

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **API Consistency** | Developers use unified middleware style for HTTP and WebSocket |
| **DRY** | Base class eliminates receive/send wrapping duplication |
| **Observability** | ExecutionTime + XRay middleware provide full WebSocket session visibility |
| **Connection Pooling** | `per_message` DB mode uses connection pool efficiently |
| **JSON Serialization** | Automatic serialization reduces consumer boilerplate |
| **Exception Handling** | Unified error format (same as HTTP `LambRestApiJsonMiddleware`) |
| **Async-First** | No sync/async switching overhead (ASGI-native) |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **New module** | Requires documentation and usage examples |
| **Per-message DB overhead** | Benchmarking will show overhead (estimate: <1ms per message) |
| **Timing storage** | Optional DB storage (like HTTP `ExecutionTimeMiddleware`) |
| **Learning curve** | Migration guide with HTTP → WebSocket comparison |
| **Async-only** | No sync fallback (ASGI spec requirement, documented) |

---

## F. Decisions Required

This section contains all decisions requiring stakeholder approval before implementation.

### F.1 DB Middleware Mode

**Decision #6:** DB session lifetime mode for `LambWebSocketSQLAlchemyMiddleware`?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | `per_message` only | Safe default, prevents pool exhaustion | No per-session option |
| **B** | `per_message` (default) + `per_session` (opt-in) | Flexible, advanced use cases | Risk of pool exhaustion |
| **C** | `per_session` only | No per-message overhead | Pool exhaustion risk |

**Recommendation:** **Option A** — `per_message` only (simpler API, safe default)

**Rationale:**
1. 90% use cases (chat, notifications) work fine with per_message
2. Safe default — prevents connection pool exhaustion
3. Advanced users can implement per_session logic in consumer directly
4. Consistent with HTTP (`LambSQLAlchemyMiddleware` per-request)

**For long-running sessions:** Implement in consumer directly (see [Appendix A.3.B](#a3b-consumer-level-per_session-db-connection)).

---

### F.2 ExecutionTime Middleware Granularity

**Decision #7:** Logging granularity for `LambWebSocketExecutionTimeMiddleware`?

| Option | Logging | Storage | Use Case |
|--------|---------|---------|----------|
| **A** | Per-message (all) | Per-session | Full visibility, high log volume |
| **B** | Per-message (slow only) + Session summary | Per-session | Balanced (recommended) |
| **C** | Aggregated only | Per-session | Low overhead, limited visibility |
| **D** | Hybrid: Per-message (all at DEBUG) + Slow (at INFO) + Session summary | Per-session | Complete visibility (recommended) |

**Recommendation:** **Option D** — Hybrid mode

**Settings (v4.0 — Aligned with HTTP `LAMB_EXECUTION_TIME_*`):**

| Setting | Status | Default | Description | HTTP Analog |
|---------|--------|---------|-------------|-------------|
| `LAMB_EXECUTION_TIME_WS_LOG_MARKERS_SLOW_THRESHOLD` | **Introduced** | `1.0` | Log messages slower than threshold (seconds) | `LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL` |
| `LAMB_EXECUTION_TIME_WS_LOG_MARKERS_ALL` | **Introduced** | `False` | Log all messages at DEBUG level | `LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL` |
| `LAMB_EXECUTION_TIME_WS_LOG_TOTAL_SUMMARY` | **Introduced** | `True` | Log session summary on disconnect | `LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL` |
| `LAMB_EXECUTION_TIME_WS_STORE` | **Introduced** | `False` | Store metrics to DB (future) | `LAMB_EXECUTION_TIME_STORE` |
| `LAMB_EXECUTION_TIME_WS_COLLECT_MARKERS` | **Introduced** | `True` | Collect per-message markers | `LAMB_EXECUTION_TIME_COLLECT_MARKERS` |

**Breaking Change (v4.0):** Settings renamed for consistency with HTTP middleware naming convention:
- Pattern: `LAMB_EXECUTION_TIME_WS_*` (not `LAMB_WEBSOCKET_EXECUTION_TIME_*`)
- Rationale: Groups all ExecutionTime settings together (HTTP + WebSocket)
- Migration: Automated search/replace (`LAMB_WEBSOCKET_EXECUTION_TIME_` → `LAMB_EXECUTION_TIME_WS_`)

**Behavior:**
- All messages logged at DEBUG level (for debugging)
- Slow messages (>threshold) logged at INFO level
- Session summary always logged on disconnect (total duration, message count, slow messages)

---

### F.3 DB Storage: Whether to Store

**Decision #8:** Store timing metrics to DB (like HTTP `ExecutionTimeMiddleware`)?

| Option | Behavior |
|--------|----------|
| **A** | Yes, optional (`store_to_db=True/False`, default: False) |
| **B** | No, logging only |
| **C** | Only for errors/slow sessions |

**Recommendation:** **Option A** — Optional, default False (future work)

**Rationale:**
1. **Consistency with HTTP** — HTTP `ExecutionTimeMiddleware` supports optional DB storage
2. **Future analytics** — Stored metrics enable historical analysis, alerting, dashboards
3. **Performance** — Default `False` avoids overhead for projects that don't need it
4. **Flexibility** — Projects can enable/disable without code changes

**Background Writer:** Reuse HTTP `async_db_writer_queue` + `async_db_writer_worker` task (unified writer for HTTP + WebSocket).

**Settings:**

| Setting | Status | Default | Description |
|---------|--------|---------|-------------|
| `LAMB_WEBSOCKET_EXECUTION_TIME_DB_STORE` | **Introduced** | `False` | Store timing metrics to DB |

---

### F.4 DB Storage: Model Extension Strategy

**Decision #9:** How to store WebSocket-specific fields in DB model?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A** | Add new columns with `ws_` prefix | Explicit, queryable, indexed | Schema migration required |
| **B** | Store in existing `context` JSON field | No schema changes, flexible | Less queryable, no indexing |
| **C** | Hybrid: key fields as columns, rest in `context` | Balanced approach | More complex model |

**Recommendation:** **Option C** — Hybrid approach

**Proposed Model Extension:**
```python
class LambExecutionTimeMetric:
    # Existing HTTP fields (reuse)
    metric_id: int
    start_time: datetime
    app_name: str | None
    url_name: str | None  # For WebSocket: consumer class name
    http_method: str | None  # For WebSocket: "WEBSOCKET"
    
    # WebSocket-specific additions (Option C - hybrid)
    ws_session_id: str | None  # Indexed, for correlation
    ws_message_count: int | None  # Queryable metric
    
    # Additional WebSocket metadata (in context JSON)
    # context: {
    #     "ws_connect_time": "...",
    #     "ws_disconnect_time": "...",
    #     "ws_total_duration": 123.45,
    #     "ws_slow_message_count": 5,
    #     "ws_markers": [...]
    # }
```

**Rationale:**
1. `ws_session_id` — useful for correlation, should be queryable/indexed
2. `ws_message_count` — useful for analytics, should be queryable
3. Detailed markers/timestamps — flexible JSON storage is sufficient
4. Backward compatible — existing HTTP queries unaffected

---

### F.5 XRay: XLine Auto-Generation

**Decision #10:** Auto-generate `xline` on first WebSocket connection if not present in headers?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | No (same as HTTP) — `xline` is None if not in headers | Consistent with HTTP, explicit correlation only | No automatic session grouping |
| **B** | Yes — generate deterministic `xline` from connection params | Automatic session grouping, easier debugging | Different from HTTP behavior |
| **C** | Yes — generate random `xline` UUID | Unique per session, easy tracking | Not deterministic, harder to correlate |

**Recommendation:** **Option A** — No auto-generation (same as HTTP)

**Rationale:**
1. **Consistency with HTTP** — HTTP `LambXRayMiddleware` does NOT auto-generate `xline`
2. **Explicit correlation** — `xline` should be set by client for logical request grouping
3. **WebSocket is different** — Single connection ≠ multiple HTTP requests under one logical unit
4. **Client responsibility** — If client wants correlation, it should send `X-Lamb-XLine` header during handshake

**Implementation:**
```python
# Same as HTTP behavior
# xray: from header OR uuid4() if missing
# xline: from header OR None if missing (NO auto-generation)
```

---

### F.6 DeviceInfo: HTTP Refactor First

**Decision #11:** Refactor HTTP `device_info_factory` to accept dict-like interface before implementing WebSocket version?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A** | Refactor HTTP first (accept dict-like) | Unified logic, no duplication | Upfront refactoring cost |
| **B** | Create WebSocket adapter (wrap scope) | Faster implementation | Code duplication |
| **C** | Duplicate logic in WebSocket middleware | Independent evolution | Maintenance burden |

**Recommendation:** **Option A** — Refactor HTTP first

**Proposed Refactor:**
```python
# Current HTTP implementation
def device_info_factory(request: LambRequest) -> DeviceInfo:
    # Accesses request.META directly
    device_family = dpath_value(request.META, settings.LAMB_DEVICE_INFO_HEADER_FAMILY, ...)


# Proposed refactor (dict-like interface)
def device_info_factory(headers: dict[str, str], request=None) -> DeviceInfo:
    # headers can be request.META (HTTP) or scope['headers'] (WebSocket)
    if request is not None:
        # Backward compatible: extract from request.META
        headers = {key: value for key, value in request.META.items() if key.startswith("HTTP_")}

    device_family = dpath_value(headers, settings.LAMB_DEVICE_INFO_HEADER_FAMILY, ...)
```

**Rationale:**
1. **Code reuse** — Single `device_info_factory` for HTTP + WebSocket
2. **Consistency** — Same extraction logic, same fields
3. **Maintainability** — Changes to device info logic apply to both
4. **Testing** — Single test suite for both protocols

**Implementation impact:**
- Refactor `lamb/types/device_info_type.py` (device_info_factory)
- Update HTTP `LambDeviceInfoMiddleware` to call refactored version
- Implement WebSocket `LambWebSocketDeviceInfoMiddleware` using same function

---

### F.7 Settings Cleanup (v4.0 Breaking Changes)

**Decision #12:** Remove deprecated v3.x settings and unify naming?

| Setting | Current Name | v4.0 Action | Rationale |
|---------|-------------|-------------|-----------|
| **X-Ray header** | `LAMB_LOGGING_HEADER_XRAY` | **Removed** | Deprecated in v3.x, use `LAMB_LOG_HEADER_XRAY` |
| **X-Line header** | `LAMB_EVENT_LOGGING_HEADER_TRACKID` | **Removed** | Deprecated in v3.x, use `LAMB_LOG_HEADER_XLINE` |
| **X-Headers namespace** | `LAMB_LOG_XHEADERS_NAMESPACE` | **Renamed** | → `LAMB_LOG_HEADER_XNAMESPACE` (consistent naming) |

**Recommendation:** **Remove deprecated settings** in v4.0 (clean break, MAJOR version)

**Migration:**
```python
# v3.x (deprecated)
LAMB_LOGGING_HEADER_XRAY = "X-Custom-XRay"
LAMB_EVENT_LOGGING_HEADER_TRACKID = "X-Custom-XLine"
LAMB_LOG_XHEADERS_NAMESPACE = uuid.NAMESPACE_OID

# v4.0 (new names)
LAMB_LOG_HEADER_XRAY = "X-Custom-XRay"
LAMB_LOG_HEADER_XLINE = "X-Custom-XLine"
LAMB_LOG_HEADER_XNAMESPACE = uuid.NAMESPACE_OID
```

**Impact:**
- Projects using deprecated settings must update (grep: `LAMB_LOGGING_HEADER_XRAY`, `LAMB_EVENT_LOGGING_HEADER_TRACKID`)
- `LAMB_LOG_XHEADERS_NAMESPACE` → `LAMB_LOG_HEADER_XNAMESPACE` (automated search/replace)
- No runtime warnings — settings removed entirely (fail-fast on missing config)

---

### F.8 WebSocket ExecutionTime Settings Naming

**Decision #13:** Align WebSocket ExecutionTime settings with HTTP naming convention?

| WebSocket Setting (Original) | HTTP Analog | Proposed Name | Rationale |
|------------------------------|-------------|---------------|-----------|
| `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_SLOW_THRESHOLD` | `LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL` | `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_MARKERS_SLOW_THRESHOLD` | Explicit: markers slow threshold |
| `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_ALL_MESSAGES` | `LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL` | `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_MARKERS_ALL` | Explicit: markers all |
| `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_SESSION_SUMMARY` | `LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL` | `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_TOTAL_SUMMARY` | Explicit: total summary |
| `LAMB_WEBSOCKET_EXECUTION_TIME_DB_STORE` | `LAMB_EXECUTION_TIME_STORE` | `LAMB_WEBSOCKET_EXECUTION_TIME_STORE` | Consistent: store |
| `LAMB_WEBSOCKET_EXECUTION_TIME_COLLECT_MARKERS` | `LAMB_EXECUTION_TIME_COLLECT_MARKERS` | `LAMB_WEBSOCKET_EXECUTION_TIME_COLLECT_MARKERS` | Already consistent |

**Recommendation:** **Rename for consistency** — WebSocket settings follow HTTP pattern:
- `LOG_MARKERS_*` — per-message marker logging
- `LOG_TOTAL_*` — session-level summary logging
- `STORE` — DB storage flag
- `COLLECT_MARKERS` — marker collection flag

**Rationale:**
1. **Predictability** — Developers familiar with HTTP settings know WebSocket equivalents
2. **Documentation** — Single pattern to document
3. **Maintenance** — Easier to keep settings in sync

---

### F.9 DeviceInfo Deep Revamp

**Decision #14:** Comprehensive DeviceInfo refactor for HTTP + WebSocket unification?

**Scope of Revamp:**
1. **Extract basic header logic** — Unify HTTP (`request.META`) and WebSocket (`scope['headers']`) extraction
2. **IP extraction abstraction** — `get_client_ip()` adapter for both protocols
3. **GeoIP2 integration** — Reuse same GeoIP2 lookup logic for HTTP + WebSocket
4. **Optional fields** — Make GeoIP2, IP collection truly optional (performance)
5. **Caching** — Optional LRU cache for repeated GeoIP2 lookups (same IP in session)

**Proposed Architecture:**
```python
# lamb/types/device_info_type.py (refactored)


def device_info_factory(
    headers: dict[str, str],
    client_ip: str | None = None,
    request=None,  # Backward compatibility
) -> DeviceInfo:
    """Unified device info factory for HTTP + WebSocket.

    Args:
        headers: Dict of headers (HTTP: request.META, WebSocket: scope['headers'] decoded)
        client_ip: Optional pre-extracted IP address (if None, extracted from headers)
        request: Optional HTTP request for backward compatibility

    Returns:
        DeviceInfo instance with extracted fields
    """
    # Backward compatibility: extract from request.META
    if request is not None and not headers:
        headers = {key: value for key, value in request.META.items() if key.startswith("HTTP_")}
        if client_ip is None:
            client_ip, _ = get_client_ip(request)

    # Extract basic fields (unified logic)
    device_family = dpath_value(headers, settings.LAMB_DEVICE_INFO_HEADER_FAMILY, ...)
    # ... other fields

    # GeoIP2 lookup (optional)
    if settings.LAMB_DEVICE_INFO_COLLECT_GEO and client_ip:
        geoip2_info = lookup_geoip2_cached(client_ip)  # LRU cache

    return DeviceInfo(...)
```

**Recommendation:** **Full revamp in v4.0** — Break change, but enables:
- Single code path for HTTP + WebSocket
- Better performance (caching, optional GeoIP2)
- Cleaner API (explicit parameters)

**Implementation impact:**
- Refactor `lamb/types/device_info_type.py` (major rewrite)
- Update `lamb/middleware/http/device_info.py` (call new API)
- Implement `lamb/middleware/websocket/device_info.py` (use same function)
- Characterization tests required (per `🔴 DEV-004`)

---

### F.10 Common Utilities Extraction

**Decision #15:** Extract shared logic between middleware into common utilities module?

**Candidates for Extraction:**

| Utility | Current Location | Proposed Location | Used By |
|---------|-----------------|-------------------|---------|
| **Header extraction** | `device_info.py`, `xray.py` | `lamb/middleware/utils.py` | DeviceInfo, XRay, WebSocket analogs |
| **IP extraction** | `device_info.py` (via `get_client_ip`) | `lamb/middleware/utils.py` | DeviceInfo, WebSocket DeviceInfo |
| **GeoIP2 lookup** | `device_info.py` (via `get_*_info`) | `lamb/ext/geoip.py` (enhanced) | DeviceInfo, WebSocket DeviceInfo |
| **Exception formatting** | `rest.py` | `lamb/middleware/utils.py` | JsonMiddleware (HTTP + WebSocket) |
| **Scope/request helpers** | N/A | `lamb/middleware/utils.py` | All middleware |

**Proposed Module Structure:**
```python
# lamb/middleware/utils.py (NEW)


def extract_headers(source: dict | LambRequest) -> dict[str, str]:
    """Extract headers from HTTP request or WebSocket scope."""


def extract_client_ip(source: dict | LambRequest) -> str | None:
    """Extract client IP from HTTP request or WebSocket scope."""


def format_exception_response(error: Exception) -> dict[str, Any]:
    """Unified exception formatting for JSON middleware."""


def validate_scope_type(scope: dict, expected_type: str) -> None:
    """Validate ASGI scope type (WebSocket middleware)."""
```

**Recommendation:** **Extract common utilities** in v4.0:
- Reduces code duplication
- Easier testing (single location)
- Better maintainability

**Implementation impact:**
- Create `lamb/middleware/utils.py`
- Refactor `device_info.py`, `xray.py`, `rest.py` to use utilities
- Update WebSocket middleware to use same utilities

---

### F.11 MIDDLEWARE_WS Configuration Strategy

**Decision #16:** Should WebSocket middleware be configured via `MIDDLEWARE_WS` setting (similar to Django's `MIDDLEWARE`)?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Manual Stack** | Build middleware stack manually in `asgi.py` | Explicit control, clear order | More boilerplate, error-prone |
| **B: MIDDLEWARE_WS Setting** | `MIDDLEWARE_WS = [...]` in `settings.py`, auto-applied | Consistent with Django pattern, less boilerplate | Less explicit, order less visible |
| **C: Hybrid** | `MIDDLEWARE_WS` optional, manual override available | Best of both worlds | More complex implementation |

**Recommendation:** **Option C** — Hybrid approach

**Proposed Implementation:**
```python
# settings.py
LAMB_WEBSOCKET_MIDDLEWARE = [
    "lamb.middleware.websocket.LambWebSocketScopeMiddleware",
    "lamb.middleware.websocket.LambWebSocketExecutionTimeMiddleware",
    "lamb.middleware.websocket.LambWebSocketXRayMiddleware",
    "lamb.middleware.websocket.LambWebSocketSQLAlchemyMiddleware",
    "lamb.middleware.websocket.LambWebSocketJsonMiddleware",
]

# asgi.py (auto-apply if setting exists)
from lamb.middleware.websocket import build_websocket_middleware_stack

ws_application = build_websocket_middleware_stack(
    URLRouter(ws_urlpatterns),
    middleware_list=settings.LAMB_WEBSOCKET_MIDDLEWARE,  # Optional
)
```

**Rationale:**
1. **Django consistency** — Follows familiar `MIDDLEWARE` pattern
2. **Flexibility** — Projects can use setting or manual stack
3. **Default stack** — Library can provide sensible defaults
4. **Testing** — Easier to test different middleware combinations

**Implementation impact:**
- Add `LAMB_WEBSOCKET_MIDDLEWARE` to `lamb/settings.py`
- Implement `build_websocket_middleware_stack()` helper
- Update documentation with both patterns

---

## G. Implementation & Release Strategy

### G.1 Release Strategy

> **This is a v4.0 proposal** — New module with structural refactoring of existing middleware and settings cleanup.

| Aspect | Approach |
|--------|----------|
| **Version** | v4.0 (MAJOR — new module + structural refactoring + breaking settings changes) |
| **Deprecation** | Deprecated settings removed (see [F.8](#f8-settings-cleanup), [F.9](#f9-websocket-execution-time-settings)) |
| **Migration** | Documentation-driven (HTTP → WebSocket guide + settings migration) |

**Rationale:** Major version bump required for:
1. **New functionality** — WebSocket middleware module
2. **Structural refactoring** — HTTP middleware moved to `lamb/middleware/http/`
3. **Settings cleanup** — Removal of deprecated v3.x settings (breaking change)
4. **Settings unification** — WebSocket settings aligned with HTTP naming convention

**Breaking Changes (v4.0):**
- Removed deprecated settings: `LAMB_LOGGING_HEADER_XRAY`, `LAMB_EVENT_LOGGING_HEADER_TRACKID`
- Renamed: `LAMB_LOG_XHEADERS_NAMESPACE` → `LAMB_LOG_HEADER_XNAMESPACE`
- WebSocket ExecutionTime settings use unified naming: `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_*` → `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_MARKERS_*`

**See:** [F.8](#f8-settings-cleanup) (settings cleanup), [F.9](#f9-websocket-execution-time-settings) (WebSocket settings naming), [F.10](#f10-deviceinfo-revamp) (DeviceInfo revamp).

### G.2 Documentation Strategy

Documentation will include:

1. **Migration Guide** — HTTP → WebSocket middleware comparison table
2. **API Documentation** — Base class + each middleware with parameters
3. **Code Examples** — Basic, advanced, real-world patterns
4. **Sequence Diagrams** — Middleware chain for connect/receive/send/disconnect
5. **Module Structure Guide** — Explanation of `http/` vs `websocket/` split

**@technical-writer task:** Define optimal documentation structure.

### G.3 Implementation Checklist

#### Phase 1: Module Structure, HTTP Refactoring & Settings Cleanup
- [ ] **Characterization tests for HTTP middleware** (per `🔴 DEV-004`)
- [ ] **Settings audit:** Grep for deprecated settings usage in codebase:
  - [ ] `LAMB_LOGGING_HEADER_XRAY`
  - [ ] `LAMB_EVENT_LOGGING_HEADER_TRACKID`
  - [ ] `LAMB_LOG_XHEADERS_NAMESPACE`
- [ ] **Update `lamb/settings.py`:**
  - [ ] Remove `LAMB_LOGGING_HEADER_XRAY` (deprecated)
  - [ ] Remove `LAMB_EVENT_LOGGING_HEADER_TRACKID` (deprecated)
  - [ ] Rename `LAMB_LOG_XHEADERS_NAMESPACE` → `LAMB_LOG_HEADER_XNAMESPACE`
  - [ ] Add WebSocket ExecutionTime settings with new naming:
    - [ ] `LAMB_EXECUTION_TIME_WS_LOG_MARKERS_SLOW_THRESHOLD`
    - [ ] `LAMB_EXECUTION_TIME_WS_LOG_MARKERS_ALL`
    - [ ] `LAMB_EXECUTION_TIME_WS_LOG_TOTAL_SUMMARY`
    - [ ] `LAMB_EXECUTION_TIME_WS_STORE`
    - [ ] `LAMB_EXECUTION_TIME_WS_COLLECT_MARKERS`
  - [ ] Add `LAMB_WEBSOCKET_MIDDLEWARE` setting (F.12 decision)
- [ ] Create `lamb/middleware/http/` directory
- [ ] Move existing HTTP middleware files to `http/` subdirectory:
  - [ ] `base.py` → `http/base.py`
  - [ ] `cors.py` → `http/cors.py`
  - [ ] `db.py` → `http/db.py`
  - [ ] `device_info.py` → `http/device_info.py`
  - [ ] `execution_time.py` → `http/execution_time.py`
  - [ ] `grequest.py` → `http/grequest.py`
  - [ ] `rest.py` → `http/rest.py`
  - [ ] `xray.py` → `http/xray.py`
- [ ] Update imports in moved files
- [ ] Create `lamb/middleware/http/__init__.py` with re-exports
- [ ] **Create `lamb/middleware/utils.py`** (F.11 decision):
  - [ ] Extract `extract_headers()` function
  - [ ] Extract `extract_client_ip()` function
  - [ ] Extract `format_exception_response()` function
  - [ ] Extract `validate_scope_type()` function
- [ ] **Refactor `device_info_factory` for dict-like interface** (F.7, F.10 decisions):
  - [ ] Add characterization tests for current `device_info_factory(request)` signature
  - [ ] Implement backward-compatible dict-like interface
  - [ ] Add LRU cache for GeoIP2 lookups
  - [ ] Update HTTP `LambDeviceInfoMiddleware` to use refactored version
- [ ] Create `lamb/middleware/websocket/` directory
- [ ] Create `lamb/middleware/websocket/__init__.py` with re-exports
- [ ] Update `lamb/middleware/__init__.py` with combined re-exports (HTTP + WebSocket)

#### Phase 2: WebSocket Middleware Implementation
- [ ] `lamb/middleware/websocket/base.py` — `LambWebSocketMiddlewareMixin`
- [ ] `lamb/middleware/websocket/scope.py` — `LambWebSocketScopeMiddleware`
- [ ] `lamb/middleware/websocket/db.py` — `LambWebSocketSQLAlchemyMiddleware`
- [ ] `lamb/middleware/websocket/json.py` — `LambWebSocketJsonMiddleware`
- [ ] `lamb/middleware/websocket/timing.py` — `LambWebSocketExecutionTimeMiddleware`
- [ ] `lamb/middleware/websocket/xray.py` — `LambWebSocketXRayMiddleware`
- [ ] `lamb/middleware/websocket/device_info.py` — `LambWebSocketDeviceInfoMiddleware`
- [ ] `lamb/middleware/websocket/__init__.py` — Public API exports

#### Phase 3: Testing
- [ ] Unit tests for base class (scope validation)
- [ ] Unit tests for each middleware (isolation)
- [ ] Integration tests with Django Channels consumers
- [ ] Test middleware chaining order
- [ ] Test contextvars propagation (Scope middleware)
- [ ] Test DB session lifecycle (per_message mode)
- [ ] Test JSON serialization (dict, `response_encode` objects, exceptions)
- [ ] Test ExecutionTime markers (connect, receive, send, disconnect)
- [ ] Test DeviceInfo field extraction from handshake
- [ ] Test XRay/XLine extraction and propagation
- [ ] Characterization tests for HTTP middleware (ensure no regressions)

#### Phase 4: Documentation
- [ ] API reference for all 6 middleware
- [ ] Migration guide (HTTP → WebSocket comparison)
- [ ] Usage examples (asgi.py patterns, consumer examples)
- [ ] Configuration reference (reuse HTTP settings)
- [ ] Troubleshooting guide (common issues)
- [ ] Update `docs/middleware/` index with WebSocket section

#### Phase 5: Verification
- [ ] @breaking-guard: Verify no impact on existing HTTP middleware
- [ ] @developer: Review implementation feasibility
- [ ] @test-engineer: Review test coverage
- [ ] @technical-writer: Review documentation completeness
- [ ] Benchmark DB middleware overhead (per_message mode)
- [ ] Performance tests (1000+ concurrent WebSocket connections)

#### Phase 6: Release
- [ ] CHANGELOG update per `🔴 DOC-201`–`DOC-204`
- [ ] Update `lamb/__init__.py` version
- [ ] Create release notes
- [ ] Announce to stakeholders

---

## H. Success Metrics

- [ ] All 6 middleware implemented with 100% test coverage
- [ ] Integration tests pass with real Django Channels consumers
- [ ] Documentation complete (migration guide + API reference + examples)
- [ ] Performance benchmark: <1ms overhead per message for DB middleware
- [ ] Zero regressions in existing HTTP middleware tests
- [ ] Adopted in at least 1 project within 3 months

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Naming convention? | **LambWebSocket*Middleware** (synergy with HTTP) | ✅ Approved |
| 2 | Async-only support? | **Yes** (ASGI spec requirement) | ✅ Approved |
| 3 | Base class with hooks? | **No** (minimalist, Django Channels pattern) | ✅ Approved |
| 4 | Module structure? | **Split http/ and websocket/** subdirectories | ✅ Approved |
| 5 | ASGI application pattern? | **Mixed HTTP+WebSocket** (Project Messenger pattern) | ✅ Approved |
| 6 | DB Middleware mode? | **per_message only** (safe default) | ⏳ TBD |
| 7 | ExecutionTime granularity? | **Hybrid: all (DEBUG) + slow (INFO) + session summary** | ⏳ TBD |
| 8 | DB storage: whether to store? | **Optional, default False** (future work) | ⏳ TBD |
| 9 | DB storage: model extension? | **Hybrid** (ws_ columns + context JSON) | ⏳ TBD |
| 10 | XRay XLine auto-generation? | **No** (same as HTTP — explicit correlation only) | ⏳ TBD |
| 11 | DeviceInfo HTTP refactor? | **Yes** (refactor device_info_factory for dict-like interface) | ⏳ TBD |
| 12 | Settings cleanup (deprecated)? | **Remove** `LAMB_LOGGING_HEADER_XRAY`, `LAMB_EVENT_LOGGING_HEADER_TRACKID`; **Rename** `LAMB_LOG_XHEADERS_NAMESPACE` → `LAMB_LOG_HEADER_XNAMESPACE` | ⏳ TBD |
| 13 | WebSocket ExecutionTime naming? | **Align** with HTTP (`LAMB_EXECUTION_TIME_WS_*`) | ⏳ TBD |
| 14 | DeviceInfo deep revamp? | **Yes** (unified HTTP+WebSocket, caching, optional GeoIP2) | ⏳ TBD |
| 15 | Common utilities extraction? | **Yes** (shared logic between middleware) | ⏳ TBD |
| 16 | MIDDLEWARE_WS configuration? | **Hybrid** (setting + manual override) | ⏳ TBD |
| 17 | **Release version (v3.8 vs v4.0)?** | **Organizational decision** — Both technically acceptable. v3.8: faster delivery, breaking changes acceptable (zero usage). v4.0: semantic versioning purity, slower. **Recommendation: v3.8** | ⏳ **TBD — Stakeholder decision required** |

---

## J. Related Tasks

### Core Implementation
- [ ] @developer: Review code drafts in Appendix A for feasibility
- [ ] @technical-writer: Define documentation structure and priorities
- [ ] @test-engineer: Design test strategy (unit + integration with Docker services)
- [ ] @breaking-guard: Verify no impact on existing HTTP middleware
- [ ] Create tmp_docs for work-in-progress drafts
- [ ] Benchmark DB middleware overhead (per_message mode)

### Settings & Configuration
- [ ] **Settings audit:** Grep for `LAMB_LOGGING_HEADER_XRAY`, `LAMB_EVENT_LOGGING_HEADER_TRACKID` usage
- [ ] **Settings migration:** Update `lamb/settings.py` (remove deprecated, rename `LAMB_LOG_XHEADERS_NAMESPACE`)
- [ ] **WebSocket settings:** Implement `LAMB_WEBSOCKET_EXECUTION_TIME_*` with unified naming
- [ ] **Documentation:** Settings migration guide (v3.x → v4.0)

### DeviceInfo Revamp (F.10)
- [ ] Research: Unify HTTP + WebSocket timing storage code (future)
- [ ] **New:** Refactor `device_info_factory` for dict-like interface (F.7, F.10)
- [ ] **New:** Research GeoIP2 integration for WebSocket (D.6.6)
- [ ] **New:** Implement LRU cache for GeoIP2 lookups
- [ ] **New:** Characterization tests for `device_info_factory` (before refactor)

### Common Utilities (F.11)
- [ ] **New:** Create `lamb/middleware/utils.py` module
- [ ] **New:** Extract header extraction logic
- [ ] **New:** Extract IP extraction logic
- [ ] **New:** Extract exception formatting logic
- [ ] **New:** Refactor existing middleware to use utilities

### Database & Metrics
- [ ] **New:** Design DB model extension for WebSocket metrics (F.5)
- [ ] Research: Unify HTTP + WebSocket ExecutionTime storage (shared writer queue)

### Documentation
- [ ] **New:** Settings migration guide (deprecated → new names)
- [ ] **New:** DeviceInfo revamp documentation (HTTP + WebSocket unification)
- [ ] **New:** Common utilities API reference

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
04 December 2026

### K.3 Last Updated
06 December 2026

---

## Appendix A: Code Drafts

> **Note:** These are preliminary implementation drafts. All code must be refined during actual implementation phase with proper error handling, edge cases, and performance optimizations.

### A.1 LambWebSocketMiddlewareMixin (Base Class)

```python
# lamb/middleware/websocket/base.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import logging
from typing import Any

from lamb.exc import ProgrammingError

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketMiddlewareMixin"]


class LambWebSocketMiddlewareMixin:
    """Base mixin for WebSocket middleware (async-only)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive, send) -> None:
        if scope.get("type") != "websocket":
            raise ProgrammingError(
                f"Expected websocket scope, got {scope.get('type')!r}. "
                f"{self.__class__.__name__} must be used only with WebSocket connections."
            )

        await self.app(scope, receive, send)
```

---

### A.2 LambWebSocketScopeMiddleware

```python
# lamb/middleware/websocket/scope.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import contextvars
import logging

from lamb.middleware.websocket.base import LambWebSocketMiddlewareMixin

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketScopeMiddleware"]

_ws_scope = contextvars.ContextVar("ws_scope", default=None)


class LambWebSocketScopeMiddleware(LambWebSocketMiddlewareMixin):
    """WebSocket scope storage in contextvars."""
    
    async def __call__(self, scope, receive, send):
        await super().__call__(scope, receive, send)
        
        _ws_scope.set(scope)
        logger.debug(f"<{self.__class__.__name__}>: Attached scope to context")
        
        try:
            await self.app(scope, receive, send)
        finally:
            _ws_scope.set(None)
            logger.debug(f"<{self.__class__.__name__}>: Detached scope from context")
    
    @classmethod
    def get_scope(cls, default=None):
        """Get current WebSocket scope from contextvars."""
        return _ws_scope.get()
```

---

### A.3 LambWebSocketSQLAlchemyMiddleware

```python
# lamb/middleware/websocket/db.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import contextlib
import logging

from django.conf import settings

from lamb.db.context import lamb_db_context
from lamb.middleware.websocket.base import LambWebSocketMiddlewareMixin

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketSQLAlchemyMiddleware"]


class LambWebSocketSQLAlchemyMiddleware(LambWebSocketMiddlewareMixin):
    """Database session management for WebSocket consumers (per_message mode)."""

    async def __call__(self, scope, receive, send):
        await super().__call__(scope, receive, send)

        async def wrapped_receive():
            msg = await receive()

            async with contextlib.AsyncExitStack() as stack:
                db_sessions = {}

                for db_key in settings.LAMB_DB_CONFIG:
                    db_session = await stack.enter_async_context(lamb_db_context(db_key=db_key, pooled=True))
                    db_sessions[db_key] = db_session

                    if db_key == "default":
                        scope["lamb_db_session"] = db_session

                scope["lamb_db_session_map"] = db_sessions

                try:
                    return msg
                finally:
                    scope.pop("lamb_db_session", None)
                    scope.pop("lamb_db_session_map", None)

        await self.app(scope, wrapped_receive, send)
```

#### A.3.B Consumer-Level per_session DB Connection

```python
# consumers.py
# DRAFT - Example pattern to be documented
from channels.generic.websocket import AsyncWebsocketConsumer
from lamb.db.context import lamb_db_context
import json


class BatchConsumer(AsyncWebsocketConsumer):
    """Consumer with per-session DB connection (long-running)."""
    
    async def connect(self):
        self.longlive_db_session = await lamb_db_context().__aenter__()
        await self.accept()
    
    async def receive(self, text_data):
        data = json.loads(text_data)
        result = await self.longlive_db_session.execute(query, data)
        await self.send(json.dumps(result))
    
    async def disconnect(self, close_code):
        await self.longlive_db_session.__aexit__(None, None, None)
```

---

### A.4 LambWebSocketJsonMiddleware

```python
# lamb/middleware/websocket/json.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import json
import logging
from typing import Any

from lamb.exc import ApiError
from lamb.json.encoder import JsonEncoder
from lamb.middleware.websocket.base import LambWebSocketMiddlewareMixin

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketJsonMiddleware"]


class LambWebSocketJsonMiddleware(LambWebSocketMiddlewareMixin):
    """
    Automatic JSON serialization for WebSocket messages with exception handling.

    Features:
    - dict/list → JSON for websocket.send text messages
    - Objects with response_encode() → custom serialization (SQLAlchemy models, etc.)
    - Exception handling: Catch exceptions, format as unified error response
    - Bytes pass-through (no encoding — if user sends bytes, they understand why)
    """

    async def __call__(self, scope, receive, send):
        await super().__call__(scope, receive, send)

        # Wrap send to serialize outgoing messages
        async def wrapped_send(message):
            if message.get("type") == "websocket.send":
                if "text" in message:
                    data = message["text"]

                    # dict/list → JSON
                    if isinstance(data, dict | list):
                        message["text"] = json.dumps(data, cls=JsonEncoder)

                    # Objects with response_encode() protocol
                    elif hasattr(data, "response_encode"):
                        message["text"] = json.dumps(data.response_encode(), cls=JsonEncoder)

                    # Bytes pass-through (no encoding)
                    # If user sends bytes, they understand why

            return await send(message)

        # Wrap app to catch exceptions
        async def wrapped_app(scope, receive, send):
            try:
                await self.app(scope, receive, send)
            except Exception as e:
                # Send error response (unified format)
                await send(
                    {
                        "type": "websocket.send",
                        "text": json.dumps(self._format_error(e), cls=JsonEncoder),
                    }
                )

        await wrapped_app(scope, receive, wrapped_send)

    def _format_error(self, error: Exception) -> dict[str, Any]:
        """Format error in unified JSON structure (synergy with HTTP LambRestApiJsonMiddleware)."""
        from lamb.middleware.http.rest import LambRestApiJsonMiddleware
        from lamb.exc import ApiError, ServerError

        # Wrap non-ApiError exceptions for consistent formatting
        if not isinstance(error, ApiError):
            wrapped_exc = error
            error = ServerError()
            error.__cause__ = wrapped_exc

        # Delegate to HTTP middleware's exception formatting
        return LambRestApiJsonMiddleware._default_exception_serializer(error, request=None)[0]
```

**Consumer Example (no manual error handling):**
```python
# consumers.py
from channels.generic.websocket import AsyncWebsocketConsumer
from lamb.exc import ApiError


class ChatConsumer(AsyncWebsocketConsumer):
    async def receive(self, text_data):
        # No try/except needed - middleware catches automatically
        user = await get_user_from_db(...)
        if not user:
            raise ApiError("User not found", app_error_code="USER_NOT_FOUND")

        await self.send(user)  # Auto-serialized via response_encode()
```

---

### A.5 LambWebSocketExecutionTimeMiddleware

```python
# lamb/middleware/websocket/timing.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import contextlib
import logging

from lamb.execution_time import ExecutionTimeMeter
from lamb.middleware.websocket.base import LambWebSocketMiddlewareMixin

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketExecutionTimeMiddleware"]

_ws_etm = contextvars.ContextVar("ws_etm", default=None)


class LambWebSocketExecutionTimeMiddleware(LambWebSocketMiddlewareMixin):
    """Timing metrics for WebSocket sessions."""

    def __init__(
        self,
        app,
        log_slow_threshold: float = 1.0,
        log_all_messages: bool = False,
        log_session_summary: bool = True,
        store_to_db: bool = False,
    ):
        super().__init__(app)
        self.log_slow_threshold = log_slow_threshold
        self.log_all_messages = log_all_messages
        self.log_session_summary = log_session_summary
        self.store_to_db = store_to_db

    async def __call__(self, scope, receive, send):
        await super().__call__(scope, receive, send)

        meter = ExecutionTimeMeter()
        scope["lamb_ws_execution_meter"] = meter
        meter.append_marker("connect")
        _ws_etm.set(meter)

        async def wrapped_receive():
            msg = await receive()
            meter.append_marker("receive")

            if self.log_all_messages:
                logger.debug(f"<{self.__class__.__name__}>: Received message")

            return msg

        async def wrapped_send(message):
            meter.append_marker("send")
            return await send(message)

        try:
            await self.app(scope, wrapped_receive, wrapped_send)
        finally:
            meter.append_marker("disconnect")
            self._finalize_and_log(scope, meter)
            _ws_etm.set(None)

    @classmethod
    def append_mark(cls, scope, message: str):
        with contextlib.suppress(Exception):
            scope["lamb_ws_execution_meter"].append_marker(message)

    @classmethod
    def get_global_etm(cls) -> ExecutionTimeMeter | None:
        """Get current ExecutionTimeMeter from context (like HTTP get_global_etm)."""
        return _ws_etm.get()

    def _finalize_and_log(self, scope, meter: ExecutionTimeMeter):
        """Finalize meter and log session summary."""
        if not self.log_session_summary:
            return

        total_duration = meter.get_total_time()
        markers = meter.get_measurements()
        slow_count = sum(1 for m in markers if m[1] > self.log_slow_threshold)

        logger.info(
            f"<{self.__class__.__name__}>: Session completed - "
            f"duration={total_duration:.3f}s, messages={len(markers)}, slow={slow_count}"
        )

        # Log slow messages
        for marker_name, duration, _, _ in markers:
            if duration > self.log_slow_threshold:
                logger.info(f"<{self.__class__.__name__}>: Slow marker - {marker_name}={duration:.3f}s")

        # Store to DB (future - reuse HTTP async_db_writer_queue)
        if self.store_to_db:
            # TODO: Implement DB storage (reuse HTTP async_db_writer_worker pattern)
            pass
```

---

### A.6 LambWebSocketXRayMiddleware

```python
# lamb/middleware/websocket/xray.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import logging
import uuid

from lamb.middleware.websocket.base import LambWebSocketMiddlewareMixin
from lamb.utils import dpath_value, get_settings_value
from lamb.utils.core import lazy_default_ro
from lamb.utils.transformers import transform_uuid
from lamb.utils.validators import validate_not_empty

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketXRayMiddleware"]


class LambWebSocketXRayMiddleware(LambWebSocketMiddlewareMixin):
    """X-Ray/X-Line tracing for WebSocket sessions (same as HTTP)."""

    @lazy_default_ro("X-Lamb-XRay")
    def settings_header_xray(self) -> str:
        result = get_settings_value(
            "LAMB_LOG_HEADER_XRAY",
            "LAMB_LOGGING_HEADER_XRAY",
            req_type=str,
            allow_none=False,
            transform=validate_not_empty,
        )
        return result

    @lazy_default_ro("X-Lamb-XLine")
    def settings_header_xline(self) -> str:
        result = get_settings_value(
            "LAMB_LOG_HEADER_XLINE",
            "LAMB_EVENT_LOGGING_HEADER_TRACKID",
            req_type=str,
            allow_none=False,
            transform=validate_not_empty,
        )
        return result

    @lazy_default_ro(uuid.NAMESPACE_OID)
    def settings_x_namespace(self) -> uuid.UUID:
        result = get_settings_value(
            "LAMB_LOG_XHEADERS_NAMESPACE",
            req_type=str,
            allow_none=False,
            transform=transform_uuid,
        )
        return result

    def _transform_uuid(self, value):
        if isinstance(value, uuid.UUID):
            return value
        value = validate_not_empty(value, min_length=1)

        try:
            return uuid.UUID(value)
        except (TypeError, ValueError) as e:
            result = uuid.uuid5(self.settings_x_namespace, value)
            logger.debug(f"<{self.__class__.__name__}>: telemetry replaced value: {value} -> {result}")
            return result

    async def __call__(self, scope, receive, send):
        await super().__call__(scope, receive, send)

        # Extract headers from scope['headers'] (like HTTP request.META)
        headers = scope.get("headers", [])
        meta = {}
        for key, value in headers:
            meta[f"HTTP_{key.decode('utf-8').upper().replace('-', '_')}"] = value.decode("utf-8")

        # Extract xray (from header OR uuid4())
        xray = dpath_value(
            meta,
            self.settings_header_xray,
            str,
            transform=self._transform_uuid,
            default=uuid.uuid4(),
        )

        # Extract xline (from header OR None - NO auto-generation)
        xline = dpath_value(
            meta,
            self.settings_header_xline,
            str,
            transform=self._transform_uuid,
            default=None,
        )

        # Attach to scope
        scope["lamb_xray"] = xray
        scope["lamb_xline"] = xline

        logger.debug(f"<{self.__class__.__name__}>: Did attach x-fields to scope: xray={xray}, xline={xline}")

        await self.app(scope, receive, send)
```

---

### A.7 LambWebSocketDeviceInfoMiddleware

**Extraction Strategy:**

| Component | Approach | Complexity |
|-----------|----------|------------|
| **Basic fields (8/10)** | Unified with HTTP via dict-like interface | Low |
| **IP address** | Extract from `scope['client']` or `X-Forwarded-For` header | Medium |
| **GeoIP2 lookup** | Reuse HTTP `lookup_geoip2()` function | High (requires research) |

**See:**
- Decision [F.7](#f7-deviceinfo-http-refactor) for `device_info_factory` refactor discussion
- Section [D.6.6](#d66-lambwebsocketdeviceinfomiddleware) for detailed unification analysis

```python
# lamb/middleware/websocket/device_info.py
# DRAFT - Implementation details to be refined
from __future__ import annotations

import logging

from django.conf import settings

from lamb.middleware.websocket.base import LambWebSocketMiddlewareMixin

logger = logging.getLogger(__name__)

__all__ = ["LambWebSocketDeviceInfoMiddleware"]


class LambWebSocketDeviceInfoMiddleware(LambWebSocketMiddlewareMixin):
    """Collect device information from WebSocket handshake."""

    async def __call__(self, scope, receive, send):
        await super().__call__(scope, receive, send)

        # Extract device info from handshake headers (scope['headers'])
        device_info = self._extract_device_info(scope)

        # Attach to scope (available for entire session)
        scope["lamb_device_info"] = device_info
        logger.debug(f"<{self.__class__.__name__}>: Attached device info: {device_info}")

        await self.app(scope, receive, send)

    def _extract_device_info(self, scope) -> dict:
        """Extract device info from WebSocket handshake headers."""
        # Step 1: Extract headers (unified with HTTP)
        headers = scope.get("headers", [])
        meta = {}
        for key, value in headers:
            meta[f"HTTP_{key.decode('utf-8').upper().replace('-', '_')}"] = value.decode("utf-8")

        # Step 2: Extract IP (WebSocket-specific)
        # Option A: From scope['client'] (ASGI standard)
        client = scope.get("client")
        ip_address = client[0] if client else None

        # Option B: From X-Forwarded-For header (if behind proxy)
        # ip_address = meta.get('HTTP_X_FORWARDED_FOR', ip_address)

        # Step 3: GeoIP2 lookup (reuse HTTP function)
        geoip2_info = None
        if settings.LAMB_DEVICE_INFO_COLLECT_GEO and ip_address:
            # TODO: Reuse HTTP lookup_geoip2(ip_address) function
            geoip2_info = self._lookup_geoip2(ip_address)

        # Step 4: Build device info dict
        return {
            "device_family": meta.get(settings.LAMB_DEVICE_INFO_HEADER_FAMILY),
            "device_platform": meta.get(settings.LAMB_DEVICE_INFO_HEADER_PLATFORM),
            "device_os": meta.get(settings.LAMB_DEVICE_INFO_HEADER_OS_VERSION),
            "device_locale": meta.get(settings.LAMB_DEVICE_INFO_HEADER_LOCALE),
            "app_version": meta.get(settings.LAMB_DEVICE_INFO_HEADER_APP_VERSION),
            "app_build": meta.get(settings.LAMB_DEVICE_INFO_HEADER_APP_BUILD),
            "app_id": meta.get(settings.LAMB_DEVICE_INFO_HEADER_APP_ID),
            "ip_address": ip_address,
            "ip_routable": self._is_routable(ip_address) if ip_address else None,
            "geoip2_info": geoip2_info,
        }

    def _lookup_geoip2(self, ip_address: str) -> dict | None:
        """Lookup GeoIP2 info for IP address (reuse HTTP logic)."""
        # TODO: Reuse HTTP GeoIP2 lookup function
        pass

    def _is_routable(self, ip_address: str) -> bool:
        """Check if IP address is routable (reuse HTTP logic)."""
        # TODO: Reuse HTTP is_routable function
        pass
```

---

## Appendix B: Settings Reference

### B.1 Reused Settings (from HTTP)

These settings are **shared** between HTTP and WebSocket middleware — same name, same default, same behavior:

| Setting | Middleware | Default | Description |
|---------|------------|---------|-------------|
| `LAMB_LOG_HEADER_XRAY` | XRay | `"X-Lamb-XRay"` | Header name for X-Ray trace ID |
| `LAMB_LOG_HEADER_XLINE` | XRay | `"X-Lamb-XLine"` | Header name for X-Line track ID |
| `LAMB_LOG_XHEADERS_NAMESPACE` | XRay | `uuid.NAMESPACE_OID` | UUID namespace for deterministic generation |
| `LAMB_DEVICE_INFO_HEADER_FAMILY` | DeviceInfo | `"HTTP_X_DEVICE_FAMILY"` | Header for device family |
| `LAMB_DEVICE_INFO_HEADER_PLATFORM` | DeviceInfo | `"HTTP_X_DEVICE_PLATFORM"` | Header for device platform |
| `LAMB_DEVICE_INFO_HEADER_OS_VERSION` | DeviceInfo | `"HTTP_X_OS_VERSION"` | Header for OS version |
| `LAMB_DEVICE_INFO_HEADER_LOCALE` | DeviceInfo | `"HTTP_X_LOCALE"` | Header for locale |
| `LAMB_DEVICE_INFO_HEADER_APP_VERSION` | DeviceInfo | `"HTTP_X_APP_VERSION"` | Header for app version |
| `LAMB_DEVICE_INFO_HEADER_APP_BUILD` | DeviceInfo | `"HTTP_X_APP_BUILD"` | Header for app build number |
| `LAMB_DEVICE_INFO_HEADER_APP_ID` | DeviceInfo | `"HTTP_X_APP_ID"` | Header for app identifier |
| `LAMB_DEVICE_INFO_COLLECT_IP` | DeviceInfo | `True` | Enable IP address collection |
| `LAMB_DEVICE_INFO_COLLECT_GEO` | DeviceInfo | `True` | Enable GeoIP2 lookup |

### B.2 Introduced Settings (WebSocket-specific)

These settings are **new** for WebSocket middleware — not used by HTTP:

| Setting | Middleware | Default | Description |
|---------|------------|---------|-------------|
| `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_SLOW_THRESHOLD` | ExecutionTime | `1.0` | Log messages slower than threshold (seconds) |
| `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_ALL_MESSAGES` | ExecutionTime | `False` | Log all messages at DEBUG level |
| `LAMB_WEBSOCKET_EXECUTION_TIME_LOG_SESSION_SUMMARY` | ExecutionTime | `True` | Log session summary on disconnect |
| `LAMB_WEBSOCKET_EXECUTION_TIME_DB_STORE` | ExecutionTime | `False` | Store timing metrics to DB |

---

## Appendix C: Usage Examples

### C.1 ASGI Application (Mixed HTTP + WebSocket)

```python
# myapp/asgi.py
import os

from channels.routing import URLRouter
from django_asgi_lifespan.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myapp.settings")

django_application = get_asgi_application()
ws_application = build_websocket_stack(URLRouter(ws_urlpatterns))


async def application(scope, receive, send):
    """Route based on scope type."""
    if scope["type"] in {"http", "lifespan"}:
        await django_application(scope, receive, send)
    elif scope["type"] == "websocket":
        await ws_application(scope, receive, send)
    else:
        raise NotImplementedError(f"Unknown scope type {scope['type']}")
```

### C.2 Consumer Examples

**Example 1: Basic Consumer with DB Session**
```python
from channels.generic.websocket import AsyncWebsocketConsumer
import json


class ChatConsumer(AsyncWebsocketConsumer):
    async def receive(self, text_data):
        data = json.loads(text_data)
        db_session = self.scope["lamb_db_session"]
        result = await db_session.execute(query, data)
        await self.send({"message": "received"})
```

**Example 2: Consumer with Exception Handling (Automatic)**
```python
from channels.generic.websocket import AsyncWebsocketConsumer
from lamb.exc import ApiError


class ChatConsumer(AsyncWebsocketConsumer):
    async def receive(self, text_data):
        # No try/except - middleware catches automatically
        user = await get_user_from_db(...)
        if not user:
            raise ApiError("User not found", app_error_code="USER_NOT_FOUND")

        await self.send(user)  # Auto-serialized via response_encode()
```

**Example 3: Consumer with Timing Markers**
```python
from channels.generic.websocket import AsyncWebsocketConsumer
from lamb.middleware.websocket import LambWebSocketExecutionTimeMiddleware


class ChatConsumer(AsyncWebsocketConsumer):
    async def receive(self, text_data):
        data = json.loads(text_data)
        LambWebSocketExecutionTimeMiddleware.append_mark(self.scope, "process_message")
        await self.send({"message": "received"})
```

**Example 4: Consumer with Device Info**
```python
from channels.generic.websocket import AsyncWebsocketConsumer


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        device_info = self.scope.get("lamb_device_info")
        platform = device_info.get("device_platform")
        if platform == "ios":
            pass  # iOS-specific handling
        await self.accept()
```
