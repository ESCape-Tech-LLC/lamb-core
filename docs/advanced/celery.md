# Celery Integration

Lamb provides seamless integration with Celery for asynchronous task processing with support for Redis/Valkey brokers, multiple queues, and structured logging.

## Broker Configuration

```python
# settings.py
LAMB_BROKER_URL = "redis://localhost:6379/0"
LAMB_BROKER_RESULT_URL = "redis://localhost:6379/1"
LAMB_BROKER_TRANSPORT_OPTIONS = {}
LAMB_BROKER_RESULT_TRANSPORT_OPTIONS = {}
```

### Using Redis Config

```python
from lamb.service.redis.config import RedisConfig, Mode

LAMB_REDIS_CONFIG = {
    "broker": RedisConfig(
        host="redis.local",
        port=6379,
        mode=Mode.GENERIC,
        password="broker_pass",
        default_db=0,
    ),
    "result": RedisConfig(
        host="redis.local",
        port=6379,
        mode=Mode.GENERIC,
        password="broker_pass",
        default_db=1,
    ),
}

LAMB_BROKER_URL = LAMB_REDIS_CONFIG["broker"].broker_url
LAMB_BROKER_RESULT_URL = LAMB_REDIS_CONFIG["result"].url
```

## Celery App Configuration

Create `celery_config.py`:

```python
# celery_config.py
import enum
import os

from celery import Celery
from celery.signals import after_setup_logger, after_setup_task_logger
from django.conf import settings
from kombu import Exchange, Queue

import lamb.log.constants
from lamb.log.formatters import CeleryJsonFormatter, CeleryMultilineFormatter

__all__ = ["CeleryQueues", "celery_app"]

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myapp.settings")


@enum.unique
class CeleryQueues(enum.StrEnum):
    default = "default"
    email = "email"
    maintenance = "maintenance"


celery_app = Celery(
    main="myapp",
    broker=settings.LAMB_BROKER_URL,
    backend=settings.LAMB_BROKER_RESULT_URL,
    broker_connection_retry_on_startup=True,
    task_serializer="json",
    accept_content=["json"],
    enable_utc=True,
    task_queues=tuple([Queue(q, exchange=Exchange(q), routing_key=q) for q in CeleryQueues.__members__]),
    task_default_queue=CeleryQueues.default,
    task_default_exchange=CeleryQueues.default,
    task_default_routing_key=CeleryQueues.default,
    autodiscover_tasks=lambda: settings.INSTALLED_APPS,
    worker_log_format=lamb.log.constants.LAMB_LOG_FORMAT_CELERY_MAIN_SIMPLE,
    worker_task_log_format=lamb.log.constants.LAMB_LOG_FORMAT_CELERY_TASK_SIMPLE,
    broker_transport_options=settings.LAMB_BROKER_TRANSPORT_OPTIONS,
    result_backend_transport_options=settings.LAMB_BROKER_RESULT_TRANSPORT_OPTIONS,
)

# Scheduled tasks
celery_app.conf.beat_schedule = {
    "cleanup-expired-sessions": {
        "task": "modules.auth.tasks.cleanup_expired_sessions_task",
        "schedule": 300.0,  # Every 5 minutes
        "options": {"queue": CeleryQueues.maintenance},
    },
}

# Logging formatter
celery_formatter_cls = CeleryJsonFormatter if settings.LAMB_LOG_JSON_ENABLE else CeleryMultilineFormatter


@after_setup_task_logger.connect
def setup_task_logger(logger, *args, **kwargs):
    for handler in logger.handlers:
        handler.setFormatter(celery_formatter_cls(lamb.log.constants.LAMB_LOG_FORMAT_CELERY_TASK_SIMPLE))


@after_setup_logger.connect
def setup_logger(logger, *args, **kwargs):
    for handler in logger.handlers:
        handler.setFormatter(celery_formatter_cls(lamb.log.constants.LAMB_LOG_FORMAT_CELERY_MAIN_SIMPLE))
```

## Register Celery in Django

```python
# myproject/__init__.py
from .celery_config import celery_app  # noqa: F401
```

## Define Tasks

```python
# modules/roles/tasks.py
from celery import shared_task
from myapp.celery_config import CeleryQueues


@shared_task(queue=CeleryQueues.email)
def send_welcome_email(user_id: str):
    user = User.objects.get(user_id=user_id)
    # Send email logic
    pass


@shared_task(queue=CeleryQueues.maintenance)
def cleanup_expired_sessions_task():
    # Maintenance task logic
    pass
```

## Running Workers

```bash
# Development
celery -A myapp worker -l info -Q default,email,maintenance

# Production
celery -A myapp worker -l info -Q default,email,maintenance \
  --concurrency=4 --prefetch-multiplier=1

# Celery Beat (scheduled tasks)
celery -A myapp beat -l info
```

---
