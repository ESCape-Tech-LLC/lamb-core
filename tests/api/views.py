"""Views exercising the exception-to-response conversion chain.

Ported from .tests_legacy/middleware/views.py for full-stack middleware tests.
"""

from lamb import exc
from lamb.rest.decorators import rest_allowed_http_methods
from lamb.rest.rest_view import RestView
from lamb.utils import LambRequest


@rest_allowed_http_methods(["GET", "POST"])
class InvalidParam(RestView):
    """Raises a client error - exercises the ApiError-to-400 JSON conversion chain"""

    def get(self, request: LambRequest, *args, **kwargs):
        raise exc.InvalidParamTypeError("")

    def post(self, request: LambRequest, *args, **kwargs):
        raise exc.InvalidParamTypeError("")


def unknown(request: LambRequest, *args, **kwargs):
    """Raises an untyped exception - exercises the wrap-to-ServerError 500 chain"""
    raise Exception("Unknown")  # noqa: TRY002 - untyped error is the point of this fixture view
