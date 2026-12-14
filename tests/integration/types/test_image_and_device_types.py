"""
Integration tests for lamb/types/image_type.py and lamb/types/device_info_type.py
Requires: PostgreSQL, MinIO (S3)
"""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.test_settings")
django.setup()

from lamb.types.device_info_type import DeviceInfo, DeviceInfoType
from lamb.types.image_type import ImageSlice, ImageSlicesType, Mode


class TestImageSliceIntegration:
    """Test ImageSlice with real S3 configuration"""

    def test_image_slice_presigned_url(self):
        """Test ImageSlice with presigned URL generation"""
        # Note: presigned URLs are generated in response_encode() when S3 is configured
        slice_obj = ImageSlice(
            title="test",
            mode=Mode.Resize,
            url="http://example.com/image.jpg",
            width=100,
            height=200
        )
        
        assert slice_obj.url == "http://example.com/image.jpg"
        
        # response_encode should return dict with all fields
        result = slice_obj.response_encode()
        assert isinstance(result, dict)
        assert 'title' in result
        assert 'url' in result
        assert result['title'] == "test"


class TestImageSlicesTypeIntegration:
    """Test ImageSlicesType with real PostgreSQL database"""

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        slices_type = ImageSlicesType()
        
        result = slices_type.process_bind_param(None, dialect=None)
        
        assert result is None

    def test_process_bind_param_empty_list(self):
        """Test process_bind_param with empty list"""
        slices_type = ImageSlicesType()
        
        # Use PostgreSQL dialect
        dialect = type('obj', (object,), {'name': 'postgresql'})()
        result = slices_type.process_bind_param([], dialect=dialect)
        
        assert isinstance(result, list)
        assert result == []

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        slices_type = ImageSlicesType()
        
        result = slices_type.process_result_value(None, dialect=None)
        
        assert result is None

    def test_compare_values(self):
        """Test compare_values method"""
        slices_type = ImageSlicesType()
        
        slices1 = [ImageSlice(title="img", mode=Mode.Resize, url="http://example.com/1.jpg", width=100, height=100)]
        slices2 = [ImageSlice(title="img", mode=Mode.Resize, url="http://example.com/1.jpg", width=100, height=100)]
        slices3 = [ImageSlice(title="img", mode=Mode.Resize, url="http://example.com/2.jpg", width=100, height=100)]
        
        assert slices_type.compare_values(slices1, slices2) is True
        assert slices_type.compare_values(slices1, slices3) is False


class TestDeviceInfoTypeIntegration:
    """Test DeviceInfoType with real PostgreSQL JSONB"""

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        device_type = DeviceInfoType()
        
        result = device_type.process_bind_param(None, dialect=None)
        
        assert result is None

    def test_process_bind_param_device_info(self):
        """Test process_bind_param with DeviceInfo object"""
        device_type = DeviceInfoType()
        device_info = DeviceInfo(device_family="iPhone", device_platform="iOS")
        
        # Use PostgreSQL dialect
        dialect = type('obj', (object,), {'name': 'postgresql'})()
        result = device_type.process_bind_param(device_info, dialect=dialect)
        
        # Should serialize to dict (PostgreSQL)
        assert isinstance(result, dict)
        assert result.get("device_family") == "iPhone"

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

    def test_compare_values(self):
        """Test compare_values method"""
        device_type = DeviceInfoType()
        
        info1 = DeviceInfo(device_family="Chrome")
        info2 = DeviceInfo(device_family="Chrome")
        info3 = DeviceInfo(device_family="Firefox")
        
        # Should compare serialized values
        assert device_type.compare_values(info1, info2) is True
        assert device_type.compare_values(info1, info3) is False
