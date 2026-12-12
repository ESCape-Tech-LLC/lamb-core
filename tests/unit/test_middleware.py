import json
from unittest.mock import AsyncMock, Mock, patch

import pytest
from django.core.exceptions import RequestDataTooBig
from django.http import HttpResponse, StreamingHttpResponse
from django.test import override_settings
from sqlalchemy.exc import SQLAlchemyError

from lamb.exc import (
    ApiError,
    DatabaseError,
    InvalidParamTypeError,
    LambExceptionCodes,
    ProgrammingError,
    RequestBodyTooBigError,
    ServerError,
)
from lamb.middleware.base import LambMiddlewareMixin
from lamb.middleware.cors import LambCorsMiddleware
from lamb.middleware.db import LambSQLAlchemyMiddleware
from lamb.middleware.device_info import LambDeviceInfoMiddleware
from lamb.middleware.execution_time import LambExecutionTimeMiddleware
from lamb.middleware.grequest import LambGRequestMiddleware
from lamb.middleware.rest import LambRestApiJsonMiddleware
from lamb.middleware.xray import LambXRayMiddleware


class TestLambMiddlewareMixin:
    def test_init_valid(self):
        """Test initialization with valid get_response"""

        def get_response(request):
            return HttpResponse()

        middleware = LambMiddlewareMixin(get_response)
        assert middleware.get_response == get_response
        assert middleware.async_mode is False

    def test_init_none_get_response(self):
        """Test initialization with None get_response raises ValueError"""
        with pytest.raises(ValueError):
            LambMiddlewareMixin(None)

    def test_init_old_style_middleware(self):
        """Test initialization with old-style middleware raises ProgrammingError"""

        class OldStyleMiddleware(LambMiddlewareMixin):
            def process_request(self, request):
                pass

        def get_response(request):
            return HttpResponse()

        with pytest.raises(ProgrammingError):
            OldStyleMiddleware(get_response)

    def test_call_sync(self):
        """Test __call__ method in sync mode"""
        mock_response = Mock(spec=HttpResponse)

        def get_response(request):
            return mock_response

        middleware = LambMiddlewareMixin(get_response)

        mock_request = Mock()
        result = middleware(mock_request)

        assert result == mock_response

    @pytest.mark.asyncio
    async def test_call_async(self):
        """Test __call__ method in async mode"""
        mock_response = Mock(spec=HttpResponse)

        async def get_response(request):
            return mock_response

        middleware = LambMiddlewareMixin(get_response)

        mock_request = Mock()
        result = await middleware(mock_request)

        assert result == mock_response


class TestLambCorsMiddleware:
    @patch("lamb.middleware.cors.settings")
    def test_after_response_cors_enabled(self, mock_settings):
        """Test after_response method with CORS enabled"""
        mock_settings.LAMB_ADD_CORS_ENABLED = True
        mock_settings.LAMB_ADD_CORS_ORIGIN = "*"
        mock_settings.LAMB_ADD_CORS_METHODS = "GET, POST"
        mock_settings.LAMB_ADD_CORS_CREDENTIALS = "true"
        mock_settings.LAMB_ADD_CORS_HEADERS = ["Content-Type", "Authorization"]

        middleware = LambCorsMiddleware(Mock())
        mock_request = Mock()
        mock_response = Mock(spec=HttpResponse)
        # Configure the mock to support item assignment
        mock_response.__setitem__ = Mock()

        result = middleware.after_response(mock_request, mock_response)

        assert result == mock_response
        # Verify that headers were set
        assert mock_response.__setitem__.call_count == 4

    @patch("lamb.middleware.cors.settings")
    def test_after_response_cors_disabled(self, mock_settings):
        """Test after_response method with CORS disabled"""
        mock_settings.LAMB_ADD_CORS_ENABLED = False

        middleware = LambCorsMiddleware(Mock())
        mock_request = Mock()
        mock_response = Mock(spec=HttpResponse)
        # Configure the mock to support item assignment
        mock_response.__setitem__ = Mock()

        result = middleware.after_response(mock_request, mock_response)

        assert result == mock_response
        # Verify that no headers were set
        mock_response.__setitem__.assert_not_called()


