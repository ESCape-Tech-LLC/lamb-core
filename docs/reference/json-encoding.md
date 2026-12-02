# JSON Encoding

Lamb provides automatic JSON serialization for response objects through middleware, eliminating the need for manual serialization in views.

## Overview

**Key principle:** Return Python objects directly from views — Lamb automatically serializes them to JSON.

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET"])
class UserView(RestView):
    async def get(self, request, user_id):
        user = await self._get_user(user_id)
        return user  # ✅ Auto-serialized to JSON by middleware
```

**No need for:**
```python
# ❌ Don't do this
from lamb.json import JsonResponse

return JsonResponse(user.to_dict())  # Manual serialization not needed
```

---

## How It Works

### Middleware Pipeline

The `LambRestApiJsonMiddleware` automatically serializes responses:

```python
# settings.py
MIDDLEWARE = [
    # ... other middleware ...
    "lamb.middleware.rest.LambRestApiJsonMiddleware",  # MUST be last
]
```

**Processing flow:**

```
View returns object → LambRestApiJsonMiddleware → JsonEncoder → JSON response
```

### Automatic Serialization

The following types are automatically serialized:

| Type | Serialization |
|------|---------------|
| **dict** | Direct JSON conversion |
| **SQLAlchemy models** | Via `ResponseEncodableMixin` |
| **dataclasses** | Via `dataclasses.asdict()` |
| **datetime** | Via `LAMB_RESPONSE_DATETIME_TRANSFORMER` |
| **date** | Via `LAMB_RESPONSE_DATE_FORMAT` |
| **Decimal** | `float()` |
| **UUID** | `str()` |
| **set** | `list()` |
| **PhoneNumber** | E.164 format with extension |

---

## ResponseEncodableMixin

All SQLAlchemy models should inherit from `ResponseEncodableMixin` for automatic serialization. For complete model setup, see [Models](../core/models.md#basic-model-setup).

```python
from sqlalchemy.orm import Mapped, mapped_column
from lamb.db.mixins import TimeMarksMixinTZ
from lamb.db.session import DeclarativeBase
from lamb.json.mixins import ResponseEncodableMixin


# AppBase is defined in lamb.db.session (see Models documentation)
class User(AppBase):
    __tablename__ = "app_users"
    
    user_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()
    email: Mapped[str] = mapped_column()
```

**What gets serialized:**

- **Columns** — All `mapped_column()` fields
- **Hybrid properties** — `@hybrid_property` decorated methods
- **Synonyms** — SQLAlchemy mapper synonyms

**Example output:**

```json
{
  "user_id": 1,
  "name": "Alice",
  "email": "alice@example.com",
  "time_created": 1704067200,
  "time_updated": 1704067200
}
```

---

## ResponseConformProtocol

The protocol that defines the serialization contract:

```python
from typing import Protocol, Any, runtime_checkable
from lamb.utils import LambRequest


@runtime_checkable
class ResponseConformProtocol(Protocol):
    @classmethod
    def response_attributes(cls) -> list[Any] | None:
        """Return list of attributes to serialize, or None for all"""
        pass

    def response_encode(self, request: LambRequest | None = None) -> Any:
        """Serialize object to JSON-compatible structure"""
        pass
```

### Implementation

`ResponseEncodableMixin` implements this protocol for SQLAlchemy models:

```python
# lamb/json/mixins.py
class ResponseEncodableMixin:
    @classmethod
    def response_attributes(cls) -> list[Any] | None:
        return None  # Serialize all columns by default

    def response_encode(self, request: LambRequest | None = None) -> Any:
        # Automatic serialization logic
        pass
```

---

## Custom Field Selection

Override `response_attributes()` to control which fields are serialized:

### Exclude Sensitive Fields

```python
class User(AppBase):
    __tablename__ = "app_users"
    
    user_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()
    email: Mapped[str] = mapped_column()
    password_hash: Mapped[str] = mapped_column()  # Sensitive!
    
    @classmethod
    def response_attributes(cls) -> list[Any]:
        return ["user_id", "name", "email"]  # Exclude password_hash
```

### Include Computed Fields

```python
from sqlalchemy.orm import column_property
from sqlalchemy import select


