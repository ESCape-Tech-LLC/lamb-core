"""Unit tests for ``lamb.middleware.execution_time`` (``LambExecutionTimeMiddleware``).

Covers (branch ``fix/execution_time``, coverage/characterization mode):

- Task B-1: storage gate ``_should_store_metric`` + sync/async parity
  (``STORE`` in/off x method in/out of ``SKIP_METHODS``).
- Task B-2: ``LAMB_EXECUTION_TIME_STORE`` edge - missing / junk value ->
  silent False flip (``lazy_default_ro`` default), no exceptions on the request path.
- Task B-3: async writer lifecycle - gated no-op / INITIAL task creation /
  RESTART after the previous task completes.
- Task B-4: worker - batch <= 500 with add_all/commit, ``CancelledError`` exit,
  DB error -> sleep + continue.
- Task A (worker error-branch queue accounting - FIXED in this branch): the
  error branch originally consumed the failed batch WITHOUT ``task_done()`` -
  the unfinished-task count leaked and ``queue.join()`` hung forever
  (characterized + xfail'd 2026-12-16, tracked in tests/TODO.md #4). The
  stakeholder-approved fix (variant A) calls ``task_done()`` for every
  dequeued item; the failed batch's metrics are dropped - metric loss is
  ACCEPTED by design (no requeue). The tests pin the fixed contract.
- Task B-5: ``_metrics_finalize`` - ``_lamb_error`` extraction (incl. ``ApiError``
  with ``__cause__`` -> ``wrapped``), response=None status codes, context
  validation (list/dict kept, scalar -> warning + dropped), COLLECT_MARKERS
  on/off, always-appended "finish" marker.
- Task B-6: ``_metrics_log`` - total/markers levels via caplog, ``SKIP_URLS``
  suppresses the total log line ONLY (logging, not storage).
- Task B-7: module-level writer globals isolation - the autouse fixture below
  cancels the worker task, rebinds the queue/task globals to fresh values and
  patches ``lamb_db_context`` with harmless mock sessions for the whole test.

Note: ``LAMB_EXECUTION_TIME_STORE_RATES`` is intentionally NOT tested as a
feature - it is read but not consulted in the storage decision (deferred by
stakeholder decision).
"""

import asyncio
import contextlib
import logging
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest
from django.conf import settings
from django.http import HttpResponse
from django.test import override_settings

import lamb.middleware.execution_time as et
from lamb.exc import LambExceptionCodes, ServerError
from lamb.execution_time.model import LambExecutionTimeMarker, LambExecutionTimeMetric
from lamb.middleware.execution_time import LambExecutionTimeMiddleware

logger_name = "lamb.middleware.execution_time"

# batch cap inside async_db_writer_worker
WORKER_BATCH_CAP = 500


def _noop(request):
    """Trivial sync get_response for direct middleware instantiation."""
    return HttpResponse()


def _instrumented_request(method="GET"):
    """Build a Mock request shaped for ``_metrics_finalize`` / ``__call__``.

    ``headers``/``GET`` are plain dicts, ``lamb_device_info`` is None and
    ``path`` points at a non-existent route (``resolve`` failure is suppressed
    by the middleware, app_name/url_name stay "INVALID").
    """
    request = Mock()
    request.method = method
    request.headers = {}
    request.GET = {}
    request.lamb_device_info = None
    request.path = "/no-such-route-for-unit-tests/"
    return request


def _build_mock_db_context():
    """Build a MagicMock replacement for ``lamb_db_context``.

    The sync session is a plain ``MagicMock`` (sync path: ``add``/``commit``
    are not awaited); the async session has an ``AsyncMock`` ``commit`` (the
    worker awaits it) while ``add_all`` stays a plain ``MagicMock`` (the
    worker calls it without await) - no "coroutine never awaited" noise.
    """
    sync_session = MagicMock()
    async_session = MagicMock()
    async_session.commit = AsyncMock()

    ctx = MagicMock()
    ctx.return_value.__enter__.return_value = sync_session
    ctx.return_value.__aenter__ = AsyncMock(return_value=async_session)
    ctx.return_value.__exit__ = MagicMock(return_value=False)
    ctx.return_value.__aexit__ = AsyncMock(return_value=False)

    # convenience handles for assertions inside tests
    ctx.sync_session = sync_session
    ctx.async_session = async_session
    return ctx


