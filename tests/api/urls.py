"""URL routes for the ``tests.api`` test application.

``app_name = "api"`` matches ``LAMB_RESPONSE_APPLY_TO_APPS`` in the test
settings, so ``LambRestApiJsonMiddleware`` processes responses and
exceptions for these routes.
"""

from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("invalid_param/", views.InvalidParam, name="invalid_param"),
    path("unknown/", views.unknown, name="unknown"),
    path("upload/", views.Upload, name="upload"),
]
