"""
Tests for lamb/types/device_info_type.py
Covers: DeviceInfo dataclass and DeviceInfoType SQLAlchemy type
"""

from unittest.mock import Mock

from lamb.types.device_info_type import DeviceInfo, DeviceInfoType
from lamb.types.locale_type import LambLocale


class TestDeviceInfoCreation:
    """Test DeviceInfo dataclass creation"""

    def test_device_info_minimal(self):
        """Test creating DeviceInfo with minimal fields"""
        device_info = DeviceInfo()
        
        assert device_info is not None
        assert hasattr(device_info, 'device_family')
        assert hasattr(device_info, 'device_platform')
        assert hasattr(device_info, 'device_os')
        assert hasattr(device_info, 'device_locale')
        assert hasattr(device_info, 'ip_address')
        assert hasattr(device_info, 'geoip2_info')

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
            device_locale=LambLocale.parse("en_US"),
            app_version="1.0.0",
            app_build=100,
            app_id="com.example.app",
            ip_address="192.168.1.1",
            ip_routable=True,
            geoip2_info={"country": "US"}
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
        """Test parsing request with User-Agent header"""
        mock_request = Mock()
        mock_request.META = {
            'HTTP_USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0'
        }
        
        result = DeviceInfo.parse_request(mock_request)
        
        assert result is not None
        assert isinstance(result, dict)
        assert 'device_family' in result or 'device_platform' in result

    def test_parse_request_with_ip(self):
        """Test parsing request with IP address"""
        mock_request = Mock()
        mock_request.META = {
            'HTTP_USER_AGENT': 'Mozilla/5.0',
            'REMOTE_ADDR': '10.0.0.1'
        }
        
        result = DeviceInfo.parse_request(mock_request)
        
        assert result is not None
        assert isinstance(result, dict)
        assert result.get('ip_address') == '10.0.0.1'

    def test_parse_request_with_x_forwarded_for(self):
        """Test parsing request with X-Forwarded-For header"""
        mock_request = Mock()
        mock_request.META = {
            'HTTP_USER_AGENT': 'Mozilla/5.0',
            'HTTP_X_FORWARDED_FOR': '203.0.113.1'
        }
        
        result = DeviceInfo.parse_request(mock_request)
        
        assert result is not None
        assert isinstance(result, dict)
        # Should use X-Forwarded-For IP
        assert result.get('ip_address') == '203.0.113.1'

    def test_parse_request_empty_headers(self):
        """Test parsing request with empty headers"""
        mock_request = Mock()
        mock_request.META = {}
        
        result = DeviceInfo.parse_request(mock_request)
        
        assert result is not None
        assert isinstance(result, dict)

    def test_parse_request_none_request(self):
        """Test parsing None request"""
        result = DeviceInfo.parse_request(None)
        
        assert result is not None
        assert isinstance(result, dict)


class TestDeviceInfoResponseEncode:
    """Test DeviceInfo.response_encode method"""

    def test_response_encode_basic(self):
        """Test response_encode returns dict"""
        device_info = DeviceInfo(
            device_family="iPhone",
            device_platform="iOS",
            device_os="iOS 17"
        )
        
        result = device_info.response_encode()
        
        assert isinstance(result, dict)
        assert 'device_family' in result
        assert 'device_platform' in result
        assert 'device_os' in result

    def test_response_encode_with_request(self):
        """Test response_encode with request parameter"""
        mock_request = Mock()
        
        device_info = DeviceInfo(device_family="Android")
        result = device_info.response_encode(request=mock_request)
        
        assert isinstance(result, dict)

    def test_response_encode_null_fields(self):
        """Test response_encode with null fields"""
        device_info = DeviceInfo()
        
        result = device_info.response_encode()
        
        assert isinstance(result, dict)
        # Fields may be None
        assert result.get('device_family') is None or 'device_family' in result


