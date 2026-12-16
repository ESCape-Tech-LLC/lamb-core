"""Tests for validate_ip_address (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamValueError
from lamb.utils.validators import validate_ip_address


class TestValidateIPAddress:
    """Test validate_ip_address function"""

    # =========================================================================
    # VALID IPv4
    # =========================================================================

    def test_validate_ip_address_valid_ipv4_basic(self):
        """Test valid basic IPv4"""
        result = validate_ip_address("192.168.1.1")
        assert result == "192.168.1.1"

    def test_validate_ip_address_valid_ipv4_localhost(self):
        """Test valid IPv4 localhost"""
        result = validate_ip_address("127.0.0.1")
        assert result == "127.0.0.1"

    def test_validate_ip_address_valid_ipv4_broadcast(self):
        """Test valid IPv4 broadcast"""
        result = validate_ip_address("255.255.255.255")
        assert result == "255.255.255.255"

    def test_validate_ip_address_valid_ipv4_zero(self):
        """Test valid IPv4 all zeros"""
        result = validate_ip_address("0.0.0.0")
        assert result == "0.0.0.0"

    def test_validate_ip_address_valid_ipv4_edge(self):
        """Test valid IPv4 edge values"""
        result = validate_ip_address("1.1.1.1")
        assert result == "1.1.1.1"

    # =========================================================================
    # VALID IPv6
    # =========================================================================

    def test_validate_ip_address_valid_ipv6_full(self):
        """Test valid full IPv6"""
        result = validate_ip_address("2001:0db8:85a3:0000:0000:8a2e:0370:7334")
        assert result == "2001:0db8:85a3:0000:0000:8a2e:0370:7334"

    def test_validate_ip_address_valid_ipv6_localhost(self):
        """Test valid IPv6 localhost"""
        result = validate_ip_address("::1")
        assert result == "::1"

    def test_validate_ip_address_valid_ipv6_all_zeros(self):
        """Test valid IPv6 all zeros"""
        result = validate_ip_address("::")
        assert result == "::"

    def test_validate_ip_address_valid_ipv6_mapped_ipv4(self):
        """Test valid IPv6 mapped IPv4"""
        result = validate_ip_address("::ffff:192.0.2.1")
        assert result == "::ffff:192.0.2.1"

    def test_validate_ip_address_valid_ipv6_compressed(self):
        """Test valid compressed IPv6"""
        result = validate_ip_address("2001:db8::1")
        assert result == "2001:db8::1"

    # =========================================================================
    # INVALID IPv4 - NEGATIVE TESTS
    # =========================================================================

    def test_validate_ip_address_invalid_ipv4_octet_too_high(self):
        """Test invalid IPv4 with octet > 255"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("345.12.0.1")

    def test_validate_ip_address_invalid_ipv4_first_octet_256(self):
        """Test invalid IPv4 with first octet 256"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("256.1.1.1")

    def test_validate_ip_address_invalid_ipv4_second_octet_256(self):
        """Test invalid IPv4 with second octet 256"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("1.256.1.1")

    def test_validate_ip_address_invalid_ipv4_third_octet_256(self):
        """Test invalid IPv4 with third octet 256"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("1.1.256.1")

    def test_validate_ip_address_invalid_ipv4_fourth_octet_256(self):
        """Test invalid IPv4 with fourth octet 256"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("1.1.1.256")

    def test_validate_ip_address_invalid_ipv4_negative_octet(self):
        """Test invalid IPv4 with negative octet"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("-1.1.1.1")

    def test_validate_ip_address_invalid_ipv4_too_few_octets(self):
        """Test invalid IPv4 with too few octets"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192.168.1")

    def test_validate_ip_address_invalid_ipv4_too_many_octets(self):
        """Test invalid IPv4 with too many octets"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192.168.1.1.1")

    def test_validate_ip_address_invalid_ipv4_empty_octet(self):
        """Test invalid IPv4 with empty octet"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192..1.1")

    def test_validate_ip_address_invalid_ipv4_letters(self):
        """Test invalid IPv4 with letters"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192.168.a.1")

    def test_validate_ip_address_invalid_ipv4_spaces(self):
        """Test invalid IPv4 with spaces"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192. 168.1.1")

    def test_validate_ip_address_invalid_ipv4_trailing_dot(self):
        """Test invalid IPv4 with trailing dot"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192.168.1.")

    def test_validate_ip_address_invalid_ipv4_leading_dot(self):
        """Test invalid IPv4 with leading dot"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address(".192.168.1.1")

    def test_validate_ip_address_invalid_ipv4_hex_format(self):
        """Test invalid IPv4 in hex format"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("0xC0.0xA8.0x01.0x01")

    def test_validate_ip_address_invalid_ipv4_octal_format(self):
        """Test invalid IPv4 in octal format"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("0300.0250.0001.0001")

    # =========================================================================
    # INVALID IPv6 - NEGATIVE TESTS
    # =========================================================================

    def test_validate_ip_address_invalid_ipv6_too_many_groups(self):
        """Test invalid IPv6 with too many groups"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("2001:0db8:85a3:0000:0000:8a2e:0370:7334:1234")

    def test_validate_ip_address_invalid_ipv6_too_few_groups(self):
        """Test invalid IPv6 with too few groups (no :: compression)"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("2001:0db8:85a3")

    def test_validate_ip_address_invalid_ipv6_invalid_chars(self):
        """Test invalid IPv6 with invalid characters"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("2001:0db8:85a3:000g:0000:8a2e:0370:7334")

    def test_validate_ip_address_invalid_ipv6_double_colon_multiple(self):
        """Test invalid IPv6 with multiple :: compressions"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("2001::db8::1")

    def test_validate_ip_address_invalid_ipv6_group_too_long(self):
        """Test invalid IPv6 with group > 4 hex digits"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("2001:0db88:85a3:0000:0000:8a2e:0370:7334")

    def test_validate_ip_address_invalid_ipv6_trailing_colon(self):
        """Test invalid IPv6 with trailing colon"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("2001:0db8:85a3:")

    def test_validate_ip_address_invalid_ipv6_leading_colon(self):
        """Test invalid IPv6 with leading colon (no ::)"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address(":2001:0db8:85a3:0000:0000:8a2e:0370:7334")

    # =========================================================================
    # GENERAL INVALID TESTS
    # =========================================================================

    def test_validate_ip_address_invalid_empty_string(self):
        """Test invalid empty string"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("")

    def test_validate_ip_address_invalid_whitespace(self):
        """Test invalid whitespace only"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("   ")

    def test_validate_ip_address_invalid_random_string(self):
        """Test invalid random string"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("not.an.ip.address")

    def test_validate_ip_address_invalid_url(self):
        """Test invalid URL (not IP)"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("https://example.com")

    def test_validate_ip_address_invalid_domain(self):
        """Test invalid domain name"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("example.com")

    def test_validate_ip_address_invalid_ipv4_mapped_notation(self):
        """Test invalid IPv4-mapped notation"""
        with pytest.raises(InvalidParamValueError):
            validate_ip_address("192.168.1.1:8080")

    def test_validate_ip_address_none(self):
        """None is rejected: ipaddress.ip_address(None) raises ValueError -> InvalidParamValueError"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_ip_address(None)

        assert exc_info.value.message == "Invalid ip address"
        assert isinstance(exc_info.value.__cause__, ValueError)
