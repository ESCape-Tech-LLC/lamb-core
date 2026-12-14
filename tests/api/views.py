"""Views exercising the exception-to-response conversion chain.

Ported from .tests_legacy/middleware/views.py for full-stack middleware tests.
Also hosts the S3 upload fixture view for the e2e upload chain tests.
"""

from django.conf import settings

from lamb import exc
from lamb.rest.decorators import rest_allowed_http_methods
from lamb.rest.rest_view import RestView
from lamb.service.aws.s3engine import S3Engine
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


@rest_allowed_http_methods(["POST"])
class Upload(RestView):
    """E2E upload fixture: multipart file → S3 (MinIO) → presigned URL back.

    Exercises the full chain: Django multipart parsing (InMemoryUploadedFile
    vs TemporaryUploadedFile depending on FILE_UPLOAD_MAX_MEMORY_SIZE),
    S3Engine.put_object body normalization, and presigned URL generation
    against the real MinIO endpoint. The response dict is JSON-encoded by
    LambRestApiJsonMiddleware (api app is in LAMB_RESPONSE_APPLY_TO_APPS).
    """

    def post(self, request: LambRequest, *args, **kwargs):
        upload = request.FILES["file"]
        engine = S3Engine(config=settings.LAMB_S3_CONFIG["test-bucket"])
        path = f"e2e/{upload.name}"
        etag = engine.put_object(body=upload, path=path, file_type=upload.content_type)
        url = engine.generate_presigned_url(path=path, expires_in=300)
        return {
            "etag": etag,
            "path": path,
            "upload_class": type(upload).__name__,
            "size": upload.size,
            "url": url,
        }
