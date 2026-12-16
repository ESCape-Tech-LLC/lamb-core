"""
Integration tests for lamb/service/redis modules
Covers: Real Redis connections, caching, throttling with actual Redis instances
"""

import time

import pytest
import redis.exceptions
from django.conf import settings

from lamb.service.redis.cache import json_cached, rejson_cached
from lamb.service.redis.config import Mode, RedisConfig
from lamb.service.redis.pool import get_redis_async, get_redis_sync
from lamb.service.redis.throttling import (
    ThrottlingError,
    redis_rate_check_lua,
    redis_rate_check_pipelined,
    redis_rate_clear_lua,
)

# Service-unavailability exceptions ONLY — anything else (including AssertionError) must FAIL the test,
# never masquerade as a skip
_UNAVAILABLE_ERRORS = (
    ConnectionError,
    TimeoutError,
    redis.exceptions.ConnectionError,
    redis.exceptions.BusyLoadingError,
    redis.exceptions.TimeoutError,
)


@pytest.fixture(scope="module")
def redis_config():
    """Create Redis configuration for testing with test instance"""
    # Get primary Redis config from settings dict
    valkey_config = settings.LAMB_VALKEY_CONFIG.get("a-cache")
    if not valkey_config:
        pytest.skip("Redis configuration not found in LAMB_VALKEY_CONFIG")

    config = RedisConfig(
        host=valkey_config.host,
        port=valkey_config.port,
        password=valkey_config.password,
        default_db=valkey_config.default_db,
        mode=Mode.GENERIC,
    )

    # Skip ONLY when the service is unreachable — configuration errors must fail
    try:
        conn = config.redis()
        conn.ping()
    except _UNAVAILABLE_ERRORS as e:
        pytest.skip(f"Redis server not available for integration tests: {e}")

    return config


@pytest.fixture
def redis_connection(redis_config):
    """Create a Redis connection for testing"""
    return redis_config.redis()


@pytest.fixture
def async_redis_connection(redis_config):
    """Create an async Redis connection for testing"""
    import asyncio

    # Run the async function in a new event loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        connection = loop.run_until_complete(redis_config.aredis())
        yield connection
    finally:
        loop.close()


class TestRedisConfigIntegration:
    """Integration tests for Redis configuration"""

    def test_redis_config_connection(self, redis_config):
        """Test that RedisConfig can create a working connection"""
        conn = redis_config.redis()
        assert conn.ping() is True

    @pytest.mark.asyncio
    async def test_redis_config_async_connection(self, redis_config):
        """Test that RedisConfig can create a working async connection"""
        conn = await redis_config.aredis()
        assert await conn.ping() is True


class TestRedisPoolIntegration:
    """Integration tests for Redis connection pooling"""

    def test_get_redis_sync_connection(self):
        """Test that get_redis_sync creates a working connection"""
        # Configure LAMB_REDIS_CONFIG for this test
        from django.conf import settings

        from lamb.service.redis.config import Mode, RedisConfig

        if not hasattr(settings, "LAMB_REDIS_CONFIG"):
            # Get primary Valkey config from settings dict
            valkey_config = settings.LAMB_VALKEY_CONFIG.get("a-cache")
            if valkey_config:
                settings.LAMB_REDIS_CONFIG = {
                    "cache": RedisConfig(
                        host=valkey_config.host,
                        port=valkey_config.port,
                        password=valkey_config.password,
                        default_db=valkey_config.default_db,
                        mode=Mode.GENERIC,
                    )
                }

        try:
            conn = get_redis_sync("cache")
            assert conn.ping() is True
        except _UNAVAILABLE_ERRORS as e:
            pytest.skip(f"Redis server not available for integration tests: {e}")

    @pytest.mark.asyncio
    async def test_get_redis_async_connection(self):
        """Test that get_redis_async creates a working connection"""
        # Configure LAMB_REDIS_CONFIG for this test
        from django.conf import settings

        from lamb.service.redis.config import Mode, RedisConfig

        if not hasattr(settings, "LAMB_REDIS_CONFIG"):
            # Get primary Valkey config from settings dict
            valkey_config = settings.LAMB_VALKEY_CONFIG.get("a-cache")
            if valkey_config:
                settings.LAMB_REDIS_CONFIG = {
                    "cache": RedisConfig(
                        host=valkey_config.host,
                        port=valkey_config.port,
                        password=valkey_config.password,
                        default_db=valkey_config.default_db,
                        mode=Mode.GENERIC,
                    )
                }

        try:
            conn = get_redis_async("cache")
            assert await conn.ping() is True
        except _UNAVAILABLE_ERRORS as e:
            pytest.skip(f"Redis server not available for integration tests: {e}")


