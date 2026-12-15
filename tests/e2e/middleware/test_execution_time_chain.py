"""E2E execution-time chain: HTTP request -> LambExecutionTimeMiddleware -> PostgreSQL -> row.

Full-chain verification of the storage contract on branch ``fix/execution_time``:

1. Sync (WSGI) request with ``LAMB_EXECUTION_TIME_STORE=True`` -> the sync
   storage path (``_metrics_store_db``) commits a ``lamb_execution_time_metric``
   row inline (http_method / status_code / elapsed_time).
2. Async (ASGI) request with ``LAMB_EXECUTION_TIME_STORE=True`` -> the async
   storage path (``_a_metrics_store_db``) enqueues the metric and a background
   worker task commits it; the row appears after the STDLIB completion signal
   ``await asyncio.wait_for(async_db_writer_queue.join(), timeout=5)`` (the
   worker's success branch calls ``task_done()`` per item - no test tuning,
   production code is not changed).
3. ``LAMB_EXECUTION_TIME_STORE=False`` (sync AND async) -> no rows; the async
   worker task is never created (gate checked before task creation).
4. Method listed in ``LAMB_EXECUTION_TIME_SKIP_METHODS`` -> no rows.

Chain order note: ``LambExecutionTimeMiddleware`` sits OUTSIDE
``LambRestApiJsonMiddleware`` so the response it finalizes may carry the
hidden ``_lamb_error`` attribute, and INSIDE/AFTER ``LambDeviceInfoMiddleware``
so ``request.lamb_device_info`` exists (the metric copies it unconditionally).
Fixture views: ``tests/api/views.py::ExecutionTimePingView`` /
``ExecutionTimePingSyncView`` (``/execution_time_ping[_sync]/``).

As in test_device_info_chain.py, clients are created INSIDE the tests (the
middleware chain is built lazily on the first request and cached on the
client), and ``override_settings`` is applied at METHOD level (Django only
allows class-level overrides on SimpleTestCase subclasses; pytest does not
inject fixtures into unittest-style classes).
"""

import asyncio
import contextlib

import pytest
import sqlalchemy as sa
from django.test import AsyncClient, Client, override_settings

import lamb.middleware.execution_time as et
from lamb.db.context import lamb_db_context
from lamb.db.session import get_engine
from lamb.execution_time.model import LambExecutionTimeMetric

# Full MIDDLEWARE list from tests/settings.py duplicated here: override_settings
# replaces MIDDLEWARE WHOLESALE. LambExecutionTimeMiddleware is inserted after
# LambSQLAlchemyMiddleware and BEFORE LambRestApiJsonMiddleware (it must see
# responses already converted - including ``_lamb_error`` - by the REST layer).
_MIDDLEWARE_WITH_EXECUTION_TIME = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "lamb.middleware.device_info.LambDeviceInfoMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "lamb.middleware.execution_time.LambExecutionTimeMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
]

# Deterministic device-info baseline (same rationale as test_device_info_chain.py)
_DEVICE_FLAGS = {"LAMB_DEVICE_INFO_COLLECT_IP": False, "LAMB_DEVICE_INFO_COLLECT_GEO": False}


@pytest.fixture(scope="function")
def execution_time_metric_table():
    """Create, clean and drop the ``lamb_execution_time_metric`` table around a test.

    Same pattern as the ``execution_time_metric_model`` fixture in
    test_device_info_chain.py (function scope + explicit DROP for per-test
    isolation). ``create_all`` is scoped to the single table via ``tables=``;
    the hypertable event listener is inert (LAMB_EXECUTION_TIME_TIMESCALE=False).
    """
    engine = get_engine(db_key="default", pooled=False, sync=True)
    table = LambExecutionTimeMetric.__table__
    table.metadata.create_all(bind=engine, tables=[table])
    try:
        with engine.begin() as conn:
            conn.execute(sa.text("DELETE FROM lamb_execution_time_metric"))
        yield
    finally:
        table.drop(bind=engine, checkfirst=True)


@pytest.fixture(autouse=True)
def reset_writer_globals():
    """Reset the module-level async writer globals around every test.

    ``async_db_writer_queue`` / ``async_db_writer_task`` are process-wide
    module state and would leak across tests (and across sync/async classes).
    Async tests additionally cancel + await the worker task inside their own
    body (the event loop must still be running to await a clean shutdown);
    this fixture is the safety net for the sync tests and any leftover task.
    """

    def _cancel_pending():
        task = et.async_db_writer_task
        if task is not None and not task.done():
            task.cancel()

    _cancel_pending()
    et.async_db_writer_queue = asyncio.Queue()
    et.async_db_writer_task = None
    try:
        yield
    finally:
        _cancel_pending()
        et.async_db_writer_queue = asyncio.Queue()
        et.async_db_writer_task = None


async def _shutdown_worker_task():
    """Cancel and await the worker task - clean shutdown inside the running loop."""
    task = et.async_db_writer_task
    if task is not None and not task.done():
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def _fetch_rows_sync():
    """Read all metric rows via a fresh NON-pooled session (no identity-map caching)."""
    with lamb_db_context(pooled=False, db_key="default") as session:
        return session.execute(sa.select(LambExecutionTimeMetric)).scalars().all()


