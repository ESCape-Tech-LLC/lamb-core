from sqlalchemy.ext.hybrid import hybrid_property

# Models

## Introduction

Lamb uses SQLAlchemy 2.0 as its primary ORM, completely bypassing Django ORM. This decision provides:

### Why SQLAlchemy Instead of Django ORM

- **Full async support**: Native async/await for all database operations
- **Modern API**: SQLAlchemy 2.0 with type hints and `Mapped[]` annotations
- **PostgreSQL-first**: Advanced types (JSONB, arrays, enums) without workarounds
- **Multi-database**: Native support for multiple databases, replicas, and failover
- **No abstraction leaks**: Direct access to SQLAlchemy's full feature set

### Deep Integration

Lamb provides deep integration with SQLAlchemy through:

- Custom session management via `request.lamb_db_session`
- Automatic connection pooling and engine configuration
- Async-first session makers with `AsyncSession`
- Built-in mixins for timestamps and JSON serialization

---

## Basic Model Setup

### Minimal Model

```python
from sqlalchemy.orm import Mapped, mapped_column
from lamb.db.mixins import TimeMarksMixinTZ
from lamb.db.session import DeclarativeBase
from lamb.json.mixins import ResponseEncodableMixin
from lamb.types.annotations.postgresql import int_i, str_v


class AppBase(TimeMarksMixinTZ, ResponseEncodableMixin, DeclarativeBase):
    __abstract__ = True


class User(AppBase):
    __tablename__ = "app_users"
    
    user_id: Mapped[int_i] = mapped_column(primary_key=True)
    name: Mapped[str_v] = mapped_column()
```

### Key Components

| Component | Purpose |
|-----------|---------|
| `DeclarativeBase` | SQLAlchemy 2.0 declarative base |
| `TimeMarksMixinTZ` | Automatic `time_created` / `time_updated` with timezone |
| `ResponseConformProtocol`          | JSON serialization protocol         |
| `ResponseEncodableMixin` | Protocol implementation for known objects |
| `lamb.types.annotations.postgresql` | Type-safe PostgreSQL annotations |

---

## JSON Serialization

### Protocol

Lamb uses `ResponseEncodableMixin` which implements `ResponseConformProtocol`:

```python
@runtime_checkable
class ResponseConformProtocol(Protocol):
    @classmethod
    def response_attributes(cls) -> list[Any] | None:
        pass

    def response_encode(self, request: LambRequest | None = None) -> Any:
        pass
```

### Default Serialization

For SQLAlchemy declarative models, serialization is automatic:

```python
class User(AppBase):
    __tablename__ = "app_users"
    user_id: Mapped[int_i] = mapped_column(primary_key=True)
    name: Mapped[str_v] = mapped_column()
    email: Mapped[str_v] = mapped_column()
    # time_created, time_updated from TimeMarksMixinTZ


user = User(user_id=1, name="Alice", email="alice@example.com")
# JSON response:
# {
#   "user_id": 1,
#   "name": "Alice",
#   "email": "alice@example.com",
#   "time_created": 1704067200,  # transformed by LAMB_RESPONSE_DATETIME_TRANSFORMER
#   "time_updated": 1704067200
# }
```

### What Gets Serialized

By default, the following are included:

- **Columns**: All `mapped_column()` fields
- **Synonyms**: `ins.mapper.synonyms`
- **Hybrid properties**: `@hybrid_property` decorated methods

### Custom Field Selection

Override `response_attributes()` to control which fields are serialized:

```python
class User(AppBase):
    __tablename__ = "app_users"
    user_id: Mapped[int_i] = mapped_column(primary_key=True)
    name: Mapped[str_v] = mapped_column()
    email: Mapped[str_v] = mapped_column()
    password_hash: Mapped[str_v] = mapped_column()  # sensitive field
    
    @classmethod
    def response_attributes(cls) -> list[Any]:
        return ["user_id", "name", "email"]  # exclude password_hash
```

Or use descriptors:

