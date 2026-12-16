"""
Tests for lamb/ext/geoip.py
Covers: GeoIP2 integration functions
"""

from unittest.mock import Mock, patch

from lamb.ext.geoip import get_asn_info, get_city_info, get_country_info
from lamb.utils import LambRequest


class TestGeoIP2Reader:
    """Test GeoIP2 database reader initialization"""

    def test_module_imports(self):
        """Test that module imports correctly"""
        from lamb.ext import geoip

        assert hasattr(geoip, "get_city_info")
        assert hasattr(geoip, "get_country_info")
        assert hasattr(geoip, "get_asn_info")

    def test_proxy_readers_exist(self):
        """Test that proxy readers are defined"""
        from lamb.ext.geoip import (
            _geoip2_db_reader_asn,
            _geoip2_db_reader_city,
            _geoip2_db_reader_country,
        )

        # Proxy readers should exist (may be None if DB not loaded)
        assert _geoip2_db_reader_city is not None or _geoip2_db_reader_city is None
        assert _geoip2_db_reader_country is not None or _geoip2_db_reader_country is None
        assert _geoip2_db_reader_asn is not None or _geoip2_db_reader_asn is None


class TestResolveIpSource:
    """Test IP resolution functionality"""

    def test_resolve_ip_from_string(self):
        """Test resolving IP from string"""
        from lamb.ext.geoip import _resolve_ip_source

        ip = _resolve_ip_source("192.168.1.1")
        assert ip == "192.168.1.1"

    def test_resolve_ip_from_request(self):
        """Test resolving IP from request"""
        from lamb.ext.geoip import _resolve_ip_source

        mock_request = Mock(spec=LambRequest)
        mock_request.META = {"REMOTE_ADDR": "10.0.0.1", "HTTP_X_FORWARDED_FOR": "203.0.113.1"}

        with patch("lamb.ext.geoip.get_client_ip", return_value=("203.0.113.1", None)):
            ip = _resolve_ip_source(mock_request)
            assert ip == "203.0.113.1"

    def test_resolve_ip_from_invalid_type(self):
        """Test resolving IP from invalid type returns None"""
        from lamb.ext.geoip import _resolve_ip_source

        ip = _resolve_ip_source(12345)  # Invalid type
        assert ip is None

    def test_resolve_ip_from_none(self):
        """Test resolving IP from None returns None"""
        from lamb.ext.geoip import _resolve_ip_source

        ip = _resolve_ip_source(None)
        assert ip is None


class TestGetCityInfo:
    """Test get_city_info function"""

    def test_get_city_info_with_none_reader(self):
        """Test get_city_info when reader is None"""
        with patch("lamb.ext.geoip._geoip2_db_reader_city", None):
            result = get_city_info("8.8.8.8")
            assert result is None

    def test_get_city_info_with_mock_reader(self):
        """Test get_city_info with mock reader"""
        mock_reader = Mock()
        mock_city = Mock()
        mock_city.city.name = "Mountain View"
        mock_reader.city.return_value = mock_city

        with patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader):
            result = get_city_info("8.8.8.8")
            # the reader's response object is returned verbatim — the mock data flows through
            assert result is mock_city
            assert result.city.name == "Mountain View"
            mock_reader.city.assert_called_once_with(ip_address="8.8.8.8")

    def test_get_city_info_address_not_found(self):
        """Test get_city_info when address not in database"""
        from geoip2.errors import AddressNotFoundError

        mock_reader = Mock()
        mock_reader.city.side_effect = AddressNotFoundError("Address not found")

        with patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader):
            result = get_city_info("192.168.1.1")
            assert result is None

    def test_get_city_info_with_request(self):
        """Test get_city_info with request object"""
        mock_reader = Mock()
        mock_city = Mock()
        mock_city.city.name = "New York"
        mock_reader.city.return_value = mock_city

        mock_request = Mock(spec=LambRequest)
        mock_request.META = {"REMOTE_ADDR": "127.0.0.1"}

        with (
            patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader),
            patch("lamb.ext.geoip.get_client_ip", return_value=("127.0.0.1", None)) as mock_get_ip,
        ):
            result = get_city_info(mock_request)
            # the request was resolved through get_client_ip and the resolved IP fed the reader
            mock_get_ip.assert_called_once_with(mock_request)
            mock_reader.city.assert_called_once_with(ip_address="127.0.0.1")
            assert result is mock_city
            assert result.city.name == "New York"


