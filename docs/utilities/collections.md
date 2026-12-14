# Filters, Sorting, Pagination

Utilities for filtering, sorting, and paginating SQLAlchemy query results with support for query parameter parsing and validation.

## Related Utilities

- **[Validators & Transformers](validators_transformers.md)** — Input validation and type conversion
- **[dpath](dpath.md)** — Safe nested dictionary access

---

## Filters

Apply filters to SQLAlchemy queries using `lamb.utils.filters`.

**Available filter classes:**

| Filter | Purpose | Example |
|--------|---------|---------|
| `ColumnValueFilter` | Exact match, ranges | `status=active`, `age.min=18` |
| `ColumnBooleanFilter` | Boolean field | `is_active=true` |
| `EnumFilter` | Enum with auto-transform | `status=active` |
| `DateFilter` | Date field | `created_date=2024-01-15` |
| `DatetimeFilter` | Datetime field | `created_at=2024-01-15T10:30:00Z` |
| `JsonDataFilter` | JSONB field | `metadata.role==admin` |
| `PostgresqlFastTextSearchFilter` | Full-text search | `q=hello%20world` |

**See [Filters API Reference](#filters-api-reference) below for detailed documentation.**

```python
from functools import partial
from lamb.utils import response_filtered
from lamb.utils.filters import (
    ColumnBooleanFilter,
    ColumnValueFilter,
    EnumFilter,
    DatetimeFilter,
)
from modules.core.models import User
```

### Available Filters

| Filter                           | Description              | Example                           |
|----------------------------------|--------------------------|-----------------------------------|
| `ColumnValueFilter`              | Exact match, ranges      | `status=active`, `age.min=18`     |
| `ColumnBooleanFilter`            | Boolean field            | `is_active=true`                  |
| `EnumFilter`                     | Enum with auto-transform | `status=active`                   |
| `DateFilter`                     | Date field               | `created_date=2024-01-15`         |
| `DatetimeFilter`                 | Datetime field           | `created_at=2024-01-15T10:30:00Z` |
| `JsonDataFilter`                 | JSONB field              | `metadata.role==admin`            |
| `PostgresqlFastTextSearchFilter` | Full-text search         | `q=hello%20world`                 |

### Usage

```python
class UserListView(RestView):
    async def get(self, request):
        filters = [
            ColumnBooleanFilter(User.is_active, arg_name="is_active"),
            EnumFilter(User.role, arg_name="role"),
            DatetimeFilter(User.time_created, arg_name="created_after"),
            ColumnValueFilter(User.age),
        ]

        query = select(User)
        query = response_filtered(query=query, filters=filters, params=request.GET)

        result = await db_session.scalars(query).all()
        return {"users": result}
```

### ColumnValueFilter Quantifiers

| Quantifier | Example             | SQL                   |
|------------|---------------------|-----------------------|
| `.min`     | `age.min=18`        | `age >= 18`           |
| `.max`     | `age.max=65`        | `age <= 65`           |
| `.greater` | `age.greater=18`    | `age > 18`            |
| `.less`    | `age.less=65`       | `age < 65`            |
| `.exclude` | `age.exclude=20,25` | `age NOT IN (20, 25)` |

> ⚠️ **Note:** `.gt` and `.lt` are **not supported**. Use `.greater` and `.less` instead.

---

## Sorting

Apply sorting via query parameters with validation against model columns.

```python
from lamb.utils import response_sorted
from modules.core.models import User


class UserListView(RestView):
    async def get(self, request):
        db_session = request.lamb_db_session

        query = select(User)

        # Apply sorting from request params
        query = response_sorted(
            query=query,
            model_class=User,  # For column introspection
            params=request.GET,
            default_sorting="created_at{desc}",  # Default: newest first
        )

        result = await db_session.scalars(query).all()
        return {"users": result}
```

### Request Parameters

| Parameter       | Default           | Description                                |
|-----------------|-------------------|--------------------------------------------|
| `sorting`       | `default_sorting` | Comma-separated sort fields with direction |
| `start_sorting` | None              | Applied **before** client sorting          |
| `final_sorting` | PK-based          | Applied **after** client sorting           |

### Sorting Format

**Syntax:** `field{direction}`

- `field` — Model column name (validated via introspection)
- `direction` — `asc` or `desc` (default: `desc` if omitted)

**Request Examples:**

```
GET /api/users/?sorting=created_at{asc}           # Ascending
GET /api/users/?sorting=created_at{desc}          # Descending (newest first)
GET /api/users/?sorting=created_at{desc},id{asc}  # Multi-sort
GET /api/users/                                   # Default: created_at{desc}
```

### Advanced Usage

```python
query = response_sorted(
    query=query,
    model_class=User,
    params=request.GET,
    default_sorting="created_at{desc}",
    start_sorting="status{asc}",  # First: sort by status
    final_sorting="id{asc}",  # Last: sort by PK for stability
)
```

> ⚠️ **Note:** Sorting fields are validated against model columns. Invalid fields raise `InvalidParamValueError`.

---

## Pagination

Offset/limit pagination with optional COUNT skip.

### Async Pagination (Recommended)

```python
from lamb.utils import a_response_paginated
from modules.core.models import User


class UserListView(RestView):
    async def get(self, request):
        db_session = request.lamb_db_session

        # Build query
        query = select(User)

        # Paginate
        pagination_result = await a_response_paginated(
            collection=query,
            params=request.GET,  # or explicit: params={"offset": 0, "limit": 20}
            db_session=db_session,
        )

        return pagination_result
```

**Request Examples:**

```
GET /api/users/?offset=0&limit=20
GET /api/users/?offset=20&limit=20
GET /api/users/?total_omit=true&offset=0&limit=100  # skip COUNT query
```

**Response:**

```json
{
  "total_count": 150,
  "offset": 0,
  "limit": 20,
  "items": [
    {
      "id": 1,
      "username": "alice"
    },
    {
      "id": 2,
      "username": "bob"
    },
    ...
  ]
}
```

### Sync Pagination (Legacy)

```python
from lamb.utils import response_paginated


class UserListView(RestView):
    def get(self, request):
        db_session = request.lamb_db_session

        query = db_session.query(User)

        pagination_result = response_paginated(
            data=query,
            request=request,
        )

        return pagination_result
```

---

### Request Parameters

| Parameter    | Default | Description                |
|--------------|---------|----------------------------|
| `offset`     | 0       | Starting position          |
| `limit`      | 100     | Items per page (max: 5000) |
| `total_omit` | false   | Skip COUNT query           |

### Response Format

**Standard (with COUNT):**

```json
{
  "total_count": 150,
  "offset": 0,
  "limit": 20,
  "items": [
    ...
  ]
}
```

**With `total_omit=true`:**

```json
{
  "total_count": null,
  "offset": 0,
  "limit": 100,
  "items": [
    ...
  ]
}
```

---

### ⚠️ NOTABENE: `total_omit` for DB Load Reduction

The `total_omit` parameter (or `omit_total=true` in query params) **completely skips the COUNT query** to the database:

| Parameter                    | COUNT Query | When to Use                                           |
|------------------------------|-------------|-------------------------------------------------------|
| `total_omit=false` (default) | ✅ Executed | When you need pagination with "pages" and total count |
| `total_omit=true`            | ❌ Skipped  | Infinite scroll, "Load more", streaming processing    |

**Advantages of `total_omit=true`:**

- **Radical DB load reduction**: Eliminates heavy `COUNT(*)` query, especially critical for large tables (millions of
  rows)
- **Faster response time**: No waiting for COUNT before returning data
- **No locking**: Tables are not locked during COUNT in some DBMS

**Disadvantages:**

- `total_count` in response will be `null`
- Cannot show "Page 5 of 42"
- Client must handle `null` or use "Load more" pattern

**Use Cases:**

| Use Case                      | `total_omit` | Reason                 |
|-------------------------------|--------------|------------------------|
| Admin panel with page numbers | `false`      | Need total pages       |
| Infinite scroll (mobile app)  | `true`       | No "pages" concept     |
| "Load more" button            | `true`       | Sequential loading     |
| API for streaming processing  | `true`       | Total count irrelevant |

**Example:**

```python
class UserListView(RestView):
    async def get(self, request):
        db_session = request.lamb_db_session
        query = select(User)

        # Infinite scroll: omit total for performance
        pagination_result = await a_response_paginated(
            collection=query,
            params=request.GET,  # client sends: ?offset=0&limit=20&omit_total=true
            db_session=db_session,
        )

        # total_count will be None
        # {"total_count": null, "offset": 0, "limit": 20, "items": [...]}
        return pagination_result
```

---

### Configuration

```python
# lamb/settings.py defaults
LAMB_PAGINATION_LIMIT_DEFAULT = 100
LAMB_PAGINATION_LIMIT_MAX = 5000
LAMB_PAGINATION_KEY_TOTAL = "total_count"
LAMB_PAGINATION_KEY_OMIT_TOTAL = "total_omit"
```

**Override in settings:**

```python
# settings.py
LAMB_PAGINATION_LIMIT_DEFAULT = 50
LAMB_PAGINATION_LIMIT_MAX = 1000
LAMB_PAGINATION_KEY_OMIT_TOTAL = "omit_total"  # Alternative param name
```

---

### Complete Example: Filters + Sorting + Pagination

```python
from lamb.utils import response_filtered, response_sorted, a_response_paginated
from lamb.utils.filters import ColumnBooleanFilter, ColumnValueFilter, DatetimeFilter


class UserListView(RestView):
    async def get(self, request):
        db_session = request.lamb_db_session

        # 1. Build base query
        query = select(User)

        # 2. Apply filters
        filters = [
            ColumnBooleanFilter(User.is_active, arg_name="is_active"),
            ColumnValueFilter(User.age, arg_name="age"),
            DatetimeFilter(User.time_created, arg_name="created_after"),
        ]
        query = response_filtered(query=query, filters=filters, params=request.GET)

        # 3. Apply sorting
        query = response_sorted(
            query=query,
            model_class=User,
            params=request.GET,
            default_sorting="created_at{desc}",
        )

        # 4. Paginate
        pagination_result = await a_response_paginated(
            collection=query,
            params=request.GET,
            db_session=db_session,
        )

        return pagination_result
```

**Request:**

```
GET /api/users/?status=active&age.min=18&sorting=created_at{desc}&offset=0&limit=10
```

---



---

## Real-World Examples

### Example 1: Friend Requests List 

Complex filtering with enum and datetime, multi-field sorting:

```python
from lamb.utils import response_filtered, response_sorted, a_response_paginated
from lamb.utils.filters import DatetimeFilter, EnumFilter
from modules.core.models import FriendRequest
from modules.core.constants import FriendRequestStatus


class FriendRequestListView(RestView):
    async def get(self, request):
        master_user = await get_master_user(request)

        # Build base query with business logic
        stmt = select(FriendRequest)
        stmt = stmt.where(
            or_(
                FriendRequest.sender_user_id == master_user.user_id,
                FriendRequest.receiver_user_id == master_user.user_id,
            )
        )

        # Apply filters from query params
        filters = [
            DatetimeFilter(FriendRequest.time_updated),
            EnumFilter(FriendRequest.status),
        ]
        stmt = response_filtered(query=stmt, filters=filters, params=request.GET)

        # Apply sorting with multi-field default
        stmt = response_sorted(
            query=stmt,
            model_class=FriendRequest,
            params=request.GET,
            default_sorting="time_updated{asc}",
        )

        # Paginate
        result = await a_response_paginated(
            collection=stmt,
            params=request.GET,
            db_session=self.db_session,
        )

        return envelope_response_encrypted(payload=result, user=request.app_user, request=request)
```

**Request:**

```
GET /api/friend-requests/?status=confirmed&time_updated.min=2024-01-01T00:00:00Z&sorting=time_updated{desc}&offset=0&limit=20
```

---

### Example 2: Tables List with Visibility 

Column value filters with complex WHERE clauses:

```python
from lamb.utils import response_filtered, response_sorted
from lamb.utils.filters import ColumnValueFilter, ColumnBooleanFilter, DatetimeFilter, EnumFilter
from modules.pythia.models import MetaTable, MetaProjection
from modules.core.query.visibility import get_visibility_trees


class TableListView(RestView):
    async def get(self, request):
        # Base query
        stmt = select(MetaTable)

        # Apply filters from query params
        filters = [
            ColumnValueFilter(MetaTable.database_id),
            EnumFilter(MetaTable.kind),
        ]
        stmt = response_filtered(query=stmt, filters=filters, params=request.GET)

        # Add business logic WHERE clause
        visibility_tree = await get_visibility_trees(await request.app_user, self.db_pythia)
        stmt = stmt.where(
            or_(
                MetaTable.table_id.in_(visibility_tree.table_ids),
                MetaTable.database_id.in_(visibility_tree.db_ids.direct_ids()),
            )
        )

        # Apply sorting
        stmt = response_sorted(
            query=stmt,
            model_class=MetaTable,
            params=request.GET,
        )

        result = await self.db_pythia.scalars(stmt)
        return result.all()
```

**Request:**

```
GET /api/tables/?database_id=550e8400-e29b-41d4-a716-446655440000&kind=table&sorting=title{asc}
```

---

### Example 3: Multi-Field Sorting 

Complex multi-field default sorting with boolean priority:

```python
class ProjectionListView(RestView):
    async def get(self, request):
        stmt = select(MetaProjection)

        # Multiple filter types
        filters = [
            ColumnValueFilter(MetaProjection.projection_id),
            ColumnValueFilter(MetaProjection.database_id),
            ColumnValueFilter(MetaProjection.table_id),
            ColumnBooleanFilter(MetaProjection.is_primary),
            DatetimeFilter(MetaProjection.time_created),
            DatetimeFilter(MetaProjection.time_updated),
        ]
        stmt = response_filtered(query=stmt, filters=filters, params=request.GET)

        # Visibility filter
        visibility_tree = await get_visibility_trees(await request.app_user, self.db_pythia)
        stmt = stmt.where(
            or_(
                MetaProjection.projection_id.in_(visibility_tree.projection_ids),
                MetaProjection.table_id.in_(visibility_tree.table_ids.direct_ids()),
                MetaProjection.database_id.in_(visibility_tree.db_ids.direct_ids()),
            )
        )

        # Multi-field default sorting: primary first, then by creation time
        stmt = response_sorted(
            query=stmt,
            model_class=MetaProjection,
            params=request.GET,
            default_sorting="is_primary{desc},time_created{asc},projection_id{desc}",
        )

        # Paginate
        return await a_response_paginated(
            stmt,
            params=request.GET,
            db_session=self.db_pythia,
        )
```

**Request:**

```
GET /api/projections/?is_primary=true&time_created.min=2024-01-01&offset=0&limit=50
```

**Response sorting order:**

1. Primary projections first (`is_primary{desc}`)
2. Older projections first (`time_created{asc}`)
3. Higher IDs first for stability (`projection_id{desc}`)

---


## Patterns Summary

### Filter + Sort + Paginate Pattern

```python
# 1. Build base query
stmt = select(Model)

# 2. Apply business logic WHERE
stmt = stmt.where(Model.user_id == user_id)

# 3. Apply filters from query params
filters = [
    ColumnValueFilter(Model.field1),
    EnumFilter(Model.field2),
    DatetimeFilter(Model.time_created),
]
stmt = response_filtered(query=stmt, filters=filters, params=request.GET)

# 4. Apply sorting
stmt = response_sorted(
    query=stmt,
    model_class=Model,
    params=request.GET,
    default_sorting="time_created{desc}",
)

# 5. Paginate
result = await a_response_paginated(
    collection=stmt,
    params=request.GET,
    db_session=db_session,
)
```

### Common Filter Combinations

| Use Case             | Filters                                |
|----------------------|----------------------------------------|
| **List with status** | `EnumFilter(Model.status)`             |
| **Date range**       | `DatetimeFilter(Model.time_created)`   |
| **Boolean flag**     | `ColumnBooleanFilter(Model.is_active)` |
| **ID/UUID lookup**   | `ColumnValueFilter(Model.id)`          |
| **Multiple fields**  | All of the above combined              |

### Common Sorting Patterns

| Pattern            | Example                    | Use Case               |
|--------------------|----------------------------|------------------------|
| **Newest first**   | `time_created{desc}`       | Feed, activity log     |
| **Oldest first**   | `time_created{asc}`        | Chronological history  |
| **Priority first** | `is_primary{desc},id{asc}` | Primary items first    |
| **Alphabetical**   | `title{asc},id{asc}`       | Lists, directories     |
| **Stable sort**    | `field{desc},pk{asc}`      | Deterministic ordering |

---

## Filters API Reference

Detailed documentation for filter classes from `lamb.utils.filters`.

### Filter Base Class

```python
class Filter:
    """Abstract filter for model query"""
    
    def __init__(
        self,
        arg_name: str,
        req_type: type,
        req_type_transformer: Callable | None = None,
    ):
        """
        :param arg_name: Query parameter name
        :param req_type: Required type for conversion
        :param req_type_transformer: Optional transformer callable
        """
```

### FieldValueFilter

Basic SQLAlchemy attribute comparing filter.

**Supported operators:**
- `__eq__` — Equal (default)
- `__ne__` — Not equal
- `__gt__` — Greater than
- `__ge__` — Greater or equal
- `__lt__` — Less than
- `__le__` — Less or equal

**Query parameter syntax:**
```python
# Equal (default)
?status=active

# Not equal
?status.exclude=cancelled

# Greater than
?age.greater=18

# Greater or equal
?age.min=18

# Less than
?age.less=65

# Less or equal
?age.max=65
```

### ColumnValueFilter

Syntax sugar for column-based filters. Automatically infers `arg_name` and `req_type` from column.

```python
# Basic usage
ColumnValueFilter(User.email)  # arg_name="email", req_type=str

# With custom arg_name
ColumnValueFilter(User.email, arg_name="user_email")

# With custom type
ColumnValueFilter(User.metadata, req_type=json)
```

### Specialized Filters

**DateFilter:**
```python
DateFilter(User.created_date)
# Query: ?created_date=2024-01-15
# Uses: transform_date with LAMB_RESPONSE_DATE_FORMAT
```

**DatetimeFilter:**
```python
DatetimeFilter(User.created_at)
# Query: ?created_at=2024-01-15T10:30:00Z
# Uses: transform_datetime with automatic timezone handling
```

**ColumnBooleanFilter:**
```python
ColumnBooleanFilter(User.is_active)
# Query: ?is_active=true
# Accepts: "1", "true", "yes", "t", "on" (case-insensitive)
```

**EnumFilter:**
```python
EnumFilter(User.status)
# Query: ?status=active
# Auto-transforms string to enum using transform_string_enum
```

**JsonDataFilter:**
```python
JsonDataFilter(User.metadata)
# Query: ?metadata=role==admin
# Query: ?metadata=level>=5
# Supports: ==, !=, <=, >=, <, >
```

**PostgresqlFastTextSearchFilter:**
```python
PostgresqlFastTextSearchFilter(columns=[User.title, User.description])
# Query: ?search_text=hello%20world
# Uses: websearch_to_tsquery with Russian config
```

### Filter Descriptor Syntax (JsonDataFilter)

```
key_path.operator=value
```

**Examples:**
```
# Equality
metadata.role==admin

# Numeric comparison
metadata.level>=5
metadata.price<100.50

# Nested paths
metadata.user.profile.age==30

# Null check
metadata.deleted_at==null
```

---

## Related Documentation

- **[Validators & Transformers](validators_transformers.md)** — Input validation used by filters
- **[dpath](dpath.md)** — Nested dictionary access for parameter extraction
- **[Models](../core/models.md)** — SQLAlchemy model definitions
- **[Views](../core/views.md)** — Using filters in REST views