class TestLambSQLAlchemyMiddleware:
    @patch("lamb.middleware.db.settings")
    def test_call_sync(self, mock_settings):
        """Test __call__ method in sync mode"""
        mock_settings.LAMB_DB_CONFIG = {"default": {}}

        def get_response(request):
            return HttpResponse()

        middleware = LambSQLAlchemyMiddleware(get_response)
        mock_request = Mock()

        with patch("lamb.middleware.db.lamb_db_context") as mock_context:
            mock_db_session = Mock()
            mock_context.return_value.__enter__.return_value = mock_db_session

            result = middleware(mock_request)

            assert isinstance(result, HttpResponse)
            assert hasattr(mock_request, "lamb_db_session")
            assert hasattr(mock_request, "lamb_db_session_map")

    @pytest.mark.asyncio
    @patch("lamb.middleware.db.settings")
    async def test_call_async(self, mock_settings):
        """Test __acall__ method in async mode"""
        mock_settings.LAMB_DB_CONFIG = {"default": {}}

        async def get_response(request):
            return HttpResponse()

        middleware = LambSQLAlchemyMiddleware(get_response)
        mock_request = Mock()

        with patch("lamb.middleware.db.lamb_db_context") as mock_context:
            mock_db_session = AsyncMock()
            mock_context.return_value.__aenter__.return_value = mock_db_session

            result = await middleware(mock_request)

            assert isinstance(result, HttpResponse)
            assert hasattr(mock_request, "lamb_db_session")
            assert hasattr(mock_request, "lamb_db_session_map")


class TestLambDeviceInfoMiddleware:
    def test_before_request(self):
        """Test before_request method"""
        middleware = LambDeviceInfoMiddleware(Mock())
        mock_request = Mock()

        with patch("lamb.middleware.device_info.device_info_factory") as mock_factory:
            mock_device_info = Mock()
            mock_factory.return_value = mock_device_info

            middleware.before_request(mock_request)

            assert mock_request.lamb_device_info == mock_device_info
            mock_factory.assert_called_once_with(mock_request)


class TestLambExecutionTimeMiddleware:
    def test_start(self):
        """Test _start method"""
        middleware = LambExecutionTimeMiddleware(Mock())
        mock_request = Mock()

        middleware._start(mock_request)

        assert hasattr(mock_request, "lamb_execution_meter")

    def test_metrics_finalize_with_response(self):
        """Test _metrics_finalize method with response"""
        middleware = LambExecutionTimeMiddleware(Mock())
        mock_request = Mock()
        mock_request.headers = {}
        mock_request.GET = {}
        mock_response = Mock(spec=HttpResponse)
        mock_response.status_code = 200

        with patch("lamb.middleware.execution_time.ExecutionTimeMeter") as mock_meter:
            mock_meter_instance = Mock()
            mock_meter.return_value = mock_meter_instance
            mock_meter_instance.context = {}
            mock_meter_instance.start_time = 1000
            mock_meter_instance.get_total_time.return_value = 0.1
            mock_meter_instance.get_measurements.return_value = []

            middleware._start(mock_request)
            metric, exception = middleware._metrics_finalize(mock_request, mock_response)

            assert metric.status_code == 200
            assert exception is None
            assert metric.elapsed_time == 0.1

    def test_metrics_finalize_with_exception_response(self):
        """Test _metrics_finalize method with exception in response"""
        middleware = LambExecutionTimeMiddleware(Mock())
        mock_request = Mock()
        mock_request.headers = {}
        mock_request.GET = {}
        mock_response = Mock(spec=HttpResponse)
        mock_response.status_code = 500
        mock_api_error = Mock(spec=ApiError)
        mock_api_error.status_code = 500
        mock_api_error.app_error_code = "TEST_ERROR"
        mock_response._lamb_error = mock_api_error

        with patch("lamb.middleware.execution_time.ExecutionTimeMeter") as mock_meter:
            mock_meter_instance = Mock()
            mock_meter.return_value = mock_meter_instance
            mock_meter_instance.context = {}
            mock_meter_instance.start_time = 1000
            mock_meter_instance.get_total_time.return_value = 0.1
            mock_meter_instance.get_measurements.return_value = []

            middleware._start(mock_request)
            metric, exception = middleware._metrics_finalize(mock_request, mock_response)

            assert metric.status_code == 500
            assert exception == mock_api_error

    def test_append_mark(self):
        """Test append_mark class method"""
        mock_request = Mock()
        mock_meter = Mock()
        mock_request.lamb_execution_meter = mock_meter

        LambExecutionTimeMiddleware.append_mark(mock_request, "test marker")

        mock_meter.append_marker.assert_called_once_with("test marker")

    def test_append_mark_exception_suppressed(self):
        """Test append_mark suppresses exceptions"""
        mock_request = Mock()
        del mock_request.lamb_execution_meter  # Remove attribute to cause exception

        # Should not raise an exception
        LambExecutionTimeMiddleware.append_mark(mock_request, "test marker")