class User(AppBase):
    __tablename__ = "app_users"
    
    user_id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column()
    last_name: Mapped[str] = mapped_column()
    
    @hybrid_property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
    
    @classmethod
    def response_attributes(cls) -> list[Any]:
        return [
            cls.user_id,
            cls.first_name,
            cls.last_name,
            cls.full_name,  # Include computed property
            cls.time_created,
        ]
```

---

## JsonEncoder

The core encoder class that handles type conversion:

### Configuration

```python
# settings.py
LAMB_RESPONSE_ENCODER = "lamb.json.encoder.JsonEncoder"  # Default
LAMB_RESPONSE_DATETIME_TRANSFORMER = "lamb.utils.transformers.transform_datetime_seconds_int"
LAMB_RESPONSE_DATE_FORMAT = "%Y-%m-%d"
```

### Type Transformers

| Type | Default Transformer | Output |
|------|---------------------|--------|
| `datetime` | `transform_datetime_seconds_int` | `1704067200` (Unix timestamp) |
| `date` | `strftime(LAMB_RESPONSE_DATE_FORMAT)` | `"2024-01-01"` |
| `Decimal` | `float()` | `10.5` |
| `UUID` | `str()` | `"550e8400-e29b-41d4-a716-446655440000"` |
| `set` | `list()` | `[1, 2, 3]` |
| `PhoneNumber` | `.e164` | `"+12025551234"` |
| `dataclass` | `dataclasses.asdict()` | `{"field": "value"}` |

### Custom Datetime Transformer

```python
# settings.py
LAMB_RESPONSE_DATETIME_TRANSFORMER = "myapp.transformers.transform_datetime_iso"


# myapp/transformers.py
def transform_datetime_iso(dt: datetime) -> str:
    return dt.isoformat()
```

**Output:**
```json
{
  "time_created": "2024-01-01T12:00:00"
}
```

---

## Callback Support

Use `callback` parameter to modify encoded objects before final serialization:

### Add Computed Fields

```python
from lamb.json import JsonResponse
from lamb.utils import LambRequest


class BookView(RestView):
    @staticmethod
    def _callback(obj: object, encoded_obj: dict, request: LambRequest) -> dict:
        """Modify encoded objects before JSON serialization."""
        # Add computed fields to Book model
        if isinstance(obj, Book):
            encoded_obj["full_title"] = f"{obj.title} ({obj.year})"
            encoded_obj["author_name"] = obj.author.name if obj.author else None
        
        return encoded_obj
    
    async def get(self, request, book_id):
        book = await self._find_book(book_id)
        
        return JsonResponse(
            data=book,
            status=200,
            callback=self._callback,
            request=request,
        )
```

**Output:**
```json
{
  "book_id": 1,
  "title": "1984",
  "year": 1949,
  "full_title": "1984 (1949)",  # ← Added by callback
  "author_name": "George Orwell"  # ← Added by callback
}
```

### Conditional Fields

```python
def _callback(obj, encoded_obj, request):
    # Add user-specific data when request is available
    if isinstance(obj, Product) and request is not None:
        encoded_obj["is_in_wishlist"] = request.user.is_in_wishlist(obj)
        encoded_obj["is_favorite"] = request.user.is_favorite(obj)
    
    return encoded_obj
```

---

## Usage in Views

### Return Object Directly (Recommended)

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET"])
class UserView(RestView):
    async def get(self, request, user_id):
        db_session = request.lamb_db_session
        user = await db_session.get(User, user_id)

        if not user:
            from lamb.exc import NotExistError

            raise NotExistError(f"User {user_id} not found")

        return user  # ✅ Auto-serialized by middleware
```

### Return List of Objects

```python
@a_rest_allowed_http_methods(["GET"])
class UserListView(RestView):
    async def get(self, request):
        db_session = request.lamb_db_session
        users = await db_session.scalars(select(User)).all()
        
        return {"users": users}  # ✅ List auto-serialized
```

### Return Dict with Objects

```python
@a_rest_allowed_http_methods(["GET"])
class UserProfileView(RestView):
    async def get(self, request, user_id):
        db_session = request.lamb_db_session
        user = await db_session.get(User, user_id)
        orders = await db_session.scalars(select(Order).where(Order.user_id == user_id)).all()

        return {
            "user": user,  # ✅ Serialized
            "orders": orders,  # ✅ List serialized
            "total_orders": len(orders),
        }
```

### Use JsonResponse for Custom Status

