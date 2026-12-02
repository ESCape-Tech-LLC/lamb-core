"""
Tests for lamb/service/redis/pool.py
Covers: Connection pooling functionality, sync/async pool management
"""

from unittest.mock import MagicMock, patch

import pytest

from lamb.exc import ProgrammingError
from lamb.service.redis.pool import _redis_pool_registry, _redis_pool_registry_sync, get_redis_async, get_redis_sync


class TestRedisPoolManagement:
    """Test Redis connection pool management"""

    def setup_method(self):
        """Clear pool registries before each test"""
        _redis_pool_registry.clear()
        _redis_pool_registry_sync.clear()

    @patch('lamb.service.redis.pool.settings')
    @patch('lamb.service.redis.pool.redis_async.ConnectionPool.from_url')
    @patch('lamb.service.redis.pool.redis_async.Redis')
    def test_get_redis_async_creates_new_pool(self, mock_redis, mock_pool_from_url, mock_settings):
        """Test that get_redis_async creates a new pool when one doesn't exist"""
        # Setup mock settings
        mock_config = MagicMock()
        mock_config.url = "redis://localhost:6379/0"
        mock_settings.LAMB_REDIS_CONFIG = {
            "test_key": mock_config
        }
        
        # Setup mock pool
        mock_pool = MagicMock()
        mock_pool_from_url.return_value = mock_pool
        
        # Setup mock Redis instance
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        # Call function
        result = get_redis_async("test_key")
        
        # Assertions
        mock_pool_from_url.assert_called_once_with("redis://localhost:6379/0", max_connections=10000)
        mock_redis.assert_called_once_with(connection_pool=mock_pool)
        assert result == mock_redis_instance
        assert "test_key" in _redis_pool_registry

    @patch('lamb.service.redis.pool.settings')
    def test_get_redis_async_missing_key_raises_error(self, mock_settings):
        """Test that get_redis_async raises ProgrammingError when key is missing"""
        mock_settings.LAMB_REDIS_CONFIG = {}
        
        with pytest.raises(ProgrammingError):
            get_redis_async("missing_key")

    @patch('lamb.service.redis.pool.settings')
    @patch('lamb.service.redis.pool.redis.ConnectionPool.from_url')
    @patch('lamb.service.redis.pool.redis.Redis')
    def test_get_redis_sync_creates_new_pool(self, mock_redis, mock_pool_from_url, mock_settings):
        """Test that get_redis_sync creates a new pool when one doesn't exist"""
        # Setup mock settings
        mock_config = MagicMock()
        mock_config.url = "redis://localhost:6379/0"
        mock_settings.LAMB_REDIS_CONFIG = {
            "test_key": mock_config
        }
        
        # Setup mock pool
        mock_pool = MagicMock()
        mock_pool_from_url.return_value = mock_pool
        
        # Setup mock Redis instance
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        # Call function
        result = get_redis_sync("test_key")
        
        # Assertions
        mock_pool_from_url.assert_called_once_with("redis://localhost:6379/0", max_connections=10000)
        mock_redis.assert_called_once_with(connection_pool=mock_pool)
        assert result == mock_redis_instance
        assert "test_key" in _redis_pool_registry_sync

    @patch('lamb.service.redis.pool.settings')
    def test_get_redis_sync_missing_key_raises_error(self, mock_settings):
        """Test that get_redis_sync raises ProgrammingError when key is missing"""
        mock_settings.LAMB_REDIS_CONFIG = {}
        
        with pytest.raises(ProgrammingError):
            get_redis_sync("missing_key")

    @patch('lamb.service.redis.pool.settings')
    @patch('lamb.service.redis.pool.redis_async.ConnectionPool.from_url')
    @patch('lamb.service.redis.pool.redis_async.Redis')
    def test_get_redis_async_reuses_existing_pool(self, mock_redis, mock_pool_from_url, mock_settings):
        """Test that get_redis_async reuses existing pool for same key"""
        # Setup mock settings
        mock_config = MagicMock()
        mock_config.url = "redis://localhost:6379/0"
        mock_settings.LAMB_REDIS_CONFIG = {
            "test_key": mock_config
        }
        
        # Setup mock pool
        mock_pool = MagicMock()
        mock_pool_from_url.return_value = mock_pool
        
        # Setup mock Redis instances
        mock_redis_instance1 = MagicMock()
        mock_redis_instance2 = MagicMock()
        mock_redis.side_effect = [mock_redis_instance1, mock_redis_instance2]
        
        # First call
        result1 = get_redis_async("test_key")
        
        # Second call with same key
        result2 = get_redis_async("test_key")
        
        # Assertions
        # Pool should only be created once
        mock_pool_from_url.assert_called_once_with("redis://localhost:6379/0", max_connections=10000)
        # Redis should be called twice with same pool
        assert mock_redis.call_count == 2
        assert mock_redis.call_args_list[0][1]['connection_pool'] == mock_pool
        assert mock_redis.call_args_list[1][1]['connection_pool'] == mock_pool
        assert result1 == mock_redis_instance1
        assert result2 == mock_redis_instance2
        assert "test_key" in _redis_pool_registry
        assert len(_redis_pool_registry) == 1

    @patch('lamb.service.redis.pool.settings')
    @patch('lamb.service.redis.pool.redis.ConnectionPool.from_url')
    @patch('lamb.service.redis.pool.redis.Redis')
    def test_get_redis_sync_reuses_existing_pool(self, mock_redis, mock_pool_from_url, mock_settings):
        """Test that get_redis_sync reuses existing pool for same key"""
        # Setup mock settings
        mock_config = MagicMock()
        mock_config.url = "redis://localhost:6379/0"
        mock_settings.LAMB_REDIS_CONFIG = {
            "test_key": mock_config
        }
        
        # Setup mock pool
        mock_pool = MagicMock()
        mock_pool_from_url.return_value = mock_pool
        
        # Setup mock Redis instances
        mock_redis_instance1 = MagicMock()
        mock_redis_instance2 = MagicMock()
        mock_redis.side_effect = [mock_redis_instance1, mock_redis_instance2]
        
        # First call
        result1 = get_redis_sync("test_key")
        
        # Second call with same key
        result2 = get_redis_sync("test_key")
        
        # Assertions
        # Pool should only be created once
        mock_pool_from_url.assert_called_once_with("redis://localhost:6379/0", max_connections=10000)
        # Redis should be called twice with same pool
        assert mock_redis.call_count == 2
        assert mock_redis.call_args_list[0][1]['connection_pool'] == mock_pool
        assert mock_redis.call_args_list[1][1]['connection_pool'] == mock_pool
        assert result1 == mock_redis_instance1
        assert result2 == mock_redis_instance2
        assert "test_key" in _redis_pool_registry_sync
        assert len(_redis_pool_registry_sync) == 1
