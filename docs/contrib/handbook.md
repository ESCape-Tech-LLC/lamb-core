# Handbook Pattern

Lamb provides a handbook pattern for managing reference data and enumerations with automatic JSON serialization.

## Overview

The handbook pattern is designed for:

- **Reference data** — Statuses, roles, types, categories
- **Enumerations** — Fixed sets of values with IDs and titles
- **Automatic serialization** — Different output for references vs full descriptions

## Components

### HandbookMixin

Base mixin for handbook objects with dual serialization:

```python
from lamb.contrib.handbook import HandbookMixin


class Status(HandbookMixin):
    __attrs__ = ("id", "title")
    __handbook_attrs__ = ("id", "title", "description")
    
    def __init__(self, id, title, description=None):
        self.id = id
        self.title = title
        self.description = description
```

**Serialization behavior:**

| Context | Method | Output |
|---------|--------|--------|
| **As reference** (in other objects) | `response_encode()` | `1` (ID only) |
| **As full object** (direct response) | `handbook_encode()` | `{"id": 1, "title": "Active", "description": "..."}` |

---

### HandbookEnumMixin

Special version for enumerations with automatic value assignment:

```python
from enum import Enum
from lamb.contrib.handbook import HandbookEnumMixin


class UserStatus(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title")
    
    ACTIVE = (1, "Active")
    INACTIVE = (2, "Inactive")
    BLOCKED = (3, "Blocked")
```

**Usage:**

```python
# Get single status
status = UserStatus.ACTIVE
print(status.response_encode())  # 1
print(status.handbook_encode())  # {"id": 1, "title": "Active"}

# Get all statuses (class method)
print(UserStatus.response_encode())
# [
#   {"id": 1, "title": "Active"},
#   {"id": 2, "title": "Inactive"},
#   {"id": 3, "title": "Blocked"}
# ]
```

---

## Configuration

### Custom Attributes

Override `__attrs__` to change which fields are used:

```python
class DocumentType(HandbookEnumMixin, Enum):
    __attrs__ = ("code", "name", "requires_verification")
    
    PASSPORT = ("passport", "Passport", True)
    DRIVERS_LICENSE = ("drivers_license", "Driver's License", True)
    ID_CARD = ("id_card", "ID Card", False)
```

### Custom Handbook Fields

Override `__handbook_attrs__` to control full description output:

```python
class UserRole(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title")
    __handbook_attrs__ = ("id", "title", "permissions", "level")
    
    ADMIN = (1, "Administrator", ["read", "write", "delete"], 100)
    USER = (2, "Regular User", ["read"], 10)
```

---

## Usage in Models

### As Foreign Key Reference

```python
from sqlalchemy.orm import Mapped, mapped_column
from lamb.contrib.handbook import HandbookMixin

# AppBase is defined in lamb.db.session (see Models documentation)


class OrderStatus(HandbookMixin, AppBase):
    __tablename__ = "ref_order_statuses"
    
    __attrs__ = ("id", "title")
    
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column()


class Order(AppBase):
    __tablename__ = "orders"
    
    order_id: Mapped[int] = mapped_column(primary_key=True)
    status_id: Mapped[int] = mapped_column()
    status: Mapped[OrderStatus] = relationship()
```

**JSON output:**

```python
# Order with status reference
order = Order(order_id=1, status_id=1, status=status_obj)

# In view response
return order

# Output:
{
    "order_id": 1,
    "status_id": 1,
    "status": 1,  # ← response_encode() returns ID only
    "time_created": 1704067200,
    "time_updated": 1704067200,
}
```

---

### As Direct Response

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET"])
class OrderStatusListView(RestView):
    async def get(self, request):
        # Return all statuses as full handbook
        db_session = request.lamb_db_session
        statuses = await db_session.scalars(select(OrderStatus)).all()

        # Each status will use handbook_encode() when serialized directly
        return {"statuses": [s.handbook_encode(request) for s in statuses]}
```

**Output:**

```json
{
  "statuses": [
    {"id": 1, "title": "New"},
    {"id": 2, "title": "Processing"},
    {"id": 3, "title": "Shipped"},
    {"id": 4, "title": "Delivered"}
  ]
}
```

---

## Usage in Views

### Return Handbook from View

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods
from lamb.contrib.handbook import HandbookEnumMixin
from enum import Enum


class PaymentStatus(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title")
    
    PENDING = (1, "Pending")
    PAID = (2, "Paid")
    REFUNDED = (3, "Refunded")


@a_rest_allowed_http_methods(["GET"])
class PaymentStatusListView(RestView):
    async def get(self, request):
        # Return all payment statuses
        # HandbookEnumMixin.response_encode() returns list when called on class
        return PaymentStatus.response_encode()
```