```python
from lamb.json import JsonResponse


@a_rest_allowed_http_methods(["POST"])
class UserCreateView(RestView):
    async def post(self, request):
        user = await self._create_user(request)
        
        return JsonResponse(
            data=user,
            status=201,  # Created
            callback=self._callback,  # Optional
            request=request,
        )
```

### Use Callback for Complex Responses

```python
from lamb.json import JsonResponse
from lamb.utils import LambRequest


class OrderView(RestView):
    @staticmethod
    def _callback(obj, encoded_obj, request):
        # Add status title from handbook
        if isinstance(obj, Order):
            encoded_obj["status_title"] = obj.status.title if obj.status else None
        
        # Add user permissions
        if isinstance(obj, User) and request:
            encoded_obj["permissions"] = request.user.get_permissions()
        
        return encoded_obj
    
    async def get(self, request, order_id):
        order = await self._find_order(order_id)
        
        return JsonResponse(
            data=order,
            callback=self._callback,
            request=request,
        )
```

---

## Error Serialization

### Default Error Format

```json
{
  "error_code": 10,
  "error_message": "Object not found",
  "error_details": {
    "object_id": 123
  }
}
```

### Custom Error Serializer

```python
# settings.py
def custom_error_serializer(exception, request):
    return {
        "errorCode": exception.app_error_code,
        "errorMessage": exception.message,
        "errorDetails": exception.error_details,
    }, exception.status_code


LAMB_RESPONSE_EXCEPTION_SERIALIZER = "myapp.serializers.custom_error_serializer"
```

**Output:**
```json
{
  "errorCode": 10,
  "errorMessage": "Object not found",
  "errorDetails": {
    "object_id": 123
  }
}
```

---

## Best Practices

### 1. Return Objects, Not Dicts

```python
# ✅ Good
return user

# ❌ Bad
return {"user_id": user.user_id, "name": user.name}
```

### 2. Use response_attributes() for Control

```python
class User(AppBase):
    @classmethod
    def response_attributes(cls) -> list[Any]:
        return ["user_id", "name", "email"]  # Explicit list
```

### 3. Exclude Sensitive Data

```python
class User(AppBase):
    password_hash: Mapped[str] = mapped_column()
    
    @classmethod
    def response_attributes(cls) -> list[Any]:
        # Never include password_hash
        return ["user_id", "name", "email"]
```

### 4. Use Callback for Computed Fields

```python
def _callback(obj, encoded_obj, request):
    if isinstance(obj, Product):
        encoded_obj["discounted_price"] = obj.price * 0.9
    return encoded_obj
```

### 5. Keep Middleware Last

```python
MIDDLEWARE = [
    # ... all other middleware ...
    "lamb.middleware.rest.LambRestApiJsonMiddleware",  # MUST be last
]
```

---

## Troubleshooting

### Issue: Object not serialized to JSON

**Cause:** `LambRestApiJsonMiddleware` not last or missing

**Solution:**
```python
MIDDLEWARE = [
    # ... other middleware ...
    "lamb.middleware.rest.LambRestApiJsonMiddleware",  # LAST!
]
```

---

### Issue: Sensitive field in response

**Cause:** Field not excluded via `response_attributes()`

**Solution:**
```python
@classmethod
def response_attributes(cls) -> list[Any]:
    return ["user_id", "name"]  # Exclude password_hash
```

---

### Issue: DateTime as string instead of timestamp

**Cause:** Wrong `LAMB_RESPONSE_DATETIME_TRANSFORMER`

**Solution:**
```python
# For timestamp (default)
LAMB_RESPONSE_DATETIME_TRANSFORMER = "lamb.utils.transformers.transform_datetime_seconds_int"

# For ISO string
LAMB_RESPONSE_DATETIME_TRANSFORMER = "lamb.utils.transformers.transform_datetime_iso"
```

---

### Issue: Callback not called

**Cause:** Callback not passed to `JsonResponse`

**Solution:**
```python
return JsonResponse(
    data=object,
    callback=self._callback,  # ← Don't forget this
    request=request,
)
```

---

## Related Documentation

- [Models](../core/models.md) — SQLAlchemy model serialization
- [Views](../core/views.md) — Returning responses from views
- [Middleware](../core/middleware.md) — LambRestApiJsonMiddleware
- [Handbook](../contrib/handbook.md) — Handbook pattern for reference data
- [Types](../reference/types.md) — Custom type system
