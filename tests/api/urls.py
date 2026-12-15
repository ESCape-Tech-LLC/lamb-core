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
    path("device_echo/", views.DeviceEchoView, name="device_echo"),
    path("device_store/", views.DeviceStoreView, name="device_store"),
    path("device_read/", views.DeviceReadView, name="device_read"),
    path("device_echo_sync/", views.DeviceEchoSyncView, name="device_echo_sync"),
    path("device_store_sync/", views.DeviceStoreSyncView, name="device_store_sync"),
    path("device_read_sync/", views.DeviceReadSyncView, name="device_read_sync"),
    path("execution_time_ping/", views.ExecutionTimePingView, name="execution_time_ping"),
    path("execution_time_ping_sync/", views.ExecutionTimePingSyncView, name="execution_time_ping_sync"),
]
