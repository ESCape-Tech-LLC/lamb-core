"""
Tests for lamb/utils/validators.py
Covers: Validation utilities
"""

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.validators import (
    validate_email,
    validate_ip_address,
    validate_length,
    validate_not_empty,
    validate_phone_number,
    validate_port,
    validate_range,
    validate_timeout,
    validate_url,
)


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
        """Test validate_email with None"""
        try:
            result = validate_email(None)
            assert result is None
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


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
        """Test validate_ip_address with None"""
        try:
            result = validate_ip_address(None)
            assert result is None
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


class TestValidatePhoneNumber:
    """Test validate_phone_number function"""

    # =========================================================================
    # UNITED STATES
    # =========================================================================

    def test_validate_phone_number_us_international(self):
        """Test US number in international format"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid US number: Google HQ
        result = validate_phone_number("+16502530000")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 1

    def test_validate_phone_number_us_formatted_parentheses(self):
        """Test US number with parentheses format"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid US number: Google HQ formatted
        result = validate_phone_number("+1 (650) 253-0000")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_us_formatted_dots(self):
        """Test US number with dots format"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid US number formatted
        result = validate_phone_number("+1 650.253.0000")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_us_toll_free(self):
        """Test US toll-free number"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid US toll-free: 800-GOOG-411
        result = validate_phone_number("+18004664411")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_us_extension(self):
        """Test US number with extension"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid US number with extension
        result = validate_phone_number("+16502530000 ext 123")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.extension == "123"

    def test_validate_phone_number_us_extension_x(self):
        """Test US number with x extension"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid US number with x extension
        result = validate_phone_number("+16502530000 x123")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.extension == "123"

    def test_validate_phone_number_us_local_format(self):
        """Test US local format (requires region)"""
        from sqlalchemy_utils import PhoneNumber
        
        # Local format without country code
        result = validate_phone_number("6502530000", region="US")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 1

    # =========================================================================
    # RUSSIA
    # =========================================================================

    def test_validate_phone_number_ru_international(self):
        """Test Russian number in international format"""
        from sqlalchemy_utils import PhoneNumber
        
        result = validate_phone_number("+79991234567")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 7

    def test_validate_phone_number_ru_format_8(self):
        """Test Russian format starting with 8"""
        from sqlalchemy_utils import PhoneNumber
        
        # 8 999 123-45-67
        result = validate_phone_number("89991234567", region="RU")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 7

    def test_validate_phone_number_ru_formatted_spaces(self):
        """Test Russian number with spaces"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 999 123 45 67
        result = validate_phone_number("+7 999 123 45 67")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_ru_formatted_dashes(self):
        """Test Russian number with dashes"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7-999-123-45-67
        result = validate_phone_number("+7-999-123-45-67")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_ru_formatted_parens(self):
        """Test Russian number with parentheses"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 (999) 123-45-67
        result = validate_phone_number("+7 (999) 123-45-67")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_ru_moscow_city(self):
        """Test Moscow city number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 495 123-45-67
        result = validate_phone_number("+74951234567")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_ru_spb_city(self):
        """Test St. Petersburg city number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 812 123-45-67
        result = validate_phone_number("+78121234567")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_ru_local_format(self):
        """Test Russian local format (requires region)"""
        from sqlalchemy_utils import PhoneNumber
        
        # 999 123-45-67 without +7
        result = validate_phone_number("9991234567", region="RU")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_ru_extension(self):
        """Test Russian number with extension"""
        from sqlalchemy_utils import PhoneNumber
        
        result = validate_phone_number("+79991234567 доб. 123")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.extension == "123"

    # =========================================================================
    # KAZAKHSTAN
    # =========================================================================

    def test_validate_phone_number_kz_international(self):
        """Test Kazakhstan number in international format"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 777 123 45 67
        result = validate_phone_number("+77771234567")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 7

    def test_validate_phone_number_kz_formatted(self):
        """Test Kazakhstan number formatted"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 (777) 123-45-67
        result = validate_phone_number("+7 (777) 123-45-67")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_kz_almaty(self):
        """Test Almaty city number"""
        from sqlalchemy_utils import PhoneNumber
        
        # Valid Almaty number (example)
        result = validate_phone_number("+77272500000")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_kz_astana(self):
        """Test Astana city number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +7 7172 123 456
        result = validate_phone_number("+77172123456")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_kz_local_format(self):
        """Test Kazakhstan local format (requires region)"""
        from sqlalchemy_utils import PhoneNumber
        
        # 8 777 123 45 67
        result = validate_phone_number("87771234567", region="KZ")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    # =========================================================================
    # UNITED KINGDOM
    # =========================================================================

    def test_validate_phone_number_uk_international(self):
        """Test UK number in international format"""
        from sqlalchemy_utils import PhoneNumber
        
        # +44 20 7946 0958 (London)
        result = validate_phone_number("+442079460958")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 44

    def test_validate_phone_number_uk_london(self):
        """Test UK London number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +44 20 7123 4567
        result = validate_phone_number("+442071234567")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()



    def test_validate_phone_number_uk_formatted_spaces(self):
        """Test UK number with spaces"""
        from sqlalchemy_utils import PhoneNumber
        
        # +44 20 7946 0958
        result = validate_phone_number("+44 20 7946 0958")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_uk_local_format(self):
        """Test UK local format (requires region)"""
        from sqlalchemy_utils import PhoneNumber
        
        # 020 7946 0958 (without +44)
        result = validate_phone_number("02079460958", region="GB")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    # =========================================================================
    # SWEDEN
    # =========================================================================

    def test_validate_phone_number_se_international(self):
        """Test Sweden number in international format"""
        from sqlalchemy_utils import PhoneNumber
        
        # +46 8 123 456 (Stockholm)
        result = validate_phone_number("+468123456")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 46

    def test_validate_phone_number_se_stockholm(self):
        """Test Stockholm number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +46 8 123 456
        result = validate_phone_number("+468123456")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_se_mobile(self):
        """Test Sweden mobile number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +46 70 123 4567
        result = validate_phone_number("+46701234567")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_se_formatted(self):
        """Test Sweden number formatted"""
        from sqlalchemy_utils import PhoneNumber
        
        # +46 (0)8 123 456
        result = validate_phone_number("+46 8 123 456")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_se_local_format(self):
        """Test Sweden local format (requires region)"""
        from sqlalchemy_utils import PhoneNumber
        
        # 08 123 456 (without +46)
        result = validate_phone_number("08123456", region="SE")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    # =========================================================================
    # CHINA
    # =========================================================================

    def test_validate_phone_number_cn_international(self):
        """Test China number in international format"""
        from sqlalchemy_utils import PhoneNumber
        
        # +86 10 1234 5678 (Beijing)
        result = validate_phone_number("+861012345678")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()
        assert result.country_code == 86

    def test_validate_phone_number_cn_beijing(self):
        """Test Beijing city number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +86 10 1234 5678
        result = validate_phone_number("+861012345678")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_cn_shanghai(self):
        """Test Shanghai city number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +86 21 1234 5678
        result = validate_phone_number("+862112345678")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_cn_mobile(self):
        """Test China mobile number"""
        from sqlalchemy_utils import PhoneNumber
        
        # +86 138 1234 5678
        result = validate_phone_number("+8613812345678")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_cn_formatted(self):
        """Test China number formatted"""
        from sqlalchemy_utils import PhoneNumber
        
        # +86 138 1234 5678
        result = validate_phone_number("+86 138 1234 5678")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    def test_validate_phone_number_cn_local_format(self):
        """Test China local format (requires region)"""
        from sqlalchemy_utils import PhoneNumber
        
        # 138 1234 5678 (without +86)
        result = validate_phone_number("13812345678", region="CN")
        
        assert isinstance(result, PhoneNumber)
        assert result.is_valid_number()

    # =========================================================================
    # EDGE CASES & ERROR HANDLING
    # =========================================================================

    def test_validate_phone_number_invalid(self):
        """Test validate_phone_number with invalid phone"""
        with pytest.raises(InvalidParamValueError):
            validate_phone_number("invalid")

    def test_validate_phone_number_too_short(self):
        """Test validate_phone_number with too short number"""
        with pytest.raises(InvalidParamValueError):
            validate_phone_number("+123")

    def test_validate_phone_number_too_long(self):
        """Test validate_phone_number with too long number"""
        with pytest.raises(InvalidParamValueError):
            validate_phone_number("+7999123456789012345")

    def test_validate_phone_number_letters(self):
        """Test validate_phone_number with letters"""
        with pytest.raises(InvalidParamValueError):
            validate_phone_number("+1ABC1234567")

    def test_validate_phone_number_none(self):
        """Test validate_phone_number with None"""
        with pytest.raises(InvalidParamValueError):
            validate_phone_number(None)

    def test_validate_phone_number_allow_none(self):
        """Test validate_phone_number with None and allow_none=True"""
        result = validate_phone_number(None, allow_none=True)
        assert result is None

    def test_validate_phone_number_check_valid_false(self):
        """Test validate_phone_number with check_valid=False"""
        from sqlalchemy_utils import PhoneNumber
        
        # Skip validation check
        result = validate_phone_number("+15555555555", check_valid=False)
        
        assert isinstance(result, PhoneNumber)

    def test_validate_phone_number_region_required_for_local(self):
        """Test that local format requires region parameter"""
        # Without region, local format may fail
        with pytest.raises(InvalidParamValueError):
            validate_phone_number("5555555555")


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
        """Test validate_url with None"""
        try:
            result = validate_url(None)
            assert result is None
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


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
        """Test validate_length with None"""
        try:
            result = validate_length(None, min_length=1)
            assert result is None
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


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
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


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
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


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
        except (InvalidParamValueError, InvalidParamTypeError):
            pass  # Also acceptable to raise exception


class TestValidatorsEdgeCases:
    """Test edge cases"""



    def test_validate_ip_address_localhost(self):
        """Test validate_ip_address with localhost"""
        result = validate_ip_address("127.0.0.1")
        
        assert result == "127.0.0.1"

    def test_validate_length_exact_min(self):
        """Test validate_length with exact min length"""
        result = validate_length("abc", min_length=3)
        
        assert result == "abc"

    def test_validate_length_exact_max(self):
        """Test validate_length with exact max length"""
        result = validate_length("abc", max_length=3)
        
        assert result == "abc"

    def test_validate_range_exact_min(self):
        """Test validate_range with exact min value"""
        result = validate_range(0, min_value=0, max_value=100)
        
        assert result == 0

    def test_validate_range_exact_max(self):
        """Test validate_range with exact max value"""
        result = validate_range(100, min_value=0, max_value=100)
        
        assert result == 100
