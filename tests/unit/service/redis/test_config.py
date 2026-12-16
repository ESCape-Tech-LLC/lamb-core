"""
Tests for lamb/service/redis/config.py
Covers: RedisConfig class, connection methods, mode handling
"""

from unittest.mock import MagicMock, patch

import pytest

from lamb.exc import ImproperlyConfiguredError
from lamb.service.redis.config import Mode, RedisConfig


class TestRedisConfigModes:
    """Test Redis configuration modes"""

    def test_generic_mode_creation(self):
        """Test creating RedisConfig with GENERIC mode"""
        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, password="testpass123", default_db=0)

        assert config.mode == Mode.GENERIC
        assert config.host == "localhost"
        assert config.port == 6379
        assert config.password == "testpass123"
        assert config.default_db == 0

    def test_sentinel_mode_creation(self):
        """Test creating RedisConfig with SENTINEL mode"""
        config = RedisConfig(
            host="localhost",
            port=26379,
            mode=Mode.SENTINEL,
            password="testpass123",
            sentinel_service_name="mymaster",
            default_db=1,
        )

        assert config.mode == Mode.SENTINEL
        assert config.host == ["localhost"]
        assert config.port == [26379]
        assert config.password == "testpass123"
        assert config.sentinel_service_name == "mymaster"
        assert config.default_db == 1

    def test_cluster_mode_creation(self):
        """Test creating RedisConfig with CLUSTER_101 mode"""
        config = RedisConfig(host=["node1", "node2"], port=[6379, 6380], mode=Mode.CLUSTER_101, password="testpass123")

        assert config.mode == Mode.CLUSTER_101
        assert config.host == ["node1", "node2"]
        assert config.port == [6379, 6380]
        assert config.password == "testpass123"
        assert config.default_db == 0  # Should default to 0 for cluster

    def test_cluster_mode_with_non_zero_db_raises_error(self):
        """Test that cluster mode with non-zero DB raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host=["node1", "node2"],
                port=[6379, 6380],
                mode=Mode.CLUSTER_101,
                password="testpass123",
                default_db=1,  # This should cause an error
            )

    def test_sentinel_mode_without_service_name_raises_error(self):
        """Test that sentinel mode without service name raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host="localhost",
                port=26379,
                mode=Mode.SENTINEL,
                password="testpass123",
                # Missing sentinel_service_name
            )


class TestRedisConfigValidation:
    """Test Redis configuration validation"""

    def test_host_port_length_mismatch_raises_error(self):
        """Test that mismatched host/port lengths raise ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host=["host1", "host2"],
                port=[6379],  # Only one port
                mode=Mode.GENERIC,
            )

    def test_generic_mode_with_multiple_ports_raises_error(self):
        """Test that generic mode with multiple ports raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host="localhost",
                port=[6379, 6380],  # Multiple ports not allowed for generic
                mode=Mode.GENERIC,
            )


class TestRedisConfigUrlGeneration:
    """Test URL generation functionality"""

    def test_generic_url_generation(self):
        """Test URL generation for generic mode"""
        config = RedisConfig(
            host="localhost", port=6379, mode=Mode.GENERIC, username="testuser", password="testpass", default_db=2
        )

        url = config.url
        # furl omits the username when it's empty, and formats the URL accordingly
        assert url == "redis://:testpass@localhost/2"

    def test_generic_url_generation_without_auth(self):
        """Test URL generation without authentication"""
        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, default_db=0)

        url = config.url
        assert url == "redis://localhost"

    def test_broker_url_generation_generic(self):
        """Test broker URL generation for generic mode"""
        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, password="testpass")

        broker_url = config.broker_url
        assert broker_url == config.url  # Should be the same for generic mode


