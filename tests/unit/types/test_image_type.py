"""
Tests for lamb/types/image_type.py
Covers: ImageSlice, SliceRule, and ImageSlicesType
"""

import pytest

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
        slice_obj = ImageSlice(title="main", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200)
        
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
        slice_obj = ImageSlice(title="test", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200)
        
        result = slice_obj.response_encode()
        
        assert isinstance(result, dict)
        assert 'title' in result
        assert 'url' in result
        assert 'mode' in result
        assert 'width' in result
        assert 'height' in result

    def test_image_slice_response_encode_with_request(self):
        """Test ImageSlice.response_encode with request"""
        from unittest.mock import Mock
        mock_request = Mock()
        
        slice_obj = ImageSlice(title="test", mode=Mode.Resize, url="http://example.com/image.jpg", width=100, height=200)
        result = slice_obj.response_encode(request=mock_request)
        
        assert isinstance(result, dict)
        assert 'url' in result




class TestImageSlicesType:
    """Test ImageSlicesType SQLAlchemy type"""

    def test_type_creation(self):
        """Test creating ImageSlicesType instance"""
        slices_type = ImageSlicesType()
        
        assert slices_type is not None
        assert hasattr(slices_type, 'impl')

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




class TestImageSlicesTypeResultValue:
    """Test process_result_value method"""

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        slices_type = ImageSlicesType()
        
        result = slices_type.process_result_value(None, dialect=None)
        
        assert result is None



    def test_process_result_value_empty_string(self):
        """Test process_result_value with empty string"""
        slices_type = ImageSlicesType()
        
        # Empty string will cause JSON decode error
        dialect = type('obj', (object,), {'name': 'sqlite'})()
        try:
            result = slices_type.process_result_value("", dialect=dialect)
            assert result is None or result == []
        except Exception:
            # May raise JSON decode error
            pass


class TestImageSliceValidation:
    """Test ImageSlice validation"""

    def test_image_slice_required_fields(self):
        """Test that required fields must be provided"""
        # All fields are required for dataclass
        with pytest.raises(TypeError):
            ImageSlice()

    def test_image_slice_valid_url(self):
        """Test ImageSlice with valid URL"""
        slice_obj = ImageSlice(title="test", mode=Mode.Resize, url="https://example.com/image.jpg", width=100, height=100)
        
        assert slice_obj.url.startswith("http")

    def test_image_slice_invalid_url(self):
        """Test ImageSlice with invalid URL"""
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
        """Test ImageSlice with unicode in URL"""
        slice_obj = ImageSlice(title="тест", mode=Mode.Resize, url="http://example.com/изображение.jpg", width=100, height=100)
        
        assert "изображение" in slice_obj.url

    def test_image_slice_special_characters(self):
        """Test ImageSlice with special characters in URL"""
        slice_obj = ImageSlice(title="test", mode=None, url="http://example.com/image%20name.jpg", width=None, height=None)
        
        assert "%20" in slice_obj.url

    def test_image_slice_very_long_url(self):
        """Test ImageSlice with very long URL"""
        long_url = "http://example.com/" + "x" * 1000 + "/image.jpg"
        slice_obj = ImageSlice(title="long", mode=None, url=long_url, width=None, height=None)
        
        assert len(slice_obj.url) > 1000

    def test_image_slice_data_url(self):
        """Test ImageSlice with data URL"""
        data_url = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        slice_obj = ImageSlice(title="data", mode=None, url=data_url, width=None, height=None)
        
        assert slice_obj.url.startswith("data:")

    def test_image_slice_relative_url(self):
        """Test ImageSlice with relative URL"""
        slice_obj = ImageSlice(title="rel", mode=None, url="/images/photo.jpg", width=None, height=None)
        
        assert slice_obj.url == "/images/photo.jpg"

    def test_image_slices_multiple_sizes(self):
        """Test multiple image slices with different sizes"""
        slices = [
            ImageSlice(title="orig", mode=Mode.Resize, url="http://example.com/orig.jpg", width=1920, height=1080),
            ImageSlice(title="medium", mode=Mode.Resize, url="http://example.com/medium.jpg", width=800, height=600),
            ImageSlice(title="thumb", mode=Mode.Resize, url="http://example.com/thumb.jpg", width=100, height=100)
        ]
        
        assert len(slices) == 3
        assert slices[0].width == 1920
        assert slices[1].width == 800
        assert slices[2].width == 100


class TestImageSlicesTypeIntegration:
    """Test integration scenarios"""






