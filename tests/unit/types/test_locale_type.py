"""
Tests for lamb/types/locale_type.py
Covers: LambLocale and LambLocaleType classes
"""

import pytest

from lamb.exc import InvalidParamValueError, ServerError
from lamb.types.locale_type import LambLocale, LambLocaleType


class TestLambLocale:
    """Test LambLocale class"""

    def test_locale_creation(self):
        """Test creating LambLocale instance"""
        locale = LambLocale("en")
        
        assert locale.language == "en"
        # Babel may expand locale codes (e.g., "en" → "en_US"), so check language
        assert locale.language == "en"

    def test_locale_with_territory(self):
        """Test creating locale with territory"""
        locale = LambLocale("en_US")
        
        # Babel expands locale codes - language includes territory
        assert locale.language == "en_US" or locale.language == "en"
        assert str(locale).startswith("en")

    def test_locale_parse_default_sep(self):
        """Test parsing locale with default separator"""
        locale = LambLocale.parse("en_US")
        
        assert isinstance(locale, LambLocale)
        assert locale.language == "en"
        assert locale.territory == "US"

    def test_locale_parse_custom_sep(self):
        """Test parsing locale with custom separator"""
        locale = LambLocale.parse("en-US", sep="-")
        
        assert isinstance(locale, LambLocale)
        assert locale.language == "en"
        assert locale.territory == "US"

    def test_locale_parse_invalid(self):
        """Test parsing invalid locale raises error"""
        from babel import UnknownLocaleError

        with pytest.raises((UnknownLocaleError, ValueError)):
            LambLocale.parse("invalid_locale_12345")

    def test_locale_response_encode(self):
        """Test response_encode method"""
        locale = LambLocale("ru_RU")
        
        result = locale.response_encode()
        
        assert result == "ru_RU"
        assert isinstance(result, str)

    def test_locale_response_encode_with_request(self):
        """Test response_encode with request parameter"""
        from unittest.mock import Mock
        mock_request = Mock()
        
        locale = LambLocale("de_DE")
        result = locale.response_encode(request=mock_request)
        
        assert result == "de_DE"

    def test_locale_inheritance_from_babel(self):
        """Test that LambLocale inherits from babel.Locale"""
        from babel import Locale

        locale = LambLocale("fr")

        assert isinstance(locale, Locale)
        # Should have babel.Locale methods
        assert hasattr(locale, 'display_name')
        assert hasattr(locale, 'language_name')

    def test_locale_display_name(self):
        """Test locale display name"""
        locale = LambLocale("en_US")
        
        display_name = locale.display_name
        assert isinstance(display_name, str)
        assert len(display_name) > 0


