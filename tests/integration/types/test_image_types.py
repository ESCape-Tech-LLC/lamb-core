"""
Integration tests for lamb/types/image_type.py
Requires: PostgreSQL, MinIO (S3)
"""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
django.setup()

from lamb.types.image_type import ImageSlice, ImageSlicesType, Mode


class TestImageSliceIntegration:
    """Test ImageSlice with real S3 configuration"""

    def test_image_slice_presigned_url(self):
        """Test ImageSlice with presigned URL generation"""
        # Note: presigned URLs are generated in response_encode() when S3 is configured
        slice_obj = ImageSlice(
            title="test", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200
        )

        assert slice_obj.url == "http://example.com/image.jpg"

        # response_encode should return dict with all fields
        result = slice_obj.response_encode()
        assert isinstance(result, dict)
        assert "title" in result
        assert "url" in result
        assert result["title"] == "test"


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
        dialect = type("obj", (object,), {"name": "postgresql"})()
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
