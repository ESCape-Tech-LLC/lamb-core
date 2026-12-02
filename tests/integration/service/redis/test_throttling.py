"""
Tests for lamb/service/redis/throttling.py
Covers: Rate limiting functionality, LUA scripts, throttling checks
"""

from unittest.mock import MagicMock, patch

import pytest

from lamb.exc import (
    ExternalServiceError,
    ImproperlyConfiguredError,
    ThrottlingError,
)
from lamb.service.redis.throttling import (
    _check_limits,
    _hash_marked_bucket_name,
    _RateLimit,
    redis_rate_check_lua,
    redis_rate_check_pipelined,
    redis_rate_clear_lua,
)


class TestRateLimitUtilities:
    """Test utility functions for rate limiting"""

    def test_check_limits_valid(self):
        """Test _check_limits with valid limits"""
        limits = [(10, 60), (100, 3600)]  # 10 per minute, 100 per hour
        result = _check_limits(limits)
        
        assert isinstance(result, dict)
        assert result[60] == 10
        assert result[3600] == 100

    def test_check_limits_duplicate_duration_takes_minimum(self):
        """Test _check_limits takes minimum limit for duplicate durations"""
        limits = [(10, 60), (5, 60)]  # Two limits for 60 seconds
        result = _check_limits(limits)
        
        assert result[60] == 5  # Should take the minimum (5)

    def test_check_limits_invalid_duration_raises_error(self):
        """Test _check_limits with invalid duration raises ImproperlyConfiguredError"""
        limits = [(10, -1)]  # Negative duration
        with pytest.raises(ImproperlyConfiguredError):
            _check_limits(limits)

    def test_check_limits_invalid_limit_raises_error(self):
        """Test _check_limits with invalid limit raises ImproperlyConfiguredError"""
        limits = [(-1, 60)]  # Negative limit
        with pytest.raises(ImproperlyConfiguredError):
            _check_limits(limits)

    def test_check_limits_zero_duration_raises_error(self):
        """Test _check_limits with zero duration raises ImproperlyConfiguredError"""
        limits = [(10, 0)]  # Zero duration
        with pytest.raises(ImproperlyConfiguredError):
            _check_limits(limits)

    def test_check_limits_zero_limit_raises_error(self):
        """Test _check_limits with zero limit raises ImproperlyConfiguredError"""
        limits = [(0, 60)]  # Zero limit
        with pytest.raises(ImproperlyConfiguredError):
            _check_limits(limits)

    def test_hash_marked_bucket_name_adds_hash_tags(self):
        """Test _hash_marked_bucket_name adds hash tags when not present"""
        result = _hash_marked_bucket_name("test_bucket")
        assert result == "{test_bucket}"

    def test_hash_marked_bucket_name_preserves_existing_hash_tags(self):
        """Test _hash_marked_bucket_name preserves existing hash tags"""
        result = _hash_marked_bucket_name("{test_bucket}")
        assert result == "{test_bucket}"

    def test_hash_marked_bucket_name_preserves_partial_hash_tags(self):
        """Test _hash_marked_bucket_name preserves partially hashed names"""
        result = _hash_marked_bucket_name("prefix{test_bucket}suffix")
        assert result == "prefix{test_bucket}suffix"


class TestRateLimitDataClass:
    """Test _RateLimit data class functionality"""

    def test_rate_limit_success_property_within_limit(self):
        """Test _RateLimit success property when current is within limit"""
        rate_limit = _RateLimit(
            key="test_key",
            limit=10,
            current=5,
            duration=60,
            time_slot=1000
        )
        
        assert rate_limit.success is True

    def test_rate_limit_success_property_at_limit(self):
        """Test _RateLimit success property when current equals limit"""
        rate_limit = _RateLimit(
            key="test_key",
            limit=10,
            current=10,
            duration=60,
            time_slot=1000
        )
        
        assert rate_limit.success is True

    def test_rate_limit_success_property_over_limit(self):
        """Test _RateLimit success property when current exceeds limit"""
        rate_limit = _RateLimit(
            key="test_key",
            limit=10,
            current=15,
            duration=60,
            time_slot=1000
        )
        
        assert rate_limit.success is False


class TestRedisRateCheckPipelined:
    """Test redis_rate_check_pipelined function"""

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_check_pipelined_success(self, mock_logger):
        """Test successful rate check with pipelined approach"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        mock_pipeline = MagicMock()
        mock_conn.pipeline.return_value = mock_pipeline
        
        # Mock pipeline execution results (all below limit)
        mock_pipeline.execute.side_effect = [
            [5],  # First limit check: current count = 5
            [10]  # Second limit check: current count = 10
        ]
        
        # Test limits
        limits = [(10, 60), (100, 3600)]  # 10 per minute, 100 per hour
        
        # This should not raise an exception
        redis_rate_check_pipelined(mock_conn, "test_bucket", limits)
        
        # Verify pipeline calls
        assert mock_pipeline.incr.call_count == 2
        assert mock_pipeline.expire.call_count == 2
        assert mock_pipeline.execute.call_count == 2

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_check_pipelined_throttling_error(self, mock_logger):
        """Test rate check that exceeds limits raises ThrottlingError"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        mock_pipeline = MagicMock()
        mock_conn.pipeline.return_value = mock_pipeline
        
        # Mock pipeline execution results (first one exceeds limit)
        mock_pipeline.execute.return_value = [15]  # Current count = 15 (exceeds limit of 10)
        
        # Test limits
        limits = [(10, 60)]
        
        # This should raise ThrottlingError
        with pytest.raises(ThrottlingError):
            redis_rate_check_pipelined(mock_conn, "test_bucket", limits)
        
        # Verify the calls were made
        mock_pipeline.incr.assert_called_once()
        mock_pipeline.expire.assert_called_once()
        mock_pipeline.execute.assert_called_once()