def _track_task_done(queue):
    """Wrap ``queue.task_done`` with a call counter (public-API observation).

    Python 3.14 removed the public ``Queue.unfinished_tasks`` attribute (only
    the private ``_unfinished_tasks`` remains), so the unfinished-task state
    is observed through the public ``task_done()`` surface instead.

    Returns:
        Mutable counter dict with a "calls" key.
    """
    counter = {"calls": 0}
    original = queue.task_done

    def counting_task_done():
        counter["calls"] += 1
        original()

    queue.task_done = counting_task_done
    return counter


@pytest.fixture(autouse=True)
async def isolated_async_writer():
    """Isolate module-level writer globals and patch the DB context (Task B-7).

    ``async_db_writer_queue`` / ``async_db_writer_task`` are process-wide
    module state - without a reset they leak across tests (unfinished_tasks
    from the error-branch tests would break ``join()`` assertions later).
    Also patches ``lamb_db_context`` with a harmless mock so a stray worker
    tick never touches the real database.
    """
    old_task = et.async_db_writer_task
    if old_task is not None and not old_task.done():
        old_task.cancel()
        with contextlib.suppress(Exception):
            await old_task

    ctx = _build_mock_db_context()
    with patch.object(et, "lamb_db_context", ctx):
        et.async_db_writer_queue = asyncio.Queue()
        et.async_db_writer_task = None
        try:
            yield ctx
        finally:
            task = et.async_db_writer_task
            if task is not None and not task.done():
                task.cancel()
                with contextlib.suppress(Exception):
                    await task
            et.async_db_writer_queue = asyncio.Queue()
            et.async_db_writer_task = None


async def _wait_until(predicate, timeout=5.0, description="condition", sleep_fn=None):
    """Poll ``predicate`` until True or timeout - no timing guessing."""
    sleep_fn = sleep_fn or asyncio.sleep
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not predicate():
        if loop.time() > deadline:
            raise AssertionError(f"Timed out ({timeout}s) waiting for: {description}")
        await sleep_fn(0.005)


async def _cancel_task(task):
    """Cancel a worker task and await its shutdown (idempotent)."""
    if task is not None and not task.done():
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


# =============================================================================
# Task B-1: storage gate matrix + sync/async parity
# =============================================================================


