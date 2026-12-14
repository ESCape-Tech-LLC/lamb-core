# Lifespan Manager

> **Note:** Lifespan manager is **not part of the framework** — it's a recommended pattern for managing shared resources in ASGI applications.

## Purpose

Manage shared resources (S3 clients, aiohttp sessions, Redis brokers) across the application lifecycle:

- **Attach** resources on startup
- **Yield** state to requests
- **Detach** resources on shutdown

## Implementation

```python
# modules/core/lifespan_manager.py
import contextlib
import logging
from collections import defaultdict

import aiohttp
from django.conf import settings

from lamb.service.aws.s3engine import AsyncS3Engine

logger = logging.getLogger(__name__)

__all__ = ["lifespan_manager"]


@contextlib.asynccontextmanager
async def lifespan_manager():
    state = defaultdict(dict)

    # Attach: aiohttp session
    connector = aiohttp.TCPConnector(limit=200)
    aiohttp_session = aiohttp.ClientSession(
        connector=connector,
        trust_env=True,
    )
    state["aiohttp"]["session"] = aiohttp_session
    logger.debug(f"lifespan_manager. attached. aiohttp_session={aiohttp_session}")

    # Attach: async S3 clients
    stack = contextlib.AsyncExitStack()
    boto3_contexts = []
    for bucket, conn_cfg in settings.LAMB_S3_CONFIG.items():
        aws_client_creator = AsyncS3Engine.construct_async_creator(conn_cfg)
        aws_client = await stack.enter_async_context(aws_client_creator)
        s3_engine = AsyncS3Engine(config=conn_cfg, client=aws_client)

        s3_record = {
            "conn_cfg": conn_cfg,
            "aws_client": aws_client,
            "s3_engine": s3_engine,
        }
        state["aioboto3"][bucket] = s3_record
        logger.debug(f"lifespan_manager. attached. aioboto3 S3 client: {bucket=}")
        boto3_contexts.append(aws_client)

    # Attach: push broker
    from modules.push.utils import get_broker

    push_broker = get_broker()
    await push_broker.connect()
    logger.debug(f"lifespan_manager. attached. push broker={push_broker}")

    # Yield state to requests
    try:
        yield state
    finally:
        logger.info(f"lifespan_manager. closing contexts")
        await push_broker.stop()
        await aiohttp_session.close()
        for ctx in boto3_contexts:
            await ctx.close()
```

## Registration

```python
# modules/core/apps.py
from django.apps import AppConfig
from django_asgi_lifespan.register import register_lifespan_manager

from modules.core.lifespan_manager import lifespan_manager


class CoreAppConfig(AppConfig):
    name = "modules.core"

    def ready(self):
        register_lifespan_manager(context_manager=lifespan_manager)
```

## Usage in Views

```python
@a_rest_allowed_http_methods(["GET", "POST"])
class MediaView(RestView):
    async def post(self, request):
        # Access S3 engine from lifespan state
        s3_state = request.state["aioboto3"]["media_minio"]
        s3_engine: AsyncS3Engine = s3_state["s3_engine"]

        file_obj = request.FILES["file"]
        file_path = f"uploads/{uuid.uuid4()}.jpg"
        await s3_engine.put_object(path=file_path, body=file_obj, file_type=file_obj.content_type)

        return {"file_path": file_path}

    async def get(self, request, file_path):
        # Use aiohttp session from lifespan state
        session = request.state["aiohttp"]["session"]

        async with session.get(f"http://minio.local:9000/media/{file_path}") as resp:
            content = await resp.read()
            return JsonResponse(content)
```

---