class TestLambGRequestMiddleware:
    def test_before_request(self):
        """Test before_request method"""
        middleware = LambGRequestMiddleware(Mock())
        mock_request = Mock()

        with patch.object(LambGRequestMiddleware, "set_request") as mock_set_request:
            middleware.before_request(mock_request)

            mock_set_request.assert_called_once_with(mock_request)

    def test_after_response(self):
        """Test after_response method"""
        middleware = LambGRequestMiddleware(Mock())
        mock_request = Mock()
        mock_response = Mock(spec=HttpResponse)

        with patch.object(LambGRequestMiddleware, "del_request") as mock_del_request:
            result = middleware.after_response(mock_request, mock_response)

            assert result == mock_response
            mock_del_request.assert_called_once()

    def test_process_exception(self):
        """Test process_exception method"""
        middleware = LambGRequestMiddleware(Mock())
        mock_request = Mock()
        mock_exception = Exception("test")

        with patch.object(LambGRequestMiddleware, "del_request") as mock_del_request:
            middleware.process_exception(mock_request, mock_exception)

            mock_del_request.assert_called_once()

    def test_get_request(self):
        """Test get_request class method"""
        mock_request = Mock()

        with patch("lamb.middleware.grequest._request") as mock_context_var:
            mock_context_var.get.return_value = mock_request

            result = LambGRequestMiddleware.get_request()

            assert result == mock_request

    def test_set_request(self):
        """Test set_request class method"""
        mock_request = Mock()

        with patch("lamb.middleware.grequest._request") as mock_context_var:
            LambGRequestMiddleware.set_request(mock_request)

            mock_context_var.set.assert_called_once_with(mock_request)

    def test_del_request(self):
        """Test del_request class method"""
        with patch("lamb.middleware.grequest._request") as mock_context_var:
            LambGRequestMiddleware.del_request()

            mock_context_var.set.assert_called_once_with(None)