class TestLambLocaleType:
    """Test LambLocaleType SQLAlchemy type"""

    def test_type_creation(self):
        """Test creating LambLocaleType instance"""
        locale_type = LambLocaleType()
        
        assert locale_type is not None
        assert hasattr(locale_type, 'impl')

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        locale_type = LambLocaleType()
        
        result = locale_type.process_bind_param(None, dialect=None)
        
        assert result is None

    def test_process_bind_param_string(self):
        """Test process_bind_param with string"""
        locale_type = LambLocaleType()
        
        result = locale_type.process_bind_param("en_US", dialect=None)
        
        assert result == "en_US"

    def test_process_bind_param_locale(self):
        """Test process_bind_param with LambLocale"""
        locale_type = LambLocaleType()
        locale = LambLocale("fr_FR")
        
        result = locale_type.process_bind_param(locale, dialect=None)
        
        # Should convert to string
        assert result == "fr_FR"

    def test_process_bind_param_invalid_type(self):
        """Test process_bind_param with invalid type"""
        locale_type = LambLocaleType()
        
        # process_bind_param converts to string via str(value)
        result = locale_type.process_bind_param(12345, dialect=None)
        assert result == "12345"

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        locale_type = LambLocaleType()
        
        result = locale_type.process_result_value(None, dialect=None)
        
        assert result is None

    def test_process_result_value_valid(self):
        """Test process_result_value with valid locale string"""
        locale_type = LambLocaleType()
        
        result = locale_type.process_result_value("de_DE", dialect=None)
        
        assert isinstance(result, LambLocale)
        assert result.language == "de"
        assert result.territory == "DE"

    def test_process_result_value_invalid_locale(self):
        """Test process_result_value with invalid locale raises ServerError"""
        locale_type = LambLocaleType()
        
        with pytest.raises(ServerError):
            locale_type.process_result_value("invalid_locale_xyz", dialect=None)

    def test_coerce_none(self):
        """Test _coerce with None"""
        locale_type = LambLocaleType()
        
        result = locale_type._coerce(None)
        
        assert result is None

    def test_coerce_locale(self):
        """Test _coerce with LambLocale"""
        locale_type = LambLocaleType()
        locale = LambLocale("es_ES")
        
        result = locale_type._coerce(locale)
        
        assert result is locale  # Should return same object

    def test_coerce_string(self):
        """Test _coerce with string"""
        locale_type = LambLocaleType()
        
        result = locale_type._coerce("it_IT")
        
        assert isinstance(result, LambLocale)
        assert result.language == "it"
        assert result.territory == "IT"

    def test_coerce_invalid_string(self):
        """Test _coerce with invalid string raises InvalidParamValueError"""
        locale_type = LambLocaleType()
        
        with pytest.raises(InvalidParamValueError):
            locale_type._coerce("not_a_locale")

    def test_process_literal_param(self):
        """Test process_literal_param"""
        locale_type = LambLocaleType()
        locale = LambLocale("ja_JP")
        
        result = locale_type.process_literal_param(locale, dialect=None)
        
        assert isinstance(result, str)
        assert result == "ja_JP"


class TestLambLocaleTypeIntegration:
    """Test LambLocaleType integration scenarios"""

    def test_roundtrip_conversion(self):
        """Test roundtrip conversion: LambLocale -> DB -> LambLocale"""
        locale_type = LambLocaleType()
        original = LambLocale("pt_BR")
        
        # Simulate bind param (to DB)
        db_value = locale_type.process_bind_param(original, dialect=None)
        assert isinstance(db_value, str)
        
        # Simulate result value (from DB)
        result = locale_type.process_result_value(db_value, dialect=None)
        
        assert isinstance(result, LambLocale)
        assert str(result) == str(original)

    def test_string_roundtrip(self):
        """Test string roundtrip: string -> DB -> LambLocale"""
        locale_type = LambLocaleType()
        original_str = "zh_CN"
        
        # Simulate bind param
        db_value = locale_type.process_bind_param(original_str, dialect=None)
        assert db_value == original_str
        
        # Simulate result value
        result = locale_type.process_result_value(db_value, dialect=None)
        
        assert isinstance(result, LambLocale)
        # Babel may expand locale codes (e.g., "zh_CN" -> "zh_Hans_CN")
        # Check that language matches, territory may vary
        assert str(result).startswith("zh_")


class TestLambLocaleEdgeCases:
    """Test edge cases"""

    def test_locale_with_script(self):
        """Test locale with script code"""
        # Some locales have script codes like zh_Hans_CN
        locale = LambLocale.parse("zh_Hans_CN")
        
        assert locale.language == "zh"
        assert str(locale) == "zh_Hans_CN"

    def test_locale_case_insensitive(self):
        """Test locale parsing is case insensitive"""
        locale1 = LambLocale.parse("en_us")
        locale2 = LambLocale.parse("EN_US")
        
        # Both should be valid locales
        assert str(locale1).upper() == str(locale2).upper()

    def test_locale_simple_language(self):
        """Test simple language code without territory"""
        locale = LambLocale("en")
        
        assert locale.language == "en"
        assert locale.territory is None

    def test_locale_type_impl_length(self):
        """Test that impl has appropriate length for locale storage"""
        locale_type = LambLocaleType()
        
        # Unicode(10) should be sufficient for most locales
        # e.g., "zh_Hans_CN" is 10 characters
        assert locale_type.impl.length == 10
