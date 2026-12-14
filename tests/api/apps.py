"""App configuration for the ``tests.api`` test application."""

from django.apps import AppConfig


class ApiConfig(AppConfig):
    """Test application config; the default app label is ``api``.

    The label matches ``LAMB_RESPONSE_APPLY_TO_APPS`` in ``tests/settings.py``
    so ``LambRestApiJsonMiddleware`` processes this app's routes.
    """

    name = "tests.api"
