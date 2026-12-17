"""
Tests for lamb/types/device_info_type.py
Covers: DeviceInfo dataclass and DeviceInfoType SQLAlchemy type
"""

import json
import logging
from unittest.mock import Mock

import pytest
import sqlalchemy as sa

from lamb.json.encoder import JsonEncoder
from lamb.types.device_info_type import _DEFAULT_LOCALE, DeviceInfo, DeviceInfoType
from lamb.types.locale_type import LambLocale


class TestDeviceInfoCreation:
    """Test DeviceInfo dataclass creation"""

    def test_device_info_minimal(self):
        """Test creating DeviceInfo with minimal fields — defaults are None, locale normalizes to default"""
        device_info = DeviceInfo()

        assert device_info.device_family is None
        assert device_info.device_platform is None
        assert device_info.device_os is None
        # Contract A: device_locale is ALWAYS a usable LambLocale — even default construction
        assert isinstance(device_info.device_locale, LambLocale)
        assert device_info.device_locale == _DEFAULT_LOCALE
        assert device_info.ip_address is None
        assert device_info.geoip2_info is None

    def test_device_info_with_device_family(self):
        """Test creating DeviceInfo with device family"""
        device_info = DeviceInfo(device_family="iPhone")

        assert device_info.device_family == "iPhone"

    def test_device_info_with_platform(self):
        """Test creating DeviceInfo with platform"""
        device_info = DeviceInfo(device_platform="iOS")

        assert device_info.device_platform == "iOS"

    def test_device_info_with_os(self):
        """Test creating DeviceInfo with OS"""
        device_info = DeviceInfo(device_os="iOS 17")

        assert device_info.device_os == "iOS 17"

    def test_device_info_with_all_fields(self):
        """Test creating DeviceInfo with all fields"""
        device_info = DeviceInfo(
            device_family="iPhone",
            device_platform="iOS",
            device_os="iOS 17",
            device_locale=LambLocale("en_US"),
            app_version="1.0.0",
            app_build=100,
            app_id="com.example.app",
            ip_address="192.168.1.1",
            ip_routable=True,
            geoip2_info={"country": "US"},
        )

        assert device_info.device_family == "iPhone"
        assert device_info.device_platform == "iOS"
        assert device_info.device_os == "iOS 17"
        assert device_info.app_version == "1.0.0"
        assert device_info.app_build == 100
        assert device_info.ip_address == "192.168.1.1"


