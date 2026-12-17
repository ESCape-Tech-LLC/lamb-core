"""Views exercising the exception-to-response conversion chain.

Ported from .tests_legacy/middleware/views.py for full-stack middleware tests.
Also hosts the S3 upload fixture view for the e2e upload chain tests and the
device info fixture views (echo/store/read) for the device info middleware
chain tests. The device info views come in sync/async PAIRS with 1:1 response
contracts: async trio (DeviceEchoView/DeviceStoreView/DeviceReadView -
a_rest_allowed_http_methods + async def handlers, ASGI test path / AsyncClient)
and sync trio (DeviceEchoSyncView/DeviceStoreSyncView/DeviceReadSyncView -
rest_allowed_http_methods + def handlers, WSGI test path / Client). Class
naming follows the reference-project convention (Project Databases / Project
Messenger / Project Special: every view class carries the View suffix, e.g.
DatabaseView, UserListView); those projects are uniformly async, so the Sync
indicator suffix marks the sync pair.
"""

import sqlalchemy as sa
from django.conf import settings

from lamb import exc
from lamb.execution_time.model import LambExecutionTimeMetric
from lamb.rest.decorators import a_rest_allowed_http_methods, rest_allowed_http_methods
from lamb.rest.rest_view import RestView
from lamb.service.aws.s3engine import S3Engine
from lamb.utils import LambRequest


@rest_allowed_http_methods(["GET", "POST"])
class InvalidParam(RestView):
    """Raises a client error - exercises the ApiError-to-400 JSON conversion chain"""

    def get(self, request: LambRequest, *args, **kwargs):
        raise exc.InvalidParamTypeError("")

    def post(self, request: LambRequest, *args, **kwargs):
        raise exc.InvalidParamTypeError("")


def unknown(request: LambRequest, *args, **kwargs):
    """Raises an untyped exception - exercises the wrap-to-ServerError 500 chain"""
    raise Exception("Unknown")  # noqa: TRY002 - untyped error is the point of this fixture view


@rest_allowed_http_methods(["POST"])
class Upload(RestView):
    """E2E upload fixture: multipart file → S3 (MinIO) → presigned URL back.

    Exercises the full chain: Django multipart parsing (InMemoryUploadedFile
    vs TemporaryUploadedFile depending on FILE_UPLOAD_MAX_MEMORY_SIZE),
    S3Engine.put_object body normalization, and presigned URL generation
    against the real MinIO endpoint. The response dict is JSON-encoded by
    LambRestApiJsonMiddleware (api app is in LAMB_RESPONSE_APPLY_TO_APPS).
    """

    def post(self, request: LambRequest, *args, **kwargs):
        upload = request.FILES["file"]
        engine = S3Engine(config=settings.LAMB_S3_CONFIG["test-bucket"])
        path = f"e2e/{upload.name}"
        etag = engine.put_object(body=upload, path=path, file_type=upload.content_type)
        url = engine.generate_presigned_url(path=path, expires_in=300)
        return {
            "etag": etag,
            "path": path,
            "upload_class": type(upload).__name__,
            "size": upload.size,
            "url": url,
        }


@a_rest_allowed_http_methods(["GET"])
class DeviceEchoView(RestView):
    """Echoes the request's parsed device info - covers the headers-to-middleware leg.

    Async canon: ``a_rest_allowed_http_methods`` + ``async def`` handler, exercised
    through the ASGI test path (``AsyncClient``). Returns
    ``request.lamb_device_info.response_encode()`` (a dict with ``device_locale``
    as a canonical BCP 47 hyphen string (AP-009); ip/geo fields are hidden).
    Requires ``LambDeviceInfoMiddleware``
    in the chain - see ``tests/e2e/middleware/test_device_info_chain.py``.
    Sync pair: ``DeviceEchoSyncView`` (1:1 response contract).
    """

    async def get(self, request: LambRequest, *args, **kwargs):
        return request.lamb_device_info.response_encode()


@a_rest_allowed_http_methods(["POST"])
class DeviceStoreView(RestView):
    """Stores the request's device info into a ``LambExecutionTimeMetric`` row.

    Async canon: ``a_rest_allowed_http_methods`` + ``async def`` handler. Covers
    the middleware-to-DB leg of the device info chain: the view attaches
    ``request.lamb_device_info`` to a fresh metric and commits explicitly -
    ``LambSQLAlchemyMiddleware`` only closes the session, it never commits.
    Under the ASGI chain the attached session is an ``AsyncSession``
    (``LambSQLAlchemyMiddleware.__acall__``): ``add()`` is sync, ``commit()`` is
    awaited. Returns the stored metric's PK (filled by the Identity column after
    commit; the async session maker sets ``expire_on_commit=False``).
    Sync pair: ``DeviceStoreSyncView`` (1:1 response contract).
    """

    async def post(self, request: LambRequest, *args, **kwargs):
        metric = LambExecutionTimeMetric()
        metric.device_info = request.lamb_device_info
        metric.http_method = request.method
        metric.status_code = 200
        request.lamb_db_session.add(metric)
        await request.lamb_db_session.commit()
        return {"metric_id": metric.metric_id}