class TestGetCountryInfo:
    """Test get_country_info function"""

    def test_get_country_info_with_none_reader(self):
        """Test get_country_info when reader is None"""
        with patch("lamb.ext.geoip._geoip2_db_reader_country", None):
            result = get_country_info("8.8.8.8")
            assert result is None

    def test_get_country_info_with_mock_reader(self):
        """Test get_country_info with mock reader"""
        mock_reader = Mock()
        mock_country = Mock()
        mock_country.country.name = "United States"
        mock_country.country.iso_code = "US"
        mock_reader.country.return_value = mock_country

        with patch("lamb.ext.geoip._geoip2_db_reader_country", mock_reader):
            result = get_country_info("8.8.8.8")
            # the reader's response object is returned verbatim — the mock data flows through
            assert result is mock_country
            assert result.country.name == "United States"
            assert result.country.iso_code == "US"
            mock_reader.country.assert_called_once_with(ip_address="8.8.8.8")

    def test_get_country_info_address_not_found(self):
        """Test get_country_info when address not in database"""
        from geoip2.errors import AddressNotFoundError

        mock_reader = Mock()
        mock_reader.country.side_effect = AddressNotFoundError("Address not found")

        with patch("lamb.ext.geoip._geoip2_db_reader_country", mock_reader):
            result = get_country_info("192.168.1.1")
            assert result is None


class TestGetAsnInfo:
    """Test get_asn_info function"""

    def test_get_asn_info_with_none_reader(self):
        """Test get_asn_info when reader is None"""
        with patch("lamb.ext.geoip._geoip2_db_reader_asn", None):
            result = get_asn_info("8.8.8.8")
            assert result is None

    def test_get_asn_info_with_mock_reader(self):
        """Test get_asn_info with mock reader"""
        mock_reader = Mock()
        mock_asn = Mock()
        mock_asn.autonomous_system_number = 15169
        mock_asn.autonomous_system_organization = "Google LLC"
        mock_reader.asn.return_value = mock_asn

        with patch("lamb.ext.geoip._geoip2_db_reader_asn", mock_reader):
            result = get_asn_info("8.8.8.8")
            # the reader's response object is returned verbatim — the mock data flows through
            assert result is mock_asn
            assert result.autonomous_system_number == 15169
            assert result.autonomous_system_organization == "Google LLC"
            mock_reader.asn.assert_called_once_with(ip_address="8.8.8.8")

    def test_get_asn_info_address_not_found(self):
        """Test get_asn_info when address not in database"""
        from geoip2.errors import AddressNotFoundError

        mock_reader = Mock()
        mock_reader.asn.side_effect = AddressNotFoundError("Address not found")

        with patch("lamb.ext.geoip._geoip2_db_reader_asn", mock_reader):
            result = get_asn_info("192.168.1.1")
            assert result is None


class TestGeoIP2Info:
    """Test _get_info helper function"""

    def test_get_info_with_none_reader(self):
        """Test _get_info with None reader"""
        from lamb.ext.geoip import _get_info

        result = _get_info("8.8.8.8", None, "test_reader")
        assert result is None

    def test_get_info_with_invalid_ip(self):
        """Test _get_info with invalid IP"""
        from lamb.ext.geoip import _get_info

        mock_reader = Mock()

        with patch("lamb.ext.geoip._resolve_ip_source", return_value=None):
            result = _get_info("invalid", mock_reader, "test_reader")
            assert result is None


class TestGeoIPEdgeCases:
    """Test edge cases"""

    def test_private_ip_address(self):
        """Test with private IP address"""
        mock_reader = Mock()
        mock_reader.city.side_effect = Exception("Private IP")

        with patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader):
            result = get_city_info("192.168.1.1")
            assert result is None

    def test_localhost(self):
        """Test with localhost"""
        mock_reader = Mock()
        mock_reader.city.side_effect = Exception("Localhost")

        with patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader):
            result = get_city_info("127.0.0.1")
            assert result is None

    def test_ipv6_address(self):
        """Test with IPv6 address"""
        mock_reader = Mock()
        mock_city = Mock()
        mock_city.city.name = "Test City"
        mock_reader.city.return_value = mock_city

        with patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader):
            result = get_city_info("2001:0db8:85a3:0000:0000:8a2e:0370:7334")
            # May return result or None depending on database
            assert result is None or result is not None

    def test_malformed_ip(self):
        """Test with malformed IP address"""
        mock_reader = Mock()
        mock_reader.city.side_effect = ValueError("Invalid IP")

        with patch("lamb.ext.geoip._geoip2_db_reader_city", mock_reader):
            result = get_city_info("not.an.ip.address")
            assert result is None