class TestDeviceInfoParseRequest:
    """Test DeviceInfo.parse_request method"""

    def test_parse_request_with_user_agent(self):
        """Test parsing request with User-Agent header — UA is NOT a device-info header source"""
        mock_request = Mock()
        mock_request.META = {"HTTP_USER_AGENT": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"}

        result = DeviceInfo.parse_request(mock_request)

        assert isinstance(result, dict)
        # only the configured X-Lamb-* headers feed device fields — none present here
        assert result["device_family"] is None
        assert result["device_platform"] is None
        assert result["device_os"] is None
        # locale is always normalized to a usable LambLocale (default when header is absent)
        assert isinstance(result["device_locale"], LambLocale)
        assert result["device_locale"] == _DEFAULT_LOCALE

    def test_parse_request_with_ip(self):
        """Test parsing request with IP address"""
        mock_request = Mock()
        mock_request.META = {"HTTP_USER_AGENT": "Mozilla/5.0", "REMOTE_ADDR": "10.0.0.1"}

        result = DeviceInfo.parse_request(mock_request)

        assert result is not None
        assert isinstance(result, dict)
        assert result.get("ip_address") == "10.0.0.1"

    def test_parse_request_with_x_forwarded_for(self):
        """Test parsing request with X-Forwarded-For header"""
        mock_request = Mock()
        mock_request.META = {"HTTP_USER_AGENT": "Mozilla/5.0", "HTTP_X_FORWARDED_FOR": "203.0.113.1"}

        result = DeviceInfo.parse_request(mock_request)

        assert result is not None
        assert isinstance(result, dict)
        # Should use X-Forwarded-For IP
        assert result.get("ip_address") == "203.0.113.1"

    def test_parse_request_empty_headers(self):
        """Test parsing request with empty headers"""
        mock_request = Mock()
        mock_request.META = {}

        result = DeviceInfo.parse_request(mock_request)

        assert result is not None
        assert isinstance(result, dict)
        # No X-Lamb-* headers: the locale falls back to the configured default
        # (LAMB_DEVICE_INFO_DEFAULT_LOCALE = "en_US" -> canonical "en-US")
        assert result["device_locale"] == _DEFAULT_LOCALE
        assert str(result["device_locale"]) == "en-US"

    def test_parse_request_none_request(self):
        """Test parsing None request — the graceful exception path returns an empty dict"""
        result = DeviceInfo.parse_request(None)

        # request.META on None raises AttributeError inside the parse try-block:
        # the documented contract logs it and returns an EMPTY dict (no keys — the
        # default-locale fallback path is pinned by the empty-headers test above)
        assert result == {}


class TestDeviceInfoResponseEncode:
    """Test DeviceInfo.response_encode method"""

    def test_response_encode_basic(self):
        """Test response_encode returns dict"""
        device_info = DeviceInfo(device_family="iPhone", device_platform="iOS", device_os="iOS 17")

        result = device_info.response_encode()

        assert isinstance(result, dict)
        assert "device_family" in result
        assert "device_platform" in result
        assert "device_os" in result

    def test_response_encode_with_request(self):
        """Test response_encode with request parameter — locale encoded as string, private fields hidden"""
        mock_request = Mock()

        device_info = DeviceInfo(device_family="Android")
        result = device_info.response_encode(request=mock_request)

        # the request kwarg is threaded through to to_json/locale encoding (LambLocale ignores it)
        assert result["device_family"] == "Android"
        assert isinstance(result["device_locale"], str)
        # response_encode hides the private IP/geo fields
        assert "ip_address" not in result
        assert "ip_routable" not in result
        assert "geoip2_info" not in result

    def test_response_encode_null_fields(self):
        """Test response_encode with null fields"""
        device_info = DeviceInfo()

        result = device_info.response_encode()

        assert isinstance(result, dict)
        # Null fields are present as keys with None values (to_json = dataclasses.asdict;
        # response_encode only hides the private ip/geo fields)
        assert "device_family" in result and result["device_family"] is None


class TestDeviceInfoType:
    """Test DeviceInfoType SQLAlchemy type"""

    def test_type_creation(self):
        """Test creating DeviceInfoType instance — impl/python_type and encoder default"""
        device_type = DeviceInfoType()

        # VARCHAR storage type, DeviceInfo python type, default JsonEncoder
        assert isinstance(device_type.impl, sa.VARCHAR)
        assert device_type.python_type is DeviceInfo
        assert device_type._encoder_class is JsonEncoder

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        device_type = DeviceInfoType()

        result = device_type.process_bind_param(None, dialect=None)

        assert result is None

    def test_process_bind_param_device_info(self):
        """Test process_bind_param with DeviceInfo"""
        device_type = DeviceInfoType()
        device_info = DeviceInfo(device_family="iPhone", device_platform="iOS", device_os="iOS 17")

        result = device_type.process_bind_param(device_info, dialect=type("obj", (object,), {"name": "postgresql"})())

        # Should serialize to JSON dict (PostgreSQL)
        assert isinstance(result, dict)
        assert result.get("device_family") == "iPhone"


class TestDeviceInfoTypeResultValue:
    """Test process_result_value method"""

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        device_type = DeviceInfoType()

        result = device_type.process_result_value(None, dialect=None)

        assert result is None

    def test_process_result_value_json_string(self):
        """Test process_result_value with JSON string"""
        device_type = DeviceInfoType()
        json_str = '{"device_family": "iPhone", "device_platform": "iOS", "device_os": "iOS 17"}'

        # Use non-PostgreSQL dialect to trigger JSON parsing
        dialect = type("obj", (object,), {"name": "sqlite"})()
        result = device_type.process_result_value(json_str, dialect=dialect)

        # Should deserialize to DeviceInfo object
        assert result is not None
        assert isinstance(result, DeviceInfo)
        assert result.device_family == "iPhone"

    def test_process_result_value_invalid_locale_falls_back_to_default(self):
        """Test invalid stored locale falls back to default instead of raising.

        Semantics changed vs the fail-fast version: ServerError no longer
        escapes process_result_value for an invalid locale string - the
        rebuilt DeviceInfo degrades gracefully to the default locale
        (__post_init__ -> convert_locale_or_default).
        """
        # Arrange - non-PG dialect (JSON string path); unique locale string
        # (convert_locale_or_default is lru_cached across the whole session)
        dialect = type("obj", (object,), {"name": "sqlite"})()
        json_str = json.dumps({"device_family": "iPhone", "device_locale": "bogus_locale_67890"})

        # Act
        device_type = DeviceInfoType()
        result = device_type.process_result_value(json_str, dialect=dialect)

        # Assert
        assert isinstance(result, DeviceInfo)
        assert result.device_family == "iPhone"
        assert result.device_locale == _DEFAULT_LOCALE

    def test_process_result_value_empty_string(self):
        """Test process_result_value with empty string — postgresql path rejects non-mapping storage value"""
        device_type = DeviceInfoType()

        # postgresql dialect skips JSON decoding: "" reaches the class constructor as **kwargs → TypeError
        dialect = type("obj", (object,), {"name": "postgresql"})()
        with pytest.raises(TypeError):
            device_type.process_result_value("", dialect=dialect)


class TestDeviceInfoGeoIP:
    """Test GeoIP integration"""

    def test_device_info_with_geoip(self):
        """Test DeviceInfo with GeoIP data"""
        device_info = DeviceInfo(ip_address="8.8.8.8", geoip2_info={"country": "US", "city": "Mountain View"})

        assert device_info.geoip2_info is not None
        assert device_info.geoip2_info.get("country") == "US"
        assert device_info.geoip2_info.get("city") == "Mountain View"

    def test_device_info_geoip_none(self):
        """Test DeviceInfo without GeoIP data"""
        device_info = DeviceInfo(ip_address="192.168.1.1")

        assert device_info.geoip2_info is None


class TestDeviceInfoEdgeCases:
    """Test edge cases"""

    def test_device_info_unicode_platform(self):
        """Test DeviceInfo with unicode platform string"""
        device_info = DeviceInfo(device_platform="日本語")

        assert device_info.device_platform == "日本語"

    def test_device_info_long_device_family(self):
        """Test DeviceInfo with very long device family"""
        long_df = "Device " + ("x" * 1000)
        device_info = DeviceInfo(device_family=long_df)

        assert len(device_info.device_family) > 1000

    def test_device_info_special_characters(self):
        """Test DeviceInfo with special characters"""
        device_info = DeviceInfo(device_family="Device <script>alert('xss')</script>", device_os="OS & Platform")

        assert "<script>" in device_info.device_family
        assert "&" in device_info.device_os

    def test_device_info_ipv6(self):
        """Test DeviceInfo with IPv6 address"""
        device_info = DeviceInfo(ip_address="2001:0db8:85a3:0000:0000:8a2e:0370:7334")

        assert ":" in device_info.ip_address

    def test_device_info_mobile(self):
        """Test DeviceInfo with mobile device"""
        device_info = DeviceInfo(device_family="iPhone", device_os="iOS 17", device_platform="iOS")

        assert device_info.device_family == "iPhone"
        assert device_info.device_os == "iOS 17"

    def test_device_info_tablet(self):
        """Test DeviceInfo with tablet device"""
        device_info = DeviceInfo(device_family="iPad", device_os="iPadOS 17", device_platform="iPadOS")

        assert device_info.device_family == "iPad"


class TestDeviceInfoTypeDialects:
    """Test DeviceInfoType with different SQL dialects"""

    def test_compare_values(self):
        """Test compare_values method"""
        device_type = DeviceInfoType()

        info1 = DeviceInfo(device_family="Chrome")
        info2 = DeviceInfo(device_family="Chrome")
        info3 = DeviceInfo(device_family="Firefox")

        # Should compare serialized values
        assert device_type.compare_values(info1, info2) is True
        assert device_type.compare_values(info1, info3) is False


class TestDeviceInfoTypeIntegration:
    """Test integration scenarios"""

    def test_roundtrip_conversion(self):
        """Test roundtrip: DeviceInfo -> DB -> DeviceInfo"""
        device_type = DeviceInfoType()
        original = DeviceInfo(device_family="Safari", device_os="macOS", device_platform="Mac")

        # Bind param (to DB) - use PostgreSQL dialect
        dialect = type("obj", (object,), {"name": "postgresql"})()
        db_value = device_type.process_bind_param(original, dialect=dialect)
        assert isinstance(db_value, dict)

        # For PostgreSQL, result is already dict - serialize to JSON string for process_result_value
        db_value_str = json.dumps(db_value)
        # Use non-PG dialect to trigger JSON parsing
        result_dialect = type("obj", (object,), {"name": "sqlite"})()
        result = device_type.process_result_value(db_value_str, dialect=result_dialect)

        assert result is not None
        assert isinstance(result, DeviceInfo)
        assert result.device_family == "Safari"

    def test_parse_and_store(self):
        """Test parsing request and storing"""
        mock_request = Mock()
        mock_request.META = {"HTTP_USER_AGENT": "Mozilla/5.0 Safari/17.0", "REMOTE_ADDR": "127.0.0.1"}

        result = DeviceInfo.parse_request(mock_request)
        assert result is not None
        assert isinstance(result, dict)

        # Should be storable - convert dict to DeviceInfo first
        device_info = DeviceInfo(**result)
        device_type = DeviceInfoType()
        dialect = type("obj", (object,), {"name": "postgresql"})()
        db_value = device_type.process_bind_param(device_info, dialect=dialect)
        assert isinstance(db_value, dict)


class TestDeviceInfoPostInit:
    """Test DeviceInfo.__post_init__ locale re-parsing (DB stores device_locale as a string).

    Graceful semantics: an invalid or ``None`` locale falls back to
    ``_DEFAULT_LOCALE`` via ``convert_locale_or_default`` (ERROR-logged for
    invalid strings) - the earlier fail-fast ``ServerError`` version no
    longer applies.
    """

    def test_post_init_string_locale_parsed_to_lamb_locale(self):
        """Test string device_locale is re-parsed to LambLocale"""
        # Arrange
        stored_locale = "en_US"

        # Act
        result = DeviceInfo(device_locale=stored_locale)

        # Assert
        assert isinstance(result.device_locale, LambLocale)
        assert result.device_locale == LambLocale("en_US")

    def test_post_init_russian_locale_parsed(self):
        """Test string ru_RU device_locale is re-parsed to LambLocale"""
        # Arrange
        stored_locale = "ru_RU"

        # Act
        result = DeviceInfo(device_locale=stored_locale)

        # Assert
        assert isinstance(result.device_locale, LambLocale)
        assert result.device_locale == LambLocale("ru_RU")

    def test_post_init_dash_separator_locale_parsed(self):
        """Test device_locale with dash separator is parsed (BCP 47 native form, AP-009)"""
        # Arrange - BCP 47 hyphens are native; underscores normalize at parse (AP-009)
        stored_locale = "pt-BR"

        # Act
        result = DeviceInfo(device_locale=stored_locale)

        # Assert
        assert isinstance(result.device_locale, LambLocale)
        assert result.device_locale == LambLocale("pt-BR")

    def test_post_init_none_locale_falls_back_to_default(self):
        """Test None device_locale falls back to the default locale.

        Semantics changed vs the fail-fast version: None is no longer kept
        as None - convert_locale_or_default maps None to _DEFAULT_LOCALE
        (settings.LAMB_DEVICE_INFO_DEFAULT_LOCALE).
        """
        # Act
        result = DeviceInfo(device_locale=None)

        # Assert
        assert result.device_locale == _DEFAULT_LOCALE

    def test_post_init_locale_object_passthrough(self):
        """Test LambLocale object is passed through without re-parsing"""
        # Arrange
        locale = LambLocale("de_DE")

        # Act
        result = DeviceInfo(device_locale=locale)

        # Assert
        assert isinstance(result.device_locale, LambLocale)
        assert result.device_locale == locale

    def test_post_init_invalid_locale_falls_back_to_default_with_error_log(self, caplog):
        """Test invalid string device_locale gracefully falls back to the default locale.

        Semantics changed vs the fail-fast version: instead of raising
        ServerError("Invalid stored device locale"), the parse failure is
        logged at ERROR level and the locale becomes _DEFAULT_LOCALE
        (convert_locale_or_default graceful degradation).
        """
        # Arrange - unique string: convert_locale_or_default is lru_cached,
        # a cache hit would skip the ERROR log
        invalid_locale = "invalid_locale_12345"

        # Act
        with caplog.at_level(logging.ERROR, logger="lamb.types.device_info_type"):
            result = DeviceInfo(device_locale=invalid_locale)

        # Assert
        assert result.device_locale == _DEFAULT_LOCALE
        # ERROR log mentions the parsing failure and the offending value
        assert "parsing failed" in caplog.text
        assert invalid_locale in caplog.text

    @pytest.mark.parametrize(
        "corrupted_locale",
        [
            {"nested": 1},  # corrupted JSONB object value (unhashable)
            42,  # corrupted numeric value (hashable, non-str)
            ["en_US"],  # corrupted list value (unhashable)
        ],
        ids=["dict", "int", "list"],
    )
    def test_post_init_unsupported_locale_type_falls_back_to_default_with_warning(self, caplog, corrupted_locale):
        """Characterization of the storage-corruption guard (device_info_type.py:117-126).

        Contract A: device_locale is ALWAYS a usable LambLocale after
        construction - unsupported types (e.g. a corrupted non-string object
        restored from JSONB) are logged at WARNING level with their type and
        replaced with _DEFAULT_LOCALE; unhashable values never reach the
        lru_cache'd convert_locale_or_default, so its TypeError for
        unhashable inputs is unreachable from this call-site.
        """
        # Arrange - type name as rendered in the WARNING log (type=<class '...'>)
        expected_type_repr = f"<class '{type(corrupted_locale).__name__}'>"

        # Act
        with caplog.at_level(logging.WARNING, logger="lamb.types.device_info_type"):
            result = DeviceInfo(device_locale=corrupted_locale)

        # Assert
        assert result.device_locale == _DEFAULT_LOCALE
        assert isinstance(result.device_locale, LambLocale)
        # WARNING log names the unsupported type (guard branch, not the
        # ERROR-logging parse-failure branch); <ClassName> prefix per the
        # module log-convention
        assert "<DeviceInfo>" in caplog.text
        assert "Unsupported device_locale type" in caplog.text
        assert expected_type_repr in caplog.text

    def test_to_json_locale_always_string_characterization(self):
        """Characterization (breaking-guard re-audit, F2): to_json ALWAYS emits device_locale as a string.

        __post_init__ guarantees a LambLocale for every normal instance
        (None/invalid -> default), so only the non-None branch of to_json is
        exercised; the None-else branch (device_info_type.py:268-269) is
        unreachable for normal instances.
        """
        for locale_input in (None, "ru_RU", "invalid_to_json_555", LambLocale("de_DE")):
            stored = DeviceInfo(device_locale=locale_input).to_json()
            assert isinstance(stored["device_locale"], str)

    def test_roundtrip_locale_survives_db_serialization(self):
        """Regression test: locale string survives DB serialization round-trip (fix 0a9eb03)"""
        # Arrange
        original = DeviceInfo(device_locale="ru_RU", device_family="iPhone")
        device_type = DeviceInfoType()
        dialect = type("obj", (object,), {"name": "sqlite"})()

        # Act - serialize to DB (device_locale becomes a string in the dict)
        stored = original.to_json()
        assert isinstance(stored["device_locale"], str)

        # Act - deserialize from DB (non-PG path: JSON string -> DeviceInfo)
        result = device_type.process_result_value(json.dumps(stored), dialect=dialect)

        # Assert
        assert isinstance(result, DeviceInfo)
        assert isinstance(result.device_locale, LambLocale)
        assert result.device_locale == LambLocale("ru_RU")
        assert result.device_family == "iPhone"

    def test_response_encode_locale_string_and_hidden_fields(self):
        """Test response_encode returns locale as string and hides private fields"""
        # Arrange
        device_info = DeviceInfo(
            device_locale="en_US",
            ip_address="192.168.1.1",
            ip_routable=True,
            geoip2_info={"country": "US"},
        )

        # Act
        result = device_info.response_encode()

        # Assert
        assert isinstance(result["device_locale"], str)
        assert "ip_address" not in result
        assert "ip_routable" not in result
        assert "geoip2_info" not in result