async def _fetch_rows_async():
    """Async twin of ``_fetch_rows_sync``."""
    async with lamb_db_context(pooled=False, db_key="default") as session:
        result = await session.execute(sa.select(LambExecutionTimeMetric))
        return result.scalars().all()


@pytest.mark.e2e
class TestExecutionTimeChainAsyncE2E:
    """Async (ASGI) chain: worker-task storage path."""

    @override_settings(
        MIDDLEWARE=_MIDDLEWARE_WITH_EXECUTION_TIME,
        LAMB_EXECUTION_TIME_STORE=True,
        LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS",
        **_DEVICE_FLAGS,
    )
    async def test_async_request_stores_metric_via_worker(self, execution_time_metric_table):
        """Async request + STORE=True -> row committed by the background worker.

        Completion is observed through the stdlib queue completion signal
        (``join()`` + ``wait_for`` timeout) - the worker calls ``task_done()``
        after each committed batch, so join() completing proves the commit.
        """
        # Arrange - client created inside the test (lazy chain caching)
        client = AsyncClient()

        # Act
        response = await client.get("/execution_time_ping/")

        # Assert - response passed the full chain
        assert response.status_code == 200
        assert response.json() == {"ok": True}

        # Assert - worker task was started and the row lands in PostgreSQL
        assert et.async_db_writer_task is not None
        await asyncio.wait_for(et.async_db_writer_queue.join(), timeout=5)

        rows = await _fetch_rows_async()
        assert len(rows) == 1
        row = rows[0]
        assert row.http_method == "GET"
        assert row.status_code == 200
        assert row.elapsed_time > 0
        assert row.app_name == "api"
        assert row.url_name == "execution_time_ping"

        # clean worker shutdown inside the still-running loop
        await _shutdown_worker_task()

    @override_settings(
        MIDDLEWARE=_MIDDLEWARE_WITH_EXECUTION_TIME,
        LAMB_EXECUTION_TIME_STORE=False,
        LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS",
        **_DEVICE_FLAGS,
    )
    async def test_async_store_disabled_no_rows_no_task(self, execution_time_metric_table):
        """Async request + STORE=False -> no row AND no worker task created"""
        client = AsyncClient()

        response = await client.get("/execution_time_ping/")

        assert response.status_code == 200
        assert await _fetch_rows_async() == []
        # the gate is checked BEFORE task creation - nothing to clean up
        assert et.async_db_writer_task is None
        assert et.async_db_writer_queue.empty()

    @override_settings(
        MIDDLEWARE=_MIDDLEWARE_WITH_EXECUTION_TIME,
        LAMB_EXECUTION_TIME_STORE=True,
        LAMB_EXECUTION_TIME_SKIP_METHODS="GET",
        **_DEVICE_FLAGS,
    )
    async def test_async_skip_method_no_rows(self, execution_time_metric_table):
        """Async request with method in SKIP_METHODS -> no row, no worker task"""
        client = AsyncClient()

        response = await client.get("/execution_time_ping/")

        assert response.status_code == 200
        assert await _fetch_rows_async() == []
        assert et.async_db_writer_task is None
        assert et.async_db_writer_queue.empty()


@pytest.mark.e2e
class TestExecutionTimeChainSyncE2E:
    """Sync (WSGI) chain: inline storage path (``_metrics_store_db``)."""

    @override_settings(
        MIDDLEWARE=_MIDDLEWARE_WITH_EXECUTION_TIME,
        LAMB_EXECUTION_TIME_STORE=True,
        LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS",
        **_DEVICE_FLAGS,
    )
    def test_sync_request_stores_metric_inline(self, execution_time_metric_table):
        """Sync request + STORE=True -> row committed inline during the request"""
        # Arrange - client created inside the test (lazy chain caching)
        client = Client()

        # Act
        response = client.get("/execution_time_ping_sync/")

        # Assert - response passed the full chain
        assert response.status_code == 200
        assert response.json() == {"ok": True}

        # Assert - row already committed (sync storage path commits inline)
        rows = _fetch_rows_sync()
        assert len(rows) == 1
        row = rows[0]
        assert row.http_method == "GET"
        assert row.status_code == 200
        assert row.elapsed_time > 0
        assert row.app_name == "api"
        assert row.url_name == "execution_time_ping_sync"

    @override_settings(
        MIDDLEWARE=_MIDDLEWARE_WITH_EXECUTION_TIME,
        LAMB_EXECUTION_TIME_STORE=False,
        LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS",
        **_DEVICE_FLAGS,
    )
    def test_sync_store_disabled_no_rows(self, execution_time_metric_table):
        """Sync request + STORE=False -> no row"""
        client = Client()

        response = client.get("/execution_time_ping_sync/")

        assert response.status_code == 200
        assert _fetch_rows_sync() == []

    @override_settings(
        MIDDLEWARE=_MIDDLEWARE_WITH_EXECUTION_TIME,
        LAMB_EXECUTION_TIME_STORE=True,
        LAMB_EXECUTION_TIME_SKIP_METHODS="GET",
        **_DEVICE_FLAGS,
    )
    def test_sync_skip_method_no_rows(self, execution_time_metric_table):
        """Sync request with method in SKIP_METHODS -> no row"""
        client = Client()

        response = client.get("/execution_time_ping_sync/")

        assert response.status_code == 200
        assert _fetch_rows_sync() == []
