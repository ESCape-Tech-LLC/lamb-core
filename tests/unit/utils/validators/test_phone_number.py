"""Tests for validate_phone_number (lamb/utils/validators.py)"""

import pytest

from lamb.exc import InvalidParamValueError
from lamb.utils.validators import validate_phone_number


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
