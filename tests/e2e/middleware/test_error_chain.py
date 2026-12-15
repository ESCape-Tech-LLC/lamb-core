"""Full-stack error chain tests.

Ported from .tests_legacy/middleware/tests.py: verifies that exceptions raised
in views are converted by `LambRestApiJsonMiddleware` into proper JSON error
responses with the correct HTTP status codes, and that error handlers produce
JSON packages for Django-level errors.

No external services are required - only the Django middleware/URL stack.
"""

import json

import pytest
from django.test import Client, override_settings

from lamb.exc import LambExceptionCodes


@pytest.mark.e2e
class TestErrorChainFullStack:
    """End-to-end exception-to-response mapping through the real middleware stack"""

    def test_invalid_param_error_returns_400_json(self):
        """ApiError with 400 status is serialized as a JSON error package"""
        # Act
        response = Client().get("/invalid_param/")

        # Assert
        assert response.status_code == 400
        data = json.loads(response.content)
        assert data["error_code"] == LambExceptionCodes.InvalidParamType
        assert "error_message" in data
        assert "error_details" in data

    def test_unknown_exception_returns_500_json(self):
        """Untyped exception is wrapped into ServerError and returned as 500 JSON"""
        # Act
        response = Client().get("/unknown/")

        # Assert
        assert response.status_code == 500
        data = json.loads(response.content)
        assert data["error_code"] == LambExceptionCodes.Unknown

    @override_settings(DEBUG=False)
    def test_missing_path_returns_404_json(self):
        """Unresolved path is handled by handler404 as a JSON 404 package

        DEBUG is disabled for this test: in debug mode Django serves a technical
        HTML 404 page instead of the configured handler404.
        """
        # Act
        response = Client().get("/no_such_path/")

        # Assert
        assert response.status_code == 404
        data = json.loads(response.content)
        assert data["error_code"] == LambExceptionCodes.NotExist
