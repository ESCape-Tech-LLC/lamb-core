from unittest.mock import Mock, patch

import pytest

from lamb.exc import NotAllowedMethodError, NotRealizedMethodError
from lamb.rest.decorators import a_rest_allowed_http_methods, rest_allowed_http_methods
from lamb.rest.rest_view import RestView


class TestRestDecorators:
    def test_rest_allowed_http_methods_get(self):
        """Test that GET method is allowed"""
        mock_request = Mock()
        mock_request.method = "GET"
        mock_request.path_info = "/test"

        @rest_allowed_http_methods(["GET"])
        def dummy_view(request):
            return "OK"

        # Mock the issubclass check to return False for functions
        with patch("lamb.rest.decorators.issubclass", return_value=False):
            result = dummy_view(mock_request)
            assert result == "OK"

    def test_rest_allowed_http_methods_post_not_allowed(self):
        """Test that POST method raises NotAllowedMethodError when not allowed"""
        mock_request = Mock()
        mock_request.method = "POST"
        mock_request.path_info = "/test"

        @rest_allowed_http_methods(["GET"])
        def dummy_view(request):
            return "OK"

        # Mock the issubclass check to return False for functions
        with patch("lamb.rest.decorators.issubclass", return_value=False), pytest.raises(NotAllowedMethodError):
            dummy_view(mock_request)

    def test_rest_allowed_http_methods_options(self):
        """Test that OPTIONS method returns correct response"""
        mock_request = Mock()
        mock_request.method = "OPTIONS"
        mock_request.path_info = "/test"

        @rest_allowed_http_methods(["GET", "POST"])
        def dummy_view(request):
            return "OK"

        # Mock the issubclass check to return False for functions
        with patch("lamb.rest.decorators.issubclass", return_value=False):
            response = dummy_view(mock_request)
            assert response["Allow"] == "GET, POST"
            assert response["Content-Length"] == "0"

    @pytest.mark.asyncio
    async def test_a_rest_allowed_http_methods_get(self):
        """GET is allowed for a plain async function view — pins the decorator's real double-await contract.

        The non-RestView branch (lamb/rest/decorators.py:76) returns
        ``wrapped_object(request)`` WITHOUT awaiting it, so one await of the
        decorated view yields the inner coroutine and only the second await
        produces the view's return value. The old test accepted both shapes via
        an ``if iscoroutine`` branch; now the exact contract is pinned. Every
        real usage in the framework applies the decorator to a RestView
        subclass, which takes the properly-awaited branch (decorators.py:74);
        the latent un-awaited-coroutine return for plain async functions is
        noted in tests/TODO.md (observation, not a failing test).
        """
        import asyncio

        mock_request = Mock()
        mock_request.method = "GET"
        mock_request.path_info = "/test"

        async def dummy_view(request):
            return "OK"

        # Apply the decorator
        decorated_view = a_rest_allowed_http_methods(["GET"])(dummy_view)

        # Mock the issubclass check to return False for functions
        with patch(
            "lamb.rest.decorators.issubclass",
            side_effect=lambda obj, cls: False if cls == RestView else issubclass(obj, cls),
        ):
            # The decorator returns a coroutine we must await
            coro = decorated_view(mock_request)
            assert asyncio.iscoroutine(coro)

            # First await runs `inner`; the non-RestView branch hands back the
            # view's coroutine un-awaited (decorators.py:76)
            actual_result = await coro
            assert asyncio.iscoroutine(actual_result)

            # Second await produces the view's actual return value
            final_result = await actual_result
            assert final_result == "OK"

    def test_a_rest_allowed_http_methods_post_not_allowed(self):
        """Test that async POST method raises NotAllowedMethodError when not allowed"""
        mock_request = Mock()
        mock_request.method = "POST"
        mock_request.path_info = "/test"

        @a_rest_allowed_http_methods(["GET"])
        async def dummy_view(request):
            return "OK"

        # Mock the issubclass check to return False for functions
        with patch("lamb.rest.decorators.issubclass", return_value=False):
            import asyncio

            with pytest.raises(NotAllowedMethodError):
                asyncio.run(dummy_view(mock_request))

    def test_a_rest_allowed_http_methods_options(self):
        """Test that async OPTIONS method returns correct response"""
        mock_request = Mock()
        mock_request.method = "OPTIONS"
        mock_request.path_info = "/test"

        @a_rest_allowed_http_methods(["GET", "POST"])
        async def dummy_view(request):
            return "OK"

        # Mock the issubclass check to return False for functions
        with patch("lamb.rest.decorators.issubclass", return_value=False):
            import asyncio

            response = asyncio.run(dummy_view(mock_request))
            assert response["Allow"] == "GET, POST"
            assert response["Content-Length"] == "0"


class DummyRestView(RestView):
    def get(self, request, *args, **kwargs):
        return "GET OK"

    def post(self, request, *args, **kwargs):
        return "POST OK"


