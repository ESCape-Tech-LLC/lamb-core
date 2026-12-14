"""Route table for test API views.

`app_name = "tests"` matches `LAMB_RESPONSE_APPLY_TO_APPS` in test settings,
so `LambRestApiJsonMiddleware` processes responses/exceptions for these routes.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("invalid_param/", views.InvalidParam, name="invalid_param"),
    path("unknown/", views.unknown, name="unknown"),
]

app_name = "tests"
