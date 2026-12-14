from __future__ import annotations

import asyncio
import contextlib
import logging
import pathlib
import re
from collections.abc import Iterable
from typing import IO, Any, Protocol, Self

import aiofiles
import boto3
import furl
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.files.uploadedfile import TemporaryUploadedFile, UploadedFile

from lamb import exc
from lamb.service.aws.config import S3BucketConfig
from lamb.utils.core import compact, lazy_ro
from lamb.utils.dpath import dpath_value
from lamb.utils.validators import v_opt_string

try:
    from types_boto3_s3.s3 import S3Client
except ImportError:
    from botocore.client import BaseClient as S3Client

try:
    import aioboto3
    from aiobotocore.config import AioConfig
    from aiobotocore.session import ClientCreatorContext
except ImportError:
    aioboto3 = None
    AioConfig = None
    ClientCreatorContext = None

try:
    from types_aiobotocore_s3 import AsyncS3Client
except ImportError:
    AsyncS3Client = None

if AsyncS3Client is None:
    try:
        from aiobotocore.client import AioBaseClient as AsyncS3Client
    except ImportError:
        AsyncS3Client = None

logger = logging.getLogger(__name__)

__all__ = ["AsyncS3Engine", "S3Engine"]

type S3Path = str | pathlib.Path

type PutBody = bytes | bytearray | memoryview | IO[bytes] | UploadedFile | TemporaryUploadedFile | str | pathlib.Path


class BulkPutObject(Protocol):
    """Structural contract for ``bulk_put_objects`` items."""

    path: S3Path
    data: PutBody
    mime_type: str | None