class TestRedisCacheIntegration:
    """Integration tests for Redis caching"""

    def test_json_cached_sync_decorator(self, redis_connection):
        """Test json_cached decorator with real Redis connection"""
        import json

        # Clear any existing cache
        redis_connection.delete("integration_test_key")

        call_count = 0

        @json_cached(cache_key="integration_test_key", ttl=300)
        def test_function(request):
            nonlocal call_count
            call_count += 1
            return {"result": f"success_{call_count}"}

        # First call should execute function
        request = {}
        result1 = test_function(request)
        # JsonResponse.content is a JSON string, need to parse it
        assert json.loads(result1.content)["result"] == "success_1"
        assert call_count == 1

        # Second call should use cache
        result2 = test_function(request)
        assert json.loads(result2.content)["result"] == "success_1"  # Same result from cache
        assert call_count == 1  # Function not called again

    @pytest.mark.asyncio
    async def test_json_cached_async_decorator(self, async_redis_connection):
        """Test json_cached decorator with real async Redis connection"""
        import json

        # Clear any existing cache
        await async_redis_connection.delete("integration_test_key_async")

        call_count = 0

        @json_cached(cache_key="integration_test_key_async", ttl=300)
        async def test_function(request):
            nonlocal call_count
            call_count += 1
            return {"result": f"success_{call_count}"}

        # First call should execute function
        request = {}
        result1 = await test_function(request)
        # JsonResponse.content is a JSON string, need to parse it
        assert json.loads(result1.content)["result"] == "success_1"
        assert call_count == 1

        # Second call should use cache
        result2 = await test_function(request)
        assert json.loads(result2.content)["result"] == "success_1"  # Same result from cache
        assert call_count == 1  # Function not called again

    def test_rejson_cached_sync_decorator(self, redis_connection):
        """Test rejson_cached decorator with real Redis connection"""
        import json

        # Clear any existing cache
        redis_connection.delete("integration_rejson_test_key")

        call_count = 0

        @rejson_cached(cache_key="integration_rejson_test_key", ttl=300)
        def test_function(request):
            nonlocal call_count
            call_count += 1
            return {"result": f"json_success_{call_count}", "value": call_count}

        # First call should execute function
        request = {}
        result1 = test_function(request)
        # JsonResponse.content is a JSON string, need to parse it
        assert json.loads(result1.content)["result"] == "json_success_1"
        assert json.loads(result1.content)["value"] == 1
        assert call_count == 1

        # Second call should use cache
        result2 = test_function(request)
        assert json.loads(result2.content)["result"] == "json_success_1"  # Same result from cache
        assert json.loads(result2.content)["value"] == 1
        assert call_count == 1  # Function not called again

    @pytest.mark.asyncio
    async def test_rejson_cached_async_decorator(self, async_redis_connection):
        """Test rejson_cached decorator with real async Redis connection"""
        import json

        # Clear any existing cache
        await async_redis_connection.delete("integration_rejson_test_key_async")

        call_count = 0

        @rejson_cached(cache_key="integration_rejson_test_key_async", ttl=300)
        async def test_function(request):
            nonlocal call_count
            call_count += 1
            return {"result": f"json_success_{call_count}", "value": call_count}

        # First call should execute function
        request = {}
        result1 = await test_function(request)
        # JsonResponse.content is a JSON string, need to parse it
        assert json.loads(result1.content)["result"] == "json_success_1"
        assert json.loads(result1.content)["value"] == 1
        assert call_count == 1

        # Second call should use cache
        result2 = await test_function(request)
        assert json.loads(result2.content)["result"] == "json_success_1"  # Same result from cache
        assert json.loads(result2.content)["value"] == 1
        assert call_count == 1  # Function not called again