```python
from sqlalchemy.orm import column_property


class User(AppBase):
    __tablename__ = "app_users"
    user_id: Mapped[int_i] = mapped_column(primary_key=True)
    first_name: Mapped[str_v] = mapped_column()
    last_name: Mapped[str_v] = mapped_column()

    @hybrid_property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @classmethod
    def response_attributes(cls) -> list[Any]:
        return [cls.time_created, cls.time_updated, cls.user_id, cls.first_name, cls.last_name, cls.full_name]
```

### Type Transformers

The `JsonEncoder` handles special types:

| Type | Transformer |
|------|-------------|
| `datetime` | `LAMB_RESPONSE_DATETIME_TRANSFORMER` (default: seconds int) |
| `date` | `LAMB_RESPONSE_DATE_FORMAT` (default: `%Y-%m-%d`) |
| `Decimal` | `float()` |
| `UUID` | `str()` |
| `set` | `list()` |
| `PhoneNumber` | E.164 format |
| `dataclass` | `dataclasses.asdict()` |

### Important: Serialize-Only

**Serialization is one-way only.** Lamb does not support deserialization from JSON back to model instances. Use explicit parsing in views:

```python
from lamb.utils import parse_body_as_json, dpath_value


async def post(self, request):
    json_body = parse_body_as_json(request)

    # Manual deserialization
    user = User(
        name=dpath_value(json_body, "name", str),
        email=dpath_value(json_body, "email", str),
    )
```

---

## Cassandra/ScyllaDB Support

Lamb provides **experimental, shallow support** for Cassandra and ScyllaDB models via `cassandra-cqlengine`.

### Limitations

- ⚠️ **No deep integration**: Basic dict serialization only
- ⚠️ **No async support**: Synchronous operations only
- ⚠️ **No session management**: Manual connection handling
- ⚠️ **No automatic serialization**: Returns `dict(model)` only

### Example

```python
# Requires: pip install cassandra-driver cqlengine
from cassandra.cqlengine import columns, connection
from cassandra.cqlengine.models import Model
from lamb.json.mixins import ResponseEncodableMixin


class ScyllaModel(Model, ResponseEncodableMixin):
    __keyspace__ = "my_keyspace"
    
    id = columns.UUID(primary_key=True)
    name = columns.Text()
    created_at = columns.DateTime()


# Usage
model = ScyllaModel.create(id=uuid.uuid4(), name="Test")
# JSON response: {"id": "...", "name": "Test", "created_at": "..."}
```

### Configuration

```python
# settings.py
from cassandra.cqlengine import connection

connection.setup(
    hosts=["127.0.0.1"],
    default_keyspace="my_keyspace",
)
```

---

## Usage in Views

[//]: # (# TODO: add description of multidb connections)

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods
from sqlalchemy import select


@a_rest_allowed_http_methods(["GET", "POST"])
class UserView(RestView):
    async def get(self, request, user_id):
        # Access session from middleware
        db_session = request.lamb_db_session

        # Execute query
        result = await db_session.execute(select(User).where(User.user_id == user_id))
        user = result.scalar_one_or_none()

        # Auto-serialized to JSON via ResponseEncodableMixin
        return user

    async def post(self, request):
        db_session = request.lamb_db_session

        # Manual deserialization
        json_body = parse_body_as_json(request)
        user = User(
            name=dpath_value(json_body, "name", str),
            email=dpath_value(json_body, "email", str),
        )

        db_session.add(user)
        await db_session.commit()  # Explicit commit required

        # Auto-serialized to JSON
        return user
```

---

## Mixins Reference

### TimeMarksMixinTZ

```python
from lamb.db.mixins import TimeMarksMixinTZ


class AppBase(TimeMarksMixinTZ, DeclarativeBase):
    __abstract__ = True
```

Adds:
- `time_created`: `TIMESTAMP WITH TIME ZONE` (auto-set on insert - uses CURRENT_TIMESTAMP on server side, not python datetime.now())
- `time_updated`: `TIMESTAMP WITH TIME ZONE` (auto-update on modify - uses CURRENT_TIMESTAMP on server side, not python datetime.now())

### ResponseEncodableMixin

```python
from lamb.json.mixins import ResponseEncodableMixin


class AppBase(ResponseEncodableMixin, DeclarativeBase):
    __abstract__ = True
```

Enables automatic JSON serialization.

---


