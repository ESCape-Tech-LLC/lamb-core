"""Serializer fixtures for full-stack and unit middleware tests.

Referenced by dotted path via LAMB_RESPONSE_EXCEPTION_SERIALIZER in tests,
so it must live in a real package (tests/api has __init__.py).
"""


def custom_exception_serializer(exception, request):
    """Test-only custom exception serializer target

    Returns a minimal custom error package to prove the configured
    LAMB_RESPONSE_EXCEPTION_SERIALIZER is actually loaded and used.
    """
    _ = request  # only for kwarg matching
    return {"custom": True, "error_code": exception.app_error_code}, exception.status_code
