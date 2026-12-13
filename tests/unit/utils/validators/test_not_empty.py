"""Tests for validate_not_empty (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.validators import validate_not_empty


class TestValidateNotEmpty:
    """Test validate_not_empty function"""

    def test_validate_not_empty_string_valid(self):
        """Test validate_not_empty with valid string"""
        result = validate_not_empty("hello")

        assert result == "hello"

    def test_validate_not_empty_string_empty(self):
        """Test validate_not_empty with empty string"""
        with pytest.raises(InvalidParamValueError):
            validate_not_empty("")

    def test_validate_not_empty_int_valid(self):
        """Test validate_not_empty with valid int - raises error because int has no length"""
        # validate_not_empty uses validate_length which requires len() support
        # int does not support len(), so it raises InvalidParamTypeError
        with pytest.raises(InvalidParamTypeError):
            validate_not_empty(42)

    def test_validate_not_empty_list_valid(self):
        """Test validate_not_empty with non-empty list"""
        result = validate_not_empty([1, 2, 3])

        assert result == [1, 2, 3]

    def test_validate_not_empty_list_empty(self):
        """Test validate_not_empty with empty list"""
        with pytest.raises((InvalidParamValueError, InvalidParamTypeError)):
            validate_not_empty([])

    def test_validate_not_empty_none(self):
        """Test validate_not_empty with None"""
        with pytest.raises((InvalidParamValueError, InvalidParamTypeError)):
            validate_not_empty(None)

    def test_validate_not_empty_bytes_empty_allow_none_returns_none(self):
        """Bytes symmetry (Amendment 5): b"" is empty -> None with allow_none=True"""
        result = validate_not_empty(b"", allow_none=True)

        assert result is None

    def test_validate_not_empty_bytes_empty_raises_dict_details(self):
        """Bytes symmetry (Amendment 5): empty bytes raise with dict-shaped error_details"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_not_empty(b"", key="config")

        assert exc_info.value.message == "Field config have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": "config", "reason": "empty_value"}
