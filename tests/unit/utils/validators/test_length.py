"""Tests for validate_length (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.validators import validate_length


class TestValidateLength:
    """Test validate_length function"""

    def test_validate_length_valid(self):
        """Test validate_length with valid length"""
        result = validate_length("hello", min_length=1, max_length=10)

        assert result == "hello"

    def test_validate_length_too_short(self):
        """Test validate_length with too short string"""
        with pytest.raises(InvalidParamValueError):
            validate_length("hi", min_length=5)

    def test_validate_length_too_long(self):
        """Test validate_length with too long string"""
        with pytest.raises(InvalidParamValueError):
            validate_length("hello world", max_length=5)

    def test_validate_length_none(self):
        """None without allow_none: len(None) fails -> InvalidParamTypeError with reason 'type_mismatch'"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_length(None, min_length=1)

        assert exc_info.value.error_details == {"key": None, "reason": "type_mismatch"}
        assert isinstance(exc_info.value.__cause__, TypeError)

    def test_validate_length_exact_min(self):
        """Test validate_length with exact min length"""
        result = validate_length("abc", min_length=3)

        assert result == "abc"

    def test_validate_length_exact_max(self):
        """Test validate_length with exact max length"""
        result = validate_length("abc", max_length=3)

        assert result == "abc"

    def test_validate_length_bytes_empty_allow_none_returns_none(self):
        """Bytes symmetry (Amendment 5): b"" trims to empty -> None with allow_none=True"""
        result = validate_length(b"", allow_none=True, empty_as_none=True)

        assert result is None

    def test_validate_length_bytes_trimming(self):
        """Bytes symmetry (Amendment 5): trimming mirrors str semantics for bytes"""
        result = validate_length(b"  a  ", trimming=True)

        assert result == b"a"

    def test_validate_length_bytes_empty_raises_dict_details(self):
        """Bytes symmetry (Amendment 5): empty bytes raise "Could not be empty" with dict details"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_length(b"", key="config")

        assert exc_info.value.message == "Field config have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": "config", "reason": "empty_value"}
