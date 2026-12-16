"""
Performance tests for Redis cache.

Tests Redis cache performance with various data sizes and operations.
Requires Redis server to be available.

Usage:
    pytest tests/performance/test_redis_cache_performance.py -v -s
    pytest tests/performance/test_redis_cache_performance.py -v --log-cli-level=INFO

Note: Default iterations are optimized for CI runs (~1-2 seconds per test class).
      For detailed benchmarking, use --override-ini="addopts=-k 'iterations[10000]'"
"""

import json
import logging
import time

import pytest
from django.conf import settings

from lamb.service.redis.config import Mode, RedisConfig
from lamb.service.redis.pool import _redis_pool_registry, get_redis_async, get_redis_sync

logger = logging.getLogger(__name__)

pytestmark = pytest.mark.performance


@pytest.fixture(autouse=True, scope="class")
def reset_async_redis_pool_registry():
    """Isolate the global async Redis pool registry per test class.

    ``redis.asyncio`` connections are bound to the event loop they were created
    on, while pytest-asyncio runs each test class on its own loop
    (``asyncio_default_test_loop_scope = "class"``). ``lamb.service.redis.pool``
    keeps a module-level pool registry for the whole session, so without a reset
    a class would reuse a pool whose connections were created on a previous,
    already-closed loop -> ``RuntimeError: Event loop is closed``.

    Clearing on entry lets every class build its own pool on its own loop;
    clearing on exit drops references before the next class starts. Pool reuse
    *within* a class (e.g. leak verification) is preserved. The sync registry
    needs no reset: sync connections are plain sockets, not loop-bound.
    """
    _redis_pool_registry.clear()
    yield
    _redis_pool_registry.clear()


# =============================================================================
# SYNC REDIS PERFORMANCE TESTS
# =============================================================================


