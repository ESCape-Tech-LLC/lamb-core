"""Root urlconf for tests (referenced by `ROOT_URLCONF` in test settings).

Structure ported from .tests_legacy/api/urls.py + .tests_legacy/middleware/urls.py.
"""

from django.urls import include, path

urlpatterns = [
    path("", include("tests.api.routes")),
]

handler404 = "lamb.utils.default_views.page_not_found"

handler400 = "lamb.utils.default_views.bad_request"

handler500 = "lamb.utils.default_views.server_error"