@a_rest_allowed_http_methods(["GET"])
class DeviceReadView(RestView):
    """Reads stored device info back in the CURRENT request's DB session.

    Async canon: ``a_rest_allowed_http_methods`` + ``async def`` handler. Covers
    the DB-to-response leg: every HTTP request gets a fresh pooled session with
    a clean identity map (``LambSQLAlchemyMiddleware``), so the read always hits
    PostgreSQL - this is what makes the e2e chain verify the "no SQLAlchemy
    caching" stakeholder requirement. Under the ASGI chain the session is an
    ``AsyncSession``: the query is awaited.

    Contract: a missing/non-numeric or unknown ``metric_id`` raises
    ``InvalidParamValueError`` (400 through the error chain); a metric with a
    NULL ``device_info`` column returns ``{"device_info": None}``.
    Sync pair: ``DeviceReadSyncView`` (1:1 response contract).
    """

    async def get(self, request: LambRequest, *args, **kwargs):
        metric_id = request.GET.get("metric_id")
        if metric_id is None or not metric_id.isdigit():
            raise exc.InvalidParamValueError("metric_id query parameter is required")

        stmt = sa.select(LambExecutionTimeMetric).where(LambExecutionTimeMetric.metric_id == int(metric_id))
        result = await request.lamb_db_session.execute(stmt)
        metric = result.scalar_one_or_none()
        if metric is None:
            raise exc.InvalidParamValueError(f"Metric not found: {metric_id}")
        if metric.device_info is None:
            return {"device_info": None}
        return metric.device_info.response_encode()


# Sync pair of the async trio above: same routes shape (``*_sync`` URLs), same
# 1:1 response contracts, sync canon (rest_allowed_http_methods + def handlers).
# Under the WSGI sync chain LambSQLAlchemyMiddleware attaches a sync Session
# (lamb/middleware/base.py:59 - async mode is detected from the next-layer
# callable; lamb/db/context.py:21-26 - sync context), so add/commit/execute are
# sync calls.


@rest_allowed_http_methods(["GET"])
class DeviceEchoSyncView(RestView):
    """Sync pair of ``DeviceEchoView`` - echoes the parsed device info.

    Sync canon: ``rest_allowed_http_methods`` + ``def`` handler, exercised
    through the WSGI test path (``django.test.Client``). Response contract is
    1:1 identical to the async pair: ``request.lamb_device_info.response_encode()``.
    """

    def get(self, request: LambRequest, *args, **kwargs):
        return request.lamb_device_info.response_encode()


@rest_allowed_http_methods(["POST"])
class DeviceStoreSyncView(RestView):
    """Sync pair of ``DeviceStoreView`` - stores device info into a metric row.

    Sync canon: ``rest_allowed_http_methods`` + ``def`` handler; the attached
    session is a sync ``Session``: ``add()``/``commit()`` are sync. Response
    contract is 1:1 identical to the async pair: ``{"metric_id": ...}`` with
    status 200 (PK filled by the Identity column after commit).
    """

    def post(self, request: LambRequest, *args, **kwargs):
        metric = LambExecutionTimeMetric()
        metric.device_info = request.lamb_device_info
        metric.http_method = request.method
        metric.status_code = 200
        request.lamb_db_session.add(metric)
        request.lamb_db_session.commit()
        return {"metric_id": metric.metric_id}


@rest_allowed_http_methods(["GET"])
class DeviceReadSyncView(RestView):
    """Sync pair of ``DeviceReadView`` - reads stored device info back.

    Sync canon: ``rest_allowed_http_methods`` + ``def`` handler; the query runs
    on the sync ``Session`` attached by the WSGI chain. Response contract is
    1:1 identical to the async pair: 400 (``InvalidParamValueError``) for a
    missing/non-numeric or unknown ``metric_id``; ``{"device_info": None}`` for
    a NULL column; otherwise ``response_encode()``.
    """

    def get(self, request: LambRequest, *args, **kwargs):
        metric_id = request.GET.get("metric_id")
        if metric_id is None or not metric_id.isdigit():
            raise exc.InvalidParamValueError("metric_id query parameter is required")

        stmt = sa.select(LambExecutionTimeMetric).where(LambExecutionTimeMetric.metric_id == int(metric_id))
        metric = request.lamb_db_session.execute(stmt).scalar_one_or_none()
        if metric is None:
            raise exc.InvalidParamValueError(f"Metric not found: {metric_id}")
        if metric.device_info is None:
            return {"device_info": None}
        return metric.device_info.response_encode()


# Execution-time middleware e2e fixtures (see tests/e2e/middleware/
# test_execution_time_chain.py): minimal ping endpoints - the metric row under
# test is produced exclusively by LambExecutionTimeMiddleware storage, never
# by the view itself. Async/sync pair with a 1:1 response contract.


@a_rest_allowed_http_methods(["GET"])
class ExecutionTimePingView(RestView):
    """Minimal async endpoint for the execution-time middleware e2e chain tests.

    Async canon: ``a_rest_allowed_http_methods`` + ``async def`` handler,
    exercised through the ASGI test path (``AsyncClient``). Response is a
    plain dict JSON-encoded by ``LambRestApiJsonMiddleware``.
    Sync pair: ``ExecutionTimePingSyncView`` (1:1 response contract).
    """

    async def get(self, request: LambRequest, *args, **kwargs):
        return {"ok": True}


@rest_allowed_http_methods(["GET"])
class ExecutionTimePingSyncView(RestView):
    """Sync pair of ``ExecutionTimePingView`` - same response contract.

    Sync canon: ``rest_allowed_http_methods`` + ``def`` handler, exercised
    through the WSGI test path (``django.test.Client``).
    """

    def get(self, request: LambRequest, *args, **kwargs):
        return {"ok": True}
