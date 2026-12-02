"""
Redis integration test fixtures.

Provides fixtures for Redis standalone, Sentinel, and Cluster modes.
"""

import pytest


@pytest.fixture(scope="function")
def redis_config(redis_config_dict):
    """RedisConfig fixture for standalone Redis tests.
    
    Creates a RedisConfig with GENERIC mode for single-node Redis.
    
    Usage::
    
        def test_redis_standalone(redis_config):
            client = redis_config.redis()
            client.set("key", "value")
    """
    from lamb.service.redis.config import Mode, RedisConfig
    
    return RedisConfig(
        host=redis_config_dict["host"],
        port=redis_config_dict["port"],
        default_db=redis_config_dict["db"],
        password=redis_config_dict["password"],
        mode=Mode.GENERIC,
    )


@pytest.fixture(scope="function")
def redis_client(redis_config):
    """Sync Redis client fixture.
    
    Automatically flushes database before and after test.
    
    Usage::
    
        def test_redis_ops(redis_client):
            redis_client.set("key", "value")
            assert redis_client.get("key") == b"value"
    """
    import redis
    
    client = redis_config.redis()
    client.flushdb()
    yield client
    client.flushdb()
    client.close()


@pytest.fixture(scope="function")
async def async_redis_client(redis_config):
    """Async Redis client fixture.
    
    Automatically flushes database before and after test.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_redis_ops(async_redis_client):
            await async_redis_client.set("key", "value")
            result = await async_redis_client.get("key")
            assert result == b"value"
    """
    client = await redis_config.aredis()
    await client.flushdb()
    yield client
    await client.flushdb()
    await client.close()


@pytest.fixture(scope="function")
def redis_sentinel_client(redis_sentinel_config_dict):
    """Redis Sentinel client fixture.
    
    Creates a Sentinel connection and returns master client.
    
    Usage::
    
        def test_sentinel_ops(redis_sentinel_client):
            redis_sentinel_client.set("key", "value")
    """
    import redis
    
    try:
        sentinel = redis.Sentinel(
            [(redis_sentinel_config_dict["host"], redis_sentinel_config_dict["port"])],
            sentinel_kwargs={"password": redis_sentinel_config_dict["password"]},
        )
        master = sentinel.master_for(
            redis_sentinel_config_dict["sentinel_service_name"],
            password=redis_sentinel_config_dict["password"],
        )
        master.flushdb()
        yield master
        master.flushdb()
    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        pytest.skip(f"Redis Sentinel not available: {e}")


@pytest.fixture(scope="function")
def redis_cluster_client(redis_cluster_config_dict):
    """Redis Cluster client fixture.
    
    Creates a Cluster connection.
    
    Usage::
    
        def test_cluster_ops(redis_cluster_client):
            redis_cluster_client.set("key", "value")
    """
    try:
        from redis.cluster import RedisCluster
    except ImportError:
        pytest.skip("Redis Cluster not available (redis-py cluster support)")
    
    try:
        cluster = RedisCluster(
            host=redis_cluster_config_dict["host"],
            port=redis_cluster_config_dict["port"],
            password=redis_cluster_config_dict["password"],
        )
        # Cluster doesn't support flushdb on all nodes easily
        yield cluster
    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        pytest.skip(f"Redis Cluster not available: {e}")