class TestRedisCachePerformance:
    """Performance tests for Redis cache operations (sync)"""

    @classmethod
    def setup_class(cls):
        """Setup Redis connection for performance testing"""
        # LAMB_VALKEY_CONFIG is a dict, get 'a-cache' config
        valkey_config_dict = getattr(settings, "LAMB_VALKEY_CONFIG", {})
        if isinstance(valkey_config_dict, dict):
            cache_config = valkey_config_dict.get("a-cache")
            if cache_config and isinstance(cache_config, RedisConfig):
                cls.redis_config = cache_config
            else:
                # Fallback to default configuration
                cls.redis_config = RedisConfig(
                    host="localhost",
                    port=36379,
                    password="testpass123",
                    default_db=0,
                    mode=Mode.GENERIC,
                )
        else:
            cls.redis_config = RedisConfig(
                host="localhost",
                port=36379,
                password="testpass123",
                default_db=0,
                mode=Mode.GENERIC,
            )

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_set_get_simple(self, iterations):
        """Performance test for simple SET/GET operations"""
        client = self.redis_config.redis()
        client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"key_{i}"
            value = f"value_{i}"
            client.set(key, value)
            client.get(key)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Simple SET/GET (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)

        client.flushdb()
        client.close()
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_set_get_json(self, iterations):
        """Performance test for JSON SET/GET operations (application-level serialization)"""
        client = self.redis_config.redis()
        client.flushdb()

        test_data = {"id": 123, "name": "test", "tags": ["a", "b", "c"]}
        json_value = json.dumps(test_data)

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"json_key_{i}"
            client.set(key, json_value)
            retrieved = client.get(key)
            json.loads(retrieved)  # Deserialize
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("JSON SET/GET (app-level) (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)

        client.flushdb()
        client.close()
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_hash_operations(self, iterations):
        """Performance test for hash operations"""
        client = self.redis_config.redis()
        client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            hash_key = f"hash_{i}"
            client.hset(hash_key, mapping={"field1": "value1", "field2": "value2"})
            client.hgetall(hash_key)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Hash operations (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)

        client.flushdb()
        client.close()
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_pipeline_operations(self, iterations):
        """Performance test for pipeline operations"""
        client = self.redis_config.redis()
        client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            pipe = client.pipeline()
            for j in range(10):
                pipe.set(f"pipe_{i}_{j}", f"value_{j}")
            pipe.execute()
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 10) / elapsed if elapsed > 0 else 0
        logger.info(
            "Pipeline operations (%d iterations, 10 ops each): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec
        )

        client.flushdb()
        client.close()
        assert elapsed > 0

    def test_performance_comparison_summary(self):
        """Print comprehensive performance comparison summary for Redis operations"""
        iterations = 1000
        scenarios = {
            "simple_set_get": self._run_simple_set_get_benchmark,
            "json_set_get": self._run_json_set_get_benchmark,
            "hash_operations": self._run_hash_operations_benchmark,
        }

        results = {}

        for scenario_name, benchmark_func in scenarios.items():
            elapsed, ops_per_sec = benchmark_func(iterations)
            results[scenario_name] = {"elapsed": elapsed, "ops_per_sec": ops_per_sec}
            logger.info("%s (%d iterations): %.6fs (%.0f ops/s)", scenario_name, iterations, elapsed, ops_per_sec)

        # Log comparison summary
        logger.info("=== REDIS PERFORMANCE COMPARISON SUMMARY ===")
        logger.info("Iterations: %d", iterations)
        logger.info("")

        # Find best and worst performing operations
        best_op = max(results.items(), key=lambda x: x[1]["ops_per_sec"])
        worst_op = min(results.items(), key=lambda x: x[1]["ops_per_sec"])

        logger.info("Performance ranking (ops/s):")
        sorted_ops = sorted(results.items(), key=lambda x: x[1]["ops_per_sec"], reverse=True)
        for rank, (op_name, data) in enumerate(sorted_ops, 1):
            logger.info("  %d. %-20s: %8.0f ops/s (%.6fs)", rank, op_name, data["ops_per_sec"], data["elapsed"])

        logger.info("")
        logger.info("Fastest operation: %s (%.0f ops/s)", best_op[0], best_op[1]["ops_per_sec"])
        logger.info("Slowest operation: %s (%.0f ops/s)", worst_op[0], worst_op[1]["ops_per_sec"])

        if worst_op[1]["ops_per_sec"] > 0:
            speedup = best_op[1]["ops_per_sec"] / worst_op[1]["ops_per_sec"]
            logger.info("Speedup ratio: %.2fx", speedup)

        logger.info("=== END PERFORMANCE SUMMARY ===")

    def _run_simple_set_get_benchmark(self, iterations: int) -> tuple[float, float]:
        """Benchmark simple SET/GET operations"""
        client = self.redis_config.redis()
        client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"key_{i}"
            value = f"value_{i}"
            client.set(key, value)
            client.get(key)
        elapsed = time.perf_counter() - start_time

        client.flushdb()
        client.close()

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec

    def _run_json_set_get_benchmark(self, iterations: int) -> tuple[float, float]:
        """Benchmark JSON SET/GET operations"""
        client = self.redis_config.redis()
        client.flushdb()

        test_data = {"id": 123, "name": "test", "tags": ["a", "b", "c"]}
        json_value = json.dumps(test_data)

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"json_key_{i}"
            client.set(key, json_value)
            client.get(key)
        elapsed = time.perf_counter() - start_time

        client.flushdb()
        client.close()

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec

    def _run_hash_operations_benchmark(self, iterations: int) -> tuple[float, float]:
        """Benchmark hash operations"""
        client = self.redis_config.redis()
        client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            hash_key = f"hash_{i}"
            client.hset(hash_key, mapping={"field1": "value1", "field2": "value2"})
            client.hgetall(hash_key)
        elapsed = time.perf_counter() - start_time

        client.flushdb()
        client.close()

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec


# =============================================================================
# ASYNC REDIS PERFORMANCE TESTS
# =============================================================================


