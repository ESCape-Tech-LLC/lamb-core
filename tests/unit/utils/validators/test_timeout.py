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
        """None is rejected: bound comparison 0.0 > None fails -> InvalidParamTypeError (via validate_range)"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_timeout(None)

        assert isinstance(exc_info.value.__cause__, TypeError)
