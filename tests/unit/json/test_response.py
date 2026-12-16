"""
Tests for lamb/json/response.py
Covers: JsonResponse class with different JSON engines
"""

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
        """Test initialization with None data — encoding is skipped entirely"""
        response = JsonResponse(None)

        assert response.status_code == 200
        # __init__ guards with `if data is not None:` — content is never set, stays Django empty bytes
        assert response.content == b""

    def test_init_with_custom_status(self):
        """Test initialization with custom status code"""
        data = {"error": "not found"}
        response = JsonResponse(data, status=404)

        assert response.status_code == 404

    def test_init_with_request(self):
        """Test that request is threaded through the encoder and reaches response_encode"""
        from unittest.mock import Mock

        mock_request = Mock(name="mock-request")

        class _Conform:
            def response_attributes(self):
                return None

            def response_encode(self, request=None):
                return {"saw_request": request is mock_request}

        response = JsonResponse({"obj": _Conform()}, request=mock_request)

        # the conform object received the very request instance passed to the response
        assert response.content == b'{"obj": {"saw_request": true}}'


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
        """Test encode_object with callback — invoked with (obj, transformed_result, request) via default()"""
        import datetime
        from unittest.mock import Mock

        received = []

        def callback(obj, result, request):
            received.append((obj, result, request))
            return "processed"

        mock_request = Mock(name="mock-request")
        ts = datetime.datetime(2026, 12, 16, 12, 0, 0)

        result = JsonResponse.encode_object({"ts": ts}, callback=callback, request=mock_request)

        # callback fired exactly once for the non-serializable datetime, with the raw object,
        # the pre-callback transformed result (int seconds) and the request instance
        assert len(received) == 1
        obj_arg, transformed_arg, request_arg = received[0]
        assert obj_arg is ts
        assert isinstance(transformed_arg, int)
        assert request_arg is mock_request
        # the callback's return value replaced the transformed result in the output
        assert result == '{"ts": "processed"}'

    def test_encode_object_with_request(self):
        """Test encode_object with request — request reaches response_encode of conform objects"""
        from unittest.mock import Mock

        mock_request = Mock(name="mock-request")

        class _Conform:
            def response_attributes(self):
                return None

            def response_encode(self, request=None):
                return {"echo": request is mock_request}

        result = JsonResponse.encode_object({"obj": _Conform()}, request=mock_request)

        assert result == '{"obj": {"echo": true}}'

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
        assert b"{}" in response.content

    def test_empty_list(self):
        """Test with empty list"""
        response = JsonResponse([])

        assert response.status_code == 200
        assert b"[]" in response.content

    def test_unicode_content(self):
        """Test with unicode characters"""
        data = {"message": "Привет мир", "emoji": "🚀"}
        response = JsonResponse(data)

        assert response.status_code == 200
        # engines serialize with ensure_ascii=False — raw UTF-8 characters, no \uXXXX escapes
        assert response.content == '{"message": "Привет мир", "emoji": "🚀"}'.encode()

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

        assert hasattr(response, "_lamb_error")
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
        """Test encoder class lazy proxy resolves to the configured JsonEncoder class"""
        from lamb.json.response import _JSON_ENCODER_CLASS

        # resolve the proxy by instantiating it — the factory import must have happened
        encoder = _JSON_ENCODER_CLASS(callback=None, request=None)

        assert isinstance(encoder, JsonEncoder)
        assert encoder.callback is None
        assert encoder.request is None
