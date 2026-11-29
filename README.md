<p align="center">
  <img width="200" src="logo.svg" alt="Lamb Logo">
</p>

<p align="center">
<em>Lamb REST Framework</em>
</p>


Lamb is a framework layer on top of Django for building JSON-first REST API backends. Lamb **does not replace** Django entirely, but extends it:

- **Replaces ORM**: SQLAlchemy instead of Django ORM for database access.
- **Adds async-native**: async sessions, Redis, S3, and HTTP clients.
- **JSON-first**: automatic JSON serialization/deserialization, TypedDict schemas, custom error codes.
- **Microservice-ready**: built-in support for X-Ray tracing, Redis caching, S3 storage, pub/sub.

**Lamb does not change** Django routing, middleware infrastructure, or lifecycle. You continue to use `urls.py`,
`Middleware`, `AppConfig` — but with SQLAlchemy, async patterns, and JSON-oriented utilities.

## Installation

### Install using `uv`

```bash
uv add git+https://github.com/ESCape-Tech-LLC/lamb-core.git
```

### Install using `pip`

```bash
pip install git+https://github.com/ESCape-Tech-LLC/lamb-core.git
```

or via `requirements.txt`:

```
...
git+https://github.com/ESCape-Tech-LLC/lamb-core.git
...
```

### Install using `poetry`

```bash
poetry add git+https://github.com/ESCape-Tech-LLC/lamb-core.git
```

### Add `lamb` to your project via `settings.py`:

```python
INSTALLED_APPS = [
    "lamb.LambAppConfig",
    "modules.core",
    "modules.main",
    # ... other apps
]

MIDDLEWARE = [
    "lamb.middleware.grequest.LambGRequestMiddleware",
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    "lamb.middleware.device_info.LambDeviceInfoMiddleware",
    "django_asgi_lifespan.middleware.LifespanStateMiddleware",
    "lamb.middleware.xray.LambXRayMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
    # ... custom middleware
]
```

## Getting Started

Here's a minimal example to get you started with Lamb:

1. Create your first model in `models.py`:

```python
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import VARCHAR
from lamb.db.session import DeclarativeBase
from lamb.json.mixins import ResponseEncodableMixin


class AppBase(ResponseEncodableMixin, DeclarativeBase):
    __abstract__ = True


class Book(AppBase):
    __tablename__ = "app_books"

    book_id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(VARCHAR(255))
    isbn: Mapped[str] = mapped_column(VARCHAR(13))
```

2. Create your first view in `views.py`:

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods
from lamb.utils import parse_body_as_json, dpath_value
from sqlalchemy import select


@a_rest_allowed_http_methods(["GET", "POST"])
class BookView(RestView):
    async def get(self, request, book_id):
        db_session = request.lamb_db_session
        result = await db_session.execute(select(Book).where(Book.book_id == book_id))
        book = result.scalar_one_or_none()
        if not book:
            from lamb.exc import NotExistError

            raise NotExistError(f"Book {book_id} not found")
        return book

    async def post(self, request):
        json_body = parse_body_as_json(request)
        book = Book(
            title=dpath_value(json_body, "title", str),
            isbn=dpath_value(json_body, "isbn", str),
        )
        await request.lamb_db_session.add(book)
        await request.lamb_db_session.commit()
        return book
```

3. Add URL routing in `urls.py`:

```python
from django.urls import path
from .views import BookView

app_name = "api"

urlpatterns = [
    path("books/", BookView, name="book_list"),
    path("books/<int:book_id>/", BookView, name="book"),
]
```

---

## Documentation

For detailed documentation, see:

- [Models](./docs/core/models.md)
- [Views](./docs/core/views.md)
- [Middleware](./docs/core/middleware.md)
- [Exceptions](./docs/core/exceptions.md)
- [Logging](./docs/core/logging.md)
- [Database](./docs/services/database.md)
- [Redis](./docs/services/redis.md)
- [S3](./docs/services/s3.md)
- [Kafka](./docs/services/kafka.md)
- [DPath](./docs/utilities/dpath.md)
- [Database Collections tools](./docs/utilities/collections.md)
- [Validators](./docs/utilities/validators.md)
- [Settings](./docs/reference/settings.md)
- [Error Codes](./docs/reference/error-codes.md)
- [ASGI Runners](./docs/advanced/asgi-runners.md)
- [Snippets: Lifespan](./docs/advanced/lifespan.md)
- [Snippets: Celery](./docs/advanced/celery.md)
