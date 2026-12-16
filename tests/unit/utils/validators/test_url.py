"""Tests for validate_url (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamValueError
from lamb.utils.validators import validate_url


class TestValidateURL:
    """Test validate_url function"""

    # =========================================================================
    # VALID URLS
    # =========================================================================

    def test_validate_url_valid_https(self):
        """Test valid HTTPS URL"""
        result = validate_url("https://example.com")
        assert result == "https://example.com"

    def test_validate_url_valid_http(self):
        """Test valid HTTP URL"""
        result = validate_url("http://example.com")
        assert result == "http://example.com"

    def test_validate_url_valid_with_path(self):
        """Test valid URL with path"""
        result = validate_url("https://example.com/path/to/resource")
        assert result == "https://example.com/path/to/resource"

    def test_validate_url_valid_with_query(self):
        """Test valid URL with query parameters"""
        result = validate_url("https://example.com/search?q=test&page=1")
        assert result == "https://example.com/search?q=test&page=1"

    def test_validate_url_valid_with_fragment(self):
        """Test valid URL with fragment"""
        result = validate_url("https://example.com/page#section")
        assert result == "https://example.com/page#section"

    def test_validate_url_valid_with_port(self):
        """Test valid URL with port"""
        result = validate_url("https://example.com:8080")
        assert result == "https://example.com:8080"

    def test_validate_url_valid_subdomain(self):
        """Test valid URL with subdomain"""
        result = validate_url("https://sub.example.com")
        assert result == "https://sub.example.com"

    def test_validate_url_valid_localhost(self):
        """Test valid localhost URL"""
        result = validate_url("http://localhost:8080")
        assert result == "http://localhost:8080"

    def test_validate_url_valid_ipv4(self):
        """Test valid URL with IPv4 address"""
        result = validate_url("http://192.168.1.1:8080")
        assert result == "http://192.168.1.1:8080"

    def test_validate_url_valid_ipv6(self):
        """Test valid URL with IPv6 address"""
        result = validate_url("http://[::1]:8080")
        assert result == "http://[::1]:8080"

    # =========================================================================
    # INVALID URLS - NEGATIVE TESTS
    # =========================================================================

    def test_validate_url_invalid_no_scheme(self):
        """Test invalid URL without scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("example.com")

    def test_validate_url_invalid_not_a_url(self):
        """Test invalid random string"""
        with pytest.raises(InvalidParamValueError):
            validate_url("not_a_url")

    def test_validate_url_invalid_empty_string(self):
        """Test invalid empty string"""
        with pytest.raises(InvalidParamValueError):
            validate_url("")

    def test_validate_url_invalid_whitespace_only(self):
        """Test invalid whitespace only"""
        with pytest.raises(InvalidParamValueError):
            validate_url("   ")

    def test_validate_url_invalid_spaces(self):
        """Test invalid URL with spaces"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://example .com")

    def test_validate_url_invalid_double_scheme(self):
        """Test invalid URL with double scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://https://example.com")

    def test_validate_url_invalid_scheme_typo(self):
        """Test invalid URL with scheme typo"""
        with pytest.raises(InvalidParamValueError):
            validate_url("htp://example.com")

    def test_validate_url_invalid_only_scheme(self):
        """Test invalid URL with only scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://")

    def test_validate_url_invalid_no_domain(self):
        """Test invalid URL without domain"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https:///path")

    def test_validate_url_invalid_multiple_dots(self):
        """Test invalid URL with multiple dots"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://example..com")

    def test_validate_url_invalid_starting_dot(self):
        """Test invalid URL starting with dot in domain"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://.example.com")

    def test_validate_url_invalid_port_negative(self):
        """Test invalid URL with negative port"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://example.com:-1")

    def test_validate_url_invalid_port_not_number(self):
        """Test invalid URL with non-numeric port"""
        with pytest.raises(InvalidParamValueError):
            validate_url("https://example.com:abc")

    def test_validate_url_invalid_unsupported_scheme(self):
        """Test invalid URL with unsupported scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("ftp://example.com")

    def test_validate_url_invalid_file_scheme(self):
        """Test invalid URL with file scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("file:///etc/passwd")

    def test_validate_url_invalid_javascript_scheme(self):
        """Test invalid URL with javascript scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("javascript:alert('xss')")

    def test_validate_url_invalid_data_scheme(self):
        """Test invalid URL with data scheme"""
        with pytest.raises(InvalidParamValueError):
            validate_url("data:text/html,<script>alert('xss')</script>")

    def test_validate_url_invalid_mailto(self):
        """Test invalid mailto URL"""
        with pytest.raises(InvalidParamValueError):
            validate_url("mailto:test@example.com")

    def test_validate_url_invalid_tel(self):
        """Test invalid tel URL"""
        with pytest.raises(InvalidParamValueError):
            validate_url("tel:+1234567890")

    def test_validate_url_none(self):
        """None is rejected: django URLValidator fails non-str input -> InvalidParamValueError (cause: django ValidationError)"""
        from django.core import exceptions as django_exc

        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_url(None)

        assert exc_info.value.message == "Invalid URL format"
        assert isinstance(exc_info.value.__cause__, django_exc.ValidationError)
