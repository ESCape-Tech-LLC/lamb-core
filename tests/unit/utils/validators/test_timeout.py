"""Tests for validate_timeout (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.validators import validate_timeout


class TestValidateTimeout:
    """Test validate_timeout function"""

    def test_validate_timeout_valid(self):
        """Test validate_timeout with valid timeout"""
        result = validate_timeout(30)

        assert result == 30

    def test_validate_timeout_invalid(self):
        """Test validate_timeout with invalid timeout"""
        with pytest.raises(InvalidParamValueError):
            validate_timeout(-10)

    def test_validate_timeout_none(self):
        """Test validate_timeout with None"""
        try:
            result = validate_timeout(None)
            assert result is None
        except InvalidParamValueError, InvalidParamTypeError:
            pass  # Also acceptable to raise exception
