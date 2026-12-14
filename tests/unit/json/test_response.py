"""
Tests for lamb/json/response.py
Covers: JsonResponse class with different JSON engines
"""

import pytest

from lamb.json.encoder import JsonEncoder
from lamb.json.response import JsonResponse


class TestJsonResponseBasic:
    """Test basic JsonResponse functionality"""

    def test_init_with_dict_data(self):
        """Test initialization with dictionary data"""
        data = {"key": "value", "number": 42}
        response = JsonResponse(data)
        
        assert response.status_code == 200
        assert "application/json" in response["Content-Type"]
        assert b'"key"' in response.content
        assert b'"value"' in response.content

    def test_init_with_list_data(self):
        """Test initialization with list data"""
        data = [1, 2, 3, "test"]
        response = JsonResponse(data)
        
        assert response.status_code == 200
        assert b'[1, 2, 3, "test"]' in response.content or b'[1,2,3,"test"]' in response.content

    def test_init_with_none_data(self):
        """Test initialization with None data"""
        response = JsonResponse(None)
        
        assert response.status_code == 200
        # None should be encoded as null or empty
        assert response.content is not None

    def test_init_with_custom_status(self):
        """Test initialization with custom status code"""
        data = {"error": "not found"}
        response = JsonResponse(data, status=404)
        
        assert response.status_code == 404



    def test_init_with_request(self):
        """Test initialization with request object"""
        from unittest.mock import Mock
        mock_request = Mock()
        
        data = {"key": "value"}
        response = JsonResponse(data, request=mock_request)
        
        assert response.status_code == 200


class TestJsonResponseEncodeObject:
    """Test static encode_object method"""

    def test_encode_object_dict(self):
        """Test encode_object with dictionary"""
        data = {"key": "value", "nested": {"inner": "data"}}
        result = JsonResponse.encode_object(data)
        
        assert isinstance(result, str)
        assert '"key"' in result
        assert '"value"' in result

    def test_encode_object_with_callback(self):
        """Test encode_object with callback"""
        def callback(obj, result, request):
            if isinstance(result, str):
                result = result.replace("}", ', "processed": true}')
            return result
        
        data = {"key": "value"}
        result = JsonResponse.encode_object(data, callback=callback)
        
        assert isinstance(result, str)

    def test_encode_object_with_request(self):
        """Test encode_object with request"""
        from unittest.mock import Mock
        mock_request = Mock()
        
        data = {"key": "value"}
        result = JsonResponse.encode_object(data, request=mock_request)
        
        assert isinstance(result, str)

    def test_encode_object_custom_encoder(self):
        """Test encode_object with custom encoder kwargs"""
        data = {"key": "value"}
        result = JsonResponse.encode_object(data, indent=2)
        
        assert isinstance(result, str)
        # Note: depends on JSON engine (json/ujson/orjson)
        assert len(result) > 0


class TestJsonResponseContentTypes:
    """Test content type handling"""

    def test_content_type_charset(self):
        """Test that content type includes charset"""
        response = JsonResponse({"test": "data"})
        
        content_type = response["Content-Type"]
        assert "application/json" in content_type
        assert "charset" in content_type.lower()

    def test_content_type_exact(self):
        """Test exact content type value"""
        response = JsonResponse({"test": "data"})
        
        # Should match the constant _JSON_CONTENT_TYPE
        assert response["Content-Type"] == "application/json; charset=utf8"


class TestJsonResponseEdgeCases:
    """Test edge cases"""

    def test_empty_dict(self):
        """Test with empty dictionary"""
        response = JsonResponse({})
        
        assert response.status_code == 200
        assert b'{}' in response.content

    def test_empty_list(self):
        """Test with empty list"""
        response = JsonResponse([])
        
        assert response.status_code == 200
        assert b'[]' in response.content

    def test_unicode_content(self):
        """Test with unicode characters"""
        data = {"message": "Привет мир", "emoji": "🚀"}
        response = JsonResponse(data)
        
        assert response.status_code == 200
        # Unicode should be preserved (ensure_ascii=False)
        assert "Привет" in response.content.decode('utf-8') or "\\u041f" in response.content.decode('utf-8')

    def test_large_data(self):
        """Test with large data structure"""
        data = {"items": [{"id": i, "value": f"item_{i}"} for i in range(1000)]}
        response = JsonResponse(data)
        
        assert response.status_code == 200
        assert len(response.content) > 0


class TestJsonResponseLambError:
    """Test _lamb_error attribute"""

    def test_lamb_error_attribute_exists(self):
        """Test that _lamb_error attribute exists"""
        response = JsonResponse({"test": "data"})
        
        assert hasattr(response, '_lamb_error')
        assert response._lamb_error is None

    def test_lamb_error_can_be_set(self):
        """Test that _lamb_error can be set"""
        from lamb.exc import ApiError
        
        response = JsonResponse({"test": "data"})
        error = ApiError("test error")
        response._lamb_error = error
        
        assert response._lamb_error == error


class TestJsonResponseEngines:
    """Test different JSON engine fallbacks"""

    def test_default_engine(self):
        """Test default engine selection"""
        # This tests that the lazy proxy works
        from lamb.json.response import _JSON_DUMP_IMPL
        
        data = {"test": "data"}
        encoder = JsonEncoder()
        result = _JSON_DUMP_IMPL(data, encoder, None)
        
        assert isinstance(result, str)
        assert '"test"' in result

    def test_encoder_class_proxy(self):
        """Test encoder class lazy proxy"""
        from lamb.json.response import _JSON_ENCODER_CLASS
        
        encoder = _JSON_ENCODER_CLASS
        assert encoder is not None