class TestRedisCachePerformanceAsync:
    """Performance tests for Redis cache operations (async)"""

    @classmethod
    def setup_class(cls):
        """Setup Redis connection for performance testing"""
        valkey_config_dict = getattr(settings, "LAMB_VALKEY_CONFIG", {})
        if isinstance(valkey_config_dict, dict):
            cache_config = valkey_config_dict.get("a-cache")
            if cache_config and isinstance(cache_config, RedisConfig):
                cls.redis_config = cache_config
            else:
                cls.redis_config = RedisConfig(
                    host="localhost",
                    port=36379,
                    password="testpass123",
                    default_db=0,
                    mode=Mode.GENERIC,
                )
        else:
            cls.redis_config = RedisConfig(
                host="localhost",
                port=36379,
                password="testpass123",
                default_db=0,
                mode=Mode.GENERIC,
            )

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    async def test_performance_async_set_get(self, iterations):
        """Performance test for async SET/GET operations"""
        client = get_redis_async("a-cache")
        await client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"async_key_{i}"
            value = f"value_{i}"
            await client.set(key, value)
            await client.get(key)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Async SET/GET (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)

        await client.flushdb()
        await client.close()
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    async def test_performance_async_json(self, iterations):
        """Performance test for async JSON SET/GET operations"""
        client = get_redis_async("a-cache")
        await client.flushdb()

        test_data = {"id": 123, "name": "test", "tags": ["a", "b", "c"]}
        json_value = json.dumps(test_data)

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"async_json_key_{i}"
            await client.set(key, json_value)
            retrieved = await client.get(key)
            json.loads(retrieved)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Async JSON SET/GET (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)

        await client.flushdb()
        await client.close()
        assert elapsed > 0

    async def test_performance_comparison_summary(self):
        """Print comprehensive async performance comparison summary"""
        iterations = 1000

        # Async simple SET/GET
        client = get_redis_async("a-cache")
        await client.flushdb()

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"async_key_{i}"
            value = f"value_{i}"
            await client.set(key, value)
            await client.get(key)
        simple_elapsed = time.perf_counter() - start_time
        simple_ops = (iterations * 2) / simple_elapsed if simple_elapsed > 0 else 0

        # Async JSON SET/GET
        test_data = {"id": 123, "name": "test", "tags": ["a", "b", "c"]}
        json_value = json.dumps(test_data)

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"async_json_key_{i}"
            await client.set(key, json_value)
            await client.get(key)
        json_elapsed = time.perf_counter() - start_time
        json_ops = (iterations * 2) / json_elapsed if json_elapsed > 0 else 0

        await client.flushdb()
        await client.close()

        logger.info("=== ASYNC REDIS PERFORMANCE COMPARISON SUMMARY ===")
        logger.info("Iterations: %d", iterations)
        logger.info("")
        logger.info("Simple SET/GET: %.0f ops/s (%.6fs)", simple_ops, simple_elapsed)
        logger.info("JSON SET/GET:   %.0f ops/s (%.6fs)", json_ops, json_elapsed)

        if json_elapsed > 0:
            speedup = simple_ops / json_ops
            logger.info("Speedup: simple is %.2fx faster than JSON", speedup)

        logger.info("=== END PERFORMANCE SUMMARY ===")


# =============================================================================
# CONNECTION POOL PERFORMANCE TESTS
# =============================================================================


class TestRedisConnectionPoolPerformance:
    """Performance tests for Redis connection pooling"""

    @classmethod
    def setup_class(cls):
        """Setup Redis configuration for pool testing"""
        valkey_config_dict = getattr(settings, "LAMB_VALKEY_CONFIG", {})
        if isinstance(valkey_config_dict, dict):
            cache_config = valkey_config_dict.get("a-cache")
            if cache_config and isinstance(cache_config, RedisConfig):
                cls.redis_config = cache_config
            else:
                cls.redis_config = RedisConfig(
                    host="localhost",
                    port=36379,
                    password="testpass123",
                    default_db=0,
                    mode=Mode.GENERIC,
                )
        else:
            cls.redis_config = RedisConfig(
                host="localhost",
                port=36379,
                password="testpass123",
                default_db=0,
                mode=Mode.GENERIC,
            )

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_pool_sync(self, iterations):
        """Performance test for sync connection pool"""
        # Get pooled connection
        client = get_redis_sync("a-cache")

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"pool_key_{i}"
            value = f"value_{i}"
            client.set(key, value)
            client.get(key)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Sync pool SET/GET (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500])
    async def test_performance_pool_async(self, iterations):
        """Performance test for async connection pool"""
        # Get pooled connection
        client = get_redis_async("a-cache")

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"pool_async_key_{i}"
            value = f"value_{i}"
            await client.set(key, value)
            await client.get(key)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Async pool SET/GET (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)
        assert elapsed > 0

    def test_pool_no_leak_verification(self):
        """Verify that connection pool doesn't leak connections"""
        from lamb.service.redis.pool import _redis_pool_registry, _redis_pool_registry_sync

        # Get initial pool sizes
        initial_async_size = len(_redis_pool_registry)
        initial_sync_size = len(_redis_pool_registry_sync)

        # Create multiple connections (sync only for this test)
        for i in range(10):
            client_sync = get_redis_sync("a-cache")

            # Use connections
            client_sync.set(f"test_sync_{i}", f"value_{i}")

        # Get final pool sizes
        final_async_size = len(_redis_pool_registry)
        final_sync_size = len(_redis_pool_registry_sync)

        # Pool should reuse connections, not create new ones
        logger.info("Connection pool leak verification:")
        logger.info("  Async pools: %d -> %d", initial_async_size, final_async_size)
        logger.info("  Sync pools: %d -> %d", initial_sync_size, final_sync_size)

        # Pool count should not grow significantly
        assert final_async_size <= initial_async_size + 1, "Async pool leak detected"
        assert final_sync_size <= initial_sync_size + 1, "Sync pool leak detected"

        logger.info("  ✓ No pool leak detected")