class TestShouldStoreMetricGate:
    """Gate matrix: STORE in {True, False} x method in/out of SKIP_METHODS."""

    @pytest.mark.parametrize("store_value", [True, False], ids=["store_on", "store_off"])
    @pytest.mark.parametrize(
        "method,skipped",
        [("GET", False), ("OPTIONS", True)],
        ids=["method_not_skipped", "method_skipped"],
    )
    async def test_gate_predicate_matrix(self, store_value, method, skipped):
        """_should_store_metric == STORE and method not in SKIP_METHODS"""
        expected = store_value and not skipped

        with override_settings(LAMB_EXECUTION_TIME_STORE=store_value, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
            middleware = LambExecutionTimeMiddleware(_noop)

            assert middleware._should_store_metric(Mock(method=method)) is expected

    @pytest.mark.parametrize("store_value", [True, False], ids=["store_on", "store_off"])
    @pytest.mark.parametrize(
        "method,skipped",
        [("GET", False), ("OPTIONS", True)],
        ids=["method_not_skipped", "method_skipped"],
    )
    async def test_sync_store_db_parity_with_gate(self, store_value, method, skipped, isolated_async_writer):
        """Sync _metrics_store_db hits the DB exactly when the gate says so"""
        expected = store_value and not skipped

        with override_settings(LAMB_EXECUTION_TIME_STORE=store_value, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
            middleware = LambExecutionTimeMiddleware(_noop)
            et.lamb_db_context.reset_mock()

            middleware._metrics_store_db(Mock(method=method), LambExecutionTimeMetric())

            assert et.lamb_db_context.called is expected
            if expected:
                et.lamb_db_context.sync_session.add.assert_called_once()
                et.lamb_db_context.sync_session.commit.assert_called_once()

    @pytest.mark.parametrize("store_value", [True, False], ids=["store_on", "store_off"])
    @pytest.mark.parametrize(
        "method,skipped",
        [("GET", False), ("OPTIONS", True)],
        ids=["method_not_skipped", "method_skipped"],
    )
    async def test_async_store_db_parity_with_gate(self, store_value, method, skipped):
        """Async _a_metrics_store_db enqueues exactly when the gate says so.

        The worker task is created (INITIAL) but cannot start before the next
        loop tick, so the qsize assertion right after the call is deterministic.
        """
        expected = store_value and not skipped

        with override_settings(LAMB_EXECUTION_TIME_STORE=store_value, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
            middleware = LambExecutionTimeMiddleware(_noop)

            await middleware._a_metrics_store_db(Mock(method=method), LambExecutionTimeMetric())

            if expected:
                assert et.async_db_writer_task is not None
                assert not et.async_db_writer_task.done()
                assert et.async_db_writer_queue.qsize() == 1
            else:
                assert et.async_db_writer_task is None
                assert et.async_db_writer_queue.empty()

            await _cancel_task(et.async_db_writer_task)


# =============================================================================
# Task B-2: LAMB_EXECUTION_TIME_STORE edge - missing / junk -> silent False
# =============================================================================


class TestStoreSettingEdge:
    """Missing/junk STORE setting flips the gate to False without raising."""

    async def test_missing_store_setting_flips_gate_to_false(self, isolated_async_writer):
        """Absent LAMB_EXECUTION_TIME_STORE -> dpath failure -> lazy default False.

        override_settings cannot DELETE an attribute (UserSettingsHolder falls
        back to the parent settings object), so the injected default is removed
        from the wrapped settings object directly and restored afterwards.
        """
        original = settings.LAMB_EXECUTION_TIME_STORE  # triggers LazySettings setup
        wrapped = settings._wrapped
        try:
            del wrapped.LAMB_EXECUTION_TIME_STORE

            with override_settings(LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
                middleware = LambExecutionTimeMiddleware(_noop)

                # silent flip - no exception escapes the predicate
                assert middleware._should_store_metric(Mock(method="GET")) is False

                # and the request path stays clean: no DB call, response returned
                response = middleware(_instrumented_request())
                assert isinstance(response, HttpResponse)
                assert et.lamb_db_context.called is False
        finally:
            wrapped.LAMB_EXECUTION_TIME_STORE = original

    async def test_junk_store_setting_flips_gate_to_false(self, isolated_async_writer):
        """Junk string STORE -> transform_boolean raises -> lazy default False"""
        with override_settings(LAMB_EXECUTION_TIME_STORE="definitely-not-a-boolean"):
            middleware = LambExecutionTimeMiddleware(_noop)

            assert middleware._should_store_metric(Mock(method="GET")) is False

            # request path stays clean: no exception, no DB call
            response = middleware(_instrumented_request())
            assert isinstance(response, HttpResponse)
            assert et.lamb_db_context.called is False


# =============================================================================
# Task B-3: async writer lifecycle (INITIAL / RESTART / gated no-op)
# =============================================================================


class TestAsyncWriterLifecycle:
    """Worker task lifecycle driven by the storage gate."""

    async def test_gated_request_creates_no_task_and_enqueues_nothing(self):
        """STORE=False -> no worker task, empty queue (async path gated too)"""
        with override_settings(LAMB_EXECUTION_TIME_STORE=False):
            middleware = LambExecutionTimeMiddleware(_noop)

            await middleware._a_metrics_store_db(Mock(method="GET"), LambExecutionTimeMetric())

            assert et.async_db_writer_task is None
            assert et.async_db_writer_queue.empty()

    async def test_ungated_request_creates_initial_task_and_enqueues_metric(self, caplog):
        """First ungated call starts the worker (INITIAL) and queues the metric"""
        with (
            caplog.at_level(logging.INFO, logger=logger_name),
            override_settings(LAMB_EXECUTION_TIME_STORE=True, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"),
        ):
            middleware = LambExecutionTimeMiddleware(_noop)
            metric = LambExecutionTimeMetric()

            await middleware._a_metrics_store_db(Mock(method="GET"), metric)

        assert any("INITIAL" in r.getMessage() for r in caplog.records)
        assert et.async_db_writer_task is not None
        assert not et.async_db_writer_task.done()
        assert et.async_db_writer_queue.get_nowait() is metric

        await _cancel_task(et.async_db_writer_task)

    async def test_completed_task_triggers_restart(self, caplog):
        """After the worker task is done, the next call RESTARTs it"""
        with override_settings(LAMB_EXECUTION_TIME_STORE=True, LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS"):
            middleware = LambExecutionTimeMiddleware(_noop)

            # INITIAL
            await middleware._a_metrics_store_db(Mock(method="GET"), LambExecutionTimeMetric())
            first_task = et.async_db_writer_task
            assert first_task is not None and not first_task.done()

            # let the worker consume the queued metric (mocked DB session)
            await _wait_until(lambda: et.async_db_writer_queue.empty(), description="worker consumed the metric")
            await _cancel_task(first_task)
            assert first_task.done()

            # RESTART
            with caplog.at_level(logging.INFO, logger=logger_name):
                await middleware._a_metrics_store_db(Mock(method="GET"), LambExecutionTimeMetric())

            assert any("RESTART" in r.getMessage() for r in caplog.records)
            second_task = et.async_db_writer_task
            assert second_task is not None
            assert second_task is not first_task
            assert et.async_db_writer_queue.qsize() == 1

            await _cancel_task(second_task)


# =============================================================================
# Task B-4: worker behavior (batching, cancellation, error resilience)
# =============================================================================


class TestAsyncDbWriterWorker:
    """async_db_writer_worker against a mocked lamb_db_context."""

    async def test_worker_stores_batch_and_marks_tasks_done(self, isolated_async_writer):
        """A batch of queued metrics is add_all-ed + committed, task_done per item"""
        async_session = isolated_async_writer.async_session
        queue = et.async_db_writer_queue
        task_done_counter = _track_task_done(queue)
        items = [LambExecutionTimeMetric() for _ in range(3)]
        for item in items:
            queue.put_nowait(item)

        task = asyncio.create_task(LambExecutionTimeMiddleware.async_db_writer_worker())
        try:
            await _wait_until(lambda: async_session.commit.await_count == 1, description="worker committed the batch")

            async_session.add_all.assert_called_once()
            assert async_session.add_all.call_args.args[0] == items
            # every item marked done -> join completes
            await _wait_until(
                lambda: task_done_counter["calls"] == len(items), description="task_done() per queued item"
            )
            await asyncio.wait_for(queue.join(), timeout=2)
        finally:
            await _cancel_task(task)

    async def test_worker_batch_capped_at_500(self, isolated_async_writer):
        """First batch never exceeds 500 items even when the queue holds more"""
        async_session = isolated_async_writer.async_session
        queue = et.async_db_writer_queue
        for _ in range(WORKER_BATCH_CAP + 100):
            queue.put_nowait(LambExecutionTimeMetric())

        task = asyncio.create_task(LambExecutionTimeMiddleware.async_db_writer_worker())
        try:
            await _wait_until(
                lambda: async_session.add_all.call_count >= 1, description="worker started the first batch"
            )

            first_batch = async_session.add_all.call_args_list[0].args[0]
            assert len(first_batch) == WORKER_BATCH_CAP
        finally:
            await _cancel_task(task)

    async def test_worker_cancelled_exits_loop(self):
        """CancelledError breaks the worker loop - the task completes NORMALLY.

        The worker catches ``asyncio.CancelledError``, logs and breaks, so the
        task result is None and ``task.cancelled()`` is False (characterization
        of the graceful-shutdown contract).
        """
        task = asyncio.create_task(LambExecutionTimeMiddleware.async_db_writer_worker())
        await asyncio.sleep(0)  # let the worker reach queue.get()

        task.cancel()
        result = await task

        assert result is None
        assert task.done()
        assert not task.cancelled()

    async def test_worker_db_error_sleeps_and_continues(self, isolated_async_writer):
        """A DB error is logged, backed off (sleep) and the worker keeps running.

        The 5s backoff sleep is short-circuited to keep the test fast; the
        worker must survive the failure and persist the NEXT batch normally.
        """
        async_session = isolated_async_writer.async_session
        queue = et.async_db_writer_queue
        task_done_counter = _track_task_done(queue)

        db_is_up = False
        enter_count = 0

        class FlakyContext:
            """lamb_db_context stand-in: fails while db_is_up is False"""

            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                nonlocal enter_count
                enter_count += 1
                if not db_is_up:
                    raise RuntimeError("db unavailable")
                return async_session

            async def __aexit__(self, *exc_info):
                return False

        real_sleep = asyncio.sleep

        async def instant_sleep(delay, *args, **kwargs):
            # keep the real loop scheduler alive, skip the 5s backoff
            await real_sleep(0)

        with (
            patch.object(et, "lamb_db_context", FlakyContext),
            patch.object(et.asyncio, "sleep", instant_sleep),
        ):
            # phase 1: failing DB -> error branch, worker must survive
            queue.put_nowait(LambExecutionTimeMetric())
            task = asyncio.create_task(LambExecutionTimeMiddleware.async_db_writer_worker())
            try:
                await _wait_until(
                    lambda: queue.empty() and enter_count == 1,
                    description="worker consumed the item and hit the DB error",
                    sleep_fn=instant_sleep,
                )
                assert not task.done(), "worker must survive a DB error"

                # phase 2: DB recovered -> next item is persisted normally
                db_is_up = True
                queue.put_nowait(LambExecutionTimeMetric())
                await _wait_until(
                    # NOTE: the error branch itself already called task_done()
                    # once for the failed item (fixed contract), so the success
                    # path must bring the counter to 2 - wait for BOTH the
                    # commit and the second task_done to avoid a race
                    lambda: async_session.commit.await_count == 1 and task_done_counter["calls"] == 2,
                    description="recovered worker committed the second item and called task_done",
                    sleep_fn=instant_sleep,
                )
                assert async_session.commit.await_count == 1
            finally:
                await _cancel_task(task)


# =============================================================================
# Task A: worker error-branch queue accounting - FIXED in this branch
# =============================================================================


class TestWorkerErrorBranchTaskDone:
    """Pins the FIXED ``task_done()`` contract of the worker error branch.

    History: the error branch originally consumed the failed batch WITHOUT
    calling ``task_done()`` - the unfinished-task count leaked and
    ``queue.join()`` hung forever (characterized + xfail'd 2026-12-16,
    tracked in tests/TODO.md #4). The stakeholder-approved fix (variant A,
    this branch) calls ``task_done()`` for every dequeued item in the
    ``except Exception`` branch; the failed batch's metrics are dropped -
    metric loss is ACCEPTED by design (no requeue). The unfinished-task
    counter is observed through public ``task_done()`` calls because Python
    3.14 removed the public ``Queue.unfinished_tasks`` attribute.
    """

    @staticmethod
    def _failing_context():
        """lamb_db_context stand-in whose async enter always raises"""
        ctx = MagicMock()
        ctx.return_value.__aenter__ = AsyncMock(side_effect=RuntimeError("db unavailable"))
        return ctx

    async def test_error_branch_calls_task_done_and_join_completes(self, isolated_async_writer):
        """FIXED behavior: DB error -> task_done() per dequeued item, join() completes"""
        queue = et.async_db_writer_queue
        task_done_counter = _track_task_done(queue)
        items_count = 3
        for _ in range(items_count):
            queue.put_nowait(LambExecutionTimeMetric())

        task = asyncio.create_task(LambExecutionTimeMiddleware.async_db_writer_worker())
        try:
            with patch.object(et, "lamb_db_context", self._failing_context()):
                await _wait_until(lambda: queue.empty(), description="worker consumed the failing batch")

            # the batch was consumed from the queue...
            assert queue.empty()
            # ...and the error branch marked every dequeued item as done
            assert task_done_counter["calls"] == items_count, (
                "fixed contract: the worker error branch must call task_done() "
                "once per dequeued item so queue accounting stays consistent"
            )
            # consequently join() completes instead of hanging forever
            await asyncio.wait_for(queue.join(), timeout=2)
        finally:
            await _cancel_task(task)

    async def test_error_branch_drops_failed_batch_metrics(self, isolated_async_writer):
        """FIXED contract (accepted by design): a failed batch is NOT requeued

        The error branch calls task_done() but does not put the failed
        metrics back - they are dropped. This pins the "no requeue" decision.
        """
        queue = et.async_db_writer_queue
        task_done_counter = _track_task_done(queue)
        queue.put_nowait(LambExecutionTimeMetric())

        task = asyncio.create_task(LambExecutionTimeMiddleware.async_db_writer_worker())
        try:
            with patch.object(et, "lamb_db_context", self._failing_context()):
                await _wait_until(lambda: queue.empty(), description="worker consumed the failing batch")
                await asyncio.sleep(0.01)  # give a hypothetical requeue a chance to surface

            assert task_done_counter["calls"] == 1
            # the failed metric must be gone for good - no requeue
            assert queue.empty(), "accepted by design: the failed batch is dropped, not requeued"
            await asyncio.wait_for(queue.join(), timeout=2)
        finally:
            await _cancel_task(task)


# =============================================================================
# Task B-5: _metrics_finalize
# =============================================================================


class TestMetricsFinalize:
    """_metrics_finalize: exception extraction, status codes, context, markers."""

    async def test_finalize_extracts_lamb_error_with_wrapped_cause(self):
        """Response._lamb_error -> exception + status_code + full exc_info (wrapped cause)"""
        with override_settings(LAMB_EXECUTION_TIME_COLLECT_MARKERS=False):
            middleware = LambExecutionTimeMiddleware(_noop)
        request = _instrumented_request()
        middleware._start(request)
        await asyncio.sleep(0.002)  # ensure the finish marker differs in timestamp from start

        wrapped = ValueError("root cause")
        error = ServerError("boom")
        error.__cause__ = wrapped
        response = HttpResponse(status=500)
        response._lamb_error = error

        metric, exception = middleware._metrics_finalize(request, response)

        assert exception is error
        assert metric.status_code == 500
        assert metric.exc_info["exc"] == "boom"
        assert metric.exc_info["exc_cls"] == "ServerError"
        assert metric.exc_info["app_error_code"] == LambExceptionCodes.Unknown
        assert metric.exc_info["wrapped"]["exc"] == "root cause"
        assert metric.exc_info["wrapped"]["exc_cls"] == "ValueError"

    async def test_finalize_response_none_status_code_none(self):
        """response=None and no exception -> status_code None (characterization)

        NOTE: the ``elif isinstance(exception, ApiError)`` branch at
        lamb/middleware/execution_time.py:304-305 is unreachable through the
        public signature - ``exception`` is only ever set when ``response`` is
        an HttpResponse carrying ``_lamb_error`` (which makes the first branch
        win). Pinned here so a future refactor does not silently change it.
        """
        with override_settings(LAMB_EXECUTION_TIME_COLLECT_MARKERS=False):
            middleware = LambExecutionTimeMiddleware(_noop)
        request = _instrumented_request()
        middleware._start(request)

        metric, exception = middleware._metrics_finalize(request, None)

        assert exception is None
        assert metric.status_code is None

    @pytest.mark.parametrize(
        "context_value", [["a", "b"], {"k": "v"}, ("t",), {"s"}], ids=["list", "dict", "tuple", "set"]
    )
    async def test_finalize_valid_context_kept(self, context_value):
        """meter.context of list/tuple/set/dict type is kept on the metric"""
        with override_settings(LAMB_EXECUTION_TIME_COLLECT_MARKERS=False):
            middleware = LambExecutionTimeMiddleware(_noop)
        request = _instrumented_request()
        middleware._start(request)
        request.lamb_execution_meter.context = context_value

        metric, _ = middleware._metrics_finalize(request, HttpResponse())

        assert metric.context == context_value

    async def test_finalize_scalar_context_dropped_with_warning(self, caplog):
        """meter.context scalar -> WARNING logged, context NOT saved"""
        with override_settings(LAMB_EXECUTION_TIME_COLLECT_MARKERS=False):
            middleware = LambExecutionTimeMiddleware(_noop)
        request = _instrumented_request()
        middleware._start(request)
        request.lamb_execution_meter.context = 42

        with caplog.at_level(logging.WARNING, logger=logger_name):
            metric, _ = middleware._metrics_finalize(request, HttpResponse())

        assert metric.context is None
        assert any("Invalid request.lamb_execution_meter.context" in r.getMessage() for r in caplog.records)

    async def test_finalize_collect_markers_true_collects_markers(self):
        """COLLECT_MARKERS=True -> metric.markers filled, finish marker included

        NOTE: the whole scenario stays INSIDE the override_settings context -
        the lazy settings accessor memoizes on FIRST access, which happens
        inside ``_metrics_finalize`` (after the context exits it would read
        the restored default and collect nothing).
        """
        with override_settings(LAMB_EXECUTION_TIME_COLLECT_MARKERS=True):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = _instrumented_request()
            middleware._start(request)
            request.lamb_execution_meter.append_marker("start")
            await asyncio.sleep(
                0.002
            )  # distinct timestamps -> meaningful percentages (meter guards zero total since 2026-12-16)

            metric, _ = middleware._metrics_finalize(request, HttpResponse())

            assert metric.elapsed_time > 0
            assert [m.marker for m in metric.markers] == ["start", "finish"]

    async def test_finalize_collect_markers_false_still_appends_finish_to_meter(self):
        """COLLECT_MARKERS=False -> metric.markers empty, but the meter still gets 'finish'"""
        with override_settings(LAMB_EXECUTION_TIME_COLLECT_MARKERS=False):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = _instrumented_request()
            middleware._start(request)

            metric, _ = middleware._metrics_finalize(request, HttpResponse())

            assert metric.markers == []
            assert request.lamb_execution_meter._markers[-1].message == "finish"


# =============================================================================
# Task B-6: _metrics_log
# =============================================================================


def _loggable_metric():
    """A minimal metric record shaped for _metrics_log assertions."""
    metric = LambExecutionTimeMetric()
    metric.elapsed_time = 0.5
    metric.status_code = 200
    metric.app_name = "api"
    metric.url_name = "ping"
    return metric


class TestMetricsLog:
    """_metrics_log: total/markers levels, SKIP_URLS suppresses total log only."""

    async def test_total_level_logs_summary_line(self, caplog):
        """LOG_TOTAL_LEVEL=INFO -> one summary line with method/path/elapsed/status"""
        with override_settings(LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL="INFO", LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL=None):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = Mock(method="GET")
            request.get_full_path.return_value = "/api/ping/"

            with caplog.at_level(logging.INFO, logger=logger_name):
                middleware._metrics_log(request=request, metric=_loggable_metric(), response=HttpResponse())

        messages = [r.getMessage() for r in caplog.records]
        assert any("GET /api/ping/" in m and "0.500000 sec." in m and "200" in m for m in messages)

    async def test_total_level_logs_exception_name_without_response(self, caplog):
        """response=None -> the exception class name is appended to the summary line"""
        with override_settings(LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL="INFO", LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL=None):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = Mock(method="GET")
            request.get_full_path.return_value = "/api/ping/"

            with caplog.at_level(logging.INFO, logger=logger_name):
                middleware._metrics_log(
                    request=request,
                    metric=_loggable_metric(),
                    response=None,
                    exception=ValueError("boom"),
                )

        messages = [r.getMessage() for r in caplog.records]
        assert any("ValueError" in m for m in messages)

    async def test_markers_level_logs_each_marker(self, caplog):
        """LOG_MARKERS_LEVEL set -> one line per marker"""
        marker_1 = LambExecutionTimeMarker()
        marker_1.marker = "step1"
        marker_1.absolute_interval = 0.1
        marker_1.relative_interval = 0.1
        marker_1.percentage = 50.0
        marker_2 = LambExecutionTimeMarker()
        marker_2.marker = "step2"
        marker_2.absolute_interval = 0.2
        marker_2.relative_interval = 0.1
        marker_2.percentage = 50.0

        metric = _loggable_metric()
        metric.markers = [marker_1, marker_2]

        with override_settings(
            LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL=None, LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL="WARNING"
        ):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = Mock(method="GET")
            request.get_full_path.return_value = "/api/ping/"

            with caplog.at_level(logging.WARNING, logger=logger_name):
                middleware._metrics_log(request=request, metric=metric, response=HttpResponse())

        messages = [r.getMessage() for r in caplog.records]
        # fixed: LambExecutionTimeMarker.__str__ renders a readable one-line
        # summary ("label: relative sec. [percentage%] (absolute sec.)") instead
        # of the old object repr - f"[{index}] {m}" at execution_time.py:414
        assert any("[0] step1: 0.100000 sec. [50.00%] (0.100000 sec.)" in m for m in messages)
        assert any("[1] step2: 0.100000 sec. [50.00%] (0.200000 sec.)" in m for m in messages)
        assert len(messages) == 2

    async def test_skip_urls_suppresses_total_log_only(self, caplog):
        """SKIP_URLS matching metric.full_name silences the total line (logging only)"""
        with override_settings(
            LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL="INFO",
            LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL=None,
            LAMB_EXECUTION_TIME_SKIP_URLS=["api:ping"],
        ):
            middleware = LambExecutionTimeMiddleware(_noop)
            request = Mock(method="GET")
            request.get_full_path.return_value = "/api/ping/"

            with caplog.at_level(logging.INFO, logger=logger_name):
                middleware._metrics_log(request=request, metric=_loggable_metric(), response=HttpResponse())

        assert not any("GET /api/ping/" in r.getMessage() for r in caplog.records)

    async def test_skip_urls_do_not_affect_storage_gate(self):
        """SKIP_URLS affects logging only - the storage gate ignores it (by design)"""
        with override_settings(
            LAMB_EXECUTION_TIME_STORE=True,
            LAMB_EXECUTION_TIME_SKIP_URLS=["api:ping"],
            LAMB_EXECUTION_TIME_SKIP_METHODS="OPTIONS",
        ):
            middleware = LambExecutionTimeMiddleware(_noop)

            assert middleware._should_store_metric(Mock(method="GET")) is True