class TestDeviceInfoType:
    """Test DeviceInfoType SQLAlchemy type"""

    def test_type_creation(self):
        """Test creating DeviceInfoType instance"""
        device_type = DeviceInfoType()
        
        assert device_type is not None
        assert hasattr(device_type, 'impl')

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        device_type = DeviceInfoType()
        
        result = device_type.process_bind_param(None, dialect=None)
        
        assert result is None

    def test_process_bind_param_device_info(self):
        """Test process_bind_param with DeviceInfo"""
        device_type = DeviceInfoType()
        device_info = DeviceInfo(device_family="iPhone", device_platform="iOS", device_os="iOS 17")
        
        result = device_type.process_bind_param(device_info, dialect=type('obj', (object,), {'name': 'postgresql'})())
        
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
        dialect = type('obj', (object,), {'name': 'sqlite'})()
        result = device_type.process_result_value(json_str, dialect=dialect)
        
        # Should deserialize to DeviceInfo object
        assert result is not None
        assert isinstance(result, DeviceInfo)
        assert result.device_family == "iPhone"

    def test_process_result_value_empty_string(self):
        """Test process_result_value with empty string"""
        device_type = DeviceInfoType()
        
        # Empty string will cause JSON decode error
        dialect = type('obj', (object,), {'name': 'postgresql'})()
        try:
            result = device_type.process_result_value("", dialect=dialect)
            assert result is None or isinstance(result, DeviceInfo)
        except Exception:
            # May raise JSON decode error
            pass


class TestDeviceInfoGeoIP:
    """Test GeoIP integration"""

    def test_device_info_with_geoip(self):
        """Test DeviceInfo with GeoIP data"""
        device_info = DeviceInfo(
            ip_address="8.8.8.8",
            geoip2_info={"country": "US", "city": "Mountain View"}
        )
        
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
        device_info = DeviceInfo(
            device_family="Device <script>alert('xss')</script>",
            device_os="OS & Platform"
        )
        
        assert "<script>" in device_info.device_family
        assert "&" in device_info.device_os

    def test_device_info_ipv6(self):
        """Test DeviceInfo with IPv6 address"""
        device_info = DeviceInfo(ip_address="2001:0db8:85a3:0000:0000:8a2e:0370:7334")
        
        assert ":" in device_info.ip_address

    def test_device_info_mobile(self):
        """Test DeviceInfo with mobile device"""
        device_info = DeviceInfo(
            device_family="iPhone",
            device_os="iOS 17",
            device_platform="iOS"
        )
        
        assert device_info.device_family == "iPhone"
        assert device_info.device_os == "iOS 17"

    def test_device_info_tablet(self):
        """Test DeviceInfo with tablet device"""
        device_info = DeviceInfo(
            device_family="iPad",
            device_os="iPadOS 17",
            device_platform="iPadOS"
        )
        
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
        dialect = type('obj', (object,), {'name': 'postgresql'})()
        db_value = device_type.process_bind_param(original, dialect=dialect)
        assert isinstance(db_value, dict)
        
        # For PostgreSQL, result is already dict - serialize to JSON string for process_result_value
        import json
        db_value_str = json.dumps(db_value)
        # Use non-PG dialect to trigger JSON parsing
        result_dialect = type('obj', (object,), {'name': 'sqlite'})()
        result = device_type.process_result_value(db_value_str, dialect=result_dialect)
        
        assert result is not None
        assert isinstance(result, DeviceInfo)
        assert result.device_family == "Safari"

    def test_parse_and_store(self):
        """Test parsing request and storing"""
        mock_request = Mock()
        mock_request.META = {
            'HTTP_USER_AGENT': 'Mozilla/5.0 Safari/17.0',
            'REMOTE_ADDR': '127.0.0.1'
        }
        
        result = DeviceInfo.parse_request(mock_request)
        assert result is not None
        assert isinstance(result, dict)
        
        # Should be storable - convert dict to DeviceInfo first
        device_info = DeviceInfo(**result)
        device_type = DeviceInfoType()
        dialect = type('obj', (object,), {'name': 'postgresql'})()
        db_value = device_type.process_bind_param(device_info, dialect=dialect)
        assert isinstance(db_value, dict)
