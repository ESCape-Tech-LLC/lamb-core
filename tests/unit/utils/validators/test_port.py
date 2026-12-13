"""Tests for validate_port (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.validators import validate_port


class TestValidatePort:
    """Test validate_port function"""

    def test_validate_port_valid(self):
        """Test validate_port with valid port"""
        result = validate_port(8080)

        assert result == 8080

    def test_validate_port_invalid_low(self):
        """Test validate_port with invalid low port"""
        with pytest.raises(InvalidParamValueError):
            validate_port(0)

    def test_validate_port_invalid_high(self):
        """Test validate_port with invalid high port"""
        with pytest.raises(InvalidParamValueError):
            validate_port(70000)

    def test_validate_port_none(self):
        """Test validate_port with None"""
        try:
            result = validate_port(None)
            assert result is None
        except InvalidParamValueError, InvalidParamTypeError:
            pass  # Also acceptable to raise exception