**Output:**

```json
[
  {"id": 1, "title": "Pending"},
  {"id": 2, "title": "Paid"},
  {"id": 3, "title": "Refunded"}
]
```

---

### Filter by Handbook Value

```python
from sqlalchemy import select


class OrderListView(RestView):
    async def get(self, request):
        db_session = request.lamb_db_session
        
        # Filter by status ID
        status_id = request.GET.get("status")
        
        query = select(Order)
        if status_id:
            query = query.where(Order.status_id == int(status_id))
        
        orders = await db_session.scalars(query).all()
        return orders
```

---

## Advanced Features

### Custom Serialization

Override `response_encode()` for custom behavior:

```python
class Priority(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title", "color")

    LOW = (1, "Low", "green")
    MEDIUM = (2, "Medium", "yellow")
    HIGH = (3, "High", "red")

    def response_encode(self, request=None):
        # Include color in reference output
        return {"id": self.id, "title": self.title, "color": self.color}
```

### Handbook with Permissions

```python
class Role(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title", "permissions", "level")
    __handbook_attrs__ = ("id", "title", "permissions", "level", "description")
    
    ADMIN = (1, "Administrator", ["read", "write", "delete"], 100, "Full access")
    MANAGER = (2, "Manager", ["read", "write"], 50, "Limited write access")
    USER = (3, "User", ["read"], 10, "Read-only access")
    
    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions
```

**Usage:**

```python
async def get(self, request):
    user_role = request.user.role

    if not user_role.has_permission("write"):
        from lamb.exc import AuthForbiddenError

        raise AuthForbiddenError("Write access required")

    # Process write operation
```

---

## Best Practices

### 1. Use Enum for Fixed Sets

For fixed sets of values, prefer `HandbookEnumMixin`:

```python
# ✅ Good - fixed set
class OrderStatus(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title")
    NEW = (1, "New")
    SHIPPED = (2, "Shipped")


# ❌ Bad - use database model instead
class User(HandbookEnumMixin, Enum):  # Don't do this
    ...
```

### 2. Keep IDs Stable

Once assigned, never change handbook IDs:

```python
# ✅ Good - stable IDs
class Status(HandbookEnumMixin, Enum):
    ACTIVE = (1, "Active")
    INACTIVE = (2, "Inactive")


# ❌ Bad - don't reorder
class Status(HandbookEnumMixin, Enum):
    INACTIVE = (2, "Inactive")  # Was 1
    ACTIVE = (1, "Active")  # Was 2
```

### 3. Use response_encode() for References

When returning objects that contain handbook references:

```python
# ✅ Good - returns ID
class Order(AppBase):
    status: Mapped[OrderStatus] = relationship()
    
    # JSON: {"order_id": 1, "status": 1}

# ❌ Bad - returns full object
class Order(AppBase):
    # JSON: {"order_id": 1, "status": {"id": 1, "title": "New", ...}}
```

### 4. Use handbook_encode() for Lists

When returning handbook as main response:

```python
# ✅ Good - full description
return [s.handbook_encode() for s in statuses]

# ❌ Bad - only IDs
return [s.response_encode() for s in statuses]  # [1, 2, 3]
```

---

## Troubleshooting

### Issue: Handbook returns ID instead of dict

**Cause:** Using `response_encode()` instead of `handbook_encode()`

**Solution:**
```python
# For full description
return status.handbook_encode()

# For reference (ID only)
return status.response_encode()
```

---

### Issue: Enum values not serializing

**Cause:** Missing `HandbookEnumMixin` in inheritance

**Solution:**
```python
# ✅ Correct
class Status(HandbookEnumMixin, Enum): ...


# ❌ Incorrect
class Status(Enum):  # Missing HandbookEnumMixin
    ...
```

---

### Issue: Custom attributes not included

**Cause:** `__attrs__` or `__handbook_attrs__` not set correctly

**Solution:**
```python
class Status(HandbookEnumMixin, Enum):
    __attrs__ = ("id", "title", "color")  # For response_encode()
    __handbook_attrs__ = ("id", "title", "color", "description")  # For handbook_encode()
```

---

## Related Documentation

- [Models](../core/models.md) — SQLAlchemy model serialization
- [JSON Encoding](../reference/json-encoding.md) — How JSON encoder works with handbooks
- [Types](../reference/types.md) — Custom type system
