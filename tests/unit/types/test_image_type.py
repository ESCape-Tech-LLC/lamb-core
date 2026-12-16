"""
Tests for lamb/types/image_type.py
Covers: ImageSlice, SliceRule, and ImageSlicesType
"""

import json

import pytest
import sqlalchemy as sa

from lamb.json.encoder import JsonEncoder
from lamb.types.image_type import ImageSlice, ImageSlicesType, Mode, SliceRule


class TestSliceRule:
    """Test SliceRule class"""

    def test_slice_rule_creation(self):
        """Test creating SliceRule with required fields"""
        rule = SliceRule(title="thumbnail", side=100, mode=Mode.Resize, suffix="_thumb")

        assert rule.title == "thumbnail"
        assert rule.side == 100
        assert rule.mode == Mode.Resize
        assert rule.suffix == "_thumb"

    def test_slice_rule_with_crop_mode(self):
        """Test creating SliceRule with crop mode"""
        rule = SliceRule(title="crop", side=200, mode=Mode.Crop, suffix="_crop")

        assert rule.title == "crop"
        assert rule.side == 200
        assert rule.mode == Mode.Crop
        assert rule.suffix == "_crop"

    def test_slice_rule_default_mode(self):
        """Test SliceRule with NoAction mode"""
        rule = SliceRule(title="original", side=0, mode=Mode.NoAction, suffix="")

        assert rule.title == "original"
        assert rule.side == 0
        assert rule.mode == Mode.NoAction

    def test_slice_rule_equality(self):
        """Test SliceRule equality"""
        rule1 = SliceRule(title="test", side=100, mode=Mode.Resize, suffix="_t")
        rule2 = SliceRule(title="test", side=100, mode=Mode.Resize, suffix="_t")

        assert rule1 == rule2

    def test_slice_rule_inequality(self):
        """Test SliceRule inequality"""
        rule1 = SliceRule(title="test", side=100, mode=Mode.Resize, suffix="_t")
        rule2 = SliceRule(title="test", side=150, mode=Mode.Resize, suffix="_t")

        assert rule1 != rule2


class TestImageSlice:
    """Test ImageSlice class"""

    def test_image_slice_creation(self):
        """Test creating ImageSlice with required fields"""
        slice_obj = ImageSlice(
            title="main", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200
        )

        assert slice_obj.title == "main"
        assert slice_obj.mode == Mode.Resize
        assert slice_obj.url == "http://example.com/image.jpg"
        assert slice_obj.width == 100
        assert slice_obj.height == 200

    def test_image_slice_minimal(self):
        """Test creating ImageSlice with minimal fields"""
        slice_obj = ImageSlice(title="img", mode=None, url="http://example.com/image.jpg", width=None, height=None)

        assert slice_obj.title == "img"
        assert slice_obj.mode is None
        assert slice_obj.url == "http://example.com/image.jpg"
        assert slice_obj.width is None
        assert slice_obj.height is None

    def test_image_slice_response_encode(self):
        """Test ImageSlice.response_encode"""
        slice_obj = ImageSlice(
            title="test", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200
        )

        result = slice_obj.response_encode()

        assert isinstance(result, dict)
        assert "title" in result
        assert "url" in result
        assert "mode" in result
        assert "width" in result
        assert "height" in result

    def test_image_slice_response_encode_with_request(self):
        """Test ImageSlice.response_encode with request"""
        from unittest.mock import Mock

        mock_request = Mock()

        slice_obj = ImageSlice(
            title="test", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200
        )
        result = slice_obj.response_encode(request=mock_request)

        assert isinstance(result, dict)
        assert "url" in result


class TestImageSlicesType:
    """Test ImageSlicesType SQLAlchemy type"""

    def test_type_creation(self):
        """Test creating ImageSlicesType instance — impl/python_type and injected defaults"""
        slices_type = ImageSlicesType()

        # VARCHAR column type, list python type, and the default encoder/slice classes
        assert isinstance(slices_type.impl, sa.VARCHAR)
        assert slices_type.python_type is list
        assert slices_type._encoder_class is JsonEncoder
        assert slices_type._slice_class is ImageSlice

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


class TestImageSlicesTypeResultValue:
    """Test process_result_value method"""

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        slices_type = ImageSlicesType()

        result = slices_type.process_result_value(None, dialect=None)

        assert result is None

    def test_process_result_value_empty_string(self):
        """Test process_result_value with empty string — malformed JSON propagates unwrapped"""
        slices_type = ImageSlicesType()

        dialect = type("obj", (object,), {"name": "sqlite"})()
        # non-postgresql path calls json.loads("") — the JSONDecodeError is NOT wrapped into ServerError
        with pytest.raises(json.JSONDecodeError):
            slices_type.process_result_value("", dialect=dialect)


class TestImageSliceValidation:
    """Test ImageSlice validation"""

    def test_image_slice_required_fields(self):
        """Test that required fields must be provided"""
        # All fields are required for dataclass
        with pytest.raises(TypeError):
            ImageSlice()

    def test_image_slice_invalid_url(self):
        """Test ImageSlice with invalid URL — no URL validation is performed"""
        # ImageSlice doesn't validate URL format
        slice_obj = ImageSlice(title="test", mode=None, url="not_a_url", width=None, height=None)

        assert slice_obj.url == "not_a_url"


class TestImageSlicesTypeDialects:
    """Test ImageSlicesType with different SQL dialects"""

    def test_compare_values(self):
        """Test compare_values method"""
        slices_type = ImageSlicesType()

        slices1 = [ImageSlice(title="img", mode=Mode.Resize, url="http://example.com/1.jpg", width=100, height=100)]
        slices2 = [ImageSlice(title="img", mode=Mode.Resize, url="http://example.com/1.jpg", width=100, height=100)]
        slices3 = [ImageSlice(title="img", mode=Mode.Resize, url="http://example.com/2.jpg", width=100, height=100)]

        assert slices_type.compare_values(slices1, slices2) is True
        assert slices_type.compare_values(slices1, slices3) is False


class TestImageSliceEdgeCases:
    """Test edge cases"""

    def test_image_slice_unicode_url(self):
        """Test ImageSlice with unicode in URL — stored verbatim, no escaping or normalization"""
        url = "http://example.com/изображение.jpg"
        slice_obj = ImageSlice(title="тест", mode=Mode.Resize, url=url, width=100, height=100)

        assert slice_obj.url == url

    def test_image_slice_special_characters(self):
        """Test ImageSlice with special characters in URL — stored verbatim, %20 is not decoded"""
        url = "http://example.com/image%20name.jpg"
        slice_obj = ImageSlice(title="test", mode=None, url=url, width=None, height=None)

        assert slice_obj.url == url

    def test_image_slice_very_long_url(self):
        """Test ImageSlice with very long URL — stored verbatim, not truncated"""
        long_url = "http://example.com/" + "x" * 1000 + "/image.jpg"
        slice_obj = ImageSlice(title="long", mode=None, url=long_url, width=None, height=None)

        assert slice_obj.url == long_url

    def test_image_slice_data_url(self):
        """Test ImageSlice with data URL — stored verbatim"""
        data_url = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        slice_obj = ImageSlice(title="data", mode=None, url=data_url, width=None, height=None)

        assert slice_obj.url == data_url

    def test_image_slice_relative_url(self):
        """Test ImageSlice with relative URL — not normalized to absolute"""
        url = "/images/photo.jpg"
        slice_obj = ImageSlice(title="rel", mode=None, url=url, width=None, height=None)

        assert slice_obj.url == url


class TestImageSlicesTypeIntegration:
    """Test integration scenarios"""
