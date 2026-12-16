"""Tests for validate_email (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamValueError
from lamb.utils.validators import validate_email


class TestValidateEmail:
    """Test validate_email function"""

    # =========================================================================
    # VALID EMAILS
    # =========================================================================

    def test_validate_email_valid_basic(self):
        """Test valid basic email"""
        result = validate_email("test@example.com")
        assert result == "test@example.com"

    def test_validate_email_valid_subdomain(self):
        """Test valid email with subdomain"""
        result = validate_email("test@mail.example.com")
        assert result == "test@mail.example.com"

    def test_validate_email_valid_plus_addressing(self):
        """Test valid email with plus addressing"""
        result = validate_email("user+tag@example.com")
        assert result == "user+tag@example.com"

    def test_validate_email_valid_dots_in_local(self):
        """Test valid email with dots in local part"""
        result = validate_email("first.last@example.com")
        assert result == "first.last@example.com"

    def test_validate_email_valid_numbers(self):
        """Test valid email with numbers"""
        result = validate_email("user123@example.com")
        assert result == "user123@example.com"

    def test_validate_email_valid_long_tld(self):
        """Test valid email with long TLD"""
        result = validate_email("user@example.museum")
        assert result == "user@example.museum"

    # =========================================================================
    # INVALID EMAILS - NEGATIVE TESTS
    # =========================================================================

    def test_validate_email_invalid_no_at(self):
        """Test invalid email without @"""
        with pytest.raises(InvalidParamValueError):
            validate_email("invalid.email")

    def test_validate_email_invalid_no_domain(self):
        """Test invalid email without domain"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test@")

    def test_validate_email_invalid_no_local_part(self):
        """Test invalid email without local part"""
        with pytest.raises(InvalidParamValueError):
            validate_email("@example.com")

    def test_validate_email_invalid_multiple_at(self):
        """Test invalid email with multiple @"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test@@example.com")

    def test_validate_email_invalid_spaces(self):
        """Test invalid email with spaces"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test @example.com")

    def test_validate_email_invalid_double_dots_local(self):
        """Test invalid email with double dots in local part"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test..user@example.com")

    def test_validate_email_invalid_double_dots_domain(self):
        """Test invalid email with double dots in domain"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test@example..com")

    def test_validate_email_invalid_starting_dot(self):
        """Test invalid email starting with dot"""
        with pytest.raises(InvalidParamValueError):
            validate_email(".test@example.com")

    def test_validate_email_invalid_ending_dot(self):
        """Test invalid email ending with dot"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test@example.com.")

    def test_validate_email_invalid_empty_string(self):
        """Test invalid empty string"""
        with pytest.raises(InvalidParamValueError):
            validate_email("")

    def test_validate_email_invalid_whitespace_only(self):
        """Test invalid whitespace only"""
        with pytest.raises(InvalidParamValueError):
            validate_email("   ")

    def test_validate_email_invalid_parentheses(self):
        """Test invalid email with parentheses"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test(user)@example.com")

    def test_validate_email_invalid_commas(self):
        """Test invalid email with commas"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test,user@example.com")

    def test_validate_email_invalid_semicolons(self):
        """Test invalid email with semicolons"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test;user@example.com")

    def test_validate_email_invalid_colons(self):
        """Test invalid email with colons"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test:user@example.com")

    def test_validate_email_invalid_angle_brackets(self):
        """Test invalid email with angle brackets"""
        with pytest.raises(InvalidParamValueError):
            validate_email("<test@example.com>")

    def test_validate_email_invalid_square_brackets(self):
        """Test invalid email with square brackets"""
        with pytest.raises(InvalidParamValueError):
            validate_email("[test]@example.com")

    def test_validate_email_invalid_backslashes(self):
        """Test invalid email with backslashes"""
        with pytest.raises(InvalidParamValueError):
            validate_email("test\\user@example.com")

    def test_validate_email_none(self):
        """None is rejected: django EmailValidator fails empty input -> InvalidParamValueError (cause: django ValidationError)"""
        from django.core import exceptions as django_exc

        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_email(None)

        assert exc_info.value.message == "Invalid email format"
        assert isinstance(exc_info.value.__cause__, django_exc.ValidationError)