class TestRedisRateCheckLua:
    """Test redis_rate_check_lua function"""

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_check_lua_success(self, mock_logger):
        """Test successful rate check with LUA script"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        
        # Mock LUA script registration and execution
        mock_script = MagicMock()
        mock_conn.register_script.return_value = mock_script
        
        # Mock script response (JSON encoded)
        import json
        response_data = {
            "test_bucket:60:100": {"limit": 10, "current": 5},
            "test_bucket:3600:10": {"limit": 100, "current": 50}
        }
        mock_script.return_value = json.dumps(response_data)
        
        # Attach script to connection
        mock_conn.redis_rate_check_lua = mock_script
        
        # Test limits
        limits = [(10, 60), (100, 3600)]
        
        # This should not raise an exception
        result = redis_rate_check_lua(mock_conn, "test_bucket", limits)
        
        # Verify result
        assert isinstance(result, list)
        assert len(result) == 2
        assert all(isinstance(rl, _RateLimit) for rl in result)
        
        # Verify script was called
        mock_script.assert_called_once()

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_check_lua_compiles_script_if_needed(self, mock_logger):
        """Test that LUA script is compiled and registered if not present"""
        # Setup mock Redis connection without script
        mock_conn = MagicMock()
        if hasattr(mock_conn, 'redis_rate_check_lua'):
            delattr(mock_conn, 'redis_rate_check_lua')
        
        # Mock LUA script registration
        mock_script = MagicMock()
        mock_conn.register_script.return_value = mock_script
        
        # Mock script response (JSON encoded)
        import json
        response_data = {
            "test_bucket:60:100": {"limit": 10, "current": 5}
        }
        mock_script.return_value = json.dumps(response_data)
        
        # Test limits
        limits = [(10, 60)]
        
        # This should compile and register the script
        redis_rate_check_lua(mock_conn, "test_bucket", limits)
        
        # Verify script was registered
        assert hasattr(mock_conn, 'redis_rate_check_lua')
        mock_conn.register_script.assert_called_once()

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_check_lua_throttling_error(self, mock_logger):
        """Test rate check that exceeds limits raises ThrottlingError"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        
        # Mock LUA script registration and execution
        mock_script = MagicMock()
        mock_conn.register_script.return_value = mock_script
        
        # Mock script response with exceeded limit
        import json
        response_data = {
            "test_bucket:60:100": {"limit": 10, "current": 15}  # Exceeds limit
        }
        mock_script.return_value = json.dumps(response_data)
        
        # Attach script to connection
        mock_conn.redis_rate_check_lua = mock_script
        
        # Test limits
        limits = [(10, 60)]
        
        # This should raise ThrottlingError
        with pytest.raises(ThrottlingError):
            redis_rate_check_lua(mock_conn, "test_bucket", limits)

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_check_lua_external_service_error(self, mock_logger):
        """Test that JSON parsing errors raise ExternalServiceError"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        
        # Mock LUA script registration and execution
        mock_script = MagicMock()
        mock_conn.register_script.return_value = mock_script
        
        # Mock script response with invalid JSON
        mock_script.return_value = "invalid json"
        
        # Attach script to connection
        mock_conn.redis_rate_check_lua = mock_script
        
        # Test limits
        limits = [(10, 60)]
        
        # This should raise ExternalServiceError
        with pytest.raises(ExternalServiceError):
            redis_rate_check_lua(mock_conn, "test_bucket", limits)

    def test_redis_rate_check_lua_propagates_api_errors(self):
        """Test that API errors are propagated without wrapping"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        
        # Mock LUA script registration and execution
        mock_script = MagicMock()
        mock_conn.register_script.return_value = mock_script
        
        # Mock script to raise an API error
        mock_api_error = ThrottlingError()
        mock_script.side_effect = mock_api_error
        
        # Attach script to connection
        mock_conn.redis_rate_check_lua = mock_script
        
        # Test limits
        limits = [(10, 60)]
        
        # This should propagate the API error
        with pytest.raises(ThrottlingError):
            redis_rate_check_lua(mock_conn, "test_bucket", limits)


class TestRedisRateClearLua:
    """Test redis_rate_clear_lua function"""

    @patch('lamb.service.redis.throttling.logger')
    def test_redis_rate_clear_lua_success(self, mock_logger):
        """Test successful rate limit clearing with LUA approach"""
        # Setup mock Redis connection
        mock_conn = MagicMock()
        
        # Test limits
        limits = [(10, 60), (100, 3600)]
        
        # Call the function
        redis_rate_clear_lua(mock_conn, "test_bucket", limits)
        
        # Verify delete was called with correct keys
        mock_conn.delete.assert_called_once()
        
        # Get the arguments passed to delete
        call_args = mock_conn.delete.call_args[0]
        
        # Should have deleted 2 keys (one for each limit)
        # Note: the actual keys will be hashed like "{test_bucket}:60:timestamp"
        assert len(call_args) == 2
        # Just verify that the keys contain the expected patterns
        assert all(isinstance(arg, str) for arg in call_args)
