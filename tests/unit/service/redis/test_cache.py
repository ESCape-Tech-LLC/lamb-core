"""
Tests for lamb/service/redis/cache.py
Covers: json_cached and rejson_cached decorators, sync/async caching functionality
"""

from unittest.mock import MagicMock, patch

import pytest
from asgiref.sync import iscoroutinefunction

from lamb.json.response import JsonResponse
from lamb.service.redis.cache import json_cached, rejson_cached


class TestJsonCachedDecorator:
    """Test json_cached decorator functionality"""

    @patch('lamb.service.redis.cache.settings')
    def test_json_cached_sync_decorator(self, mock_settings):
        """Test json_cached decorator with synchronous function"""
        # Setup mock Redis config
        mock_config = MagicMock()
        mock_redis_instance = MagicMock()
        mock_config.redis.return_value = mock_redis_instance
        mock_settings.LAMB_REDIS_CONFIG = {
            "cache": mock_config
        }
        
        # Mock Redis get to return None (cache miss)
        mock_redis_instance.get.return_value = None
        mock_redis_instance.set.return_value = None
        
        # Define a test function
        @json_cached(cache_key="test_key", ttl=300, redis_conf_name="cache")
        def test_function(request):
            return {"result": "success"}
        
        # Call the decorated function
        request = MagicMock()
        result = test_function(request)
        
        # Assertions
        assert isinstance(result, JsonResponse)
        import json
        assert json.loads(result.content) == {"result": "success"}
        mock_redis_instance.get.assert_called_once_with("test_key")
        # Get the actual value that was set
        expected_value = json.dumps({"result": "success"})
        mock_redis_instance.set.assert_called_once_with(
            name="test_key",
            value=expected_value,
            ex=300
        )
        
        # Verify it's not a coroutine function
        assert not iscoroutinefunction(test_function)

    @patch('lamb.service.redis.cache.settings')
    def test_json_cached_sync_cache_hit(self, mock_settings):
        """Test json_cached decorator with cache hit in synchronous function"""
        # Setup mock Redis config
        mock_config = MagicMock()
        mock_redis_instance = MagicMock()
        mock_config.redis.return_value = mock_redis_instance
        mock_settings.LAMB_REDIS_CONFIG = {
            "cache": mock_config
        }
        
        # Mock Redis get to return cached data
        cached_data = '{"result": "cached"}'
        mock_redis_instance.get.return_value = cached_data
        mock_redis_instance.set.return_value = None
        
        # Define a test function
        @json_cached(cache_key="test_key", ttl=300, redis_conf_name="cache")
        def test_function(request):
            return {"result": "fresh"}  # This should not be called
        
        # Call the decorated function
        request = MagicMock()
        result = test_function(request)
        
        # Assertions
        assert isinstance(result, JsonResponse)
        import json
        assert json.loads(result.content) == {"result": "cached"}
        mock_redis_instance.get.assert_called_once_with("test_key")
        mock_redis_instance.set.assert_not_called()  # Should not set cache on hit

    @patch('lamb.service.redis.cache.settings')
    @pytest.mark.asyncio
    async def test_json_cached_async_decorator(self, mock_settings):
        """Test json_cached decorator with asynchronous function"""
        from unittest.mock import AsyncMock
        
        # Setup mock Redis config
        mock_config = MagicMock()
        mock_redis_instance = MagicMock()
        mock_config.aredis = AsyncMock(return_value=mock_redis_instance)
        mock_settings.LAMB_REDIS_CONFIG = {
            "cache": mock_config
        }
        
        # Mock Redis get to return None (cache miss)
        mock_redis_instance.get = AsyncMock(return_value=None)
        mock_redis_instance.set = AsyncMock()
        
        # Define a test async function
        @json_cached(cache_key="test_key", ttl=300, redis_conf_name="cache")
        async def test_function(request):
            return {"result": "success"}
        
        # Call the decorated function
        request = MagicMock()
        result = await test_function(request)
        
        # Assertions
        assert isinstance(result, JsonResponse)
        import json
        assert json.loads(result.content) == {"result": "success"}
        mock_redis_instance.get.assert_called_once_with("test_key")
        mock_redis_instance.set.assert_called_once()
        
        # Verify it's a coroutine function
        assert iscoroutinefunction(test_function)

    @patch('lamb.service.redis.cache.settings')
    @pytest.mark.asyncio
    async def test_json_cached_async_cache_hit(self, mock_settings):
        """Test json_cached decorator with cache hit in asynchronous function"""
        from unittest.mock import AsyncMock
        
        # Setup mock Redis config
        mock_config = MagicMock()
        mock_redis_instance = MagicMock()
        mock_config.aredis = AsyncMock(return_value=mock_redis_instance)
        mock_settings.LAMB_REDIS_CONFIG = {
            "cache": mock_config
        }
        
        # Mock Redis get to return cached data
        cached_data = '{"result": "cached"}'
        mock_redis_instance.get = AsyncMock(return_value=cached_data)
        mock_redis_instance.set = AsyncMock()
        
        # Define a test async function
        @json_cached(cache_key="test_key", ttl=300, redis_conf_name="cache")
        async def test_function(request):
            return {"result": "fresh"}  # This should not be called
        
        # Call the decorated function
        request = MagicMock()
        result = await test_function(request)
        
        # Assertions
        assert isinstance(result, JsonResponse)
        import json
        assert json.loads(result.content) == {"result": "cached"}
        mock_redis_instance.get.assert_called_once_with("test_key")
        mock_redis_instance.set.assert_not_called()  # Should not set cache on hit


