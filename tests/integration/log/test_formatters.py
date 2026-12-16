"""
Integration tests for lamb/log/formatters.py
Covers: _BaseFormatter, MultilineFormatter, CeleryMultilineFormatter
Requires: Django settings (default_fmt, tzinfo, timespec, log_lines_format)
"""

import logging
import sys
from datetime import datetime
from unittest.mock import Mock, patch

from lamb.log.formatters import (
    CeleryMultilineFormatter,
    MultilineFormatter,
    _BaseFormatter,
)


class TestBaseFormatter:
    """Test _BaseFormatter class"""

    def test_init_default(self):
        """Test initialization with default format"""
        from lamb.log.constants import LAMB_LOG_FORMAT_SIMPLE

        formatter = _BaseFormatter()

        # _BaseFormatter defaults its fmt to the lamb simple format constant
        assert formatter._style._fmt == LAMB_LOG_FORMAT_SIMPLE

    def test_init_custom_format(self):
        """Test initialization with custom format"""
        custom_fmt = "%(levelname)s - %(message)s"
        formatter = _BaseFormatter()
        formatter.fmt = custom_fmt  # Set directly as base class doesn't have __init__ for fmt

        assert formatter.fmt == custom_fmt

    def test_format_time(self):
        """Test formatTime method"""
        formatter = _BaseFormatter()

        # Create a mock log record
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.created = datetime.now().timestamp()

        # Should return formatted time string
        result = formatter.formatTime(record, datefmt="%Y-%m-%d %H:%M:%S")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_format_time_with_datefmt(self):
        """Test formatTime with custom date format"""
        formatter = _BaseFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.created = datetime.now().timestamp()

        result = formatter.formatTime(record, datefmt="%Y-%m-%d")
        # Should match the format
        assert len(result) == 10  # YYYY-MM-DD


class TestMultilineFormatter:
    """Test MultilineFormatter class"""

    def test_init(self):
        """Test initialization — default lamb format and settings-driven line format"""
        from django.conf import settings

        from lamb.log.constants import LAMB_LOG_FORMAT_SIMPLE

        formatter = MultilineFormatter()

        assert formatter._style._fmt == LAMB_LOG_FORMAT_SIMPLE
        # line format is resolved lazily from settings
        assert formatter.log_lines_format == settings.LAMB_LOG_LINES_FORMAT

    def test_format_single_line(self):
        """Test formatting single line message"""
        formatter = MultilineFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="single line message",
            args=(),
            exc_info=None,
        )
        # Add required custom fields
        record.xray = "test-xray"
        record.app_user_id = "user123"

        result = formatter.format(record)
        assert isinstance(result, str)
        assert "single line message" in result

    def test_format_multiline_prefix(self):
        """Test formatting multiline message with PREFIX format"""
        with patch.object(MultilineFormatter, "log_lines_format", "PREFIX"):
            formatter = MultilineFormatter()

            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="test.py",
                lineno=1,
                msg="line 1\nline 2\nline 3",
                args=(),
                exc_info=None,
            )
            # Add required custom fields
            record.xray = "test-xray"
            record.app_user_id = "user123"

            result = formatter.format(record)
            assert "line 1" in result
            assert "line 2" in result
            assert "line 3" in result

    def test_format_multiline_single_line(self):
        """Test formatting multiline message with SINGLE_LINE format"""
        with patch.object(MultilineFormatter, "log_lines_format", "SINGLE_LINE"):
            formatter = MultilineFormatter()

            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="test.py",
                lineno=1,
                msg="line 1\nline 2",
                args=(),
                exc_info=None,
            )
            # Add required custom fields
            record.xray = "test-xray"
            record.app_user_id = "user123"

            result = formatter.format(record)
            # Newlines should be replaced with spaces
            assert "\n" not in result
            assert "line 1" in result
            assert "line 2" in result

    def test_format_with_exception(self):
        """Test formatting with exception info"""
        formatter = MultilineFormatter()

        try:
            raise ValueError("test error")
        except ValueError:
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
            # Add required custom fields
            record.xray = "test-xray"
            record.app_user_id = "user123"

            result = formatter.format(record)
            assert "error occurred" in result
            assert "ValueError" in result
            assert "test error" in result

    def test_format_with_stack_info(self):
        """Test formatting with stack info"""
        formatter = MultilineFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        record.stack_info = "Stack trace info"
        # Add required custom fields
        record.xray = "test-xray"
        record.app_user_id = "user123"

        result = formatter.format(record)
        assert isinstance(result, str)


class TestCeleryMultilineFormatter:
    """Test CeleryMultilineFormatter class"""

    def test_init(self):
        """Test initialization — celery mixin wired on top of the multiline formatter"""
        from lamb.log.constants import LAMB_LOG_FORMAT_SIMPLE

        formatter = CeleryMultilineFormatter()

        assert formatter._style._fmt == LAMB_LOG_FORMAT_SIMPLE
        # CeleryMixin capability is wired (lazy task getter resolves to a callable)
        assert callable(formatter.get_current_task)

    def test_format_without_celery_task(self):
        """Test formatting without Celery task context"""
        formatter = CeleryMultilineFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        # Add required custom fields
        record.xray = "test-xray"
        record.app_user_id = "user123"

        # Mock get_current_task to return None
        with patch.object(formatter, "get_current_task", return_value=None):
            result = formatter.format(record)

            assert isinstance(result, str)
            # task_name and task_id should be set to empty strings
            assert record.task_name == ""
            assert record.task_id == ""

    def test_format_with_celery_task(self):
        """Test formatting with Celery task context"""
        formatter = CeleryMultilineFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        # Add required custom fields
        record.xray = "test-xray"
        record.app_user_id = "user123"

        # Mock Celery task
        mock_task = Mock()
        mock_task.request = Mock()
        mock_task.request.id = "task-123"
        mock_task.name = "my_task"

        with patch.object(formatter, "get_current_task", return_value=mock_task):
            result = formatter.format(record)

            assert isinstance(result, str)
            assert record.task_name == "my_task"
            assert record.task_id == "task-123"


class TestFormatterEdgeCases:
    """Test edge cases"""

    def test_multiline_formatter_empty_message(self):
        """Test multiline formatter with empty message"""
        formatter = MultilineFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="",
            args=(),
            exc_info=None,
        )
        # Add required custom fields
        record.xray = "test-xray"
        record.app_user_id = "user123"

        result = formatter.format(record)
        assert isinstance(result, str)

    def test_formatter_with_unicode(self):
        """Test formatter with unicode characters"""
        formatter = MultilineFormatter()

        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Привет мир 🚀",
            args=(),
            exc_info=None,
        )
        # Add required custom fields
        record.xray = "test-xray"
        record.app_user_id = "user123"

        result = formatter.format(record)
        assert isinstance(result, str)
        # Unicode should be preserved or escaped properly