class TestRedisThrottlingIntegration:
    """Integration tests for Redis throttling"""

    def test_redis_rate_check_pipelined_success(self, redis_connection):
        """Test successful rate check with pipelined approach — the request is counted in the time-slot bucket"""
        # fresh unique bucket per run — no cleanup needed (the old delete("...:60:*") glob never expanded)
        bucket_name = f"test_bucket_{int(time.time())}"

        limits = [(10, 60)]  # 10 requests per 60 seconds

        # first check on a fresh bucket must not raise
        redis_rate_check_pipelined(redis_connection, bucket_name, limits)

        # the INCR landed in exactly one time-slot bucket with counter 1 and a window TTL
        keys = list(redis_connection.scan_iter(match=f"{bucket_name}:60:*", count=100))
        assert len(keys) == 1
        assert redis_connection.get(keys[0]) == "1"
        assert redis_connection.ttl(keys[0]) > 0

    def test_redis_rate_check_pipelined_throttling(self, redis_connection):
        """Test rate check that exceeds limits raises ThrottlingError"""
        # fresh unique bucket per run — no cleanup needed (the old delete("...:60:*") glob never expanded)
        bucket_name = f"test_bucket_throttle_{int(time.time())}"

        limits = [(2, 60)]  # 2 requests per 60 seconds

        # Make 2 requests, which should succeed
        redis_rate_check_pipelined(redis_connection, bucket_name, limits)
        redis_rate_check_pipelined(redis_connection, bucket_name, limits)

        # Third request should fail
        with pytest.raises(ThrottlingError):
            redis_rate_check_pipelined(redis_connection, bucket_name, limits)

    def test_redis_rate_check_lua_success(self, redis_connection):
        """Test successful rate check with LUA script — exact first-hit values"""
        bucket_name = f"test_bucket_lua_{int(time.time())}"

        # Clear any existing data (no-op on a fresh bucket, kept for symmetry with the clear-test)
        redis_rate_clear_lua(redis_connection, bucket_name, [(10, 60)])

        limits = [(10, 60)]  # 10 requests per 60 seconds

        # This should not raise an exception
        result = redis_rate_check_lua(redis_connection, bucket_name, limits)
        assert len(result) == 1
        # first hit on a fresh bucket: counter 1 within the 10/60 window
        assert result[0].current == 1
        assert result[0].limit == 10
        assert result[0].duration == 60
        assert result[0].success is True

    def test_redis_rate_check_lua_throttling(self, redis_connection):
        """Test rate check that exceeds limits raises ThrottlingError"""
        bucket_name = f"test_bucket_lua_throttle_{int(time.time())}"

        # Clear any existing data
        redis_rate_clear_lua(redis_connection, bucket_name, [(2, 60)])

        limits = [(2, 60)]  # 2 requests per 60 seconds

        # Make requests up to the limit
        redis_rate_check_lua(redis_connection, bucket_name, limits)
        redis_rate_check_lua(redis_connection, bucket_name, limits)

        # Third request should fail
        with pytest.raises(ThrottlingError):
            redis_rate_check_lua(redis_connection, bucket_name, limits)

    def test_redis_rate_clear_lua(self, redis_connection):
        """Test clearing rate limit buckets"""
        bucket_name = f"test_bucket_clear_{int(time.time())}"

        limits = [(10, 60)]

        # Make a request to create some data
        redis_rate_check_lua(redis_connection, bucket_name, limits)

        # Clear the data
        redis_rate_clear_lua(redis_connection, bucket_name, limits)

        # Make another request - should work since we cleared
        result = redis_rate_check_lua(redis_connection, bucket_name, limits)
        assert len(result) == 1
        # exact: the clear removed the bucket, so this request starts the count at 1
        assert result[0].current == 1
        assert result[0].limit == 10