class TestRestView:
    def test_dispatch_get(self):
        """Test dispatching GET method to appropriate handler"""
        mock_request = Mock()
        mock_request.method = "GET"
        mock_request.lamb_db_session_map = {}

        view_instance = DummyRestView()
        view_instance.request = mock_request
        result = view_instance.dispatch(mock_request)
        assert result == "GET OK"

    def test_dispatch_post(self):
        """Test dispatching POST method to appropriate handler"""
        mock_request = Mock()
        mock_request.method = "POST"
        mock_request.lamb_db_session_map = {}

        view_instance = DummyRestView()
        view_instance.request = mock_request
        result = view_instance.dispatch(mock_request)
        assert result == "POST OK"

    def test_dispatch_unrealized_method(self):
        """Test dispatching unrealized method raises NotRealizedMethodError"""
        mock_request = Mock()
        mock_request.method = "PUT"
        mock_request.lamb_db_session_map = {}

        view_instance = DummyRestView()
        view_instance.request = mock_request
        with pytest.raises(NotRealizedMethodError):
            view_instance.dispatch(mock_request)

    def test_as_request_callable(self):
        """Test as_request_callable creates callable view"""
        mock_request = Mock()
        mock_request.method = "GET"
        mock_request.lamb_db_session_map = {}

        view_callable = DummyRestView.as_request_callable()
        result = view_callable(mock_request)
        assert result == "GET OK"


class TestRestViewClassBasedDecorator:
    """Class-based RestView usage of HTTP method decorators.

    Ported from .tests_legacy/decorators/tests.py. Unlike the function-based
    tests above, these exercise the real `issubclass(wrapped_object, RestView)`
    branch of the decorators (no `issubclass` mocking) and dispatch through
    `RestView.as_request_callable()`.
    """

    def test_sync_class_get_dispatch(self):
        """GET request on decorated RestView class dispatches to `get` handler"""

        @rest_allowed_http_methods(["GET"])
        class SyncView(RestView):
            def get(self, request, *args, **kwargs):
                return "OK"

        mock_request = Mock()
        mock_request.method = "GET"

        # Act
        result = SyncView(mock_request)

        # Assert
        assert result == "OK"

    def test_sync_class_post_not_allowed(self):
        """POST request on GET-only decorated RestView class raises NotAllowedMethodError"""

        @rest_allowed_http_methods(["GET"])
        class SyncView(RestView):
            def get(self, request, *args, **kwargs):
                return "OK"

        mock_request = Mock()
        mock_request.method = "POST"
        mock_request.path_info = "/test"

        # Act / Assert
        with pytest.raises(NotAllowedMethodError):
            SyncView(mock_request)

    def test_sync_class_options_response(self):
        """OPTIONS request on decorated RestView class returns Allow header"""

        @rest_allowed_http_methods(["GET", "POST"])
        class SyncView(RestView):
            def get(self, request, *args, **kwargs):
                return "OK"

        mock_request = Mock()
        mock_request.method = "OPTIONS"

        # Act
        response = SyncView(mock_request)

        # Assert
        assert response["Allow"] == "GET, POST"
        assert response["Content-Length"] == "0"

    @pytest.mark.asyncio
    async def test_async_class_get_dispatch(self):
        """GET request on decorated async RestView class dispatches to async `get` handler"""

        @a_rest_allowed_http_methods(["GET"])
        class AsyncView(RestView):
            async def get(self, request, *args, **kwargs):
                return "OK"

        mock_request = Mock()
        mock_request.method = "GET"

        # Act
        result = await AsyncView(mock_request)

        # Assert
        assert result == "OK"

    @pytest.mark.asyncio
    async def test_async_class_post_not_allowed(self):
        """POST request on GET-only decorated async RestView class raises NotAllowedMethodError"""

        @a_rest_allowed_http_methods(["GET"])
        class AsyncView(RestView):
            async def get(self, request, *args, **kwargs):
                return "OK"

        mock_request = Mock()
        mock_request.method = "POST"
        mock_request.path_info = "/test"

        # Act / Assert
        with pytest.raises(NotAllowedMethodError):
            await AsyncView(mock_request)

    def test_docstring_preserved_class_based(self):
        """Decorated RestView class preserves class and method docstrings (legacy scenario)"""

        @rest_allowed_http_methods(["GET"])
        class DocumentedView(RestView):
            """Let's preserve class docstring!"""

            def get(self, request, *args, **kwargs):
                """Let's preserve method docstring!"""
                return "OK"

        # Assert - functools.wraps copies class metadata and __dict__ onto the wrapper
        assert DocumentedView.__doc__ == "Let's preserve class docstring!"
        assert DocumentedView.get.__doc__ == "Let's preserve method docstring!"

    def test_docstring_preserved_function(self):
        """Decorated function view preserves its docstring"""

        @rest_allowed_http_methods(["GET"])
        def documented_view(request):
            """Let's preserve function docstring!"""
            return "OK"

        # Assert
        assert documented_view.__doc__ == "Let's preserve function docstring!"

    @pytest.mark.asyncio
    async def test_async_docstring_preserved_class_based(self):
        """Decorated async RestView class preserves class and method docstrings"""

        @a_rest_allowed_http_methods(["GET"])
        class AsyncDocumentedView(RestView):
            """Let's preserve async class docstring!"""

            async def get(self, request, *args, **kwargs):
                """Let's preserve async method docstring!"""
                return "OK"

        # Assert
        assert AsyncDocumentedView.__doc__ == "Let's preserve async class docstring!"
        assert AsyncDocumentedView.get.__doc__ == "Let's preserve async method docstring!"
