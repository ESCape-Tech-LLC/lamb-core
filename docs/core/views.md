# Views

Lamb provides async-first REST views built on top of Django's class-based views.

## RestView Base Class

`RestView` is the base class for all REST API views. It provides:

- **Request dispatching** — Routes HTTP methods to `get()`, `post()`, `put()`, etc.
- **Lazy body parsing** — `self.parsed_body` property for JSON/multipart
- **Database session access** — `self.db_session` for default DB, `request.lamb_db_session_map` for multiple
- **Response serialization** — Automatic JSON encoding via middleware

### Key Difference from Django CBV

**No `as_view()` required in `urls.py`**. The `@a_rest_allowed_http_methods` decorator handles view instantiation automatically:

```python
# urls.py — Lamb way (no as_view())
from django.urls import path
from lamb.rest.decorators import a_rest_allowed_http_methods
from .views import UserView

urlpatterns = [
    path("users/<int:user_id>/", UserView),  # ✅ Pass class directly
]

# Django traditional way (not needed with Lamb)
# path("users/<int:user_id>/", UserView.as_view()),  # ❌ Don't use
```

### How Decorators Work

Lamb provides two versions of the HTTP method decorator:

1. **`@rest_allowed_http_methods`** — Synchronous version for sync views
2. **`@a_rest_allowed_http_methods`** — Async version for async views (recommended)

Both decorators:
- Call `as_request_callable()` internally to instantiate the view class
- Validate HTTP method against allowed list
- Return 405 Method Not Allowed for unsupported methods
- Handle OPTIONS requests automatically with Allow header

```python
from lamb.rest.decorators import rest_allowed_http_methods, a_rest_allowed_http_methods


# Sync version (legacy)
@rest_allowed_http_methods(["GET", "POST"])
class SyncUserView(RestView):
    def get(self, request):
        return {"sync": True}


# Async version (recommended)
@a_rest_allowed_http_methods(["GET", "POST"])
class AsyncUserView(RestView):
    async def get(self, request):
        return {"async": True}
```

The `as_request_callable()` method:
- Creates view instance
- Attaches request to `self.request`
- Calls `dispatch()` to route to appropriate handler (`get()`, `post()`, etc.)

---

## Basic View

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET", "POST", "PUT", "PATCH", "DELETE"])
class BookView(RestView):
    async def get(self, request, book_id):
        # Your logic here
        return {"book_id": book_id}

    async def post(self, request):
        # Your logic here
        return {"status": "created"}
```

---

## HTTP Method Decorator

Use `@a_rest_allowed_http_methods` to specify allowed HTTP methods:

```python
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET", "POST"])
class UserView(RestView):
    async def get(self, request):
        pass

    async def post(self, request):
        pass
```

Unsupported methods automatically return `405 Method Not Allowed`.

---

## Request Body Parsing

### Using `self.parsed_body` (Recommended)

Access parsed JSON body via lazy property:

```python
from lamb.utils import dpath_value


@a_rest_allowed_http_methods(["POST"])
class BookView(RestView):
    async def post(self, request):
        # Lazy parsing on first access
        body = self.parsed_body

        # Safe nested access with type conversion
        title = dpath_value(body, "title", str)
        author_id = dpath_value(body, "author.id", int)
        price = dpath_value(body, "price", float, default=0.0)
```

**Benefits:**

- ✅ Parsed once (cached via `@lazy`)
- ✅ Handles both JSON and multipart/form-data (in this form would parse special `payload` field, other parts can be accessed with default Django `POST`, `FILES` fields)

### Manual Parsing (Alternative)

```python
from lamb.utils import parse_body_as_json


async def post(self, request):
    json_body = parse_body_as_json(request)
    title = json_body.get("title")
```

---

## Response Types

### Automatic JSON Serialization

Return dictionaries or model instances directly:

```python
async def get(self, request, user_id):
    user = await self._get_user(user_id)
    return user  # Auto-serialized to JSON
