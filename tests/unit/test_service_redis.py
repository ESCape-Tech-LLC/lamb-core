from unittest.mock import AsyncMock, Mock, patch

import pytest
import redis
import redis.asyncio as redis_asyncio

from lamb.exc import ImproperlyConfiguredError, ProgrammingError, ThrottlingError
from lamb.json import JsonResponse
from lamb.service.redis.cache import json_cached, rejson_cached
from lamb.service.redis.config import Mode, RedisConfig
from lamb.service.redis.pool import get_redis_async, get_redis_sync
from lamb.service.redis.throttling import redis_rate_check_lua, redis_rate_check_pipelined, redis_rate_clear_lua


class TestRedisConfig:
    def test_generic_mode(self):
        """Test RedisConfig in GENERIC mode"""
        config = RedisConfig(
            host="localhost",
            port=6379,
            mode=Mode.GENERIC,
            username=None,
            password="12345",
            default_db=3
        )
        assert config.mode == Mode.GENERIC
        assert config.host == "localhost"
        assert config.port == 6379
        assert config.password == "12345"
        assert config.default_db == 3

    def test_sentinel_mode(self):
        """Test RedisConfig in SENTINEL mode"""
        config = RedisConfig(
            host="sentinel",
            port=26379,
            mode=Mode.SENTINEL,
            password="12345",
            sentinel_service_name="avroid",
            default_db=4,
        )
        assert config.mode == Mode.SENTINEL
        assert config.host == ["sentinel"]
        assert config.port == [26379]
        assert config.password == "12345"
        assert config.sentinel_service_name == "avroid"
        assert config.default_db == 4

    def test_cluster_mode(self):
        """Test RedisConfig in CLUSTER_101 mode"""
        config = RedisConfig(
            host=["valkey-c-1", "valkey-c-2"],
            port=[6379, 6379],
            mode=Mode.CLUSTER_101,
            username=None,
            password="12345"
        )
        assert config.mode == Mode.CLUSTER_101
        assert config.host == ["valkey-c-1", "valkey-c-2"]
        assert config.port == [6379, 6379]
        assert config.password == "12345"

    def test_invalid_hosts_ports_length(self):
        """Test that mismatched hosts and ports lengths raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host=["host1", "host2"],
                port=[6379],
                mode=Mode.GENERIC
            )

    def test_generic_mode_multiple_ports(self):
        """Test that GENERIC mode with multiple ports raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host="localhost",
                port=[6379, 6380],
                mode=Mode.GENERIC
            )

    def test_sentinel_without_service_name(self):
        """Test that SENTINEL mode without service name raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host="sentinel",
                port=26379,
                mode=Mode.SENTINEL
            )

    def test_cluster_with_non_zero_db(self):
        """Test that CLUSTER_101 mode with non-zero db raises ImproperlyConfiguredError"""
        with pytest.raises(ImproperlyConfiguredError):
            RedisConfig(
                host=["valkey-c-1", "valkey-c-2"],
                port=[6379, 6379],
                mode=Mode.CLUSTER_101,
                default_db=1
            )


class TestRedisCache:
    @patch('lamb.service.redis.cache.settings')
    def test_json_cached_sync(self, mock_settings):
        """Test json_cached decorator with sync function"""
        mock_redis_config = Mock(spec=RedisConfig)
        mock_redis_config.url = "redis://localhost:6379/0"
        mock_redis_client = Mock(spec=redis.Redis)
        mock_redis_config.redis.return_value = mock_redis_client
        mock_settings.LAMB_REDIS_CONFIG = {"cache": mock_redis_config}
        
        mock_request = Mock()
        
        @json_cached(cache_key="test_key", ttl=300, redis_conf_name="cache")
        def dummy_view(request):
            return {"data": "test"}
        
        # Simulate cache miss
        mock_redis_client.get.return_value = None
        
        result = dummy_view(mock_request)
        
        assert isinstance(result, JsonResponse)
        # Verify that set was called with correct parameters
        mock_redis_client.set.assert_called_once()

    @patch('lamb.service.redis.cache.settings')
    @pytest.mark.asyncio
    async def test_json_cached_async(self, mock_settings):
        """Test json_cached decorator with async function"""
        mock_redis_config = Mock(spec=RedisConfig)
        mock_redis_config.url = "redis://localhost:6379/0"
        mock_redis_client = Mock(spec=redis_asyncio.Redis)
        # Make the client methods async by using AsyncMock for them specifically
        mock_redis_client.get = AsyncMock(return_value=None)
        mock_redis_client.set = AsyncMock()
        mock_redis_config.aredis = AsyncMock(return_value=mock_redis_client)
        mock_settings.LAMB_REDIS_CONFIG = {"cache": mock_redis_config}
        
        mock_request = Mock()
        
        @json_cached(cache_key="test_key", ttl=300, redis_conf_name="cache")
        async def dummy_view(request):
            return {"data": "test"}
        
        result = await dummy_view(mock_request)
        
        assert isinstance(result, JsonResponse)
        # Verify that set was awaited with correct parameters
        mock_redis_client.set.assert_awaited_once()

    @patch('lamb.service.redis.cache.get_redis_sync')
    def test_rejson_cached_sync(self, mock_get_redis_sync):
        """Test rejson_cached decorator with sync function"""
        mock_redis_client = Mock(spec=redis.Redis)
        mock_redis_json = Mock()
        mock_redis_client.json.return_value = mock_redis_json
        mock_get_redis_sync.return_value = mock_redis_client
        
        mock_request = Mock()
        
        @rejson_cached(cache_key="test_key", ttl=300, redis_conf_name="a-cache")
        def dummy_view(request):
            return {"data": "test"}
        
        # Simulate cache miss
        mock_redis_json.get.return_value = None
        
        result = dummy_view(mock_request)
        
        assert isinstance(result, JsonResponse)
        # Verify that set was called with correct parameters
        mock_redis_json.set.assert_called_once()

    @patch('lamb.service.redis.cache.get_redis_async')
    @pytest.mark.asyncio
    async def test_rejson_cached_async(self, mock_get_redis_async):
        """Test rejson_cached decorator with async function"""
        mock_redis_client = Mock(spec=redis_asyncio.Redis)
        mock_redis_json = Mock()
        mock_redis_client.json.return_value = mock_redis_json
        mock_get_redis_async.return_value = mock_redis_client
        mock_redis_json.get = AsyncMock(return_value=None)
        mock_redis_json.set = AsyncMock()
        # Add expire method as an AsyncMock
        mock_redis_client.expire = AsyncMock()
        
        mock_request = Mock()
        
        @rejson_cached(cache_key="test_key", ttl=300, redis_conf_name="a-cache")
        async def dummy_view(request):
            return {"data": "test"}
        
        result = await dummy_view(mock_request)
        
        assert isinstance(result, JsonResponse)
        # Verify that set was awaited with correct parameters
        mock_redis_json.set.assert_awaited_once()
        # Verify that expire was awaited with correct parameters
        mock_redis_client.expire.assert_awaited_once_with("test_key", 300)


class TestRedisPool:
    @patch('lamb.service.redis.pool.settings')
    def test_get_redis_async(self, mock_settings):
        """Test get_redis_async function"""
        mock_redis_config = Mock(spec=RedisConfig)
        mock_redis_config.url = "redis://localhost:6379/0"
        mock_settings.LAMB_REDIS_CONFIG = {"test": mock_redis_config}
        
        # Clear registry to ensure clean state
        from lamb.service.redis.pool import _redis_pool_registry
        _redis_pool_registry.clear()
        
        result = get_redis_async("test")
        
        assert isinstance(result, redis_asyncio.Redis)
        assert "test" in _redis_pool_registry

    @patch('lamb.service.redis.pool.settings')
    def test_get_redis_sync(self, mock_settings):
        """Test get_redis_sync function"""
        mock_redis_config = Mock(spec=RedisConfig)
        mock_redis_config.url = "redis://localhost:6379/0"
        mock_settings.LAMB_REDIS_CONFIG = {"test": mock_redis_config}
        
        # Clear registry to ensure clean state
        from lamb.service.redis.pool import _redis_pool_registry_sync
        _redis_pool_registry_sync.clear()
        
        result = get_redis_sync("test")
        
        assert isinstance(result, redis.Redis)
        assert "test" in _redis_pool_registry_sync

    def test_get_redis_async_missing_key(self):
        """Test get_redis_async with missing key raises ProgrammingError"""
        from lamb.service.redis.pool import _redis_pool_registry
        _redis_pool_registry.clear()
        
        with patch('lamb.service.redis.pool.settings') as mock_settings:
            mock_settings.LAMB_REDIS_CONFIG = {}
            
            with pytest.raises(ProgrammingError):
                get_redis_async("missing")

    def test_get_redis_sync_missing_key(self):
        """Test get_redis_sync with missing key raises ProgrammingError"""
        from lamb.service.redis.pool import _redis_pool_registry_sync
        _redis_pool_registry_sync.clear()
        
        with patch('lamb.service.redis.pool.settings') as mock_settings:
            mock_settings.LAMB_REDIS_CONFIG = {}
            
            with pytest.raises(ProgrammingError):
                get_redis_sync("missing")


class TestRedisThrottling:
    def test_redis_rate_check_pipelined_success(self):
        """Test redis_rate_check_pipelined with successful check"""
        mock_conn = Mock(spec=redis.Redis)
        mock_pipeline = Mock()
        mock_conn.pipeline.return_value = mock_pipeline
        mock_pipeline.execute.return_value = [1]  # Below limit
        
        redis_rate_check_pipelined(mock_conn, "test_bucket", [(5, 60)])
        
        mock_pipeline.incr.assert_called_once()
        mock_pipeline.expire.assert_called_once()

    def test_redis_rate_check_pipelined_throttled(self):
        """Test redis_rate_check_pipelined raises ThrottlingError when limit exceeded"""
        mock_conn = Mock(spec=redis.Redis)
        mock_pipeline = Mock()
        mock_conn.pipeline.return_value = mock_pipeline
        mock_pipeline.execute.return_value = [6]  # Above limit of 5
        
        with pytest.raises(ThrottlingError):
            redis_rate_check_pipelined(mock_conn, "test_bucket", [(5, 60)])

    def test_redis_rate_check_lua_success(self):
        """Test redis_rate_check_lua with successful check"""
        mock_conn = Mock(spec=redis.Redis)
        mock_conn.register_script = Mock()
        mock_script = Mock()
        mock_conn.redis_rate_check_lua = mock_script
        mock_script.return_value = '{"test_bucket:60:1700000000": {"limit": 5, "current": 1}}'
        
        result = redis_rate_check_lua(mock_conn, "test_bucket", [(5, 60)], increment=False)
        
        assert len(result) == 1
        assert result[0].success

    def test_redis_rate_check_lua_throttled(self):
        """Test redis_rate_check_lua raises ThrottlingError when limit exceeded"""
        mock_conn = Mock(spec=redis.Redis)
        mock_conn.register_script = Mock()
        mock_script = Mock()
        mock_conn.redis_rate_check_lua = mock_script
        mock_script.return_value = '{"test_bucket:60:1700000000": {"limit": 5, "current": 6}}'
        
        with pytest.raises(ThrottlingError):
            redis_rate_check_lua(mock_conn, "test_bucket", [(5, 60)], increment=False)

    def test_redis_rate_clear_lua(self):
        """Test redis_rate_clear_lua function"""
        mock_conn = Mock(spec=redis.Redis)
        mock_conn.delete = Mock()
        
        redis_rate_clear_lua(mock_conn, "test_bucket", [(5, 60)])
        
        mock_conn.delete.assert_called_once()