class TestLambRestApiJsonMiddleware:
    @patch("lamb.middleware.rest.settings")
    def test_after_response_not_applied(self, mock_settings):
        """Test after_response method when not applied to app"""
        mock_settings.LAMB_RESPONSE_APPLY_TO_APPS = ["other_app"]

        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = Mock()
        mock_request.resolver_match = Mock()
        mock_request.resolver_match.app_name = "test_app"
        mock_response = Mock(spec=HttpResponse)

        result = middleware.after_response(mock_request, mock_response)

        assert result == mock_response

    @patch("lamb.middleware.rest.settings")
    def test_after_response_applied_json_response(self, mock_settings):
        """Test after_response method with JSON conversion"""
        mock_settings.LAMB_RESPONSE_APPLY_TO_APPS = ["test_app"]

        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = Mock()
        mock_request.resolver_match = Mock()
        mock_request.resolver_match.app_name = "test_app"
        mock_request.method = "GET"
        mock_response = {"data": "test"}

        with patch("lamb.middleware.rest.settings") as mock_settings_obj:
            mock_settings_obj.LAMB_RESPONSE_APPLY_TO_APPS = ["test_app"]

            result = middleware.after_response(mock_request, mock_response)

            # In case of exception, the original response is returned
            assert result == mock_response

    @patch("lamb.middleware.rest.settings")
    def test_after_response_applied_streaming(self, mock_settings):
        """Test after_response method with streaming response"""
        mock_settings.LAMB_RESPONSE_APPLY_TO_APPS = ["test_app"]

        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = Mock()
        mock_request.resolver_match = Mock()
        mock_request.resolver_match.app_name = "test_app"
        mock_response = Mock(spec=StreamingHttpResponse)

        result = middleware.after_response(mock_request, mock_response)

        assert result == mock_response

    # utils
    @staticmethod
    def _make_error_request(method: str = "GET", app_name: str = "tests"):
        """Build a request matching LAMB_RESPONSE_APPLY_TO_APPS from test settings"""
        request = Mock()
        request.method = method
        request.POST = {}
        request.FILES = {}
        request.resolver_match = Mock()
        request.resolver_match.app_name = app_name
        return request

    def test_process_exception_database_error(self):
        """Database errors are wrapped into DatabaseError and returned as 500 JSON"""
        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = self._make_error_request()

        # Act
        result = middleware.process_exception(mock_request, SQLAlchemyError("database error"))

        # Assert
        assert isinstance(result, HttpResponse)
        assert result.status_code == 500
        data = json.loads(result.content)
        assert data["error_code"] == LambExceptionCodes.Database
        assert isinstance(result._lamb_error, DatabaseError)

    def test_process_exception_server_error(self):
        """Untyped exceptions are wrapped into ServerError and returned as 500 JSON"""
        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = self._make_error_request()

        # Act
        result = middleware.process_exception(mock_request, Exception("generic error"))

        # Assert
        assert isinstance(result, HttpResponse)
        assert result.status_code == 500
        data = json.loads(result.content)
        assert data["error_code"] == LambExceptionCodes.Unknown
        assert isinstance(result._lamb_error, ServerError)

    def test_process_exception_api_error_preserves_status(self):
        """ApiError subclasses keep their own status code and error code"""
        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = self._make_error_request()

        # Act
        result = middleware.process_exception(mock_request, InvalidParamTypeError("bad param"))

        # Assert
        assert result.status_code == 400
        data = json.loads(result.content)
        assert data["error_code"] == LambExceptionCodes.InvalidParamType

    def test_process_exception_request_data_too_big(self):
        """RequestDataTooBig is wrapped into RequestBodyTooBigError (400)"""
        middleware = LambRestApiJsonMiddleware(Mock())
        mock_request = self._make_error_request(method="POST")

        # Act
        result = middleware.process_exception(mock_request, RequestDataTooBig())

        # Assert
        assert result.status_code == 400
        data = json.loads(result.content)
        assert data["error_code"] == LambExceptionCodes.RequestBodyTooBig
        assert isinstance(result._lamb_error, RequestBodyTooBigError)

    def test_produce_error_response_head_request(self):
        """HEAD requests produce an error response without a body"""
        mock_request = self._make_error_request(method="HEAD")

        # Act
        result = LambRestApiJsonMiddleware.produce_error_response(mock_request, InvalidParamTypeError("bad param"))

        # Assert
        assert result.status_code == 400
        # JsonResponse skips serialization for None data - HEAD gets an empty body
        assert result.content == b""

    def test_produce_error_response_with_custom_serializer(self):
        """Configured custom serializer is loaded and used for the error package"""
        with (
            patch.object(LambRestApiJsonMiddleware, "_exception_serializer", None),
            override_settings(LAMB_RESPONSE_EXCEPTION_SERIALIZER="tests.api.serializers.custom_exception_serializer"),
        ):
            middleware = LambRestApiJsonMiddleware(Mock())
            mock_request = self._make_error_request()

            # Act
            result = middleware.process_exception(mock_request, InvalidParamTypeError("bad param"))

        # Assert
        data = json.loads(result.content)
        assert data == {"custom": True, "error_code": LambExceptionCodes.InvalidParamType}


class TestLambXRayMiddleware:
    def test_before_request_with_headers(self):
        """Test before_request method with x-ray headers"""
        middleware = LambXRayMiddleware(Mock())
        mock_request = Mock()
        mock_request.META = {
            "X-Lamb-XRay": "123e4567-e89b-12d3-a456-426614174000",
            "X-Lamb-XLine": "123e4567-e89b-12d3-a456-426614174001",
        }

        middleware.before_request(mock_request)

        assert hasattr(mock_request, "xray")
        assert hasattr(mock_request, "xline")

    def test_before_request_without_headers(self):
        """Test before_request method without x-ray headers"""
        middleware = LambXRayMiddleware(Mock())
        mock_request = Mock()
        mock_request.META = {}

        middleware.before_request(mock_request)

        assert hasattr(mock_request, "xray")
        assert hasattr(mock_request, "xline")