class TestRedisConnectionFactory:
    """Test Redis connection factory methods"""

    @patch("redis.Redis")
    @patch("redis.ConnectionPool")
    def test_generic_redis_connection(self, mock_pool, mock_redis):
        """Test creating Redis connection for generic mode"""
        mock_pool_instance = MagicMock()
        mock_pool.return_value = mock_pool_instance
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance

        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, password="testpass")

        connection = config.redis()

        mock_pool.assert_called_once_with(
            host="localhost", port=6379, db=0, username=None, password="testpass", decode_responses=True
        )
        mock_redis.assert_called_once_with(connection_pool=mock_pool_instance)
        assert connection == mock_redis_instance

    @patch("redis.sentinel.Sentinel")
    def test_sentinel_master_connection(self, mock_sentinel):
        """Test creating master connection for sentinel mode"""
        mock_sentinel_instance = MagicMock()
        mock_sentinel.return_value = mock_sentinel_instance
        mock_master = MagicMock()
        mock_sentinel_instance.master_for.return_value = mock_master

        config = RedisConfig(
            host="localhost",
            port=26379,
            mode=Mode.SENTINEL,
            password="testpass",
            sentinel_service_name="mymaster",
            sentinel_password="sentinel_pass",
        )

        connection = config.redis()

        mock_sentinel.assert_called_once_with(
            sentinels=[("localhost", 26379)],
            sentinel_kwargs={"password": "sentinel_pass"},
            decode_responses=True,
            password="testpass",
            username=None,
            db=0,
        )
        mock_sentinel_instance.master_for.assert_called_once_with(
            "mymaster",
        )
        assert connection == mock_master

    @patch("redis.sentinel.Sentinel")
    def test_sentinel_slave_connection(self, mock_sentinel):
        """Test creating slave connection for sentinel mode"""
        mock_sentinel_instance = MagicMock()
        mock_sentinel.return_value = mock_sentinel_instance
        mock_slave = MagicMock()
        mock_sentinel_instance.slave_for.return_value = mock_slave

        config = RedisConfig(
            host="localhost",
            port=26379,
            mode=Mode.SENTINEL,
            password="testpass",
            sentinel_service_name="mymaster",
            sentinel_password="sentinel_pass",
        )

        connection = config.redis(sentinel_slave=True)

        mock_sentinel_instance.slave_for.assert_called_once_with(
            "mymaster",
        )
        assert connection == mock_slave

    @patch("redis.cluster.RedisCluster")
    def test_cluster_connection(self, mock_cluster):
        """Test creating connection for cluster mode"""
        mock_cluster_instance = MagicMock()
        mock_cluster.return_value = mock_cluster_instance

        config = RedisConfig(host=["node1", "node2"], port=[6379, 6380], mode=Mode.CLUSTER_101, password="testpass")

        connection = config.redis()

        mock_cluster.assert_called_once()
        assert connection == mock_cluster_instance

    def test_unsupported_mode_raises_error(self):
        """Test that unsupported mode raises ImproperlyConfiguredError"""
        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, password="testpass")

        # Manually change mode to unsupported value
        config.mode = "UNSUPPORTED"

        with pytest.raises(ImproperlyConfiguredError):
            config.redis()


class TestAsyncRedisConnectionFactory:
    """Test async Redis connection factory methods"""

    @pytest.mark.asyncio
    @patch("redis.asyncio.Redis.from_url")
    async def test_generic_async_redis_connection(self, mock_from_url):
        """Test creating async Redis connection for generic mode — built from the config URL"""
        mock_client = MagicMock()
        mock_from_url.return_value = mock_client

        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, password="testpass")

        connection = await config.aredis()

        # the async client factory is invoked with the exact URL assembled from host/port/password
        # (furl omits the default port 6379 and the zero db from the URL)
        mock_from_url.assert_called_once_with("redis://:testpass@localhost")
        assert connection is mock_client

    @pytest.mark.asyncio
    @patch("redis.asyncio.sentinel.Sentinel")
    async def test_sentinel_async_master_connection(self, mock_sentinel):
        """Test creating async master connection for sentinel mode — manager wired from config"""
        mock_sentinel_instance = MagicMock()
        mock_sentinel.return_value = mock_sentinel_instance
        mock_master = MagicMock()
        mock_sentinel_instance.master_for.return_value = mock_master

        config = RedisConfig(
            host="localhost",
            port=26379,
            mode=Mode.SENTINEL,
            password="testpass",
            sentinel_service_name="mymaster",
            sentinel_password="sentinel_pass",
        )

        connection = await config.aredis()

        # the async sentinel manager is constructed from config host/port/password...
        mock_sentinel.assert_called_once_with(
            sentinels=[("localhost", 26379)],
            sentinel_kwargs={"password": "sentinel_pass"},
            decode_responses=True,
            password="testpass",
            username=None,
            db=0,
        )
        # ...and the master client is requested for the configured service name
        mock_sentinel_instance.master_for.assert_called_once_with("mymaster")
        assert connection is mock_master

    @pytest.mark.asyncio
    async def test_unsupported_mode_raises_error_async(self):
        """Test that unsupported mode raises ImproperlyConfiguredError in async"""
        config = RedisConfig(host="localhost", port=6379, mode=Mode.GENERIC, password="testpass")

        # Manually change mode to unsupported value
        config.mode = "UNSUPPORTED"

        with pytest.raises(ImproperlyConfiguredError):
            await config.aredis()