# =============================================================================
# VALKEY JSON EXTENSION TESTS
# =============================================================================


class TestValkeyJSONExtensionPerformance:
    """Performance tests for Valkey JSON extension (if available)"""

    @classmethod
    def setup_class(cls):
        """Setup Redis connection and check JSON module availability"""
        valkey_config_dict = getattr(settings, "LAMB_VALKEY_CONFIG", {})
        if isinstance(valkey_config_dict, dict):
            cache_config = valkey_config_dict.get("a-cache")
            if cache_config and isinstance(cache_config, RedisConfig):
                cls.redis_config = cache_config
            else:
                cls.redis_config = RedisConfig(
                    host="localhost",
                    port=36379,
                    password="testpass123",
                    default_db=0,
                    mode=Mode.GENERIC,
                )
        else:
            cls.redis_config = RedisConfig(
                host="localhost",
                port=36379,
                password="testpass123",
                default_db=0,
                mode=Mode.GENERIC,
            )

        # Check if JSON module is available
        client = cls.redis_config.redis()
        try:
            # Try to use JSON.SET command
            client.execute_command("JSON.SET", "test", "$", '"test"')
            cls.json_available = True
            client.delete("test")
        except Exception:
            cls.json_available = False
        finally:
            client.close()

    # NOTE: dead `@pytest.mark.skipif(condition=False, ...)` marker removed in
    # wave 2 — the runtime `json_available` guard below is the real gate.
    # See tests/TODO.md Recently Fixed #18.
    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_valkey_json_set_get(self, iterations):
        """Performance test for Valkey JSON.SET/JSON.GET operations"""
        if not self.json_available:
            pytest.skip("Valkey JSON module not available")

        client = self.redis_config.redis()

        test_data = {"id": 123, "name": "test", "tags": ["a", "b", "c"]}

        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"vjson_key_{i}"
            client.execute_command("JSON.SET", key, "$", json.dumps(test_data))
            client.execute_command("JSON.GET", key)
        elapsed = time.perf_counter() - start_time

        ops_per_sec = (iterations * 2) / elapsed if elapsed > 0 else 0
        logger.info("Valkey JSON SET/GET (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, ops_per_sec)

        # Cleanup
        for i in range(iterations):
            client.delete(f"vjson_key_{i}")

        client.close()
        assert elapsed > 0

    # NOTE: dead `@pytest.mark.skipif(False, ...)` marker removed in wave 2 —
    # the runtime `json_available` guard below is the real gate. The test body
    # itself (logging-only comparison_summary) stays deferred per stakeholder.
    # See tests/TODO.md Recently Fixed #18.
    def test_performance_json_comparison_summary(self):
        """Compare Valkey JSON vs application-level JSON serialization"""
        if not self.json_available:
            pytest.skip("Valkey JSON module not available")

        iterations = 1000
        client = self.redis_config.redis()

        test_data = {"id": 123, "name": "test", "tags": ["a", "b", "c"]}

        # Application-level JSON (string serialization)
        json_string = json.dumps(test_data)
        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"app_json_{i}"
            client.set(key, json_string)
            retrieved = client.get(key)
            json.loads(retrieved)
        app_elapsed = time.perf_counter() - start_time
        app_ops = (iterations * 2) / app_elapsed if app_elapsed > 0 else 0

        # Valkey JSON (native JSON storage)
        start_time = time.perf_counter()
        for i in range(iterations):
            key = f"valkey_json_{i}"
            client.execute_command("JSON.SET", key, "$", json.dumps(test_data))
            client.execute_command("JSON.GET", key)
        valkey_elapsed = time.perf_counter() - start_time
        valkey_ops = (iterations * 2) / valkey_elapsed if valkey_elapsed > 0 else 0

        # Cleanup
        for i in range(iterations):
            client.delete(f"app_json_{i}")
            client.delete(f"valkey_json_{i}")

        client.close()

        logger.info("=== VALKEY JSON VS APPLICATION JSON COMPARISON ===")
        logger.info("Iterations: %d", iterations)
        logger.info("")
        logger.info("Application JSON (string): %.0f ops/s (%.6fs)", app_ops, app_elapsed)
        logger.info("Valkey JSON (native):      %.0f ops/s (%.6fs)", valkey_ops, valkey_elapsed)

        if valkey_elapsed > 0:
            speedup = valkey_ops / app_ops
            logger.info("Speedup: Valkey JSON is %.2fx faster", speedup)

        logger.info("=== END PERFORMANCE SUMMARY ===")
