"""
Tests for Redis driver selection
Covers: redis-py sync vs async (redis.asyncio), Sentinel, Cluster
"""

import pytest


@pytest.mark.skipif(not __import__("redis", fromlist=[""]), reason="redis (sync) not installed")
class TestRedisSyncDriver:
    """Test redis-py synchronous driver"""

    def test_redis_sync_client_creation(self, redis_config_dict):
        """Test creating sync Redis client"""
        import redis

        client = redis.Redis(
            host=redis_config_dict["host"],
            port=redis_config_dict["port"],
            db=redis_config_dict["db"],
        )

        assert client is not None
        assert isinstance(client, redis.Redis)

    def test_redis_sync_connection_pool(self, redis_config_dict):
        """Test sync Redis connection pool"""
        import redis

        pool = redis.ConnectionPool(
            host=redis_config_dict["host"],
            port=redis_config_dict["port"],
            db=redis_config_dict["db"],
            max_connections=10,
        )

        assert pool is not None
        client = redis.Redis(connection_pool=pool)
        assert isinstance(client, redis.Redis)

    def test_redis_sync_dsn_parsing(self, redis_config_dict):
        """Test redis DSN/URL parsing"""
        url = f"redis://{redis_config_dict['host']}:{redis_config_dict['port']}/{redis_config_dict['db']}"

        assert isinstance(url, str)
        assert redis_config_dict["host"] in url

    def test_redis_sync_from_url(self, redis_config_dict):
        """Test creating client from URL"""
        import redis

        url = f"redis://{redis_config_dict['host']}:{redis_config_dict['port']}/{redis_config_dict['db']}"
        client = redis.from_url(url)

        assert client is not None
        assert isinstance(client, redis.Redis)


@pytest.mark.skipif(not __import__("redis.asyncio", fromlist=[""]), reason="redis.asyncio not installed")
class TestRedisAsyncDriver:
    """Test redis-py async driver (redis.asyncio)"""

    @pytest.mark.asyncio
    async def test_redis_async_client_creation(self, redis_config_dict):
        """Test creating async Redis client"""
        import redis.asyncio as redis_asyncio

        client = redis_asyncio.Redis(
            host=redis_config_dict["host"],
            port=redis_config_dict["port"],
            db=redis_config_dict["db"],
        )

        assert client is not None
        assert isinstance(client, redis_asyncio.Redis)
        await client.close()

    def test_redis_async_connection_pool(self, redis_config_dict):
        """Test async Redis connection pool"""
        import redis.asyncio as redis_asyncio

        pool = redis_asyncio.ConnectionPool(
            host=redis_config_dict["host"],
            port=redis_config_dict["port"],
            db=redis_config_dict["db"],
            max_connections=10,
        )

        assert pool is not None
        client = redis_asyncio.Redis(connection_pool=pool)
        assert isinstance(client, redis_asyncio.Redis)

    def test_redis_async_from_url(self, redis_config_dict):
        """Test creating async client from URL"""
        import redis.asyncio as redis_asyncio

        url = f"redis://{redis_config_dict['host']}:{redis_config_dict['port']}/{redis_config_dict['db']}"
        client = redis_asyncio.from_url(url)

        # the driver-selection contract: from_url yields the ASYNC client class, not the sync one
        assert isinstance(client, redis_asyncio.Redis)

    @pytest.mark.asyncio
    async def test_redis_async_ping_attempt(self, redis_config_dict):
        """Test async Redis ping against the live service — skip ONLY when the service is unreachable"""
        import redis.asyncio as redis_asyncio

        client = redis_asyncio.Redis(
            host=redis_config_dict["host"],
            port=redis_config_dict["port"],
            db=redis_config_dict["db"],
            password=redis_config_dict["password"],
        )

        try:
            pong = await client.ping()
        except redis_asyncio.ConnectionError as e:
            await client.aclose()
            pytest.skip(f"Redis service unavailable for ping test: {e}")

        await client.aclose()
        # a live service must answer PING with True — no silent pass on both branches
        assert pong is True