class S3EngineBase:
    _config: S3BucketConfig

    def __init__(self, config: S3BucketConfig):
        """Store the bucket configuration used to build S3 clients.

        Args:
            config: Resolved bucket connection settings.
        """
        self._config = config

    @classmethod
    def construct_sync_client(cls, conn_cfg: S3BucketConfig) -> S3Client:
        """Build a sync boto3 S3 client for ``conn_cfg`` (signature version s3v4).

        When ``conn_cfg.signature_host`` is set, a ``before-sign.s3.GetObject``
        meta event is registered to rewrite the request host for presigned URLs.

        Args:
            conn_cfg: Bucket connection settings.

        Returns:
            Configured sync S3 client.
        """
        # Configure the S3 client with signature version s3v4 and specified region
        result = boto3.client(
            "s3",
            region_name=conn_cfg.region_name,
            config=Config(
                signature_version="s3v4",
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
            aws_access_key_id=conn_cfg.access_key,
            aws_secret_access_key=conn_cfg.secret_key,
            endpoint_url=conn_cfg.endpoint_url,
        )

        def _patch_signature_host(*, request: AWSRequest, **_):
            old_url = request.url
            _url = furl.furl(request.url)
            _url.netloc = conn_cfg.signature_host
            request.url = _url.url
            logger.debug(
                f"{cls.__name__}. generate_presigned_url: "
                f"signature host replaced with origin={old_url} -> target={request.url}"
            )

        if conn_cfg.signature_host:
            logger.warning(
                f"{cls.__name__}. generate_presigned_url: "
                f"register to meta events with signature_host={conn_cfg.signature_host}"
            )
            result.meta.events.register("before-sign.s3.GetObject", _patch_signature_host)

        return result

    @staticmethod
    def aws_s3_parse_url(url: str) -> tuple[str, str, str]:
        # TODO: adapt to non AWS s3 storages
        """Parse an S3 object URL into its components.

        Args:
            url: Absolute object URL (AWS-hosted or ``LAMB_AWS_BUCKET_URL``-based).

        Returns:
            Tuple of aws region name, bucket name, and file path.

        Raises:
            ValueError: The URL matches none of the known S3 patterns.
        """
        patterns = [
            r"^https?://s3.(?P<region>[\w-]+).amazonaws.com/(?P<bucket>[_\.\w-]+)/(?P<path>[/_\.\w-]+)$",
            r"^https?://(?P<bucket>[_\.\w-]+).s3-(?P<region>[\w-]+).amazonaws.com/(?P<path>[/_\.\w-]+)$",
        ]
        bucket_url = getattr(settings, "LAMB_AWS_BUCKET_URL", None)
        if bucket_url:
            patterns.insert(0, rf"^{bucket_url}/(?P<path>[/_\.\w-]+)$")
        match = None

        for pattern in patterns:
            match = re.match(pattern, url)
            if match:
                break

        if match is None:
            raise ValueError("No S3 url match found")

        if bucket_url:
            try:
                region = match.group("region")
            except IndexError:
                region = None

            try:
                bucket = match.group("bucket")
            except IndexError:
                bucket = None
        else:
            region = match.group("region")
            bucket = match.group("bucket")

        return region, bucket, match.group("path")

    @classmethod
    def remove_by_url(cls, url):
        """Delete the S3 object referenced by an absolute URL.

        TODO: adapt to non AWS s3 storages

        Args:
            url: Absolute object URL resolvable via ``aws_s3_parse_url`` and
                present in ``settings.LAMB_S3_CONFIG``.

        Raises:
            ValueError: The URL matches no known S3 pattern (delegated to
                ``aws_s3_parse_url``).
            StopIteration: No configured bucket matches the URL's bucket
                (bare ``next()`` over ``settings.LAMB_S3_CONFIG``).
            exc.NotExistError: The S3 key does not exist (delegated to
                ``S3Engine.delete_object``; ``__cause__`` is the
                ``botocore.exceptions.ClientError`` NoSuchKey/404 response, or
                the builtin ``FileNotFoundError``).
            exc.ServerError: The delete request failed due to an OS-level
                error (delegated from ``S3Engine.delete_object``; 500;
                ``__cause__`` is the builtin ``OSError``).
            exc.ExternalServiceError: Any other failure (delegated from
                ``S3Engine.delete_object``; 502 — ``ClientError`` with another
                error code, ``BotoCoreError`` subclass, or transport error;
                ``__cause__`` is the original exception).
        """
        _, bucket, path = cls.aws_s3_parse_url(url)

        cfg = next(c for c in settings.LAMB_S3_CONFIG if c.bucket_name == bucket)
        s3_engine = S3Engine(config=cfg)
        s3_engine.delete_object(path)

    # properties
    @lazy_ro
    def _sync_client(self) -> S3Client:
        """Lazily built sync S3 client for the configured bucket."""
        return self.construct_sync_client(self._config)

    @property
    def bucket_name(self) -> str | None:
        """Configured bucket name."""
        return self._config.bucket_name

    @property
    def bucket_url(self) -> str:
        """External bucket URL: the configured one, or an AWS-hosted fallback."""
        if self._config.bucket_url:
            return self._config.bucket_url
        if self._config.region_name is not None:
            return f"https://s3.{self._config.region_name}.amazonaws.com/{self._config.bucket_name}/"
        return f"https://{self._config.bucket_name}.s3.amazonaws.com/"

    @property
    def endpoint_url(self) -> str | None:
        """Configured endpoint URL for custom S3-compatible storage, if any."""
        return self._config.endpoint_url

    @staticmethod
    def normalize_path(value: S3Path) -> str:
        result = str(value)
        result = result.removeprefix("/")
        result = result.removesuffix("/")
        return result

    @staticmethod
    def _client_error_code(e) -> str | None:
        """Extract ``Error.Code`` from a ``botocore`` client error response.

        Args:
            e: Caught exception, expected to be a ``botocore.exceptions.ClientError``.

        Returns:
            The error code string, or ``None`` when the response is malformed
            (``response`` is ``None`` or non-indexable — ``TypeError`` is
            suppressed — or missing ``Error``/``Code`` keys).
        """
        with contextlib.suppress(AttributeError, KeyError, TypeError):
            return e.response["Error"]["Code"]
        return None

    # S3: upload body normalization
    @staticmethod
    def _prepare_body(body: PutBody) -> bytes | IO[bytes]:
        """Normalize an upload body into something botocore can consume.

        Path-like bodies are read fully into ``bytes``; Django uploads are
        read EOF-safe; in-memory buffers are copied to ``bytes``; a borrowed
        file-like stream is passed through as-is and MUST NOT be closed here.

        Raises:
            exc.InvalidParamTypeError: Unsupported ``body`` type (400).
            exc.NotExistError: Path-like body points to a missing file (404);
                ``__cause__`` is the builtin ``FileNotFoundError``.
            OSError: Other filesystem errors while opening a path; wrapped into
                ``exc.ServerError`` (500) by ``put_object``.
        """
        # ladder order matters: TemporaryUploadedFile subclasses UploadedFile
        path: S3Path | None = None
        if isinstance(body, TemporaryUploadedFile):
            path = body.temporary_file_path()
        elif isinstance(body, (str, pathlib.Path)):
            path = body
        if path is not None:
            # whole file buffered in memory — see tests/TODO.md
            # «S3 upload memory bounds» for the streaming follow-up
            try:
                with open(path, "rb") as f:
                    return f.read()
            except FileNotFoundError as e:
                raise exc.NotExistError(f"Source file not found: {path}") from e
        if isinstance(body, UploadedFile):
            # Django leaves the cursor at EOF after the upload was written —
            # rewind when possible, else read from the current position
            with contextlib.suppress(AttributeError, OSError, ValueError):
                body.seek(0)
            return body.read()
        if isinstance(body, (bytes, bytearray, memoryview)):
            return bytes(body)
        if hasattr(body, "read"):
            # borrowed stream: caller's ownership, do NOT close; botocore
            # consumes io.IOBase via synchronous read()/seek()/tell()
            return body
        raise exc.InvalidParamTypeError(f"Unsupported upload body type: {type(body).__name__}")

    # S3: object access urls
    def generate_presigned_url(
        self,
        path: S3Path,
        expiration: int = 600,
        patch_bucket_url: bool = True,
        client_method: str = "get_object",
    ) -> str:
        """Generate a presigned URL to download a file — simple and blind,
        no file existence check is performed.

        Args:
            path: Path to a stored file.
            expiration: Expiration of the link in seconds.
            patch_bucket_url: Patch the final URL with the external bucket
                link, or return an endpoint_url/signature_host-based link.
            client_method: Presigning client method name.

        Returns:
            Presigned URL string.

        Raises:
            exc.ExternalServiceError: Any presigning failure (502) — a
                ``botocore.exceptions.ClientError``, a ``BotoCoreError``
                subclass, or a transport error; ``__cause__`` is the original
                exception.
        """
        try:
            _path = self.normalize_path(path)
            response: str = self._sync_client.generate_presigned_url(
                ClientMethod=client_method,
                Params={"Bucket": self.bucket_name, "Key": _path},
                ExpiresIn=expiration,
            )

            if patch_bucket_url:
                _url_bucket = furl.furl(self.bucket_url)

                res = furl.furl(response)
                res.scheme = _url_bucket.scheme
                res.netloc = _url_bucket.netloc
                path_segments = res.path.segments
                path_segments.pop(0)  # remove bucket
                path_segments = _url_bucket.path.segments + path_segments
                res.path.segments = path_segments
                response = res.url
                logger.debug(
                    f"{self.__class__.__name__}. generate_presigned_url: bucket_url version patched with url={response}"
                )
        except exc.ApiError:
            raise
        except Exception as e:
            raise exc.ExternalServiceError(f"Failed to generate presigned URL: {path}") from e

        return response

    def generate_public_url(self, path: S3Path) -> str:
        """Build a plain public URL without presigned logic.

        Suitable for objects stored with ``public-read`` ACL.

        Args:
            path: Path to a stored file.

        Returns:
            Public URL string.
        """
        _path = self.normalize_path(path)
        if self.bucket_url is not None:
            result = furl.furl(self.bucket_url)
            result.path.add(_path)
            return result.url
        else:
            result = furl.furl()
            result.scheme = "https"
            result.host = f"{self._config.bucket_name}.s3.amazonaws.com"
            result.path.add(_path)
            return result.url


class S3Engine(S3EngineBase):
    _config: S3BucketConfig

    # properties wrappers
    @property
    def _client(self) -> S3Client:
        """Sync S3 client for this engine (lazily built)."""
        return self._sync_client

    # methods
    def put_object(
        self,
        body: PutBody,
        path: S3Path,
        file_type: str | None = None,
        private: bool | None = False,
    ) -> str:
        """Upload a payload to the configured bucket under ``path``.

        Body normalization (``_prepare_body``) is transparent: path-like
        bodies are buffered into ``bytes``, Django uploads are read EOF-safe,
        borrowed streams pass through. The prepared body is consumed by a
        single ``put_object`` client call.

        Args:
            body: Payload to upload (see ``PutBody``).
            path: Key to store the object under; leading/trailing slashes
                are normalized.
            file_type: Content type; sent as empty string when not provided.
            private: Use ``private`` ACL instead of ``public-read``.

        Returns:
            MD5 hash of the uploaded object (S3 ``ETag``, quotes stripped).

        Raises:
            exc.InvalidParamTypeError: Unsupported ``body`` type (400) raised by
                body preparation before any S3 call; re-raised unchanged, no
                ``__cause__``.
            exc.NotExistError: Path-like body missing on disk (404), re-raised
                unchanged from body preparation with ``__cause__`` the builtin
                ``FileNotFoundError``; a borrowed stream raising it mid-upload
                (404) with ``__cause__`` the builtin ``FileNotFoundError``; or
                an S3 error response reporting ``NoSuchKey``/``404`` (404) with
                ``__cause__`` the ``botocore.exceptions.ClientError``.
            exc.ServerError: Filesystem error during body preparation or upload
                (500); ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other upload failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code, a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                or a transport error; ``__cause__`` is the original exception.
        """
        logger.debug(
            f"{self.__class__.__name__}. Would try put_object file to S3: ACL={'private' if private else 'public-read'}"
        )
        try:
            prepared = self._prepare_body(body)
            _path = self.normalize_path(path)
            response: dict = self._client.put_object(
                Bucket=self.bucket_name,
                ACL="private" if private else "public-read",
                Body=prepared,
                Key=_path,
                ContentType=file_type or "",
            )
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object path not readable: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"Failed to upload object: {path}") from e
        except Exception as e:
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"Failed to upload object: {path}") from e
        logger.debug(f"{self.__class__.__name__}. Uploaded as {type(body).__name__}")
        return response.get("ETag", "").strip('"')

    def bulk_put_objects(self, data: Iterable[BulkPutObject], private: bool = False) -> None:
        """Upload an iterable of objects sequentially; all-or-nothing with rollback.

        Each item is delegated to ``put_object`` (normalization included). On
        any failure the already-uploaded keys are deleted (best effort:
        rollback errors are logged, never raised). If the first failure is
        already a lamb ``ApiError`` (e.g. ``exc.NotExistError`` /
        ``exc.InvalidParamTypeError`` from body preparation, or
        ``exc.ExternalServiceError`` / ``exc.ServerError`` from an S3 call)
        it is re-raised as-is; any other failure is re-raised wrapped.
        Failure details (failed path, error repr, rollback results)
        are written to logs only.

        Args:
            data: Objects exposing ``path`` (S3 key), ``data`` (see
                ``PutBody``) and ``mime_type`` (content type).
            private: ACL flag passed through to every ``put_object``.

        Raises:
            exc.ExternalServiceError: At least one upload failed and the first failure
                was not a lamb error (502); ``__cause__`` is that failure.
            exc.InvalidParamTypeError: The first failure was a body-preparation error
                (400); re-raised unchanged after the rollback.
            exc.NotExistError: The first failure was a missing local file or missing
                S3 key (404); re-raised unchanged after the rollback.
            exc.ServerError: The first failure was a filesystem failure (500); re-raised
                unchanged after the rollback.
        """
        objects = list(data)  # materialize: accurate counts for rollback logs
        uploaded_paths: list[str] = []
        current_path: str | None = None
        try:
            for obj in objects:
                current_path = self.normalize_path(obj.path)
                self.put_object(body=obj.data, path=obj.path, file_type=obj.mime_type, private=private)
                uploaded_paths.append(current_path)
        except Exception as e:
            logger.exception(
                f"{self.__class__.__name__}. bulk_put_objects: upload failed for "
                f"{current_path!r} after {len(uploaded_paths)} object(s) "
                f"({type(e).__name__}); rolling back uploaded objects"
            )
            for path in uploaded_paths:
                try:
                    self._client.delete_object(Bucket=self.bucket_name, Key=path)
                    logger.debug(f"{self.__class__.__name__}. bulk_put_objects: {path} has been deleted")
                except Exception:
                    logger.warning(
                        f"{self.__class__.__name__}. bulk_put_objects: rollback failed for {path}",
                        exc_info=True,
                    )
            if isinstance(e, exc.ApiError):
                raise
            raise exc.ExternalServiceError(
                message="Failed to upload batch: successfully uploaded objects were deleted"
            ) from e

    def get_object(self, path: S3Path, **kwargs):
        """Download an object from the configured bucket.

        Args:
            path: Relative path to the stored file.
            **kwargs: Additional low-level client kwargs.

        Returns:
            Object content as bytes.

        Raises:
            exc.NotExistError: The S3 key does not exist (404); ``__cause__`` is
                the ``botocore.exceptions.ClientError`` NoSuchKey/404 response,
                or the builtin ``FileNotFoundError`` raised while reading the
                response body.
            exc.ServerError: The response body could not be read due to an
                OS-level error (500); ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code
                (including malformed responses without ``Error.Code``), a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                a transport error, or a body-streaming failure
                (``ResponseStreamingError``/``IncompleteReadError``);
                ``__cause__`` is the original exception.
        """
        try:
            _path = self.normalize_path(path)
            response: dict = self._client.get_object(Bucket=self.bucket_name, Key=_path, **kwargs)
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"S3 request failed: {path}") from e
        except Exception as e:
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"S3 request failed: {path}") from e
        try:
            result = response["Body"].read()
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"Failed to read S3 object body: {path}") from e
        except Exception as e:
            raise exc.ExternalServiceError(f"Failed to read S3 object body: {path}") from e
        return result

    def delete_object(self, path: S3Path, **kwargs):
        """Remove a file from S3.

        Args:
            path: Relative path to the stored file.
            **kwargs: Additional low-level client kwargs.

        Raises:
            exc.NotExistError: The S3 key does not exist (404); ``__cause__`` is
                the ``botocore.exceptions.ClientError`` NoSuchKey/404 response,
                or the builtin ``FileNotFoundError``. Defensive branch:
                standard S3 (and MinIO) DELETE is idempotent — responds 204 and
                does not return ``NoSuchKey`` (see the integration test
                ``test_delete_nonexistent_object_no_error``); the mapping is
                kept for non-standard S3-compatible services.
            exc.ServerError: The request failed due to an OS-level error (500);
                ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code
                (including malformed responses without ``Error.Code``), a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                or a transport error; ``__cause__`` is the original exception.
        """
        try:
            _path = self.normalize_path(path)
            kwargs = compact(kwargs)
            self._client.delete_object(Bucket=self.bucket_name, Key=_path, **kwargs)
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"S3 request failed: {path}") from e
        except Exception as e:
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"S3 request failed: {path}") from e

    def head_object(self, path: S3Path, **kwargs) -> dict[str, Any]:
        """Request low-level HEAD info about the object from S3 storage.

        Args:
            path: Relative path to the stored file.
            **kwargs: Additional low-level client kwargs.

        Returns:
            S3 HEAD info dict.

        Raises:
            exc.NotExistError: The S3 key does not exist (404); ``__cause__`` is
                the ``botocore.exceptions.ClientError`` with error code
                ``NoSuchKey`` or ``404``, or the builtin ``FileNotFoundError``.
            exc.ServerError: The request failed due to an OS-level error (500);
                ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code
                (including malformed responses without ``Error.Code``), a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                or a transport error; ``__cause__`` is the original exception.
        """
        try:
            _path = self.normalize_path(path)
            response: dict = self._client.head_object(Bucket=self.bucket_name, Key=_path, **kwargs)
            return response
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"S3 request failed: {path}") from e
        except Exception as e:
            # Raise proper exception if the file does not exist; keep the HEAD
            # failure log safe for malformed error responses (repr, no indexing)
            if isinstance(e, ClientError):
                logger.info(f"{self.__class__.__name__}. HEAD exception: {e.response!r}")
                if self._client_error_code(e) in ("NoSuchKey", "404"):
                    raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"S3 request failed: {path}") from e

    def head_object_hash(self, path: S3Path) -> str:
        """Receive the MD5 hash of the file (from the ``ETag`` property).

        Args:
            path: Path to a stored file.

        Returns:
            MD5 hash string (ETag quotes stripped).

        Raises:
            exc.NotExistError: The S3 key does not exist (delegated to
                ``head_object``; ``__cause__`` is the
                ``botocore.exceptions.ClientError`` 404 response, or the
                builtin ``FileNotFoundError``).
            exc.ServerError: The HEAD request failed due to an OS-level error
                (delegated to ``head_object``; 500; ``__cause__`` is the
                builtin ``OSError``).
            exc.ExternalServiceError: Any other failure (delegated to
                ``head_object``; 502 — ``ClientError`` with another error code,
                ``BotoCoreError`` subclass, or transport error; ``__cause__``
                is the original exception), or the HEAD response carries no
                usable ``ETag`` — missing key, ``None``, empty, or non-string
                value, all converged to ``None`` via the standard
                ``dpath_value`` + ``v_opt_string`` extraction route (502 —
                unusable S3 response; explicit raise, no ``__cause__``).
        """
        _path = self.normalize_path(path)
        response = self.head_object(path=_path)
        # standard extraction route: missing key / None / empty / non-string
        # values all converge to None (dpath default + v_opt_string conversion)
        etag = dpath_value(response, "ETag", req_type=v_opt_string, allow_none=True, default=None)
        if etag is None:
            raise exc.ExternalServiceError("Unable to fetch file hash from received response")
        md5_hash: str = etag.strip('"')
        return md5_hash

    def object_exists(self, path: S3Path) -> bool:
        """Check whether the file exists in the configured bucket.

        Based on the HEAD request performed by ``head_object_hash``.

        Args:
            path: Path to a stored file.

        Returns:
            True if the object exists, otherwise False (a missing S3 key is
            reported as ``exc.NotExistError`` by ``head_object`` and mapped
            to False here).

        Raises:
            exc.NotExistError: A missing S3 key; mapped to ``False`` here (see
                ``Returns``) — does not escape this method.
            exc.ServerError: The HEAD request failed due to an OS-level error
                (500); propagated from ``head_object_hash``; ``__cause__`` is
                the builtin ``OSError``.
            exc.ExternalServiceError: Any other HEAD failure (502); propagated
                from ``head_object_hash``; ``__cause__`` is the original
                exception.
        """
        try:
            self.head_object_hash(path)
        except exc.NotExistError:
            return False
        return True

    def generate_presigned_url(self, path: S3Path, expires_in: int | None = 3600) -> str:
        """Generate a presigned download URL for a file stored in S3.

        Note: overrides ``S3EngineBase.generate_presigned_url`` with a
        different signature (kept for backward compatibility).

        Args:
            path: Stored file relative path.
            expires_in: Interval of link expiry in seconds.

        Returns:
            Presigned URL string.

        Raises:
            exc.ExternalServiceError: Any presigning failure (502) — a
                ``botocore.exceptions.ClientError``, a ``BotoCoreError``
                subclass, or a transport error; ``__cause__`` is the original
                exception.
        """
        try:
            _path = self.normalize_path(path)
            presigned_url = self._client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": _path,
                },
                ExpiresIn=expires_in,
            )
        except Exception as e:
            raise exc.ExternalServiceError(f"Failed to generate presigned URL: {path}") from e
        logger.debug(f"Generated S3 presigned URL: {presigned_url}")
        return presigned_url


