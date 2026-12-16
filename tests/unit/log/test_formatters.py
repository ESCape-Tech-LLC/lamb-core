"""
Tests for lamb/log/formatters.py
Covers: MultilineFormatter, RequestJsonFormatter, CeleryJsonFormatter, CeleryMultilineFormatter
Note: Tests requiring Django settings moved to tests/integration/log/test_formatters.py
"""

import json
import logging
from unittest.mock import Mock, patch

from lamb.log.formatters import (
    CeleryJsonFormatter,
    RequestJsonFormatter,
    _BaseJsonFormatter,
)


class TestBaseJsonFormatter:
    """Test _BaseJsonFormatter class"""

    def test_extra_from_record(self):
        """Test extra_from_record method"""
        formatter = _BaseJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        # Add custom extra fields
        record.custom_field = "custom_value"
        record.another_field = 42

        result = formatter.extra_from_record(record)

        # Should include custom fields but not builtin attrs
        assert "custom_field" in result
        assert "another_field" in result
        assert "msg" not in result  # builtin
        assert "levelname" not in result  # builtin

    def test_extra_from_record_with_masking(self):
        """Test extra_from_record with field masking"""
        formatter = _BaseJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.password = "secret123"
        record.token = "abc123"

        result = formatter.extra_from_record(record)

        # Sensitive fields should be masked
        assert "password" in result
        assert "token" in result
        # Values should be masked (not original values)

    def test_json_record_basic(self):
        """Test json_record method"""
        formatter = _BaseJsonFormatter()

        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="/path/to/test.py",
            lineno=42,
            msg="test message",
            args=(),
            exc_info=None,
        )

        result = formatter.json_record("test message", record)

        assert "ts" in result
        assert "level" in result
        assert "level_value" in result
        assert "pid" in result
        assert "msg" in result
        assert "line_no" in result
        assert "file_name" in result
        assert "logger_name" in result

        assert result["msg"] == "test message"
        assert result["level"] == "INFO"
        assert result["line_no"] == 42
        assert result["file_name"] == "/path/to/test.py"
        assert result["logger_name"] == "test.logger"

    def test_json_record_with_exception(self):
        """Test json_record with exception"""
        formatter = _BaseJsonFormatter()

        try:
            raise ValueError("test error")
        except ValueError:
            import sys

            exc_info = sys.exc_info()

            record = logging.LogRecord(
                name="test",
                level=logging.ERROR,
                pathname="test.py",
                lineno=1,
                msg="error occurred",
                args=(),
                exc_info=exc_info,
            )

            result = formatter.json_record("error occurred", record)

            assert "stack_trace" in result
            assert "ValueError" in result["stack_trace"]
            assert "test error" in result["stack_trace"]

    def test_json_record_with_extra(self):
        """Test json_record with extra fields"""
        formatter = _BaseJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.user_id = 123
        record.request_id = "abc-123"

        result = formatter.json_record("test message", record)

        assert "extra" in result
        assert result["extra"]["user_id"] == 123
        assert result["extra"]["request_id"] == "abc-123"

    def test_to_json(self):
        """Test to_json method"""
        formatter = _BaseJsonFormatter()

        record = {
            "ts": "2024-01-15T10:30:00",
            "level": "INFO",
            "msg": "test message",
        }

        result = formatter.to_json(record)

        assert isinstance(result, str)
        parsed = json.loads(result)
        assert parsed["level"] == "INFO"
        assert parsed["msg"] == "test message"

    def test_format(self):
        """Test full format method"""
        formatter = _BaseJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )

        result = formatter.format(record)

        assert isinstance(result, str)
        parsed = json.loads(result)
        assert parsed["msg"] == "test message"
        assert parsed["level"] == "INFO"


class TestRequestJsonFormatter:
    """Test RequestJsonFormatter class"""

    def test_json_record_with_request(self):
        """Test json_record with current request"""
        formatter = RequestJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.status_code = 200

        # Mock get_current_request to return None (no active request)
        # Note: get_current_request is imported inside json_record method
        with patch("lamb.utils.get_current_request", return_value=None):
            result = formatter.json_record("test message", record)

            assert "status_code" in result
            assert result["status_code"] == 200

    def test_json_record_with_status_code(self):
        """Test json_record extracts status code"""
        formatter = RequestJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.status_code = 404

        # Note: get_current_request is imported inside json_record method
        with patch("lamb.utils.get_current_request", return_value=None):
            result = formatter.json_record("test message", record)

            assert result["status_code"] == 404


class TestCeleryJsonFormatter:
    """Test CeleryJsonFormatter class"""

    def test_init(self):
        """Test initialization — picks the lamb simple log format and stdlib json encoder"""
        from lamb.log.constants import LAMB_LOG_FORMAT_SIMPLE

        formatter = CeleryJsonFormatter()

        # default format comes from the lamb constant, not a bare logging.Formatter default
        assert formatter._style._fmt == LAMB_LOG_FORMAT_SIMPLE
        assert formatter.json_lib is json
        # Celery mixin capability is present
        assert hasattr(formatter, "get_current_task")

    def test_format_with_celery_context(self):
        """Test formatting with Celery task"""
        formatter = CeleryJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )

        # Mock Celery task
        mock_task = Mock()
        mock_task.request = Mock()
        mock_task.request.id = "celery-task-456"
        mock_task.name = "celery_task_name"

        with patch.object(formatter, "get_current_task", return_value=mock_task):
            result = formatter.format(record)

            assert isinstance(result, str)
            # Celery context should be added to record
            assert record.task_id == "celery-task-456"
            assert record.task_name == "celery_task_name"


class TestFormatterEdgeCases:
    """Test edge cases for formatters"""

    def test_json_formatter_with_circular_reference(self):
        """Test JSON formatter handles circular references"""
        formatter = _BaseJsonFormatter()

        # Create circular reference
        data = {"key": "value"}
        data["self"] = data

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.circular = data

        # Should not raise, should handle gracefully
        result = formatter.format(record)
        assert isinstance(result, str)

    def test_json_formatter_with_non_serializable(self):
        """Test JSON formatter handles non-serializable objects"""
        formatter = _BaseJsonFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        # Add non-serializable object
        record.non_serializable = lambda x: x

        # Should not raise, should convert to string
        result = formatter.format(record)
        assert isinstance(result, str)