@pytest.mark.skipif(
    not (__import__("redis", fromlist=[""]) and __import__("redis.asyncio", fromlist=[""])),
    reason="Both sync and async drivers required for comparison",
)
class TestRedisDriverComparison:
    """Compare redis sync vs async drivers"""

    def test_both_drivers_available(self):
        """Test that both drivers are importable and expose distinct client classes"""
        import inspect

        import redis
        import redis.asyncio

        # two distinct driver implementations, both exposing a usable Redis client class + version
        assert inspect.isclass(redis.Redis)
        assert inspect.isclass(redis.asyncio.Redis)
        assert redis.Redis is not redis.asyncio.Redis
        assert isinstance(redis.__version__, str) and redis.__version__

    def test_sync_vs_async_client_types(self, redis_config_dict):
        """Test that sync and async clients are different types"""
        import redis
        import redis.asyncio as redis_asyncio

        sync_client = redis.Redis(host=redis_config_dict["host"], port=redis_config_dict["port"])
        async_client = redis_asyncio.Redis(host=redis_config_dict["host"], port=redis_config_dict["port"])

        assert type(sync_client) != type(async_client)
        assert isinstance(sync_client, redis.Redis)
        assert isinstance(async_client, redis_asyncio.Redis)

    def test_sync_vs_async_connection_pools(self, redis_config_dict):
        """Test that connection pools are different"""
        import redis
        import redis.asyncio as redis_asyncio

        sync_pool = redis.ConnectionPool(host=redis_config_dict["host"], port=redis_config_dict["port"])
        async_pool = redis_asyncio.ConnectionPool(host=redis_config_dict["host"], port=redis_config_dict["port"])

        assert type(sync_pool) != type(async_pool)

    def test_module_structure(self):
        """Test redis module structure — redis.asyncio is a real submodule exposing the async client"""
        import inspect

        import redis
        import redis.asyncio

        assert redis.asyncio.__name__ == "redis.asyncio"
        assert inspect.isclass(redis.asyncio.Redis)


@pytest.mark.skipif(not __import__("redis", fromlist=[""]), reason="redis (sync) not installed")
class TestRedisSentinelDriver:
    """Test redis-py Sentinel driver"""

    def test_redis_sentinel_client_creation(self, redis_sentinel_config_dict):
        """Test creating Sentinel Redis client"""
        import redis

        sentinel = redis.Sentinel(
            [(redis_sentinel_config_dict["host"], redis_sentinel_config_dict["port"])],
            sentinel_kwargs={"password": redis_sentinel_config_dict["password"]},
        )

        assert sentinel is not None
        master = sentinel.master_for(
            redis_sentinel_config_dict["sentinel_service_name"], password=redis_sentinel_config_dict["password"]
        )
        assert isinstance(master, redis.Redis)

    def test_redis_sentinel_replica_for(self, redis_sentinel_config_dict):
        """Test getting replica connection from Sentinel"""
        import redis

        sentinel = redis.Sentinel(
            [(redis_sentinel_config_dict["host"], redis_sentinel_config_dict["port"])],
            sentinel_kwargs={"password": redis_sentinel_config_dict["password"]},
        )

        replica = sentinel.slave_for(
            redis_sentinel_config_dict["sentinel_service_name"], password=redis_sentinel_config_dict["password"]
        )
        assert isinstance(replica, redis.Redis)


@pytest.mark.skipif(not __import__("redis", fromlist=[""]), reason="redis (sync) not installed")
class TestRedisClusterDriver:
    """Test redis-py Cluster driver (CLUSTER_101 mode)"""

    def test_redis_cluster_client_creation(self, redis_cluster_config_dict):
        """Test creating Cluster Redis client"""
        try:
            from redis.cluster import ClusterNode, RedisCluster
            from redis.exceptions import RedisClusterUnreachableError
        except ImportError:
            pytest.skip("Redis Cluster not available")

        try:
            # Convert dict to ClusterNode objects
            startup_nodes = [
                ClusterNode(node["host"], node["port"]) for node in redis_cluster_config_dict["startup_nodes"]
            ]
            cluster = RedisCluster(
                startup_nodes=startup_nodes,
                password=redis_cluster_config_dict["password"],
            )

            assert cluster is not None
        except ConnectionError, TimeoutError, RedisClusterUnreachableError:
            pytest.skip("Redis Cluster not available for connection test")

    def test_redis_cluster_module_available(self):
        """Test that redis.cluster module exposes the RedisCluster driver class"""
        import inspect

        from redis import cluster

        # the cluster driver class is present and usable as a type
        assert inspect.isclass(cluster.RedisCluster)