class TestRejsonCachedDecorator:
    """Test rejson_cached decorator functionality"""

    @patch('lamb.service.redis.cache.get_redis_sync')
    def test_rejson_cached_sync_decorator(self, mock_get_redis):
        """Test rejson_cached decorator with synchronous function"""
        # Setup mock Redis instances
        mock_redis_instance = MagicMock()
        mock_redis_json = MagicMock()
        mock_redis_instance.json.return_value = mock_redis_json
        mock_get_redis.return_value = mock_redis_instance
        
        # Mock Redis JSON get to return None (cache miss)
        mock_redis_json.get.return_value = None
        mock_redis_json.set.return_value = None
        mock_redis_instance.expire.return_value = None
        
        # Define a test function
        @rejson_cached(cache_key="test_key", ttl=300, redis_conf_name="a-cache")
        def test_function(request):
            return {"result": "success"}
        
        # Call the decorated function
        request = MagicMock()
        result = test_function(request)
        
        # Assertions
        assert isinstance(result, JsonResponse)
        import json
        assert json.loads(result.content) == {"result": "success"}
        mock_get_redis.assert_called_once_with("a-cache")
        mock_redis_json.get.assert_called_once_with("test_key")
        mock_redis_json.set.assert_called_once_with(
            name="test_key",
            path=".",
            obj={"result": "success"}
        )
        mock_redis_instance.expire.assert_called_once_with(name="test_key", time=300)

    @patch('lamb.service.redis.cache.get_redis_sync')
    def test_rejson_cached_sync_cache_hit(self, mock_get_redis):
        """Test rejson_cached decorator with cache hit in synchronous function"""
        # Setup mock Redis instances
        mock_redis_instance = MagicMock()
        mock_redis_json = MagicMock()
        mock_redis_instance.json.return_value = mock_redis_json
        mock_get_redis.return_value = mock_redis_instance
        
        # Mock Redis JSON get to return cached data
        cached_data = {"result": "cached"}
        mock_redis_json.get.return_value = cached_data
        mock_redis_json.set.return_value = None
        mock_redis_instance.expire.return_value = None
        
        # Define a test function
        @rejson_cached(cache_key="test_key", ttl=300, redis_conf_name="a-cache")
        def test_function(request):
            return {"result": "fresh"}  # This should not be called
        
        # Call the decorated function
        request = MagicMock()
        result = test_function(request)
        
        # Assertions
        assert isinstance(result, JsonResponse)
        import json
        assert json.loads(result.content) == {"result": "cached"}
        mock_get_redis.assert_called_once_with("a-cache")
        mock_redis_json.get.assert_called_once_with("test_key")
        mock_redis_json.set.assert_not_called()  # Should not set cache on hit
        mock_redis_instance.expire.assert_not_called()

    def test_rejson_cached_with_callable_cache_key(self):
        """Test rejson_cached with callable cache_key"""
        # Define a callable cache key function
        def cache_key_func(request, *args, **kwargs):
            return f"key_{kwargs.get('id', 'default')}"
        
        # Define a test function
        @rejson_cached(cache_key=cache_key_func, ttl=300)
        def test_function(request, object_id=None):
            return {"result": "success"}
        
        # This should not raise an exception
        assert callable(cache_key_func)

    def test_rejson_cached_with_invalid_cache_key(self):
        """Test rejson_cached with invalid cache_key type"""
        # Define a test function with invalid cache_key
        from lamb.exc import ProgrammingError
        @rejson_cached(cache_key=123, ttl=300)  # Invalid cache_key type
        def test_function(request):
            return {"result": "success"}
        
        # The error should occur when we actually call the function
        request = MagicMock()
        with pytest.raises(ProgrammingError):  # Should raise ProgrammingError
            test_function(request)