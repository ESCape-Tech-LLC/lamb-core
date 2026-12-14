"""Tests for validate_range (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.validators import validate_range


class TestValidateRange:
    """Test validate_range function"""

    def test_validate_range_valid(self):
        """Test validate_range with valid value"""
        result = validate_range(50, min_value=0, max_value=100)

        assert result == 50

    def test_validate_range_below_min(self):
        """Test validate_range with value below min"""
        with pytest.raises(InvalidParamValueError):
            validate_range(-10, min_value=0)

    def test_validate_range_above_max(self):
        """Test validate_range with value above max"""
        with pytest.raises(InvalidParamValueError):
            validate_range(150, max_value=100)

    def test_validate_range_none(self):
        """Test validate_range with None"""
        try:
            result = validate_range(None, min_value=0)
            assert result is None
        except InvalidParamValueError, InvalidParamTypeError:
            pass  # Also acceptable to raise exception

    def test_validate_range_exact_min(self):
        """Test validate_range with exact min value"""
        result = validate_range(0, min_value=0, max_value=100)

        assert result == 0

    def test_validate_range_exact_max(self):
        """Test validate_range with exact max value"""
        result = validate_range(100, min_value=0, max_value=100)

        assert result == 100
