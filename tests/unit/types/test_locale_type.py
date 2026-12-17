"""
Tests for lamb/types/locale_type.py
Covers: LambLocale and LambLocaleType classes
"""

import pytest
import sqlalchemy as sa

from lamb.exc import InvalidParamValueError, ServerError
from lamb.types.locale_type import LambLocale, LambLocaleType


class TestLambLocale:
    """Test LambLocale class"""

    def test_locale_creation(self):
        """Test creating LambLocale instance"""
        locale = LambLocale("en")

        assert locale.language == "en"
        # bare language code carries no territory
        assert locale.territory is None

    def test_locale_with_territory(self):
        """Test creating locale with territory — the constructor IS the parse path (AP-009 F.1)"""
        locale = LambLocale("en_US")

        # AP-009: the constructor parses identifiers (the old babel constructor
        # was component-based and treated the whole "en_US" string as `language`)
        assert locale.language == "en"
        assert locale.territory == "US"
        assert str(locale) == "en-US"

    def test_locale_underscore_input_normalized(self):
        """Underscore (legacy) input normalizes to the canonical components"""
        locale = LambLocale("en_US")

        assert locale.language == "en"
        assert locale.territory == "US"

    def test_locale_hyphen_input_accepted(self):
        """Hyphen (BCP 47) input is accepted and parsed"""
        locale = LambLocale("en-US")

        assert locale.language == "en"
        assert locale.territory == "US"

    def test_locale_parse_invalid(self):
        """Test parsing invalid locale raises error"""
        from langcodes.tag_parser import LanguageTagError

        with pytest.raises(LanguageTagError):
            LambLocale("invalid_locale_12345")

    def test_locale_response_encode(self):
        """Test response_encode method"""
        locale = LambLocale("ru_RU")

        result = locale.response_encode()

        # BCP 47 hyphen wire form (AP-009 F.4)
        assert result == "ru-RU"
        assert isinstance(result, str)

    def test_locale_response_encode_with_request(self):
        """Test response_encode with request parameter"""
        from unittest.mock import Mock

        mock_request = Mock()

        locale = LambLocale("de_DE")
        result = locale.response_encode(request=mock_request)

        assert result == "de-DE"

    def test_locale_no_babel_surface(self):
        """Test that the babel-specific surface is removed (AP-009 F.1)"""
        locale = LambLocale("fr")

        # no babel.Locale in the MRO
        assert not any(cls.__module__.startswith("babel") for cls in type(locale).__mro__)
        # babel-specific attributes/methods are gone
        for attr in ("variant", "display_name", "language_name", "modifier"):
            assert not hasattr(locale, attr)
        assert not hasattr(type(locale), "negotiate")

    def test_locale_posix_form(self):
        """Test the legacy underscore rendering (.posix)"""
        locale = LambLocale("en_US")

        assert locale.posix == "en_US"
        # legacy underscore rows re-parse to the same canonical tag
        assert LambLocale(locale.posix) == locale


class TestLambLocaleType:
    """Test LambLocaleType SQLAlchemy type"""

    def test_type_creation(self):
        """Test creating LambLocaleType instance — impl/python_type contract"""
        locale_type = LambLocaleType()

        # Unbounded Unicode storage type (AP-009 F.2) and LambLocale python type
        assert isinstance(locale_type.impl, sa.Unicode)
        assert locale_type.impl.length is None
        assert locale_type.python_type is LambLocale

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

        # Should convert to string (BCP 47 hyphen wire form, AP-009 F.4)
        assert result == "fr-FR"

    def test_process_bind_param_non_locale_object(self):
        """Test process_bind_param with a non-locale object — str() coercion"""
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
        from langcodes.tag_parser import LanguageTagError

        locale_type = LambLocaleType()

        with pytest.raises(ServerError) as excinfo:
            locale_type.process_result_value("invalid_locale_xyz", dialect=None)

        # exception chain (overview §A.2): ServerError.__cause__ is the engine error
        assert isinstance(excinfo.value.__cause__, LanguageTagError)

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
        from langcodes.tag_parser import LanguageTagError

        locale_type = LambLocaleType()

        # structurally malformed tag: langcodes has no CLDR coverage model, so
        # only syntax violations raise (coverage-garbage like "not_a_locale"
        # parses fine under the new engine)
        with pytest.raises(InvalidParamValueError) as excinfo:
            locale_type._coerce("invalid_locale_12345")

        # exception chain (overview §A.2): InvalidParamValueError.__cause__ is the engine error
        assert isinstance(excinfo.value.__cause__, LanguageTagError)

    def test_process_literal_param(self):
        """Test process_literal_param"""
        locale_type = LambLocaleType()
        locale = LambLocale("ja_JP")

        result = locale_type.process_literal_param(locale, dialect=None)

        assert isinstance(result, str)
        assert result == "ja-JP"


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
        # AP-009: langcodes does NOT expand likely subtags — "zh_CN" stays "zh-CN"
        assert str(result) == "zh-CN"


class TestLambLocaleEdgeCases:
    """Test edge cases"""

    def test_locale_with_script(self):
        """Test locale with script code"""
        # Some locales have script codes like zh_Hans_CN
        locale = LambLocale("zh_Hans_CN")

        assert locale.language == "zh"
        assert str(locale) == "zh-Hans-CN"

    def test_locale_case_insensitive(self):
        """Test locale parsing is case insensitive"""
        locale1 = LambLocale("en_us")
        locale2 = LambLocale("EN_US")

        # Both canonicalize to the same tag
        assert locale1 == locale2
        assert str(locale1) == "en-US"

    def test_locale_simple_language(self):
        """Test simple language code without territory"""
        locale = LambLocale("en")

        assert locale.language == "en"
        assert locale.territory is None

    def test_locale_type_impl_length(self):
        """Test that impl storage is unbounded (AP-009 F.2)"""
        locale_type = LambLocaleType()

        # Unbounded Unicode: longer tags (e.g. "en-GB-oxendict", or tags with
        # extensions/private-use) fit without dialect divergence
        assert locale_type.impl.length is None
