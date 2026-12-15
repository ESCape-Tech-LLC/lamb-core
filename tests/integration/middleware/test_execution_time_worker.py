"""Integration: async DB writer worker against REAL PostgreSQL.

The worker (``LambExecutionTimeMiddleware.async_db_writer_worker``) consumes
``async_db_writer_queue`` in batches (<= 500), persists them with
``lamb_db_context(pooled=False)`` sessions and calls ``task_done()`` per item,
so ``queue.join()`` is a sound completion signal (stdlib path, no test tuning).

Requires the dockerized test PostgreSQL (docker-compose.test.yml, localhost:35432);
skips when the server is unreachable (tests/integration/service/postgres/conftest.py
style). The ``lamb_execution_time_metric`` table is created/cleaned/dropped per
test (same pattern as tests/e2e/middleware/test_device_info_chain.py).
"""

import asyncio
import contextlib
from unittest.mock import Mock

import pytest
import sqlalchemy as sa
from django.test import override_settings

import lamb.middleware.execution_time as et
from lamb.db.context import lamb_db_context
from lamb.db.session import get_engine
from lamb.execution_time.model import LambExecutionTimeMetric
from lamb.middleware.execution_time import LambExecutionTimeMiddleware


def _noop(request):
    """Trivial sync get_response for direct middleware instantiation."""
    from django.http import HttpResponse

    return HttpResponse()


@pytest.fixture(scope="function")
def execution_time_metric_table():
    """Create, clean and drop ``lamb_execution_time_metric`` around a test.

    Skips the test when PostgreSQL is unavailable. ``create_all`` is scoped to
    the single table via ``tables=`` (the metadata is shared with contrib
    models); the hypertable event listener is inert (LAMB_EXECUTION_TIME_TIMESCALE
    defaults to False).
    """
    engine = get_engine(db_key="default", pooled=False, sync=True)
    table = LambExecutionTimeMetric.__table__
    try:
        with engine.connect() as conn:
            conn.execute(sa.text("SELECT 1"))
    except Exception as e:
        pytest.skip(f"PostgreSQL not available: {e}")

    table.metadata.create_all(bind=engine, tables=[table])
    try:
        with engine.begin() as conn:
            conn.execute(sa.text("DELETE FROM lamb_execution_time_metric"))
        yield
    finally:
        table.drop(bind=engine, checkfirst=True)


@pytest.fixture(autouse=True)
async def reset_writer_globals():
    """Isolate module-level writer globals between tests.

    ``async_db_writer_queue`` / ``async_db_writer_task`` are process-wide state:
    cancel a leftover worker, then rebind both globals to fresh values so
    ``unfinished_tasks``/queue contents cannot leak across tests.
    """
    old_task = et.async_db_writer_task
    if old_task is not None and not old_task.done():
        old_task.cancel()
        with contextlib.suppress(Exception):
            await old_task

    et.async_db_writer_queue = asyncio.Queue()
    et.async_db_writer_task = None
    try:
        yield
    finally:
        task = et.async_db_writer_task
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(Exception):
                await task
        et.async_db_writer_queue = asyncio.Queue()
        et.async_db_writer_task = None


def _build_metric(http_method="GET", status_code=200, elapsed_time=1.0):
    """Build a finalized-shaped metric record for enqueuing."""
    metric = LambExecutionTimeMetric()
    metric.http_method = http_method
    metric.status_code = status_code
    metric.elapsed_time = elapsed_time
    return metric


class TestAsyncDbWriterWorkerIntegration:
    """Worker -> real PostgreSQL persistence via the public storage path."""

    async def test_worker_persists_enqueued_metrics(self, execution_time_metric_table):
        """N metrics enqueued through _a_metrics_store_db all land in the table.

        Completion is detected with the stdlib ``queue.join()`` + wait_for
        timeout: the worker's success branch calls ``task_done()`` per item
        after commit, so join() completing proves every row was committed.
        """
        # Arrange
        with override_settings(LAMB_EXECUTION_TIME_STORE=True, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = Mock(method="GET")

            # Act - enqueue 5 metrics through the public gate
            for index in range(5):
                await middleware._a_metrics_store_db(request, _build_metric(elapsed_time=0.01 * (index + 1)))

            await asyncio.wait_for(et.async_db_writer_queue.join(), timeout=10)

        # Assert - rows committed to real PostgreSQL (fresh non-pooled session)
        async with lamb_db_context(pooled=False, db_key="default") as session:
            result = await session.execute(sa.select(LambExecutionTimeMetric))
            rows = result.scalars().all()

        assert len(rows) == 5
        assert {row.http_method for row in rows} == {"GET"}
        assert {row.status_code for row in rows} == {200}
        assert sorted(row.elapsed_time for row in rows) == pytest.approx([0.01, 0.02, 0.03, 0.04, 0.05])

    async def test_worker_batch_cap_commits_all_rows(self, execution_time_metric_table):
        """600 enqueued metrics are committed in capped batches (500 + 100).

        join() completing after both batches proves every row was committed;
        the per-batch cap itself is pinned in the unit suite.
        """
        # Arrange
        with override_settings(LAMB_EXECUTION_TIME_STORE=True, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = Mock(method="GET")

            # Act
            for _ in range(600):
                await middleware._a_metrics_store_db(request, _build_metric())

            await asyncio.wait_for(et.async_db_writer_queue.join(), timeout=30)

        # Assert
        async with lamb_db_context(pooled=False, db_key="default") as session:
            result = await session.execute(sa.select(LambExecutionTimeMetric))
            rows = result.scalars().all()

        assert len(rows) == 600