```

### Explicit JsonResponse

```python
from lamb.json import JsonResponse


async def delete(self, request, book_id):
    await self._delete_book(book_id)
    return JsonResponse(status=204)
```

### Custom Status Codes

```python
async def post(self, request):
    book = await self._create_book(request)
    return JsonResponse(book, status=201)
```

### Custom Encoder Callback

Use `callback` parameter in `JsonResponse` to modify encoded objects before serialization. This is useful for adding computed fields or including relationships that aren't part of the model's default serialization.

**Callback signature:** `(obj, encoded_obj, request) -> dict`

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

        # Add user-specific data when request is available
        if isinstance(obj, User) and request is not None:
            encoded_obj["is_favorite"] = request.user.is_favorite(obj)

        return encoded_obj

    async def get(self, request, book_id):
        book = await self._find_book(book_id)

        # Use callback to add computed fields
        return JsonResponse(
            data=book,
            status=200,
            callback=self._callback,
            request=request,
        )
```

---

## Database Access

### Single Database (Default)

Access SQLAlchemy session via `self.db_session` or `request.lamb_db_session`:

```python
from sqlalchemy import select


async def get(self, request, book_id):
    db_session = self.db_session  # or: request.lamb_db_session
    result = await db_session.execute(select(Book).where(Book.book_id == book_id))
    book = result.scalar_one_or_none()
    return book
```

> **Important:** Lamb **does not auto-commit**. You must explicitly commit:
> ```python
> await request.lamb_db_session.commit()
> ```

### Multiple Databases

Access multiple database connections via `request.lamb_db_session_map`:

```python
from sqlalchemy import select


class BookView(RestView):
    async def get(self, request, book_id):
        # Read from replica
        replica_session = request.lamb_db_session_map["replica"]
        result = await replica_session.execute(select(Book).where(Book.book_id == book_id))
        book = result.scalar_one_or_none()

        # Write to default
        default_session = request.lamb_db_session_map["default"]
        await default_session.execute(update(Book).where(Book.book_id == book_id).values(views=Book.views + 1))
        await default_session.commit()

        return book
```

**Configuration:**

```python
# settings.py
LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_HOST", "localhost"),
        # ...
    },
    "replica": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_REPLICA_HOST", "localhost"),
        # ...
    },
}
```

---


## Complete Example

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods
from lamb.json import JsonResponse
from lamb.utils import dpath_value
from sqlalchemy import select, update
from lamb.exc import NotExistError, BusinessLogicError


@a_rest_allowed_http_methods(["GET", "POST", "PATCH", "DELETE"])
class BookView(RestView):
    async def _find_book(self, request, book_id):
        db_session = self.db_session
        result = await db_session.execute(select(Book).where(Book.book_id == book_id))
        book = result.scalar_one_or_none()
        if not book:
            raise NotExistError(f"Book {book_id} not found")
        return book

    async def get(self, request, book_id):
        book = await self._find_book(request, book_id)
        return book

    async def post(self, request):
        # Using self.parsed_body for lazy parsing
        body = self.parsed_body

        book = Book(
            title=dpath_value(body, "title", str),
            isbn=dpath_value(body, "isbn", str, default=None),
            author_id=dpath_value(body, "author.id", int),
        )
        await self.db_session.add(book)
        await self.db_session.commit()
        return JsonResponse(book, status=201)

    async def patch(self, request, book_id):
        book = await self._find_book(request, book_id)
        body = self.parsed_body

        # Update only provided fields
        if "title" in body:
            book.title = dpath_value(body, "title", str)
        if "isbn" in body:
            book.isbn = dpath_value(body, "isbn", str)

        await self.db_session.commit()
        return book

    async def delete(self, request, book_id):
        book = await self._find_book(request, book_id)
        await self.db_session.delete(book)
        await self.db_session.commit()
        return JsonResponse(status=204)
```

---


