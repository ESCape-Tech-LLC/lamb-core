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
        """None is rejected: int(None) fails -> InvalidParamTypeError (via validate_positive_int)"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_port(None)

        assert exc_info.value.message == "Invalid value for int casting"
        assert isinstance(exc_info.value.__cause__, TypeError)