class AsyncS3Engine(S3EngineBase):
    # _config: S3BucketConfig
    _external_client: AsyncS3Client | None = None
    _managed_client: AsyncS3Client | None = None

    # lifecycle
    def __init__(
        self,
        config: S3BucketConfig,
        client: AsyncS3Client | None = None,
    ):
        """Initialize the async engine for the configured bucket.

        Args:
            config: Resolved bucket connection settings.
            client: Optional externally managed async S3 client; when
                provided, the engine does not create its own.
        """
        super().__init__(config=config)
        self._external_client = client

    async def __aenter__(self) -> Self:
        """Enter the async context, creating a managed client when none was
        supplied externally.

        Returns:
            The engine instance itself.
        """
        if self._external_client is not None:
            logger.debug(
                f"{self.__class__.__name__}. async context enter: uses external client -> self._managed_client skip"
            )
        else:
            logger.debug(
                f"{self.__class__.__name__}. async context enter: "
                f"no external client -> self._managed_client create and enter"
            )
            _aws_client_creator = self.construct_async_creator(self._config)
            self._managed_client = await _aws_client_creator.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Exit the async context, tearing down the managed client if one was
        created (externally supplied clients are left untouched).
        """
        if self._managed_client is not None:
            logger.info(
                f"{self.__class__.__name__}. async context exit: self._managed_client exists -> exit and destroy"
            )
            await self._managed_client.__aexit__(exc_type, exc_val, exc_tb)
            self._managed_client = None

    # builders
    @staticmethod
    def construct_async_creator(conn_cfg: S3BucketConfig) -> ClientCreatorContext[AsyncS3Client]:
        """Build an aioboto3 client-creator context for ``conn_cfg``.

        Args:
            conn_cfg: Bucket connection settings.

        Returns:
            Async client creator context; ``async with`` yields the client.
        """
        _boto_config: AioConfig = AioConfig(
            **compact(
                {
                    "signature_version": "s3v4",
                    "connect_timeout": conn_cfg.connect_timeout,
                    "read_timeout": conn_cfg.read_timeout,
                    "request_checksum_calculation": "WHEN_REQUIRED",
                    "response_checksum_validation": "WHEN_REQUIRED",
                }
            )
        )
        _aws_session: aioboto3.Session = aioboto3.Session(
            aws_access_key_id=conn_cfg.access_key,
            aws_secret_access_key=conn_cfg.secret_key,
        )
        result: ClientCreatorContext[S3Client] = _aws_session.client(
            service_name="s3",
            endpoint_url=conn_cfg.endpoint_url,
            region_name=conn_cfg.region_name,
            config=_boto_config,
        )

        return result

    # properties wrappers
    @property
    def _client(self) -> AsyncS3Client:
        """Async S3 client: the external one if provided, managed otherwise."""
        return self._external_client or self._managed_client

    # S3: upload body normalization (async counterpart)
    @staticmethod
    async def _prepare_body_async(body: PutBody) -> bytes | IO[bytes]:
        """Async counterpart of ``S3EngineBase._prepare_body`` (same contract).

        Path-like bodies are read via ``aiofiles`` so the blocking file I/O
        runs in a thread pool; all other branches delegate to the sync
        ladder — one source of truth for the supported types.

        Borrowed streams MUST be sync file-like; async-native streams (aiofiles
        objects, async iterators) are NOT adapted by aiobotocore — buffer them
        to ``bytes`` or pass a path-like body instead.

        Raises:
            exc.InvalidParamTypeError: Unsupported ``body`` type (400).
            exc.NotExistError: Path-like body missing (404); ``__cause__`` is
                the builtin ``FileNotFoundError``.
            OSError: Other filesystem errors; wrapped into ``exc.ServerError``
                (500) by ``put_object``.
        """
        path: S3Path | None = None
        if isinstance(body, TemporaryUploadedFile):
            path = body.temporary_file_path()
        elif isinstance(body, (str, pathlib.Path)):
            path = body
        if path is not None:
            # an aiofiles handle is NOT io.IOBase and its read()/seek() are
            # coroutines — aiobotocore only adapts io.IOBase bodies
            # (aiobotocore/httpsession.py:219) — so consume the file into
            # bytes here and send bytes as Body=
            try:
                async with aiofiles.open(path, "rb") as f:
                    return await f.read()
            except FileNotFoundError as e:
                raise exc.NotExistError(f"Source file not found: {path}") from e
        return S3EngineBase._prepare_body(body)

    # S3: wrapper
    async def put_object(
        self,
        path: S3Path,
        body: PutBody,
        file_type: str | None,
        private: bool | None = False,
    ) -> str:
        """Async counterpart of ``S3Engine.put_object`` (same contract).

        Body normalization (``_prepare_body_async``) buffers path-like bodies
        into ``bytes`` via ``aiofiles``; the prepared body is consumed by a
        single ``put_object`` client call. Parameter order (``path`` first)
        differs from the sync engine — kept for backward compatibility.

        Args:
            path: Key to store the object under; leading/trailing slashes
                are normalized.
            body: Payload to upload (see ``PutBody``).
            file_type: Content type; sent as empty string when not provided.
            private: Use ``private`` ACL instead of ``public-read``.

        Returns:
            MD5 hash of the uploaded object (S3 ``ETag``, quotes stripped).

        Raises:
            exc.InvalidParamTypeError: Unsupported ``body`` type (400) raised by
                body preparation before any S3 call; re-raised unchanged, no
                ``__cause__``.
            exc.NotExistError: Path-like body missing on disk (404), re-raised
                unchanged from body preparation with ``__cause__`` the builtin
                ``FileNotFoundError``; a borrowed stream raising it mid-upload
                (404) with ``__cause__`` the builtin ``FileNotFoundError``; or
                an S3 error response reporting ``NoSuchKey``/``404`` (404) with
                ``__cause__`` the ``botocore.exceptions.ClientError``.
            exc.ServerError: Filesystem error during body preparation or upload
                (500); ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other upload failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code, a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                or a transport error; ``__cause__`` is the original exception.
        """
        logger.info(
            f"{self.__class__.__name__}. Would try put_object file to S3: ACL={'private' if private else 'public-read'}"
        )
        try:
            prepared = await self._prepare_body_async(body)
            _path = self.normalize_path(path)
            response: dict = await self._client.put_object(
                Bucket=self.bucket_name,
                ACL="private" if private else "public-read",
                Body=prepared,
                Key=_path,
                ContentType=file_type or "",
            )
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object path not readable: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"Failed to upload object: {path}") from e
        except Exception as e:
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"Failed to upload object: {path}") from e
        logger.info(f"{self.__class__.__name__}. Uploaded as {type(body).__name__}")
        return response.get("ETag", "").strip('"')

    async def bulk_put_objects(self, data: Iterable[BulkPutObject], private: bool = False) -> None:
        """Upload an iterable of objects concurrently; all-or-nothing with rollback.

        All uploads run via ``asyncio.gather(..., return_exceptions=True)`` —
        siblings are NOT cancelled on first failure, results keep input
        order. On any failure the successfully uploaded keys are deleted
        (best effort: rollback errors are logged, never raised). If the first
        failure in input order is already a lamb ``ApiError`` (e.g.
        ``exc.NotExistError`` / ``exc.InvalidParamTypeError`` from body
        preparation, or ``exc.ExternalServiceError`` / ``exc.ServerError``
        from an S3 call) it is re-raised as-is; any other failure is re-raised
        wrapped. Failure details (failed paths, error reprs, rollback results)
        are written to logs only.

        Args:
            data: Objects exposing ``path`` (S3 key), ``data`` (see
                ``PutBody``) and ``mime_type`` (content type).
            private: ACL flag passed through to every upload.

        Raises:
            exc.ExternalServiceError: At least one upload failed and the first
                failure in input order was not a lamb error (502); ``__cause__``
                is that failure.
            exc.InvalidParamTypeError: The first failure in input order was a
                body-preparation error (400); re-raised unchanged after the
                rollback.
            exc.NotExistError: The first failure in input order was a missing
                local file or missing S3 key (404); re-raised unchanged after
                the rollback.
            exc.ServerError: The first failure in input order was a filesystem
                failure (500); re-raised unchanged after the rollback.
        """
        objects = list(data)
        paths = [self.normalize_path(obj.path) for obj in objects]

        async def _put_one(obj: BulkPutObject) -> None:
            await self.put_object(path=obj.path, body=obj.data, file_type=obj.mime_type, private=private)

        # NOTE: unbounded gather — N concurrent S3 requests; aiohttp's
        # default pool (100) is the practical ceiling. A Semaphore-based
        # concurrency cap is a candidate follow-up.
        results = await asyncio.gather(
            *(_put_one(obj) for obj in objects),
            return_exceptions=True,
        )

        failures = [(p, r) for p, r in zip(paths, results) if isinstance(r, BaseException)]
        if not failures:
            return
        uploaded_paths = [p for p, r in zip(paths, results) if not isinstance(r, BaseException)]

        # failure details go to logs only — the exception must not leak
        # paths/error internals to the API consumer
        for path, err in failures:
            logger.error(
                f"{self.__class__.__name__}. bulk_put_objects: upload failed for {path}: {type(err).__name__}: {err}"
            )
        logger.error(
            f"{self.__class__.__name__}. bulk_put_objects: {len(failures)}/{len(objects)} "
            f"uploads failed; rolling back {len(uploaded_paths)} uploaded object(s)"
        )
        for path in uploaded_paths:  # sequential: rare path, keep simple
            try:
                await self._client.delete_object(Bucket=self.bucket_name, Key=path)
                logger.debug(f"{self.__class__.__name__}. bulk_put_objects: {path} has been deleted")
            except Exception:
                logger.warning(
                    f"{self.__class__.__name__}. bulk_put_objects: rollback failed for {path}",
                    exc_info=True,
                )
        first_failure = failures[0][1]
        if isinstance(first_failure, exc.ApiError):
            raise first_failure
        raise exc.ExternalServiceError(
            message="Failed to upload batch: successfully uploaded objects were deleted"
        ) from first_failure

    async def get_object(self, path: S3Path, **kwargs):
        """Download an object from the configured bucket.

        Args:
            path: Relative path to the stored file.
            **kwargs: Additional low-level client kwargs.

        Returns:
            Object content as bytes.

        Raises:
            exc.NotExistError: The S3 key does not exist (404); ``__cause__`` is
                the ``botocore.exceptions.ClientError`` NoSuchKey/404 response,
                or the builtin ``FileNotFoundError`` raised while reading the
                response body.
            exc.ServerError: The response body could not be read due to an
                OS-level error (500); ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code
                (including malformed responses without ``Error.Code``), a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                a transport error, or a body-streaming failure
                (``ResponseStreamingError``/``IncompleteReadError``);
                ``__cause__`` is the original exception.
        """
        try:
            _path = self.normalize_path(path)
            response: dict = await self._client.get_object(Bucket=self.bucket_name, Key=_path, **kwargs)
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"S3 request failed: {path}") from e
        except Exception as e:
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"S3 request failed: {path}") from e
        try:
            result = await response["Body"].read()
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"Failed to read S3 object body: {path}") from e
        except Exception as e:
            raise exc.ExternalServiceError(f"Failed to read S3 object body: {path}") from e
        return result

    async def delete_object(self, path: S3Path, **kwargs):
        """Remove a file from S3.

        Args:
            path: Relative path to the stored file.
            **kwargs: Additional low-level client kwargs.

        Raises:
            exc.NotExistError: The S3 key does not exist (404); ``__cause__`` is
                the ``botocore.exceptions.ClientError`` NoSuchKey/404 response,
                or the builtin ``FileNotFoundError``. Defensive branch:
                standard S3 (and MinIO) DELETE is idempotent — responds 204 and
                does not return ``NoSuchKey`` (see the integration test
                ``test_delete_nonexistent_object_no_error``); the mapping is
                kept for non-standard S3-compatible services.
            exc.ServerError: The request failed due to an OS-level error (500);
                ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code
                (including malformed responses without ``Error.Code``), a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                or a transport error; ``__cause__`` is the original exception.
        """
        try:
            _path = self.normalize_path(path)
            kwargs = compact(kwargs)
            await self._client.delete_object(Bucket=self.bucket_name, Key=_path, **kwargs)
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"S3 request failed: {path}") from e
        except Exception as e:
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"S3 request failed: {path}") from e

    async def head_object(self, path: S3Path, **kwargs) -> dict[str, Any]:
        """Request low-level HEAD info about the object from S3 storage.

        Args:
            path: Relative path to the stored file.
            **kwargs: Additional low-level client kwargs.

        Returns:
            S3 HEAD info dict.

        Raises:
            exc.NotExistError: The S3 key does not exist (404); ``__cause__`` is
                the ``botocore.exceptions.ClientError`` with error code
                ``NoSuchKey`` or ``404``, or the builtin ``FileNotFoundError``.
            exc.ServerError: The request failed due to an OS-level error (500);
                ``__cause__`` is the builtin ``OSError``.
            exc.ExternalServiceError: Any other failure (502) — a
                ``botocore.exceptions.ClientError`` with another error code
                (including malformed responses without ``Error.Code``), a
                ``BotoCoreError`` subclass (timeouts, credentials, checksums),
                or a transport error; ``__cause__`` is the original exception.
        """
        try:
            _path = self.normalize_path(path)
            response: dict = await self._client.head_object(Bucket=self.bucket_name, Key=_path, **kwargs)
            return response
        except exc.ApiError:
            raise
        except FileNotFoundError as e:
            raise exc.NotExistError(f"S3 object not found: {path}") from e
        except OSError as e:
            raise exc.ServerError(f"S3 request failed: {path}") from e
        except Exception as e:
            # Raise proper exception if the file does not exist
            if isinstance(e, ClientError) and self._client_error_code(e) in ("NoSuchKey", "404"):
                raise exc.NotExistError(f"S3 object not found: {path}") from e
            raise exc.ExternalServiceError(f"S3 request failed: {path}") from e

    async def head_object_hash(self, path: S3Path) -> str:
        """Receive the MD5 hash of the file (from the ``ETag`` property).

        Args:
            path: Path to a stored file.

        Returns:
            MD5 hash string (ETag quotes stripped).

        Raises:
            exc.NotExistError: The S3 key does not exist (delegated to
                ``head_object``; ``__cause__`` is the
                ``botocore.exceptions.ClientError`` 404 response, or the
                builtin ``FileNotFoundError``).
            exc.ServerError: The HEAD request failed due to an OS-level error
                (delegated to ``head_object``; 500; ``__cause__`` is the
                builtin ``OSError``).
            exc.ExternalServiceError: Any other failure (delegated to
                ``head_object``; 502 — ``ClientError`` with another error code,
                ``BotoCoreError`` subclass, or transport error; ``__cause__``
                is the original exception), or the HEAD response carries no
                usable ``ETag`` — missing key, ``None``, empty, or non-string
                value, all converged to ``None`` via the standard
                ``dpath_value`` + ``v_opt_string`` extraction route (502 —
                unusable S3 response; explicit raise, no ``__cause__``).
        """
        _path = self.normalize_path(path)
        response = await self.head_object(path=_path)
        # standard extraction route: missing key / None / empty / non-string
        # values all converge to None (dpath default + v_opt_string conversion)
        etag = dpath_value(response, "ETag", req_type=v_opt_string, allow_none=True, default=None)
        if etag is None:
            raise exc.ExternalServiceError("Unable to fetch file hash from received response")
        md5_hash: str = etag.strip('"')
        return md5_hash

    async def object_exists(self, path: S3Path) -> bool:
        """Check whether the file exists in the configured bucket.

        Based on the HEAD request performed by ``head_object_hash``.

        Args:
            path: Path to a stored file.

        Returns:
            True if the object exists, otherwise False (a missing S3 key is
            reported as ``exc.NotExistError`` by ``head_object`` and mapped
            to False here).

        Raises:
            exc.NotExistError: A missing S3 key; mapped to ``False`` here (see
                ``Returns``) — does not escape this method.
            exc.ServerError: The HEAD request failed due to an OS-level error
                (500); propagated from ``head_object_hash``; ``__cause__`` is
                the builtin ``OSError``.
            exc.ExternalServiceError: Any other HEAD failure (502); propagated
                from ``head_object_hash``; ``__cause__`` is the original
                exception.
        """
        try:
            await self.head_object_hash(path)
        except exc.NotExistError:
            return False
        return True
