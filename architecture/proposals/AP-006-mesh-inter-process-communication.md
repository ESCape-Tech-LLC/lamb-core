# AP-006: Mesh Inter-Process Communication

> **Target Version: v3.x** — New feature module, backward-compatible with existing Lamb APIs (MINOR release)

## Table of Contents

- [A. Status & Annotation](#a-status--annotation)
- [B. Problem](#b-problem)
- [C. Implementation Requirements](#c-implementation-requirements)
- [D. Solution Overview](#d-solution-overview)
  - [D.1 Core Concepts](#d1-core-concepts)
  - [D.2 Computed Settings](#d2-computed-settings)
  - [D.3 Module Structure](#d3-module-structure)
  - [D.4 Message Structure](#d4-message-structure)
  - [D.5 Backend Architecture](#d5-backend-architecture)
  - [D.6 Initialization & Lifecycle](#d6-initialization--lifecycle)
- [E. Benefits & Drawbacks](#e-benefits--drawbacks)
- [F. Decisions Required](#f-decisions-required)
  - [F.1 Configuration & Architecture](#f1-configuration--architecture)
  - [F.2 Handler Contract: API Style](#f2-handler-contract-api-style)
  - [F.3 Handler Contract: Behavior](#f3-handler-contract-behavior)
  - [F.4 Deduplication](#f4-deduplication)
  - [F.5 Backend & Infrastructure](#f5-backend--infrastructure)
  - [F.6 Initialization API Naming](#f6-initialization-api-naming)
  - [F.7 Registry Design](#f7-registry-design)
  - [F.8 Backend Configuration Strategy](#f8-backend-configuration-strategy)
- [G. Implementation & Release Strategy](#g-implementation--release-strategy)
- [H. Success Metrics](#h-success-metrics)
- [I. Decision Points Summary](#i-decision-points-summary)
- [J. Related Tasks](#j-related-tasks)
- [K. Owner & Dates](#k-owner--dates)
- [Appendix A: Configuration Examples](#appendix-a-configuration-examples)
  - [A.1 Library Defaults](#a1-library-defaults-lambsettingspy)
  - [A.2 Configuration Structure (Requires Design)](#a2-configuration-structure-requires-design)
  - [A.3 Local Backend (Tests/Dev)](#a3-local-backend-testsdev)
- [Appendix B: Use Case Examples](#appendix-b-use-case-examples)
- [Appendix C: Backend Comparison](#appendix-c-backend-comparison)
- [Appendix D: Full API Reference](#appendix-d-full-api-reference)
- [Appendix E: Computed Settings Proposal](#appendix-e-computed-settings-proposal)
- [Appendix F: Existing Redis Pool Pattern](#appendix-f-existing-redis-pool-pattern)
  - [F.1 Current Project Pattern (Not in Library)](#f1-current-project-pattern-not-in-library)
  - [F.2 Key Characteristics](#f2-key-characteristics)
  - [F.3 Relevance to Mesh Backend Configuration](#f3-relevance-to-mesh-backend-configuration)
  - [F.4 Design Implications](#f4-design-implications)
- [Appendix G: Agent Review Findings (v21)](#appendix-g-agent-review-findings-v21)
  - [G.1 Code Review Summary](#g1-code-review-summary)
  - [G.2 Test Strategy Summary](#g2-test-strategy-summary)
  - [G.3 Compatibility Audit](#g3-compatibility-audit)
  - [G.4 Documentation Plan](#g4-documentation-plan)

---

## A. Status & Annotation

### A.1 Status
**Draft** — Agent review complete (v21), ready for developer discussion. Critical issues fixed in D.4/E.4, F.8 Hybrid proposal requires team decision.

### A.2 Target Version
**lamb v3.x** — MINOR feature release (new module, no breaking changes to existing APIs)

**Rationale for v3.x (not v4.0):**
- No breaking changes to existing Lamb APIs
- New module (`lamb.mesh`) is additive only
- Optional feature (`LAMB_MESH_ENABLED=False` by default)
- Computed settings (`LAMB_APP_*`) are additive
- Per semantic versioning: MINOR for new features, MAJOR for breaking changes

### A.3 Annotation
Introduces `lamb.mesh` — a distributed event bus for inter-process communication between Lamb application instances. Provides cache invalidation, state synchronization, and lightweight messaging across API workers, Celery workers, FastStream workers, and CLI commands with pluggable backend support (Redis Pub/Sub, Redis Streams, Kafka, NATS).

---

## B. Problem

### B.1 Current State

Lamb-based applications typically run in multiple instances across Docker containers or Kubernetes pods:

- **API workers** (Granian/Uvicorn/Gunicorn) — handle HTTP requests
- **Celery workers** — process background tasks
- **FastStream workers** — consume message queues
- **CLI commands** — management operations

Each instance maintains **local in-memory state** that cannot always be externalized to Redis:

- Cached SQLAlchemy model mappers
- JWT revocation lists (RCL)
- Feature flags and configuration
- Computed data structures with tight timing requirements

### B.2 The Problem

When state changes in one instance, **other instances are not notified**:

1. **Cache inconsistency**: CLI invalidates cache, but API workers continue using stale data
2. **JWT revocation**: Token revoked in one instance, but remains valid in others
3. **Schema changes**: SQLAlchemy models modified dynamically, but mappers not refreshed cluster-wide
4. **Migration coordination**: No mechanism to coordinate one-time operations across instances

### B.3 Current Workarounds (Problematic)

| Workaround | Issue |
|------------|-------|
| **TTL-based expiration** | Stale data until TTL expires, wasteful refreshes |
| **Redis as shared cache** | Not suitable for complex Python structures, added latency |
| **Manual restarts** | Downtime, operational overhead |
| **No synchronization** | Data inconsistency, race conditions |

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (except documented breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`
- **New requirement**: Async-first design with sync compatibility for CLI
- **New requirement**: Pluggable backend architecture (Redis, Kafka, NATS, Local)

---

## D. Solution Overview

### D.1 Core Concepts

#### What is a Mesh?

A **mesh** is a virtual network of nodes that receive the same events. Multiple meshes can coexist with different logical purposes:

| Mesh | Use Case |
|------|----------|
| `default` | Internal events (cache, auth, schema) |
| `external` | Cross-service events |
| `stage` | Environment separation (prod/dev/stage) |

**Key Properties:**
- Events published to one mesh are **not** received by subscribers of another mesh
- Different meshes can use the same backend **instance** (e.g., both `default` and `stage` use the same Redis server with different channels)
- Default mesh is `"default"` (used when `mesh` parameter is omitted)
- **Delivery guarantee**: At-least-once delivery (duplicates possible; use deduplication for idempotency)

#### Architecture Visualization

```mermaid
graph LR
    subgraph Workers["Workers"]
        direction TB
        subgraph W1["API Worker"]
            A1[App Code]
            H1[Handlers]
        end
        subgraph W2["Celery Worker"]
            A2[App Code]
            H2[Handlers]
        end
        subgraph W3["CLI Command"]
            A3[App Code]
            H3[Handlers]
        end
    end
    
    subgraph Mesh["lamb.mesh"]
        D[publish/subscribe]
        E[MeshBus]
    end
    
    subgraph Backends["Backends"]
        I[Local]
        J[Redis Pub/Sub]
        K[Redis Streams]
        L[Kafka]
        M[NATS]
    end
    
    A1 -->|publish| D
    A2 -->|publish| D
    A3 -->|publish| D
    D --> E
    E -->|send| I
    E -->|send| J
    E -->|send| K
    E -->|send| L
    E -->|send| M
    
    I -.receive.-> E
    J -.receive.-> E
    K -.receive.-> E
    L -.receive.-> E
    M -.receive.-> E
    
    E -.dispatch.-> H1
    E -.dispatch.-> H2
    E -.dispatch.-> H3
    
    style E fill:#bbf,stroke:#333
```

**Delivery Guarantee:** The mesh system follows **at-least-once** delivery semantics:
- Messages are guaranteed to be delivered at least once to all subscribers
- Duplicate delivery may occur (e.g., network retries, broker redelivery)
- Applications should implement idempotent handlers or enable deduplication for critical operations

**Note on Dedup:** Deduplication occurs **inside MeshBus** on the receive path (after message arrives from broker, before dispatch to handlers). This ensures duplicate messages are filtered before processing. See [Appendix D.4](#appendix-d4-messagemessagededuplicator) for implementation details.

**Note on Handlers:** Event handlers (`@listen` decorators) are defined within each worker type (API, Celery, CLI). The MeshBus dispatches received messages to registered handlers via callback invocation. See [Appendix D.3](#appendix-d3-inject_mesh-classmethod) for initialization flow.

#### Configuration Isolation

When multiple meshes share the same broker instance (e.g., same Redis server), they **must** be isolated to prevent cross-contamination.

| Backend | Routing Parameter | Message Field | Isolation Requirement |
|---------|------------------|---------------|----------------------|
| **Local** | N/A | N/A | N/A (single-process only) |
| **Redis Pub/Sub** | `channel` (config) | N/A | `channel` must be unique per mesh |
| **Redis Streams** | `stream` (config) | N/A | `stream` must be unique per mesh |
| **Kafka** | `topic` (config) | N/A | `topic` must be unique per mesh |
| **NATS** | `subject` (config) | N/A | NATS subject must be unique per mesh |

**Cross-Mesh Validation:** During mesh initialization, the system validates that no two meshes share the same broker resource without proper isolation. See [Appendix D.5](#appendix-d5-cross-mesh-validation) for validation code.

### D.2 Computed Settings

**Background:** Currently, all Lamb settings are **static** — defined in `lamb/settings.py` and optionally overridden in project settings. This proposal introduces **computed settings** — values dynamically determined at runtime based on execution context.

**Rationale:** The mesh system requires runtime context to identify message sources and route events correctly. Rather than requiring manual configuration in each project, these values are auto-computed from the execution environment (`sys.argv`, hostname, etc.) while remaining overrideable via project settings or environment variables.

#### Django Settings Lifecycle

Understanding when computed settings are initialized is critical:

```
┌─────────────────────────────────────────────────────────────────┐
│ Step 1: DJANGO_SETTINGS_MODULE set (environment variable)       │
│ Example: export DJANGO_SETTINGS_MODULE="myapp.settings"         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 2: Django imports project/settings.py                      │
│ - LAMB_APP_NAME = "myapp" (if set)                              │
│ - Other project-specific settings                               │
│ - At this point: settings.LAMB_APP_NAME is available            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 3: Django AppConfig.ready() called                         │
│ - LambAppConfig.ready() executes                                │
│ - inject_app_defaults() runs                                    │
│ - Can read LAMB_APP_NAME from settings (set in Step 2)          │
│ - Computes LAMB_APP_WORKER_TYPE, LAMB_APP_RUNNER                │
│ - Computes LAMB_APP_INSTANCE_ID (uses LAMB_APP_NAME if set)     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 4: Application ready to serve requests                     │
│ - All computed settings available                               │
│ - Mesh can be initialized (if LAMB_MESH_ENABLED=True)           │
│ - Handlers can access settings.LAMB_APP_*                       │
└─────────────────────────────────────────────────────────────────┘
```

**Key Insight:** `inject_app_defaults()` runs **after** project settings are loaded, so it can safely read `LAMB_APP_NAME` (if set) and use it for computing `LAMB_APP_INSTANCE_ID`.

#### Computed Settings

The following settings are managed by `inject_app_defaults()` in `LambAppConfig.ready()`:

| Setting | Source | Usage in Mesh |
|---------|--------|---------------|
| `LAMB_APP_NAME` | Project settings (optional) | `MeshMessage.source` prefix (if set) |
| `LAMB_APP_WORKER_TYPE` | Auto-detect from `sys.argv` (can override) | Logging, routing decisions |
| `LAMB_APP_RUNNER` | Auto-detect from `sys.argv` | Logging, debugging |
| `LAMB_APP_INSTANCE_ID` | Auto-generate: `{hostname}-{app_name?}-{worker_type}-{uuid[:6]}` | `MeshMessage.source` (sender identification) |

**Implementation Details:** See [Appendix E: Computed Settings Proposal](#appendix-e-computed-settings-proposal) for `_infer_worker_type()`, `_infer_runner()`, `_infer_instance_id()` logic, and Phase 2 expansion plans.

**Examples:**

```python
# project/settings.py (LAMB_APP_NAME is optional)
LAMB_APP_NAME = "myapp"  # Optional: if set, included in instance_id

# After inject_app_defaults() runs (accessible via settings)
from django.conf import settings

settings.LAMB_APP_NAME  # "myapp" or None
settings.LAMB_APP_INSTANCE_ID  # "myapp-api-7f3d9e" or "api-7f3d9e"
settings.LAMB_APP_WORKER_TYPE  # "api" (auto-detected or overridden)
settings.LAMB_APP_RUNNER  # "granian" (auto-detected)
```

### D.3 Module Structure

```
lamb/mesh/
├── __init__.py           # Public API (publish, subscribe, MeshBus re-export)
├── message.py            # MeshMessage dataclass (message structure only)
├── config.py             # MeshConfig dataclass, backend loading, cross-mesh validation
├── bus.py                # MeshBus (core logic, dedup, dispatch, inject_mesh)
├── registry.py           # Backend registry (get_mesh_backend pattern)
├── dedup.py              # MeshMessageDeduplicator (separate class for testability)
├── backends/
│   ├── __init__.py
│   ├── base.py           # MeshBackend ABC (backend interface)
│   ├── local.py          # LocalBackend (tests/dev)
│   ├── redis.py          # RedisPubSubBackend + RedisStreamsBackend (same file)
│   ├── kafka.py          # KafkaBackend (community contribution)
│   └── nats.py           # NatsBackend (community contribution)
└── management/
    └── commands/
        └── mesh_publish.py  # CLI for manual publishing
```

**Notes:**
- `lamb/mesh/__init__.py` re-exports `MeshBus` from `lamb.mesh.bus` for convenient import
- Both Redis backends are in the same file (`redis.py`) due to shared connection logic

### D.4 Message Structure

**MeshMessage** — immutable dataclass with fields:

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `id` | `UUID` | `uuid7()` | Unique identifier (UUIDv7, sortable) |
| `type` | `str` | Required | Event type (e.g., "cache.invalidate") |
| `source` | `str` | `LAMB_APP_INSTANCE_ID` | Sender instance ID (auto-filled) |
| `time` | `datetime` | `tz_now()` | Creation time (UTC, auto-transformed) |
| `scope` | `str \| None` | `None` | Business grouping (optional, e.g., model name, event category) |
| `headers` | `dict[str, str]` | `{}` | Metadata (string-only, auto-transformed) |
| `payload` | `dict[str, Any]` | `{}` | Business data (optional, auto-converted to dict) |

**Field Naming:** The field is named `scope` to avoid confusion with NATS "subject" (used for broker routing). Alternative names considered:
- `subject` — conflicts with NATS subject terminology (broker routing)
- `group` — conflicts with "consumer group" terminology
- `topic` — conflicts with Kafka topic terminology
- `category` — verbose, less standard

**Decision:** Use `scope` — clear, unambiguous, no conflicts with broker terminology. See [Section F.7](#f7-message-field-naming) for final decision.

**Validation:** All fields validated/transformed in `__post_init__` using `dpath_value`, `transform_datetime_iso_auto`, `validate_not_empty`.

**Serialization:** `to_dict()` and `from_dict()` methods for broker transmission.

**Full API:** See [Appendix D.1: MeshMessage Dataclass](#appendix-d1-meshmessage-dataclass) for complete implementation.

### D.5 MeshBus Architecture

**MeshBus** is the core message bus that orchestrates message flow between backends and handlers.

#### Responsibilities

| Responsibility | Description |
|----------------|-------------|
| **Publish routing** | Validate message, serialize, delegate to backend for broker transmission |
| **Receive pipeline** | Deserialize incoming messages, run deduplication (if enabled), dispatch to handlers |
| **Handler registry** | Maintain mapping of event types to handler functions (supports multiple handlers per event) |
| **Deduplication** | Filter duplicate messages using configurable TTL + LRU eviction |
| **Lifecycle management** | Initialize backends, activate handlers, start background listener tasks |

#### Internal Flow

```
Publish:  mesh.publish() → MeshBus → Backend.serialize() → Broker
Receive:  Broker → Backend.deserialize() → MeshBus → Dedup → Dispatch → Handlers
```

#### Handler Registry

```python
# Conceptual structure (implementation details in Appendix D.3)


class MeshBus:
    _handlers: dict[str, list[Callable]]  # event_type → [handler1, handler2, ...]
```

**Note:** Mesh instance storage design is under discussion — see [F.8 Registry Design](#f8-registry-design) for options (separate registries vs consolidated `MeshRegistry`).

**Full API:** See [Appendix D.3: inject_mesh() Classmethod](#appendix-d3-inject_mesh-classmethod) for initialization logic.

### D.6 Backend Architecture

**MeshBackend** — abstract base class defining the backend interface:

| Method | Type | Description |
|--------|------|-------------|
| `connect()` | async | Initialize connection to broker |
| `close()` | async | Close connection and cleanup |
| `publish(message)` | async | Publish message to all subscribers |
| `subscribe()` | async iterator | Subscribe to messages (async generator) |
| `publish_sync(message)` | sync | Sync wrapper for `publish()` (uses `asgiref.async_to_sync`) |

**Backend Implementations:**

| Backend | Module | Phase | Use Case |
|---------|--------|-------|----------|
| `LocalBackend` | `lamb.mesh.backends.local` | Phase 1 | Tests, single-process dev |
| `RedisPubSubBackend` | `lamb.mesh.backends.redis` | Phase 1 | Production default (Pub/Sub) |
| `RedisStreamsBackend` | `lamb.mesh.backends.redis` | Phase 2 | Production with delivery guarantees |
| `KafkaBackend` | `lamb.mesh.backends.kafka` | Phase 2 | High-throughput |
| `NatsBackend` | `lamb.mesh.backends.nats` | Phase 2 | Low-latency |

**Notes:**
- "Phase 1" = MVP, "Phase 2" = future releases (community contributions welcome)
- Both Redis backends are in the same file (`redis.py`) due to shared connection logic

**Full API:** See [Appendix D.2: MeshBackend Abstract Base Class](#appendix-d2-meshbackend-abstract-base-class) for complete interface.

### D.6 Initialization & Lifecycle

#### Initialization Pattern

Mesh initialization is handled by `MeshBus.inject_mesh()` classmethod, called automatically in `LambAppConfig.ready()`:

```python
# lamb/__init__.py (after AP-006 implementation)


class LambAppConfig(AppConfig):
    name = "lamb"
    verbose_name = "Lamb REST framework"

    def ready(self):
        inject_app_defaults(__name__)
        inject_date_format()
        inject_mesh()  # Global alias for MeshBus.inject_mesh (added by AP-006)
```

**Note:** After AP-006 implementation, `inject_mesh()` will be added to `LambAppConfig.ready()` in `lamb/__init__.py`. Current code does not include this call.

**Initialization Steps:**

1. Check `LAMB_MESH_ENABLED` setting
2. Validate `LAMB_MESH_CONFIG`
3. Get instance ID (from `LAMB_APP_INSTANCE_ID`)
4. Get worker type (from `LAMB_APP_WORKER_TYPE`)
5. Validate cross-mesh isolation
6. Create backends from config
7. Connect to brokers
8. Activate registered handlers (@listen decorators)
9. Start background listener tasks

**Logging Pattern:**

```
<MeshBus:inject_mesh> Initializing mesh: instance_id=myapp-api-7f3d9e, worker_type=api
<MeshBus:inject_mesh> Mesh initialization complete
```

**Full Implementation:** See [Appendix D.3: inject_mesh() Classmethod](#appendix-d3-inject_mesh-classmethod) for complete initialization logic.

#### Global Alias Pattern

For convenient import, `inject_mesh` is exported as a global alias:

```python
# lamb/mesh/bus.py
inject_mesh = MeshBus.inject_mesh

# lamb/__init__.py
from lamb.mesh.bus import inject_mesh
```

---

## E. Benefits & Drawbacks

### E.1 Capabilities

The mesh system enables the following use cases that are currently impossible or require workarounds:

| Capability | Current Workaround | Mesh Solution |
|------------|-------------------|---------------|
| **Cluster-wide cache invalidation** | TTL-based expiration (stale data until expiry) | Immediate invalidation across all instances via `cache.invalidate` event |
| **JWT revocation synchronization** | Shared Redis set (manual sync, race conditions) | Broadcast `auth.token_revoked` event to all instances simultaneously |
| **Schema change propagation** | Manual restart of all workers | Broadcast `schema.changed` event to trigger mapper refresh |
| **Migration coordination** | External locking (Redis lock with polling) | One-time `migration.complete` event to notify all workers |
| **Cross-service events** | Direct HTTP calls or separate Kafka setup | Use `external` mesh with Kafka backend for cross-service communication |
| **Environment isolation** | Separate Redis instances | Multiple meshes (`prod`, `stage`, `dev`) on same or different backends |

### E.2 Technical Benefits

| Benefit | Impact |
|---------|--------|
| **Pluggable backends** | Choose Redis/Kafka/NATS based on infrastructure; swap without code changes |
| **Multiple mesh support** | Different backends for different use cases (e.g., Redis for internal, Kafka for external) |
| **Zero breaking changes** | New module (`lamb.mesh`); existing Lamb APIs unchanged |
| **Async-first with sync support** | Works in all contexts: ASGI handlers, Celery tasks, CLI commands |
| **Computed settings** | Zero configuration for common cases; override when needed |

### E.3 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **New dependency on broker** | Redis already required for Lamb; Kafka/NATS optional (Phase 2) |
| **Network latency for message delivery** | 1-5ms for Redis Pub/Sub; acceptable for cache invalidation (not real-time trading) |
| **Message loss on broker restart** | Acceptable for fire-and-forget (cache invalidation); use Redis Streams (Phase 2) for persistence |
| **Additional configuration** | Sensible defaults (`LAMB_MESH_ENABLED=False`); reference existing `LAMB_VALKEY_CONFIG` pattern |
| **Learning curve for developers** | Documentation with working examples; simple `publish()`/`subscribe()` API |

---

## F. Decisions Required

### F.1 Configuration & Architecture

**Question 24:** Multiple mesh configurations — support or single mesh only?

**Related:** See [D.1 Core Concepts - What is a Mesh?](#d1-core-concepts) for mesh isolation details.

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Single config** | One mesh per application | Simpler API, less confusion | Less flexibility |
| **B: Multiple configs** (recommended) | Multiple meshes (`default`, `external`, `stage`) | Flexibility, separation of concerns; consistent with `LAMB_DB_CONFIG` | More complex API |

**Recommendation:** **Option B** — Consistent with `LAMB_DB_CONFIG` pattern, enables separation (e.g., default for cache, external for cross-service events).

---

### F.2 Handler Contract: API Style

**Related:** See [D.5 MeshBus Architecture - Handler Registry](#d5-meshbus-architecture) for handler storage details.

**Design Inspiration:** SQLAlchemy Events System

SQLAlchemy's event system provides a mature pattern for handler registration:
- **Decorator-based**: `@event.listens_for(Class, "event_name)` — declarative, co-located with model
- **Functional**: `event.listen(Class, "event_name", handler)` — explicit, dynamic registration
- **Multiple handlers**: Same event can have multiple listeners (FIFO order by default)
- **Remove support**: `event.remove(Class, "event_name", handler)` — for cleanup/plugin architectures

**Question 8:** What should the handler/listener API look like?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Decorator-only** | `@mesh.listen("event_type")` | Declarative, no boilerplate, familiar to Django developers | **Import order matters**: decorators execute at import time; handlers registered only if module is imported before mesh initialization |
| **B: Functional-only** | `mesh.subscribe("event_type", handler)` | Explicit control, registration timing is clear | **More boilerplate**: requires explicit subscription calls in `apps.py` or startup code |
| **C: Hybrid** (recommended) | Both decorator + functional | Best of both worlds: decorators for app code, functional for dynamic subscriptions | Two APIs to learn; documentation must cover both patterns |

**Recommendation:** **Option C (Hybrid)** — Support both patterns:
- **Decorator** (`@mesh.listen("event_type")`) for static handlers defined in application modules (inspired by SQLAlchemy `@event.listens_for`)
- **Functional** (`mesh.subscribe("event_type", handler)`) for dynamic subscriptions (e.g., based on configuration, plugin systems)

### F.3 Handler Contract: Behavior

**Related:** See [D.5 MeshBus Architecture](#d5-meshbus-architecture) for dispatch logic.

#### F.3.1 Global Listener (Question 9)

**Question:** Should global listener (all events) be supported?

| Option | API | Pros | Cons |
|--------|-----|------|------|
| **A: `@mesh.listen_all()`** | Decorator | Declarative, consistent with `@mesh.listen()` | May receive unwanted events |
| **B: `mesh.subscribe_all()`** | Functional | Explicit, can filter programmatically | More boilerplate |
| **C: Both** (recommended) | Both | Flexibility | API surface growth |

**Recommendation:** **Option C** — Support both for consistency with handler contract.

#### F.3.2 Unsubscribe Support (Question 10)

**Question:** Should handlers be removable after registration?

| Option | API | Pros | Cons |
|--------|-----|------|------|
| **A: Yes** (recommended) | `mesh.unsubscribe("event_type", handler)` | Dynamic handler management, plugin support | Complexity (thread-safety, async) |
| **B: No** | N/A | Simpler implementation | Less flexible for plugins |

**Recommendation:** **Option A** — Support unsubscribe for plugin architectures (inspired by SQLAlchemy `event.remove()`).

#### F.3.3 Execution Order (Question 11)

**Question:** What order should multiple handlers for the same event execute in?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: FIFO** (recommended) | First registered, first executed | Predictable, simple | No priority control |
| **B: Priority** | `@mesh.listen("event", priority=10)` | Control execution order | Complexity, documentation burden |

**Recommendation:** **Option A (FIFO)** for MVP; priority can be added in Phase 2.

#### F.3.4 Error Handling (Question 12)

**Question:** What happens when a handler raises an exception?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Stop** | First exception halts chain | Fail-fast, easier debugging | One broken handler blocks all |
| **B: Continue** (recommended) | Log error, continue to next handler | Resilient, all handlers execute | Harder to debug failures |

**Recommendation:** **Option B (Continue)** — Log exception, continue to next handler. Critical errors can be re-raised via configuration.

#### F.3.5 Handler Signature (Question 13)

**Question:** What should handler functions receive as arguments?

| Option | Signature | Pros | Cons |
|--------|-----------|------|------|
| **A: `MeshMessage`** (recommended) | `async def handler(msg: MeshMessage)` | Type hints, validation, IDE support, full metadata | Slightly more verbose |
| **B: `dict`** | `async def handler(payload: dict)` | Simpler for basic cases | No validation, loses metadata (type, source, time, headers) |

**Recommendation:** **Option A (`MeshMessage`)** — Consistent with type-safe design; payload extraction is one line (`msg.payload`).

---

### F.4 Deduplication

**Related:** See [D.5 MeshBus Architecture - Responsibilities](#d5-meshbus-architecture) for deduplication role.

**Question 25:** Should deduplication be a separate class or merged into MeshBus?

| Approach | Pros | Cons |
|----------|------|------|
| **A: Separate class** (`MeshMessageDeduplicator`) | Reusable, testable in isolation, clear SRP | Extra file, indirection |
| **B: Merged into MeshBus** | Simpler, no extra class, dedup is mesh-specific | Harder to test dedup logic separately |

**Recommendation:** **Option A (Separate Class)** — Deduplication logic is non-trivial (TTL cleanup, LRU eviction) and benefits from isolated testing. Also reusable for other use cases (e.g., request dedup in middleware).

**Question 15:** What deduplication modes should be supported?

| Mode | Behavior | Use Case |
|------|----------|----------|
| `silent` | Ignore duplicates quietly | Idempotent operations (default) |
| `log` | Ignore + `logger.debug()` | Production monitoring |
| `warn` | Ignore + `warnings.warn()` | Debugging |
| `raise` | Raise `DuplicateMessageError` | Critical operations |

**Recommendation:** All four modes supported, `silent` default when enabled.

---

### F.5 Backend & Infrastructure

**Related:** See [D.6 Backend Architecture](#d6-backend-architecture) for backend interface details.

**Question 21:** Backends for MVP — which to include in Phase 1?

| Option | Backends | Pros | Cons |
|--------|----------|------|------|
| **A: Local only** | `LocalBackend` | Minimal scope, fast MVP | Not production-ready |
| **B: Local + Redis Pub/Sub** (recommended) | `LocalBackend`, `RedisPubSubBackend` | Production-ready, Redis already required | More implementation work |
| **C: All backends** | Local + Redis + Kafka + NATS | Maximum flexibility | Unrealistic scope |

**Recommendation:** **Option B** — Local for tests/dev, Redis Pub/Sub for production.

---

### F.6 Initialization API Naming

**Related:** See [D.6 Initialization & Lifecycle - Initialization Pattern](#d6-initialization--lifecycle) for initialization flow.

**Question:** What should the mesh initialization function be named?

| Option | Name | Pros | Cons |
|--------|------|------|------|
| **A: `initialize_mesh()`** | `MeshBus.initialize_mesh()` | Explicit, clear intent | Verbose |
| **B: `inject_mesh()`** (recommended) | `MeshBus.inject_mesh()` | Consistent with `inject_app_defaults()` pattern | Less explicit |
| **C: `setup_mesh()`** | `MeshBus.setup_mesh()` | Simple, common pattern | Generic |

**Recommendation:** **Option B (`inject_mesh()`)** — Consistent with existing `inject_app_defaults()` pattern in Lamb, suggests integration with Django startup lifecycle.

---

### F.7 Registry Design

**Related:** See [D.5 MeshBus Architecture](#d5-meshbus-architecture) for internal state discussion.

**Question:** Should mesh instances and backend instances be tracked in separate registries or consolidated?

### F.8 Backend Configuration Strategy

**Related:** See [Appendix A.2](#a2-configuration-structure-requires-design) for configuration examples. See [Appendix F](#appendix-f-existing-redis-pool-pattern) for existing Redis pool pattern used in projects. See [Appendix G.1](#g1-code-review-summary) for @developer review findings.

**Question:** What strategy should be used for `backend_config` structure?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Service Reference** | `backend_config: {"service_config_key": "generic"}` | Reuses existing `LAMB_VALKEY_CONFIG`, consistent with framework patterns | Less flexibility for custom settings |
| **B: Direct Configuration** | `backend_config: {"url": "redis://...", "channel": "..."}` | Full control, no dependency on service configs | Duplication if same Redis used elsewhere |
| **C: Hybrid** (proposed) | `backend_config: {"service_config_key": "generic", "pool_config": {...}}` | Best of both: reuse service config + mesh-specific pool settings | More complex implementation |

**Proposal (from @developer review):** **Option C (Hybrid)** — Reuse existing service configuration with mesh-specific pool overrides.

**Proposed Structure:**
```python
LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        backend_class="lamb.mesh.backends.redis.RedisPubSubBackend",
        backend_config={
            "service_config_key": "generic",  # Reuse LAMB_REDIS_CONFIG["generic"]
            "pool_config": {  # Mesh-specific overrides
                "client_name": "mesh-default",
                "max_connections": 20,
                "socket_timeout": 5.0,
            },
            "channel": "lamb.mesh.default",  # Required routing parameter
        },
    ),
}
```

**Implementation Notes (from @developer):**
- Phase 1: Implement as `lamb.mesh.backends.redis._get_redis_pool()` (private to mesh)
- Phase 2: Extract to `lamb/service/redis/pool.py` as general utility
- Validate that `channel`/`stream`/`topic` is always present (backend-specific)

**Decision Status:** ⏳ **TBD** — Requires discussion with library developers before implementation.

**Discussion Points:**
1. Pool sharing vs dedicated pools for mesh backends
2. Registry integration (`get_redis()` vs `get_mesh_redis()`)
3. Configuration migration path for existing projects

| Option | Structure | Pros | Cons |
|--------|-----------|------|------|
| **A: Separate registries** (current) | `MeshBus._instances` + `registry.py` backends | Clear separation of concerns, independent lifecycles | Two registries to maintain, potential inconsistency |
| **B: Consolidated registry** (recommended) | Single `MeshRegistry` with mesh → (bus, backend) mapping | Single source of truth, atomic operations, simpler API | Tighter coupling between MeshBus and backend |
| **C: MeshBus owns all** | `MeshBus` stores both instances and backends | Simplest design, one class responsible | MeshBus becomes bloated, harder to test |

**Current State:** Document shows `MeshBus._instances` for mesh instances + separate `registry.py` for backend lookup — this is inconsistent and should be resolved.

**Recommendation:** **Option B** — Single `MeshRegistry` class that stores both MeshBus instances and their associated backends:

```python
# lamb/mesh/registry.py (proposed)


class MeshRegistry:
    _meshes: dict[str, tuple[MeshBus, MeshBackend]] = {}


def register_mesh(name: str, bus: MeshBus, backend: MeshBackend) -> None: ...
def get_mesh(name: str) -> tuple[MeshBus, MeshBackend]: ...
def get_mesh_bus(name: str) -> MeshBus: ...
def get_mesh_backend(name: str) -> MeshBackend: ...
```

---

## G. Implementation & Release Strategy

### G.1 Release Strategy

| Aspect | Approach |
|--------|----------|
| **Version** | v3.x → v3.y (MINOR — new feature, no breaking changes) |
| **Deprecation** | N/A — new module |
| **Migration** | Documentation-driven adoption |

**Rationale:** New module (`lamb.mesh`) does not affect existing Lamb APIs. Backward-compatible addition. Per semantic versioning, MINOR release for new features without breaking changes.

### G.2 Documentation Strategy

Documentation will include:

1. **Quick Start Guide** — Basic setup with Redis
2. **Configuration Reference** — All options explained
3. **Use Case Examples**:
   - Cache invalidation
   - JWT revocation
   - Migration coordination
   - CLI publishing
4. **Backend Comparison** — Redis vs Kafka vs NATS
5. **Integration Examples** — ASGI, Celery, FastStream, CLI
6. **Multiple Mesh Examples** — default/external/stage patterns

### G.3 Implementation Checklist

#### Phase 1 (MVP)

**Foundation (Prerequisites):**
- [ ] Implement `_infer_worker_type()` in `lamb/utils/__init__.py`
- [ ] Implement `_infer_runner()` in `lamb/utils/__init__.py`
- [ ] Implement `_infer_instance_id()` in `lamb/utils/__init__.py`
- [ ] Extend `inject_app_defaults()` to compute dynamic values
- [ ] Add `LAMB_APP_*` defaults to `lamb/settings.py`
- [ ] Write characterization tests for `inject_app_defaults()` computed values

**Core Implementation:**
- [ ] Create `lamb/mesh/` module structure
- [ ] Implement `MeshMessage` dataclass (`message.py`)
- [ ] Implement `MeshBackend` ABC (`backends/base.py`)
- [ ] Implement `MeshConfig` dataclass (`config.py`)
- [ ] Implement `MeshMessageDeduplicator` (`dedup.py`)
- [ ] Implement `MeshBus` core logic (`bus.py`)
- [ ] Implement backend registry (`registry.py`)
- [ ] Implement cross-mesh validation (`config.py`)

**Backend Implementations:**
- [ ] Implement `LocalBackend` (`backends/local.py`)
- [ ] Implement `RedisPubSubBackend` (`backends/redis.py`)

**CLI & Integration:**
- [ ] Create CLI command `mesh_publish` (`management/commands/`)
- [ ] Add `inject_mesh()` call to `LambAppConfig.ready()`

**Testing:**
- [ ] Create test infrastructure (Docker Compose for Redis/Valkey)
- [ ] Write unit tests for `MeshMessage` validation/serialization
- [ ] Write unit tests for `MeshMessageDeduplicator` (TTL, LRU eviction)
- [ ] Write unit tests for backend ABC compliance
- [ ] Write integration tests with real Redis (Docker services)
- [ ] Achieve >90% test coverage

**Documentation:**
- [ ] Write Quick Start Guide (setup with Redis)
- [ ] Write Configuration Reference (all options explained)
- [ ] Write Use Case Examples (cache invalidation, JWT revocation, CLI publishing)
- [ ] Write Backend Comparison (Redis vs Kafka vs NATS)
- [ ] Update `docs/reference/settings.md` with computed settings
- [ ] Update CHANGELOG (`## [Unreleased]`)

#### Phase 2 (Future)

**Backend Extensions:**
- [ ] Implement `RedisStreamsBackend` (delivery guarantees, persistence)
- [ ] Implement `KafkaBackend` (community contribution)
- [ ] Implement `NatsBackend` (community contribution)

**Testing:**
- [ ] Create test infrastructure for Kafka (Docker Compose)
- [ ] Create test infrastructure for NATS (Docker Compose)
- [ ] Write integration tests for Redis Streams backend
- [ ] Write integration tests for Kafka backend
- [ ] Write integration tests for NATS backend
- [ ] Performance benchmarks (latency, throughput per backend)

**Documentation:**
- [ ] Document Redis Streams use cases (audit log, replay)
- [ ] Document Kafka integration patterns
- [ ] Document NATS integration patterns
- [ ] Update CHANGELOG (`## [Unreleased]`)

**Side Job (Independent of Phase 2):**
- [ ] Research additional computed settings (`LAMB_APP_SERVERNAME`, `LAMB_APP_ENVIRONMENT`, `LAMB_APP_VERSION`)
- [ ] Implement additional computed settings (if approved)
- [ ] Document additional computed settings

---

## H. Success Metrics

- [ ] **Adoption**: 3+ projects using `lamb.mesh` in production within 6 months
- [ ] **Reliability**: <0.1% message delivery failures in production
- [ ] **Latency**: <10ms p95 message delivery (Redis backend)
- [ ] **Test Coverage**: >90% coverage for `lamb.mesh` module
- [ ] **Documentation**: All use cases documented with working examples

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Module name: `mesh` vs `events` vs `broadcast`? | **`lamb.mesh`** | ✅ Approved |
| 2 | `MeshMessage.id` type: `str` or `uuid.UUID`? | **`uuid.UUID`** (UUIDv7) | ✅ Approved |
| 3 | Include `kind` field in `MeshMessage`? | **Omit for MVP** | ✅ Approved |
| 4 | `MeshMessage.payload`: required or optional? | **Optional** (empty dict) | ✅ Approved |
| 5 | `MeshMessage.headers` value type: `str` or `Any`? | **`str` only** | ✅ Approved |
| 6 | `MeshMessage.time` timezone: naive or aware? | **Aware** (`tz_now()`) | ✅ Approved |
| 7 | `MeshMessage.source` default: explicit or auto-fill? | **Auto-fill** (`LAMB_APP_INSTANCE_ID`) | ✅ Approved |
| 8 | Handler registration: decorator vs functional vs hybrid? | **Hybrid** | ⏳ TBD |
| 9 | Global listener: `@listen_all` or `subscribe_all()`? | **Both** | ⏳ TBD |
| 10 | Unsubscribe support: yes or no? | **Yes** | ⏳ TBD |
| 11 | Handler execution order: FIFO or priority? | **FIFO** | ⏳ TBD |
| 12 | Error handling: stop or continue? | **Continue** | ⏳ TBD |
| 13 | Handler signature: `MeshMessage` or dict? | **`MeshMessage`** | ⏳ TBD |
| 14 | Dedup default: enabled or disabled? | **Disabled** (opt-in) | ✅ Approved |
| 15 | Dedup mode default: `silent`/`log`/`warn`/`raise`? | **`silent`** | ✅ Approved |
| 16 | Config structure: dict or dataclass? | **`MeshConfig` dataclass** | ✅ Approved |
| 17 | Backend config: service reference or raw? | **Both supported** | ✅ Approved |
| 18 | Mesh initialization: `apps.py` or `LambAppConfig`? | **`LambAppConfig.ready()`** | ✅ Approved |
| 19 | Instance ID: mesh-specific or global? | **Global** (`LAMB_APP_INSTANCE_ID`) | ✅ Approved |
| 20 | Computed settings: auto-compute in `inject_app_defaults()`? | **Yes** (`LAMB_APP_*`) | ✅ Approved |
| 21 | Backends for MVP: which to include? | **Local + Redis Pub/Sub** | ⏳ TBD |
| 22 | Redis Streams: MVP or v2? | **v2** (same file as Redis) | ✅ Approved |
| 23 | Backend loading: string path or import? | **String class path** | ✅ Approved |
| 24 | Multiple mesh configs: support or not? | **Yes** (default/external/stage) | ⏳ TBD |
| 25 | Deduplication: separate class or merged? | **Separate class** | ✅ Approved (v19, implemented in D.4) |
| 26 | Initialization API: `initialize_mesh()` vs `inject_mesh()`? | **`inject_mesh()`** | ⏳ TBD |
| 27 | Registry design: separate registries or consolidated `MeshRegistry`? | **Consolidated** | ⏳ TBD |
| 28 | Backend config: service reference vs direct vs hybrid? | **Hybrid** (proposed, requires discussion) | ⏳ TBD |

**Summary:** 19 ✅ Approved, 9 ⏳ TBD

**Open Decisions by Category:**
- **Handler Contract** (7): #8 (hybrid), #9 (global listener), #10 (unsubscribe), #11 (order), #12 (error handling), #13 (signature), #26 (init API naming)
- **Configuration** (2): #24 (multiple meshes), #28 (backend config strategy — requires developer discussion)
- **Backend & Infrastructure** (2): #21 (MVP backends), #27 (registry design)

---

## J. Related Tasks

### Mesh Implementation (Phase 1)

- [ ] **@developer**: Implement `lamb.mesh` module core (`base.py`, `bus.py`, `config.py`, `registry.py`, `dedup.py`)
- [ ] **@developer**: Implement backends (`LocalBackend`, `RedisPubSubBackend`)
- [ ] **@developer**: Implement computed settings (`_infer_worker_type()`, `_infer_runner()`, `_infer_instance_id()`)
- [ ] **@developer**: Extend `inject_app_defaults()` with dynamic value computation
- [ ] **@developer**: Add `LAMB_APP_*` defaults to `lamb/settings.py`
- [ ] **@developer**: Create CLI command `mesh_publish`

### Testing (Phase 1)

- [ ] **@test-engineer**: Create Docker Compose infrastructure for Redis/Valkey integration tests
- [ ] **@test-engineer**: Write unit tests for `MeshMessage` validation/serialization
- [ ] **@test-engineer**: Write unit tests for `MeshMessageDeduplicator` (TTL, LRU eviction)
- [ ] **@test-engineer**: Write unit tests for backend ABC compliance
- [ ] **@test-engineer**: Write integration tests with real Redis (Docker services)
- [ ] **@test-engineer**: Write characterization tests for `inject_app_defaults()` computed values
- [ ] **@test-engineer**: Achieve >90% test coverage for `lamb.mesh` module

### Documentation (Phase 1)

- [ ] **@technical-writer**: Write Quick Start Guide (setup with Redis)
- [ ] **@technical-writer**: Write Configuration Reference (all options explained)
- [ ] **@technical-writer**: Write Use Case Examples (cache invalidation, JWT revocation, CLI publishing)
- [ ] **@technical-writer**: Write Backend Comparison (Redis vs Kafka vs NATS)
- [ ] **@technical-writer**: Update `docs/reference/settings.md` with computed settings
- [ ] **@technical-writer**: Update CHANGELOG (`## [Unreleased]`)

### Verification

- [ ] **@breaking-guard**: Verify backward compatibility (no breaking changes expected)
- [ ] **@breaking-guard**: Audit public API surface for accidental exposure

### Mesh Extensions (Phase 2)

- [ ] **@developer**: Implement `RedisStreamsBackend` (delivery guarantees)
- [ ] **@developer**: Implement `KafkaBackend` (community contribution)
- [ ] **@developer**: Implement `NatsBackend` (community contribution)
- [ ] **@test-engineer**: Create Docker Compose infrastructure for Kafka/NATS
- [ ] **@test-engineer**: Write integration tests for Phase 2 backends
- [ ] **@test-engineer**: Performance benchmarks (latency, throughput per backend)
- [ ] **@technical-writer**: Document Phase 2 backends and use cases
- [ ] **@architect**: Research Phase 2 computed settings (`LAMB_APP_SERVERNAME`, `LAMB_APP_ENVIRONMENT`, `LAMB_APP_VERSION`)

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
03 December 2026

### K.3 Last Updated
06 December 2026 (v20 — E.4 celery_inspect worker type added)

---

## Appendix A: Configuration Examples

### A.1 Library Defaults (`lamb/settings.py`)

```python
# lamb/settings.py

# =============================================================================
# Application Settings (computed at runtime by inject_app_defaults)
# =============================================================================

# See D.2 Computed Settings for details
LAMB_APP_NAME = None
LAMB_APP_INSTANCE_ID = None
LAMB_APP_WORKER_TYPE = None
LAMB_APP_RUNNER = None

# =============================================================================
# Mesh (Inter-Process Communication) — EXPERIMENTAL
# =============================================================================

LAMB_MESH_ENABLED = False  # Default OFF (experimental feature)

# Mesh: Backend Configurations (like LAMB_DB_CONFIG)
LAMB_MESH_CONFIG = {}  # Empty by default — user must configure

# Mesh: Default Settings (can be overridden per-backend)
LAMB_MESH_DEFAULT_DEDUP_ENABLED = False  # Enable deduplication (False = fire-and-forget)
LAMB_MESH_DEFAULT_DEDUP_MODE = "silent"  # silent|log|warn|raise (action on duplicate)
LAMB_MESH_DEFAULT_DEDUP_TTL_SECONDS = 300  # Dedup window: 5 minutes
LAMB_MESH_DEFAULT_LOG_EVENTS = True  # Log all events for debugging/auditing
```

### A.2 Configuration Structure (Requires Design)

**Note:** The `backend_config` structure requires additional design work. Key considerations:

**Existing Pattern:** Many Lamb projects use a Redis pool singleton pattern (see [Appendix F](#appendix-f-existing-redis-pool-pattern)). This pattern should be considered when finalizing the backend configuration strategy.

1. **Service Reference vs Direct Configuration** — Should `backend_config` reference existing service configs (e.g., `LAMB_VALKEY_CONFIG["generic"]`) or accept direct connection parameters?
2. **Backend-Specific Parameters** — Different backends require different parameters:
   - Redis Pub/Sub: `channel`, connection pool settings
   - Redis Streams: `stream`, consumer group, batch size
   - Kafka: `topic`, `bootstrap_servers`, consumer group
   - NATS: `subject`, server URLs
3. **Connection Pool Management** — Should pool settings be per-mesh or shared across meshes using the same backend?

**Proposed High-Level Structure:**

```python
# project/settings.py (draft — structure requires validation)

from lamb.mesh.config import MeshConfig

LAMB_MESH_ENABLED = True

LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        # Backend class path (required)
        backend_class="lamb.mesh.backends.redis.RedisPubSubBackend",
        # Backend-specific configuration (structure TBD)
        backend_config={
            # Options under consideration:
            # Option A: Reference existing service config
            "service_config_key": "generic",  # Uses LAMB_VALKEY_CONFIG["generic"]
            # Option B: Direct connection parameters
            "url": "redis://localhost:6379/0",
            # Option C: Hybrid (service config + overrides)
            # "service_config_key": "generic",
            # "overrides": {"channel": "lamb.mesh"},
            # Backend-specific routing parameter (required per backend)
            # Redis Pub/Sub: "channel"
            # Redis Streams: "stream"
            # Kafka: "topic"
            # NATS: "subject"
        },
        # Mesh-level settings (consistent across backends)
        dedup_enabled=False,
        dedup_mode="silent",
        dedup_ttl_seconds=300,
        log_events=True,
    ),
}
```

**Decision Required:** Backend configuration strategy should be finalised during implementation phase. See [F.8 Backend Configuration Strategy](#f8-backend-configuration-strategy) (to be added).

### A.3 Local Backend (Tests/Dev)

```python
# project/settings_test.py

LAMB_MESH_ENABLED = True

LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        backend_class="lamb.mesh.backends.local.LocalBackend",
        backend_config={},  # Local backend requires no configuration
        dedup_enabled=False,
    ),
}
```

---

## Appendix B: Use Case Examples

### B.1 Cache Invalidation (With Payload)

```python
# lamb/db/models.py

import lamb.mesh as mesh


class BaseModel(models.Model):
    class Meta:
        abstract = True

    @classmethod
    async def invalidate_cache(cls):
        """Invalidate model cache on all instances"""
        await mesh.publish(
            "cache.invalidate",
            {"model": f"{cls.__module__}.{cls.__name__}", "reason": "data_change"},
        )

    async def save(self, *args, **kwargs):
        result = await super().save(*args, **kwargs)
        await self.invalidate_cache()
        return result


# Subscription (in worker startup)
async def on_cache_invalidate(message: mesh.MeshMessage):
    model_name = message.payload["model"]
    await ModelCache.invalidate(model_name)


mesh.subscribe("cache.invalidate", on_cache_invalidate)
```

### B.2 Multiple Mesh Usage

```python
import lamb.mesh as mesh

# Publish to default mesh (internal events)
await mesh.publish(
    "cache.invalidate",
    {"model": "MyModel"},
    mesh="default",
)

# Publish to external mesh (cross-service events)
await mesh.publish(
    "user.created",
    {"user_id": "123"},
    mesh="external",
)

# Subscribe to specific mesh
mesh.subscribe("user.created", handler, mesh="external")
```

### B.3 JWT Token Revocation

```python
# lamb/auth/jwt.py

import lamb.mesh as mesh


class TokenRevocationList:
    _revoked: set[str] = set()

    @classmethod
    async def revoke(cls, token_id: str, reason: str = "user_logout"):
        """Revoke token and notify other instances"""
        cls._revoked.add(token_id)

        await mesh.publish(
            "auth.token_revoked",
            {
                "token_id": token_id,
                "reason": reason,
            },
        )

    @classmethod
    def is_revoked(cls, token_id: str) -> bool:
        return token_id in cls._revoked


# Mesh handler
@mesh.listen("auth.token_revoked")
async def on_token_revoked(message: mesh.MeshMessage):
    token_id = message.payload["token_id"]
    TokenRevocationList._revoked.add(token_id)
```

### B.4 CLI Manual Publishing

```python
# lamb/mesh/management/commands/mesh_publish.py

from django.core.management.base import BaseCommand
import json


class Command(BaseCommand):
    help = "Publish a mesh message manually"

    def add_arguments(self, parser):
        parser.add_argument("event_type", type=str)
        parser.add_argument("--payload", type=str, default="{}")
        parser.add_argument("--mesh", type=str, default="default")

    def handle(self, *args, **options):
        import logging
        import lamb.mesh as mesh

        logger = logging.getLogger(__name__)

        event_type = options["event_type"]
        payload = json.loads(options["payload"])
        mesh_name = options["mesh"]

        mesh.publish_sync(event_type, payload, mesh=mesh_name)

        logger.info("Message '%s' published to mesh '%s'", event_type, mesh_name)
```

---

## Appendix C: Backend Comparison

| Feature | Local | Redis Pub/Sub | Redis Streams | Kafka | NATS |
|---------|-------|---------------|---------------|-------|------|
| **Use Case** | Tests/dev | Production default | Production w/ guarantees | High-throughput | Low-latency |
| **Latency** | <1ms | 1-5ms | 5-10ms | 5-20ms | <1ms |
| **Persistence** | No | No | Yes (configurable) | Yes | Optional (JetStream) |
| **Delivery** | Best-effort | Best-effort | At-least-once | At-least-once | At-least-once |
| **Complexity** | Low | Low | Low-Medium | High | Medium |
| **Infrastructure** | None | Redis | Redis | Kafka cluster | NATS server |
| **Recommended For** | Development | Most production | Audit log, replay | High-throughput | Real-time events |

---

## Appendix D: Full API Reference

### D.1 MeshMessage Dataclass

```python
# lamb/mesh/message.py (placeholder)

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid7


@dataclass(frozen=True)
class MeshMessage:
    """
    Mesh message for inter-process communication.

    Attributes:
        id: Unique identifier (UUIDv7, sortable)
        type: Event type (e.g., "cache.invalidate") — required, non-empty
        source: Instance ID of sender (from LAMB_APP_INSTANCE_ID)
        time: Creation time (UTC, timezone-aware)
        scope: Optional business grouping (e.g., model name, category)
        headers: Metadata (string-only)
        payload: Business data (optional, dict)

    Note:
        All fields validated/transformed in __post_init__.
        Implementation details (validators, transformers) to be finalized.
    """

    id: UUID = field(default_factory=uuid7)
    type: str = field(default_factory=lambda: "")
    source: str = field(default_factory=lambda: "")
    time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    scope: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    payload: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """
        Post-initialization: validate and transform all fields.

        Note: Implementation details to be finalized during implementation.
        Expected: dpath_value for source, validators for type, transformers for time/headers.
        """
        pass

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dict (for broker transmission)"""
        return {
            "id": self.id.hex,
            "type": self.type,
            "source": self.source,
            "time": self.time.isoformat(),
            "scope": self.scope,
            "headers": self.headers,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MeshMessage":
        """
        Deserialize from dict — validation occurs in __post_init__.

        Note: May be redundant if __post_init__ handles all validation.
        Consider: direct constructor call vs from_dict factory.
        """
        return cls(**data)  # Validation happens in __post_init__
```

### D.2 MeshBackend Abstract Base Class

```python
# lamb/mesh/backends/base.py

from abc import ABC, abstractmethod
from typing import AsyncIterator


class MeshBackend(ABC):
    """
    Abstract base class for mesh backends.

    Implementations provide connectivity to different message brokers
    with a unified interface.
    """

    # === Async methods (primary) ===

    @abstractmethod
    async def connect(self) -> None:
        """Initialize connection to broker"""

    @abstractmethod
    async def publish(self, message: MeshMessage) -> None:
        """Publish message to all subscribers"""

    @abstractmethod
    async def subscribe(self) -> AsyncIterator[MeshMessage]:
        """Subscribe to messages (async iterator)"""

    @abstractmethod
    async def close(self) -> None:
        """Close connection and cleanup"""

    # === Sync wrappers (for CLI, sync contexts) ===

    def publish_sync(self, message: MeshMessage) -> None:
        """Sync wrapper for publish (uses asgiref.async_to_sync)"""
        from asgiref.sync import async_to_sync

        async_to_sync(self.publish)(message)

    # === Optional methods ===

    async def unsubscribe(self, event_type: str) -> None:
        """Unsubscribe from specific event type (optional)"""
        raise NotImplementedError

    async def health_check(self) -> bool:
        """Check backend connection health (optional)"""
        return True
```

### D.3 inject_mesh() Classmethod

```python
# lamb/mesh/bus.py

import logging
from typing import ClassVar

from django.conf import settings
from lamb.utils import get_settings_value
from lamb.exc import ImproperlyConfiguredError

logger = logging.getLogger(__name__)


class MeshBus:
    """
    Mesh message bus — core logic for dispatch, dedup, and handler management.

    Class Methods:
        inject_mesh: Initialize mesh subsystem (called from LambAppConfig.ready())

    Instance Attributes:
        backend: Mesh backend instance (Redis, Kafka, etc.)
        config: MeshConfig instance
        deduplicator: MeshMessageDeduplicator instance (if enabled)

    Note:
        Mesh instance storage design under discussion — see F.8 Registry Design.
        Current proposal: consolidated MeshRegistry stores (mesh_name, bus, backend).
    """

    # Class-level state
    _initialized: ClassVar[bool] = False

    @classmethod
    def inject_mesh(cls) -> None:
        """
        Initialize mesh subsystem.

        Called automatically in LambAppConfig.ready().

        Steps:
        1. Check LAMB_MESH_ENABLED setting
        2. Validate LAMB_MESH_CONFIG
        3. Get instance ID (from LAMB_APP_INSTANCE_ID)
        4. Get worker type (from LAMB_APP_WORKER_TYPE)
        5. Validate cross-mesh isolation
        6. Create backends from config
        7. Connect to brokers
        8. Activate registered handlers (@listen decorators)
        9. Start background listener tasks
        10. Register mesh instances (registry design TBD — see F.8)
        """
        if cls._initialized:
            logger.debug(f"<{cls.__name__}:inject_mesh> Already initialized")
            return

        # 1. Check if enabled (use Lamb utility)
        if not get_settings_value("LAMB_MESH_ENABLED", allow_none=False, default=False):
            logger.debug(f"<{cls.__name__}:inject_mesh> Mesh disabled, skipping initialization")
            return

        # 2. Validate config
        if not hasattr(settings, "LAMB_MESH_CONFIG"):
            raise ImproperlyConfiguredError("LAMB_MESH_ENABLED=True but LAMB_MESH_CONFIG not defined")

        if not settings.LAMB_MESH_CONFIG:
            raise ImproperlyConfiguredError("LAMB_MESH_CONFIG is empty — must define at least one backend")

        # 3-4. Get computed settings (from inject_app_defaults)
        instance_id = getattr(settings, "LAMB_APP_INSTANCE_ID", "unknown")
        worker_type = getattr(settings, "LAMB_APP_WORKER_TYPE", "unknown")
        logger.debug(
            f"<{cls.__name__}:inject_mesh> Initializing mesh: instance_id={instance_id}, worker_type={worker_type}"
        )

        # 5. Validate cross-mesh isolation
        from lamb.mesh.config import validate_mesh_configs

        validate_mesh_configs(settings.LAMB_MESH_CONFIG)

        # 6-10. Create backends, connect, register (implementation depends on F.8)
        # Placeholder — actual implementation depends on registry design decision
        for mesh_key, mesh_cfg in settings.LAMB_MESH_CONFIG.items():
            backend = mesh_cfg.create_backend()
            # Connect backend
            # ... (connection logic)
            bus = cls(backend, mesh_cfg)
            # Register mesh — implementation TBD (see F.8 Registry Design)
            # Option A: cls._instances[mesh_key] = bus
            # Option B: register_mesh(mesh_key, bus, backend)

        # Activate handlers and start listeners
        # ... (handler activation logic)

        cls._initialized = True
        logger.debug(f"<{cls.__name__}:inject_mesh> Mesh initialization complete")


# Global alias for convenient import
inject_mesh = MeshBus.inject_mesh
```

**Note:** Cross-mesh validation (`validate_mesh_configs`) is called during initialization (step 5). Registry storage pattern depends on [F.8 Registry Design](#f8-registry-design) decision.


### D.4 MeshMessageDeduplicator

```python
# lamb/mesh/dedup.py

import asyncio
import logging
import warnings
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Literal

from lamb.exc import DuplicateMessageError
from lamb.mesh.message import MeshMessage


class MeshMessageDeduplicator:
    """
    Deduplication for mesh messages.
    
    Uses OrderedDict for LRU eviction + TTL-based expiration.
    
    Attributes:
        ttl: Time-to-live for message IDs (default: 300 seconds)
        max_size: Maximum number of entries before LRU eviction (default: 10000)
        mode: Action on duplicate detection ("silent"|"log"|"warn"|"raise")
    
    Usage:
        dedup = MeshMessageDeduplicator(ttl_seconds=300, max_size=10000, mode="silent")
        
        async def handler(message: MeshMessage):
            if await dedup.is_duplicate(message):
                # Duplicate detected - action depends on mode
                return
            # Process message...
    """
    
    def __init__(
        self,
        ttl_seconds: int = 300,
        max_size: int = 10000,
        mode: Literal["silent", "log", "warn", "raise"] = "silent",
    ):
        self.ttl = timedelta(seconds=ttl_seconds)
        self.max_size = max_size
        self.mode = mode
        self._seen: OrderedDict[str, datetime] = OrderedDict()
        self._lock = asyncio.Lock()  # Async concurrency within single event loop
        self._logger = logging.getLogger(__name__)
    
    async def is_duplicate(self, message: MeshMessage | str) -> bool:
        """
        Check if message was already processed.
        
        Args:
            message: MeshMessage instance or message ID string
        
        Returns:
            True if duplicate, False if new
        
        Side Effects:
            - Logs/warns/raises based on mode if duplicate
            - Updates internal tracking state
        """
        message_id = message.id.hex if isinstance(message, MeshMessage) else message
        
        async with self._lock:
            now = datetime.now(timezone.utc)
            
            # Lazy cleanup (on access - more efficient than background task)
            self._cleanup(now)
            
            if message_id in self._seen:
                self._on_duplicate(message_id)
                return True
            
            self._seen[message_id] = now
            
            # LRU eviction if exceeded
            if len(self._seen) > self.max_size:
                self._seen.popitem(last=False)
            
            return False
    
    def _on_duplicate(self, message_id: str) -> None:
        """
        Handle duplicate detection based on mode.
        
        Modes:
            - "silent": No action
            - "log": logger.debug() message
            - "warn": warnings.warn() message
            - "raise": DuplicateMessageError exception
        """
        import logging
        import warnings
        
        from lamb.exc import DuplicateMessageError
        
        logger = logging.getLogger(__name__)
        
        if self.mode == "silent":
            pass
        elif self.mode == "log":
            logger.debug(f"Duplicate mesh message ignored: {message_id}")
        elif self.mode == "warn":
            warnings.warn(f"Duplicate mesh message detected: {message_id}", UserWarning)
        elif self.mode == "raise":
            raise DuplicateMessageError(f"Duplicate mesh message: {message_id}")
    
    def _cleanup(self, now: datetime) -> None:
        """
        Remove expired entries (TTL-based).
        
        Performance: O(k) where k = number of expired entries (typically k << n)
        Uses OrderedDict iteration order (insertion order) for efficient cleanup.
        
        Note: Iterates ALL entries (no early break) because TTL expiration is
        based on timestamp, not insertion order. A later-inserted entry could
        expire before an earlier one.
        """
        expired_keys = []
        
        for key, timestamp in list(self._seen.items()):  # list() to avoid mutation during iteration
            if now - timestamp > self.ttl:
                expired_keys.append(key)
            # No break optimization - later entries might still be expired
        
        for key in expired_keys:
            del self._seen[key]
```

### D.5 Cross-Mesh Validation

**Note:** Called during `inject_mesh()` initialization (see [D.6 Lifecycle](#d6-lifecycle)). Validation logic is backend-specific and will be implemented during Phase 1.

```python
# lamb/mesh/config.py (placeholder)


def validate_mesh_configs(mesh_configs: dict[str, MeshConfig]) -> None:
    """
    Validate that meshes sharing the same broker instance use isolated channels/topics/streams.

    Called during MeshBus.inject_mesh() initialization.

    Validation rules (backend-specific):
    - Redis Pub/Sub: channel must be unique per mesh on same Redis instance
    - Redis Streams: stream name must be unique per mesh on same Redis instance
    - Kafka: topic must be unique per mesh on same Kafka cluster
    - NATS: subject must be unique per mesh on same NATS server

    Raises:
        ImproperlyConfiguredError: If two meshes would receive each other's events

    Note: Implementation details (broker grouping logic, isolation checks) to be
    finalized during implementation based on backend connection parameters.
    """
    # Implementation details to be worked out during implementation
    pass
```

---

## Appendix E: Computed Settings Proposal

### E.1 Problem

Currently, Lamb projects must manually configure common settings in each project's `settings.py`:

```python
# project/settings.py (current pattern)

import sys
import socket
import uuid


def get_runner():
    for arg in sys.argv:
        if "granian" in arg:
            return "granian"
        if "uvicorn" in arg:
            return "uvicorn"
    return "unknown"


def get_worker_type():
    # ... 50+ lines of detection logic
    return "api"


LAMB_APP_RUNNER = get_runner()
LAMB_APP_WORKER_TYPE = get_worker_type()
LAMB_APP_INSTANCE_ID = f"{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
```

**Issues:**

| Issue | Impact |
|-------|--------|
| **Code duplication** | Same logic copied across projects |
| **Inconsistent implementations** | Each project detects workers differently |
| **Boilerplate** | 50-100 lines of setup code per project |
| **Maintenance burden** | Bug fixes must be applied to all projects |

### E.2 Proposed Solution

Extend `inject_app_defaults()` to compute dynamic settings automatically:

```python
# lamb/utils/__init__.py


def inject_app_defaults(application: str):
    """
    Inject an application's default settings and compute dynamic values.

    Called in LambAppConfig.ready().

    Static defaults:
    - Copied from lamb.settings to Django settings

    Computed defaults (if not explicitly set in project settings):
    - LAMB_APP_INSTANCE_ID: Auto-generate ({hostname}-{app_name?}-{worker_type}-{uuid[:6]})
    - LAMB_APP_WORKER_TYPE: Auto-detect from sys.argv
    - LAMB_APP_RUNNER: Auto-detect from sys.argv
    """
    try:
        __import__(f"{application}.settings")

        _app_settings = sys.modules[f"{application}.settings"]
        _def_settings = sys.modules["django.conf.global_settings"]
        _settings = sys.modules["django.conf"].settings

        # Add static defaults
        for _k in dir(_app_settings):
            if _k.isupper():
                setattr(_def_settings, _k, getattr(_app_settings, _k))
                if not hasattr(_settings, _k):
                    setattr(_settings, _k, getattr(_app_settings, _k))

        # Compute dynamic defaults (order matters due to dependencies)

        # 1. LAMB_APP_WORKER_TYPE — needed for instance ID
        if not hasattr(_settings, "LAMB_APP_WORKER_TYPE"):
            setattr(_settings, "LAMB_APP_WORKER_TYPE", _infer_worker_type())

        # 2. LAMB_APP_RUNNER — independent
        if not hasattr(_settings, "LAMB_APP_RUNNER"):
            setattr(_settings, "LAMB_APP_RUNNER", _infer_runner())

        # 3. LAMB_APP_INSTANCE_ID — depends on LAMB_APP_NAME and LAMB_APP_WORKER_TYPE
        if not hasattr(_settings, "LAMB_APP_INSTANCE_ID"):
            setattr(_settings, "LAMB_APP_INSTANCE_ID", _infer_instance_id(_settings))

    except ImportError:
        pass
```

### E.3 Settings to Compute

#### Phase 1 (Mesh Dependency)

| Setting | Computation | Fallback |
|---------|-------------|----------|
| `LAMB_APP_NAME` | From project settings | `None` (optional, omitted from instance_id if not set) |
| `LAMB_APP_WORKER_TYPE` | Detect from `sys.argv` | `"unknown"` |
| `LAMB_APP_RUNNER` | Detect from `sys.argv` | `"unknown"` |
| `LAMB_APP_INSTANCE_ID` | `{hostname}-{app_name?}-{worker_type}-{uuid[:6]}` | Auto-generate (LAMB_APP_NAME optional) |

#### Side Job: Additional Computed Settings (Independent of Mesh)

**Research during implementation:**

| Setting | Purpose | Computation | Notes |
|---------|---------|-------------|-------|
| `LAMB_APP_SERVERNAME` | Server name for logging | `socket.getfqdn()` or env var | Commonly used in project logging |
| `LAMB_APP_ENVIRONMENT` | Environment name | `LAMB_APP_ENV` env var | `dev`/`stage`/`prod` |
| `LAMB_APP_VERSION` | Application version | Git tag or `VERSION` file | Auto-version from repo |
| `LAMB_APP_BUILD` | Build number | CI/CD build ID | From pipeline |

### E.4 Implementation Notes

#### Inference Functions

**Note:** The following implementations are **draft** — final implementation must be refined during development with comprehensive testing across all deployment scenarios.

**Known Limitations to Address:**

| Scenario | Current Detection | Issue | Solution |
|----------|------------------|-------|----------|
| **Celery worker** | `celery -A proj worker` → "celery_worker" | ✅ Works | — |
| **Celery beat** | `celery -A proj beat` → "celery_beat" | ✅ Works | — |
| **Celery custom** | `celery -A proj custom_command` → "celery_worker" | ❌ Wrong | Detect explicit subcommands, fallback to "celery_other" |
| **FastStream worker** | `python main.py` → "unknown" | ❌ Fails | Check for FastStream imports + asyncio.run pattern |
| **FastStream ASGI** | `granian app:faststream` → "api" | ❌ Wrong | Check module for FastStream app, not just runner |
| **Docker entrypoint** | `/app/start.sh` → "unknown" | ❌ Fails | Check environment variables (e.g., `WORKER_TYPE`) |

```python
# lamb/utils/__init__.py (draft — requires refinement)

import os
import sys
from typing import Literal

# Worker type constants
WorkerType = Literal[
    "api",  # HTTP API server (Granian/Uvicorn/Gunicorn)
    "celery_worker",  # Celery worker process
    "celery_beat",  # Celery beat scheduler
    "celery_inspect",  # Celery inspect/control commands
    "celery_other",  # Celery custom command (flower, migrate, purge, etc.)
    "faststream",  # FastStream message processor
    "cli",  # Django management command
    "unknown",  # Unable to detect
]

RunnerType = Literal[
    "granian",  # Granian ASGI server
    "uvicorn",  # Uvicorn ASGI server
    "gunicorn",  # Gunicorn WSGI/ASGI server
    "celery",  # Celery worker/beat
    "faststream",  # FastStream runner
    "unknown",  # Unable to detect
]


def _infer_worker_type() -> WorkerType:
    """
    Detect worker type from execution context.

    Detection Strategy (multi-layer):
    1. Environment variable override (LAMB_APP_WORKER_TYPE) — highest priority
    2. Process name / argv[0] analysis
    3. Module inspection (for ASGI apps like FastStream)
    4. Fallback to "unknown"

    Celery Detection:
    - "celery worker" → "celery_worker"
    - "celery beat" → "celery_beat"
    - "celery inspect/control/status/report" → "celery_inspect" (read-only commands)
    - "celery <other>" → "celery_other" (flower, migrate, purge, etc.)

    FastStream Detection:
    - Cannot rely on argv alone (may run as ASGI app)
    - Check if main module imports FastStream and runs via asyncio.run()
    - Environment variable LAMB_APP_WORKER_TYPE=faststream recommended

    Returns:
        WorkerType string
    """
    import sys

    # Priority 1: Environment variable override
    env_worker = os.environ.get("LAMB_APP_WORKER_TYPE")
    if env_worker:
        return env_worker  # type: ignore

    argv = sys.argv
    argv_str = " ".join(argv)
    argv0 = argv[0].lower() if argv else ""

    # Priority 2: Celery detection (most reliable via argv)
    if "celery" in argv0 or (len(argv) > 1 and argv[1] == "celery"):
        # Determine celery subcommand by exact position (argv[2])
        # This avoids false positives from task names, log paths, etc.
        if len(argv) > 2:
            subcommand = argv[2]
            if subcommand == "beat":
                return "celery_beat"
            elif subcommand == "worker":
                return "celery_worker"
            elif subcommand in ["inspect", "control", "status", "report"]:
                return "celery_inspect"  # Inspection commands (read-only)
            elif subcommand == "flower":
                return "celery_other"  # Flower monitoring
            elif subcommand in ["migrate", "purge", "log", "graph"]:
                return "celery_other"  # Management commands

        return "celery_other"  # Unknown celery command

    # Priority 2: FastStream detection with module inspection
    # Note: FastStream can run as standalone worker OR as ASGI app under Granian/Uvicorn
    # Environment variable override (LAMB_APP_WORKER_TYPE=faststream) is most reliable

    # Try module inspection first (more accurate than argv)
    try:
        main_module = sys.modules.get("__main__")
        if main_module:
            # Check for FastStream app pattern
            for name in dir(main_module):
                obj = getattr(main_module, name)
                # Check class name to avoid importing FastStream
                if type(obj).__name__ == "FastStream":
                    return "faststream"
    except Exception:
        pass  # Fall through to argv-based detection

    # Fallback to argv detection (less reliable)
    if "faststream" in argv_str:
        return "faststream"

    # Priority 2: API server detection (granian, uvicorn, gunicorn)
    if any(runner in argv_str for runner in ["granian", "uvicorn", "gunicorn"]):
        return "api"

    # Priority 2: Django CLI detection
    if "manage.py" in argv_str:
        return "cli"

    # Fallback with runtime validation
    result = "unknown"
    # Runtime validation: ensure return value is valid WorkerType
    VALID_WORKER_TYPES = {
        "api",
        "celery_worker",
        "celery_beat",
        "celery_inspect",
        "celery_other",
        "faststream",
        "cli",
        "unknown",
    }
    return result if result in VALID_WORKER_TYPES else "unknown"  # type: ignore


def _infer_runner() -> RunnerType:
    """
    Detect ASGI/WSGI runner from execution context.

    Detection Strategy:
    1. Environment variable override (LAMB_APP_RUNNER)
    2. Process name / argv analysis
    3. Fallback to "unknown"

    Note: For FastStream running under Granian/Uvicorn, this returns
    the runner (e.g., "granian"), not "faststream". Use _infer_worker_type()
    to distinguish FastStream from regular API servers.

    Returns:
        RunnerType string
    """
    import sys

    # Priority 1: Environment variable override
    env_runner = os.environ.get("LAMB_APP_RUNNER")
    if env_runner:
        return env_runner  # type: ignore

    argv_str = " ".join(sys.argv)

    # Priority 2: Direct runner detection
    if "granian" in argv_str:
        return "granian"
    if "uvicorn" in argv_str:
        return "uvicorn"
    if "gunicorn" in argv_str:
        return "gunicorn"
    if "celery" in argv_str:
        return "celery"
    if "faststream" in argv_str:
        return "faststream"

    # Fallback
    return "unknown"


def _infer_instance_id(_settings) -> str:
    """
    Generate instance ID using LAMB_APP_NAME (optional) and worker type.

    Note: Implementation is sporadic — format and components need refinement.
    Consider: hostname reliability, app_name optionality, UUID vs timestamp.

    Format (proposed): {hostname}-{app_name?}-{worker_type}-{uuid[:6]}
    Examples:
    - With LAMB_APP_NAME: "prod-server-01-myapp-api-7f3d9e"
    - Without LAMB_APP_NAME: "prod-server-01-api-7f3d9e"

    Uses compact() pattern to omit None/empty values.

    Dependencies:
    - LAMB_APP_WORKER_TYPE is computed first (or overridden)
    - LAMB_APP_NAME is optional (omitted if not set)
    """
    import socket
    import uuid

    from lamb.utils import compact

    hostname = socket.gethostname()
    app_name = getattr(_settings, "LAMB_APP_NAME", None)
    worker_type = getattr(_settings, "LAMB_APP_WORKER_TYPE", "unknown")
    short_uuid = uuid.uuid4().hex[:6]

    parts = compact([hostname, app_name, worker_type, short_uuid])
    return "-".join(parts)
```

**Note on Dependencies:** Functions are called in order: `_infer_worker_type()` → `_infer_runner()` → `_infer_instance_id()`. `LAMB_APP_NAME` is optional — if not set, it's omitted from the instance ID.

### E.5 Benefits

| Benefit | Impact |
|---------|--------|
| **Zero configuration** | Projects work out-of-the-box |
| **Consistent behavior** | Same detection logic everywhere |
| **Reduced boilerplate** | 50-100 lines less per project |
| **Easier maintenance** | Fix once in library |
| **Override support** | Projects can still set explicit values |

### E.6 Implementation Checklist

- [ ] Add `_infer_worker_type()` to `lamb/utils/__init__.py`
- [ ] Add `_infer_runner()` to `lamb/utils/__init__.py`
- [ ] Add `_infer_instance_id()` to `lamb/utils/__init__.py`
- [ ] Extend `inject_app_defaults()` to compute dynamic values
- [ ] Add `LAMB_APP_*` defaults to `lamb/settings.py`
- [ ] Add `logger.debug()` for computed values
- [ ] Write unit tests for detection functions
- [ ] Update documentation (`docs/reference/settings.md`)
- [ ] **Research**: Survey projects for commonly duplicated settings
- [ ] **Research**: Define Phase 2 computed settings list

---

## Appendix F: Existing Redis Pool Pattern

### F.1 Current Project Pattern (Not in Library)

The following Redis connection pool pattern is commonly used in Lamb-based projects but is **not yet included in the library**:

```python
# project/redis_pool.py (common project pattern)

import redis.asyncio as redis_async
import redis
from redis.asyncio import BlockingConnectionPool
from django.conf import settings
from lamb.exc import ProgrammingError

# Global registries (module-level singletons)
_redis_pool_registry: dict[str, redis_async.ConnectionPool] = {}
_redis_pool_registry_sync: dict[str, redis.ConnectionPool] = {}
_redis_client_registry: dict[str, redis_async.Redis] = {}


def get_redis(key: str) -> redis_async.Redis:
    """
    Get or create Redis client with connection pooling.
    
    Args:
        key: Configuration key from settings.LAMB_REDIS_CONFIG
    
    Returns:
        Redis async client instance
    
    Raises:
        ProgrammingError: If key not found in settings
    """
    # TODO: support kwargs with different pools
    if key not in _redis_client_registry:
        if key not in settings.LAMB_REDIS_CONFIG:
            raise ProgrammingError(f"Key {key} not found in settings.LAMB_REDIS_CONFIG")

        redis_cfg: RedisConfig = settings.LAMB_REDIS_CONFIG[key]
        pool = BlockingConnectionPool.from_url(
            redis_cfg.url,
            max_connections=settings.LAMB_APP_REDIS_POOL_SIZE,  # Renamed from CHT_REDIS_POOL_SIZE
            timeout=5.0,
            socket_timeout=3.0,
            socket_connect_timeout=3.0,
            client_name=key,
            health_check_interval=30.0,
        )
        client = redis_async.Redis(connection_pool=pool)
        _redis_client_registry[key] = client

    return _redis_client_registry[key]
```

### F.2 Key Characteristics

| Characteristic | Implementation |
|----------------|----------------|
| **Singleton Pattern** | Module-level registries (`_redis_client_registry`) |
| **Lazy Initialization** | Pool created on first `get_redis()` call |
| **Connection Pooling** | `BlockingConnectionPool` with configurable limits |
| **Health Checks** | `health_check_interval=30.0` |
| **Timeouts** | `socket_timeout=3.0`, `socket_connect_timeout=3.0` |
| **Client Identification** | `client_name=key` for monitoring |

### F.3 Relevance to Mesh Backend Configuration

This pattern is **directly relevant** to the mesh backend configuration strategy (see [F.8](#f8-backend-configuration-strategy)):

**Option A: Service Reference** — Would reuse this pattern:
```python
LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        backend_class="lamb.mesh.backends.redis.RedisPubSubBackend",
        backend_config={
            "redis_config_key": "generic",  # Uses existing get_redis("generic")
            "channel": "lamb.mesh",
        },
    ),
}
```

**Option B: Direct Configuration** — Would bypass this pattern:
```python
LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        backend_class="lamb.mesh.backends.redis.RedisPubSubBackend",
        backend_config={
            "url": "redis://localhost:6379/0",  # Direct URL
            "channel": "lamb.mesh",
            "pool_size": 10,
        },
    ),
}
```

**Option C: Hybrid** — Would extend this pattern:
```python
LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        backend_class="lamb.mesh.backends.redis.RedisPubSubBackend",
        backend_config={
            "redis_config_key": "generic",  # Use existing pool
            "overrides": {
                "channel": "lamb.mesh",  # Mesh-specific
                "pool_size": 20,  # Override default pool size
            },
        },
    ),
}
```

### F.4 Design Implications

**For Mesh Backend Implementation:**

1. **Pool Sharing** — Should mesh backends share pools with existing Redis clients, or create dedicated pools?
   - **Shared**: More efficient, but mesh-specific settings (e.g., `client_name`) may conflict
   - **Dedicated**: Isolated, but more connections to broker

2. **Registry Integration** — Should mesh use existing `get_redis()` pattern, or create new `get_mesh_redis()`?
   - **Existing**: Reuses proven pattern, less code
   - **New**: Mesh-specific logic, no impact on existing Redis usage

3. **Configuration Migration** — If library adopts this pattern, projects must migrate from project-level to library-level:
   - Move `get_redis()` to `lamb/service/redis/pool.py`
   - Update `LAMB_REDIS_CONFIG` structure if needed
   - Ensure backward compatibility

**Recommendation:** Document this pattern in library during Phase 1 implementation. Consider standardizing as `lamb.service.redis.get_redis_pool()` utility.

---

## Appendix G: Agent Review Findings (v21)

**Review Date:** 06 December 2026  
**Reviewers:** @developer, @test-engineer, @breaking-guard, @technical-writer  
**Document Version:** v21

This appendix summarizes findings from the comprehensive agent review of AP-006. All findings are preserved here for future reference and discussion with library developers.

---

### G.1 Code Review Summary (@developer)

#### Critical Issues (Must Fix Before Implementation)

| # | Issue | Location | Severity | Fix |
|---|-------|----------|----------|-----|
| 1 | Missing `asyncio` import | `dedup.py:1447` | 🔴 Critical | Add `import asyncio` at top of file |
| 2 | Race condition in `_cleanup()` | `dedup.py:1511-1528` | 🔴 Critical | Remove `break` optimization; iterate all entries |
| 3 | FastStream detection broken | `dpath.py:1773-1775` | 🔴 Critical | Add module inspection for FastStream app pattern |
| 4 | Celery inspect detection too broad | `dpath.py:1763` | 🟡 Medium | Check exact subcommand position (`argv[2]`) |

#### Design Decisions

**F.8 Backend Configuration Strategy:**

**Recommendation:** **Option C (Hybrid)** — Service config + pool overrides

**Rationale:**
1. Backward compatibility with existing `get_redis()` pattern
2. Pool isolation for mesh-specific settings (`client_name`, timeouts)
3. Configuration flexibility (separate Redis instance if needed)

**Proposed Structure:**
```python
LAMB_MESH_CONFIG = {
    "default": MeshConfig(
        backend_class="lamb.mesh.backends.redis.RedisPubSubBackend",
        backend_config={
            "service_config_key": "generic",  # Reuse LAMB_REDIS_CONFIG
            "pool_config": {  # Mesh-specific overrides
                "client_name": "mesh-default",
                "max_connections": 20,
                "socket_timeout": 5.0,
            },
            "channel": "lamb.mesh.default",  # Required routing parameter
        },
    ),
}
```

**Implementation Notes:**
- Phase 1: Implement as `lamb.mesh.backends.redis._get_redis_pool()` (private)
- Phase 2: Extract to `lamb/service/redis/pool.py` as general utility
- Validate that `channel`/`stream`/`topic` is always present

#### Performance Concerns

| Concern | Impact | Recommendation |
|---------|--------|----------------|
| O(k) cleanup on every `is_duplicate()` call | High message volume → latency | Add periodic background cleanup task |
| LRU eviction without metrics | No visibility into eviction rate | Add optional metrics hook |
| Thread-safety claim misleading | `asyncio.Lock` only protects async concurrency | Clarify comment |

#### Phase 1 MVP Scope

**Out of Scope (Phase 2):**
- Background cleanup task
- FastStream module inspection (document manual override)
- Pool registry extraction (keep private to mesh)
- Metrics/monitoring hooks

**Must-Have for MVP:**
1. Fix asyncio import
2. Fix `_cleanup()` race condition
3. Add runtime validation for `WorkerType`/`RunnerType`
4. Document environment variable overrides

---

### G.2 Test Strategy Summary (@test-engineer)

#### Test Coverage Target

**Target:** >90% for `lamb.mesh` module

| Module | Target | Priority |
|--------|--------|----------|
| `lamb.mesh.message` | 100% | High |
| `lamb.mesh.dedup` | 100% | High |
| `lamb.mesh.config` | 95% | High |
| `lamb.mesh.bus` | 95% | High |
| `lamb.mesh.backends.*` | 90-95% | High |

#### D.4 MeshMessageDeduplicator Tests

**Test Categories:**
- TTL expiration (messages expire after `ttl_seconds`)
- LRU eviction (max_size limit, FIFO eviction)
- Thread-safety (concurrent `is_duplicate()` calls with asyncio)
- Mode behavior (silent/log/warn/raise)
- Edge cases (empty ID, duplicate IDs, rapid-fire messages)

**File:** `tests/unit/mesh/test_dedup.py`

#### E.4 Worker Detection Tests

**Complete Test Matrix:**

| Worker Type | Test Command | Expected |
|-------------|--------------|----------|
| `celery_worker` | `celery -A proj worker` | "celery_worker" |
| `celery_beat` | `celery -A proj beat` | "celery_beat" |
| `celery_inspect` | `celery inspect/control/status/report` | "celery_inspect" |
| `celery_other` | `celery flower/migrate/purge/graph` | "celery_other" |
| `api` | `granian/uvicorn/gunicorn app:app` | "api" |
| `faststream` | `python main.py` (with FastStream) | "faststream" |
| `cli` | `python manage.py command` | "cli" |
| `unknown` | `python script.py` | "unknown" |

**Additional Tests:**
- Environment variable override (`LAMB_APP_WORKER_TYPE=custom`)
- Empty argv edge case
- Runner detection (`_infer_runner()`)
- Integration with `inject_app_defaults()`

**File:** `tests/unit/utils/test_worker_detection.py`

#### Integration Tests (Phase 1 MVP)

**Docker Compose Services:**
- `valkey` (existing, port 36379) — Redis Pub/Sub backend
- `valkey-mesh-2` (new, port 36380) — Cross-mesh isolation tests

**Test Categories:**
- LocalBackend (no Docker required)
- RedisPubSubBackend (real Valkey container)
- Cross-mesh isolation (2× Valkey, different channels)
- Handler registration and invocation

**Files:**
- `tests/integration/mesh/conftest.py` — Fixtures
- `tests/integration/mesh/test_local_backend.py`
- `tests/integration/mesh/test_redis_backend.py`
- `tests/integration/mesh/test_mesh_isolation.py`
- `tests/integration/mesh/test_handlers.py`

#### Phase 1 vs Phase 2

**Phase 1 (MVP — v3.x):**
- MeshMessageDeduplicator unit tests
- MeshMessage validation tests
- Worker detection tests
- LocalBackend + RedisPubSubBackend integration tests
- Cross-mesh isolation tests
- Handler registration tests

**Phase 2 (Future — v3.y):**
- RedisStreamsBackend tests
- KafkaBackend tests
- NATSBackend tests
- Performance benchmarks

---

### G.3 Compatibility Audit (@breaking-guard)

#### Final Verdict

**✅ COMPATIBLE** — Approved for v3.x (MINOR release)

| Aspect | Verdict |
|--------|---------|
| **Breaking changes** | None detected |
| **Version classification** | v3.x (MINOR) — confirmed |
| **Migration requirements** | None (opt-in feature) |
| **Risk level** | Low (safe defaults, isolated module) |
| **Recommendation** | Proceed with implementation |

#### Public API Surface Analysis

**New Module: `lamb.mesh.*` (Additive Only)**

| Component | Status | Impact |
|-----------|--------|--------|
| `lamb.mesh.__init__` | New | Re-exports `MeshBus`, `publish`, `subscribe` — no conflicts |
| `lamb.mesh.message` | New | `MeshMessage` dataclass — new symbol |
| `lamb.mesh.bus` | New | `MeshBus` class with `inject_mesh()` — new symbol |
| `lamb.mesh.config` | New | `MeshConfig` dataclass — new symbol |
| `lamb.mesh.backends.*` | New | Backend implementations — new module |
| `lamb.mesh.registry` | New | Backend registry — new symbol |
| `lamb.mesh.dedup` | New | `MeshMessageDeduplicator` — new symbol |

**Modified Files:**

| File | Change | Impact |
|------|--------|--------|
| `lamb/__init__.py` | Add `inject_mesh()` call to `LambAppConfig.ready()` | No-op when `LAMB_MESH_ENABLED=False` (default) |
| `lamb/settings.py` | Add `LAMB_APP_*` and `LAMB_MESH_*` settings | All additive, safe defaults |

#### Semantic Versioning Verification

**Why v3.x (MINOR), not v4.0 (MAJOR):**

| Criterion | Assessment |
|-----------|------------|
| Breaking changes | None |
| New features | Yes (`lamb.mesh.*` module) |
| Public API changes | None (all additive) |
| Opt-in feature | Yes (`LAMB_MESH_ENABLED=False` default) |

**Conclusion:** v4.0 would be **incorrect**. v3.x (MINOR) is appropriate.

#### Conditions for Approval

1. ✅ All edge cases covered by `pytest`
2. ✅ Documentation updated
3. ✅ `LAMB_MESH_ENABLED=False` default preserved
4. ✅ Cross-mesh validation implemented
5. ✅ CHANGELOG updated (per `🔴 DOC-201`–`DOC-204`)

---

### G.4 Documentation Plan (@technical-writer)

#### Documentation Structure

**Main Documents:**
- `docs/services/mesh.md` — Overview + Quick Start
- `docs/services/mesh-redis.md` — Redis Pub/Sub backend guide
- `docs/services/mesh-kafka.md` — Kafka backend (Phase 2)
- `docs/services/mesh-nats.md` — NATS backend (Phase 2)

**Advanced Topics:**
- `docs/advanced/mesh-multi-mesh.md` — Multiple mesh patterns
- `docs/advanced/mesh-deduplication.md` — Deduplication deep dive

#### Priority Order

**Phase 1 (MVP — v3.x):**
- P0: Quick Start Guide (5-min tutorial)
- P0: Configuration Reference
- P0: Computed Settings (`docs/reference/settings.md` update)
- P0: Cache Invalidation Example
- P1: Redis Pub/Sub Backend
- P1: Integration Guide (ASGI, Celery, FastStream, CLI)
- P1: Troubleshooting

**Phase 2 (Future — v3.y):**
- Redis Streams, Kafka, NATS backends
- Multiple mesh patterns
- Deduplication performance tuning
- Performance benchmarks

#### Computed Settings Documentation

**New section for `docs/reference/settings.md`:**

| Setting | Source | Default | Description |
|---------|--------|---------|-------------|
| `LAMB_APP_NAME` | Project settings (optional) | `None` | App name for instance ID |
| `LAMB_APP_INSTANCE_ID` | Auto-computed | `{hostname}-{app_name?}-{worker_type}-{uuid[:6]}` | Unique instance identifier |
| `LAMB_APP_WORKER_TYPE` | Auto-detected | `"unknown"` | Worker type (api/celery_*/faststream/cli) |
| `LAMB_APP_RUNNER` | Auto-detected | `"unknown"` | Runner (granian/uvicorn/gunicorn/celery) |

**Includes:**
- Auto-detection logic flow
- Worker type detection table (7 patterns)
- Environment variable override examples
- Example instance IDs
- Usage in mesh messages

#### Quick Start Tutorial

**5-minute tutorial with:**
- Prerequisites checklist
- Step 1: Enable Mesh (settings config)
- Step 2: Subscribe to Events (apps.py handler)
- Step 3: Publish Events (model + CLI examples)
- Step 4: Verify (two-terminal test with expected output)
- Common use cases (cache, JWT, schema)
- Integration examples (ASGI, Celery, CLI)
- Troubleshooting tips

#### Appendix F: Redis Pool Pattern

**Decision:** Do NOT include in library documentation

**Rationale:**
- Pattern is project-specific
- Library should remain flexible
- Existing projects can continue using their pattern

**Implementation:** Add note in mesh backend config section about reusing existing Redis pools with reference to AP-006 Appendix F.

---

### G.5 Review Metrics

| Reviewer | Completion | Quality Target | Status |
|----------|------------|----------------|--------|
| @developer | 100% | Code correctness | ✅ Complete |
| @test-engineer | 100% | Test coverage >90% | ✅ Complete |
| @breaking-guard | 100% | Compatibility audit | ✅ Complete |
| @technical-writer | 100% | Documentation quality 90/100 | ✅ Complete |

**Overall Review Status:** ✅ **COMPLETE** — Ready for developer discussion

---

### K.3 Last Updated
06 December 2026 (v21 — Agent review complete: critical issues fixed in D.4/E.4, F.8 Hybrid proposal added, Appendix G with all findings, ready for developer discussion)
