"""
Tests for lamb/service/aws/s3engine.py
Covers: S3EngineBase, S3Engine, AsyncS3Engine classes, upload body normalization
"""

import io
import pathlib
from unittest.mock import AsyncMock, Mock, patch

import pytest
from botocore.config import Config as BotoConfig
from botocore.exceptions import (
    ClientError,
    EndpointConnectionError,
    NoCredentialsError,
    ResponseStreamingError,
)
from django.core.files.uploadedfile import TemporaryUploadedFile, UploadedFile

from lamb.exc import ExternalServiceError, InvalidParamTypeError, NotExistError, ServerError
from lamb.service.aws.config import S3BucketConfig
from lamb.service.aws.s3engine import AsyncS3Engine, S3Engine, S3EngineBase


class TestS3EngineBase:
    def test_s3_engine_base_init(self):
        """Test S3EngineBase initialization"""
        config = S3BucketConfig(bucket_name="test-bucket")
        engine = S3EngineBase(config)

        assert engine._config == config

    def test_normalize_path_variations(self):
        """Test normalize_path with various path formats"""
        # Normal path
        assert S3EngineBase.normalize_path("folder/file.txt") == "folder/file.txt"

        # Path with leading slash
        assert S3EngineBase.normalize_path("/folder/file.txt") == "folder/file.txt"

        # Path with trailing slash
        assert S3EngineBase.normalize_path("folder/file.txt/") == "folder/file.txt"

        # Path with both leading and trailing slashes
        assert S3EngineBase.normalize_path("/folder/file.txt/") == "folder/file.txt"

        # Path with pathlib object
        assert S3EngineBase.normalize_path(pathlib.Path("folder/file.txt")) == "folder/file.txt"

        # Root level file
        assert S3EngineBase.normalize_path("file.txt") == "file.txt"

        # Nested folders
        assert S3EngineBase.normalize_path("/a/b/c/file.txt/") == "a/b/c/file.txt"

        # Root path collapses to an empty key
        assert S3EngineBase.normalize_path("/") == ""

        # Empty string stays empty
        assert S3EngineBase.normalize_path("") == ""

    def test_bucket_name_property(self):
        """Test bucket_name property"""
        config = S3BucketConfig(bucket_name="test-bucket")
        engine = S3EngineBase(config)

        assert engine.bucket_name == "test-bucket"

    def test_endpoint_url_property(self):
        """Test endpoint_url property"""
        config = S3BucketConfig(endpoint_url="https://s3.example.com")
        engine = S3EngineBase(config)

        assert engine.endpoint_url == "https://s3.example.com"

    def test_bucket_url_property_with_custom_url(self):
        """Test bucket_url property with custom bucket_url"""
        config = S3BucketConfig(bucket_name="test-bucket", bucket_url="https://cdn.example.com/test-bucket/")
        engine = S3EngineBase(config)

        assert engine.bucket_url == "https://cdn.example.com/test-bucket/"

    def test_bucket_url_property_with_region(self):
        """Test bucket_url property with region specified"""
        config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")
        engine = S3EngineBase(config)

        assert engine.bucket_url == "https://s3.us-west-2.amazonaws.com/test-bucket/"

    def test_bucket_url_property_default_case(self):
        """Test bucket_url property default case"""
        config = S3BucketConfig(bucket_name="test-bucket")
        engine = S3EngineBase(config)

        assert engine.bucket_url == "https://test-bucket.s3.amazonaws.com/"

    def test_aws_s3_parse_url_variations(self):
        """Test aws_s3_parse_url with different URL formats"""
        # Standard AWS S3 URL format 1
        region, bucket, path = S3EngineBase.aws_s3_parse_url(
            "https://s3.us-west-2.amazonaws.com/my-bucket/folder/file.txt"
        )
        assert region == "us-west-2"
        assert bucket == "my-bucket"
        assert path == "folder/file.txt"

        # Standard AWS S3 URL format 2
        region, bucket, path = S3EngineBase.aws_s3_parse_url(
            "https://my-bucket.s3-us-west-2.amazonaws.com/folder/file.txt"
        )
        assert region == "us-west-2"
        assert bucket == "my-bucket"
        assert path == "folder/file.txt"

    @patch("lamb.service.aws.s3engine.settings")
    def test_aws_s3_parse_url_with_custom_bucket_url(self, mock_settings):
        """Test aws_s3_parse_url with custom bucket URL from settings"""
        mock_settings.LAMB_AWS_BUCKET_URL = "https://cdn.example.com"

        _region, _bucket, path = S3EngineBase.aws_s3_parse_url("https://cdn.example.com/folder/file.txt")
        assert path == "folder/file.txt"
        # Region and bucket would be None in this case since it's a custom URL

    def test_aws_s3_parse_url_invalid_format(self):
        """Test aws_s3_parse_url with invalid URL format raises ValueError"""
        with pytest.raises(ValueError, match="No S3 url match found"):
            S3EngineBase.aws_s3_parse_url("https://invalid-url.com")


class TestS3Engine:
    def setup_method(self):
        """Setup method for tests"""
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")
        self.engine = S3Engine(config=self.config)

    @patch("lamb.service.aws.s3engine.boto3.client")
    def test_construct_sync_client_basic(self, mock_boto3_client):
        """Test construct_sync_client method basic functionality"""
        mock_client = Mock()
        mock_boto3_client.return_value = mock_client

        config = S3BucketConfig(
            region_name="us-west-2",
            access_key="access_key",
            secret_key="secret_key",
            endpoint_url="https://s3.example.com",
        )

        result = S3Engine.construct_sync_client(config)

        assert result == mock_client
        args, kwargs = mock_boto3_client.call_args
        assert args == ("s3",)
        assert kwargs["region_name"] == "us-west-2"
        assert kwargs["aws_access_key_id"] == "access_key"
        assert kwargs["aws_secret_access_key"] == "secret_key"
        assert kwargs["endpoint_url"] == "https://s3.example.com"
        boto_config = kwargs["config"]
        assert isinstance(boto_config, BotoConfig)
        assert boto_config.signature_version == "s3v4"
        assert boto_config.request_checksum_calculation == "when_required"
        assert boto_config.response_checksum_validation == "when_required"

    @patch("lamb.service.aws.s3engine.boto3.client")
    @patch("lamb.service.aws.s3engine.logger")
    def test_construct_sync_client_with_signature_host(self, mock_logger, mock_boto3_client):
        """Test construct_sync_client method with signature_host"""
        mock_client = Mock()
        mock_boto3_client.return_value = mock_client

        config = S3BucketConfig(
            region_name="us-west-2", access_key="access_key", secret_key="secret_key", signature_host="s3.example.com"
        )

        result = S3Engine.construct_sync_client(config)

        assert result == mock_client
        # Should register event handler for signature host
        mock_client.meta.events.register.assert_called_once()
        assert "before-sign.s3.GetObject" in mock_client.meta.events.register.call_args[0]
        mock_logger.warning.assert_called()

    def test_generate_public_url_with_bucket_url(self):
        """Test generate_public_url method with bucket_url"""
        config = S3BucketConfig(bucket_name="test-bucket", bucket_url="https://cdn.example.com/test-bucket/")
        engine = S3Engine(config=config)

        result = engine.generate_public_url("folder/file.txt")

        assert result == "https://cdn.example.com/test-bucket/folder/file.txt"

    def test_generate_public_url_without_bucket_url(self):
        """Test generate_public_url method without bucket_url"""
        config = S3BucketConfig(bucket_name="test-bucket")
        engine = S3Engine(config=config)

        result = engine.generate_public_url("folder/file.txt")

        assert result == "https://test-bucket.s3.amazonaws.com/folder/file.txt"


# NOTE: TestS3EngineIntegration removed — integration tests are covered by
# tests/integration/service/aws/test_s3engine_integration.py


@pytest.mark.asyncio
class TestAsyncS3Engine:
    def setup_method(self):
        """Setup method for tests"""
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")

    async def test_async_s3_engine_init(self):
        """Test AsyncS3Engine initialization"""
        engine = AsyncS3Engine(config=self.config)

        assert engine._config == self.config
        assert engine._external_client is None
        assert engine._managed_client is None

    async def test_async_s3_engine_with_external_client(self):
        """Test AsyncS3Engine initialization with external client"""
        mock_client = Mock()
        engine = AsyncS3Engine(config=self.config, client=mock_client)

        assert engine._external_client == mock_client
        assert engine._managed_client is None

    @patch("lamb.service.aws.s3engine.aioboto3.Session")
    async def test_construct_async_creator(self, mock_session_class):
        """Test construct_async_creator static method"""
        mock_session = Mock()
        mock_session_class.return_value = mock_session
        mock_session.client = Mock()

        config = S3BucketConfig(
            region_name="us-west-2",
            access_key="access_key",
            secret_key="secret_key",
            endpoint_url="https://s3.example.com",
            connect_timeout=30.0,
            read_timeout=60.0,
        )

        AsyncS3Engine.construct_async_creator(config)

        # Should create a session with correct parameters
        mock_session_class.assert_called_once_with(aws_access_key_id="access_key", aws_secret_access_key="secret_key")


class TestS3EngineMethods:
    """Test individual methods of S3Engine with mocked clients"""

    def setup_method(self):
        """Setup method for tests"""
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")
        self.engine = S3Engine(config=self.config)

    @patch.object(S3Engine, "_sync_client")
    def test_put_object_with_bytes_data(self, mock_sync_client):
        """Test put_object method with bytes data"""
        mock_sync_client.put_object.return_value = {"ETag": '"abc123"'}

        result = self.engine.put_object(
            body=b"test data", path="folder/file.txt", file_type="text/plain", private=False
        )

        assert result == "abc123"
        mock_sync_client.put_object.assert_called_once_with(
            Bucket="test-bucket", ACL="public-read", Body=b"test data", Key="folder/file.txt", ContentType="text/plain"
        )

    @patch.object(S3Engine, "_sync_client")
    def test_put_object_with_private_flag(self, mock_sync_client):
        """Test put_object method with private flag set to True"""
        mock_sync_client.put_object.return_value = {"ETag": '"xyz789"'}

        result = self.engine.put_object(
            body=b"private data", path="folder/private.txt", file_type="text/plain", private=True
        )

        assert result == "xyz789"
        mock_sync_client.put_object.assert_called_once_with(
            Bucket="test-bucket",
            ACL="private",
            Body=b"private data",
            Key="folder/private.txt",
            ContentType="text/plain",
        )

    @patch.object(S3Engine, "_sync_client")
    def test_get_object_success(self, mock_sync_client):
        """Test get_object method success case"""
        mock_body = Mock()
        mock_body.read.return_value = b"retrieved data"
        mock_sync_client.get_object.return_value = {"Body": mock_body}

        result = self.engine.get_object("folder/file.txt")

        assert result == b"retrieved data"
        mock_sync_client.get_object.assert_called_once_with(Bucket="test-bucket", Key="folder/file.txt")

    @patch.object(S3Engine, "_sync_client")
    def test_get_object_not_found(self, mock_sync_client):
        """Test get_object method raises NotExistError when object not found"""
        # Create a proper ClientError
        mock_error = ClientError(error_response={"Error": {"Code": "NoSuchKey"}}, operation_name="GetObject")
        mock_sync_client.get_object.side_effect = mock_error

        with pytest.raises(NotExistError) as exc_info:
            self.engine.get_object("folder/nonexistent.txt")

        assert exc_info.value.__cause__ is mock_error
        assert exc_info.value.status_code == 404

    @patch.object(S3Engine, "_sync_client")
    def test_delete_object_success(self, mock_sync_client):
        """Test delete_object method success case"""
        self.engine.delete_object("folder/file.txt")

        mock_sync_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="folder/file.txt")

    @patch.object(S3Engine, "_sync_client")
    def test_head_object_success(self, mock_sync_client):
        """Test head_object method success case"""
        mock_response = {"ETag": '"abc123"', "ContentLength": 100}
        mock_sync_client.head_object.return_value = mock_response

        result = self.engine.head_object("folder/file.txt")

        assert result == mock_response
        mock_sync_client.head_object.assert_called_once_with(Bucket="test-bucket", Key="folder/file.txt")

    @patch.object(S3Engine, "_sync_client")
    def test_head_object_not_found(self, mock_sync_client):
        """Test head_object method raises NotExistError when object not found"""
        # Create a proper ClientError
        mock_error = ClientError(error_response={"Error": {"Code": "404"}}, operation_name="HeadObject")
        mock_sync_client.head_object.side_effect = mock_error

        with pytest.raises(NotExistError) as exc_info:
            self.engine.head_object("folder/nonexistent.txt")

        assert exc_info.value.__cause__ is mock_error
        assert exc_info.value.status_code == 404

    @patch.object(S3Engine, "head_object")
    def test_head_object_hash_success(self, mock_head_object):
        """Test head_object_hash method success case"""
        mock_head_object.return_value = {"ETag": '"abc123"'}

        result = self.engine.head_object_hash("folder/file.txt")

        assert result == "abc123"

    @patch.object(S3Engine, "head_object")
    def test_head_object_hash_missing_etag(self, mock_head_object):
        """Test head_object_hash raises ExternalServiceError when ETag missing"""
        # standard extraction route (dpath_value + v_opt_string): missing key
        # converges to None → explicit raise, no __cause__ to chain
        mock_head_object.return_value = {"ContentLength": 100}

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            self.engine.head_object_hash("folder/file.txt")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(S3Engine, "head_object")
    def test_head_object_hash_etag_none_raises(self, mock_head_object):
        """ETag present but None: converges to None via v_opt_string → 502"""
        mock_head_object.return_value = {"ETag": None}

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            self.engine.head_object_hash("folder/file.txt")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(S3Engine, "head_object")
    def test_head_object_hash_etag_non_string_raises(self, mock_head_object):
        """ETag present but non-string (int): v_opt_string raises
        InvalidParamTypeError, which dpath's default route swallows → None →
        502 (no raw AttributeError, no 400 escape)"""
        mock_head_object.return_value = {"ETag": 123}

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            self.engine.head_object_hash("folder/file.txt")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(S3Engine, "head_object")
    def test_head_object_hash_etag_empty_raises(self, mock_head_object):
        """ETag present but empty: v_opt_string empty_as_none → None → 502"""
        mock_head_object.return_value = {"ETag": ""}

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            self.engine.head_object_hash("folder/file.txt")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(S3Engine, "head_object_hash")
    def test_object_exists_true(self, mock_head_object_hash):
        """Test object_exists method when object exists"""
        mock_head_object_hash.return_value = "abc123"

        result = self.engine.object_exists("folder/file.txt")

        assert result is True

    @patch.object(S3Engine, "head_object_hash")
    def test_object_exists_false(self, mock_head_object_hash):
        """Test object_exists method when object does not exist (head raises NotExistError)"""
        mock_head_object_hash.side_effect = NotExistError("S3 object not found: folder/nonexistent.txt")

        result = self.engine.object_exists("folder/nonexistent.txt")

        assert result is False

    @patch.object(S3Engine, "_sync_client")
    def test_generate_presigned_url_success(self, mock_sync_client):
        """Test generate_presigned_url method success case"""
        mock_sync_client.generate_presigned_url.return_value = "https://presigned-url.example.com"

        config = S3BucketConfig(bucket_name="test-bucket", bucket_url="https://cdn.example.com/")
        engine = S3Engine(config=config)

        result = engine.generate_presigned_url("folder/file.txt", expires_in=3600)

        assert result == "https://presigned-url.example.com"
        mock_sync_client.generate_presigned_url.assert_called_once_with(
            ClientMethod="get_object", Params={"Bucket": "test-bucket", "Key": "folder/file.txt"}, ExpiresIn=3600
        )


class TestPrepareBody:
    """S3EngineBase._prepare_body — sync normalization ladder (staticmethod)"""

    def test_bytes_body_returned_as_bytes(self):
        result = S3EngineBase._prepare_body(b"raw")

        assert result == b"raw"
        assert isinstance(result, bytes)

    def test_bytearray_converted_to_bytes(self):
        result = S3EngineBase._prepare_body(bytearray(b"abc"))

        assert result == b"abc"
        assert type(result) is bytes

    def test_memoryview_converted_to_bytes(self):
        result = S3EngineBase._prepare_body(memoryview(b"abc"))

        assert result == b"abc"
        assert type(result) is bytes

    def test_uploaded_file_cursor_at_eof_is_rewound(self):
        # Django leaves the cursor at EOF after the upload was written —
        # guarded seek(0) rewinds it and the full content is read
        upload = UploadedFile(file=io.BytesIO(b"uploaded payload"), name="f.txt")
        upload.seek(len(b"uploaded payload"))
        assert upload.tell() == len(b"uploaded payload")

        result = S3EngineBase._prepare_body(upload)

        assert result == b"uploaded payload"

    def test_uploaded_file_seek_failure_reads_from_current_position(self):
        # seek raising OSError is suppressed — read() proceeds from the current position
        class UnseekableUpload(UploadedFile):
            def seek(self, *args, **kwargs):
                raise OSError("not seekable")

        upload = UnseekableUpload(file=io.BytesIO(b"from zero"), name="f.txt")

        assert S3EngineBase._prepare_body(upload) == b"from zero"

    def test_str_path_read_into_bytes(self, tmp_path):
        target = tmp_path / "payload.bin"
        target.write_bytes(b"file payload")

        assert S3EngineBase._prepare_body(str(target)) == b"file payload"

    def test_pathlib_path_read_into_bytes(self, tmp_path):
        target = tmp_path / "payload.bin"
        target.write_bytes(b"path payload")

        assert S3EngineBase._prepare_body(target) == b"path payload"

    def test_missing_path_raises_not_exist_from_file_not_found(self, tmp_path):
        missing = tmp_path / "missing.bin"

        with pytest.raises(NotExistError) as exc_info:
            S3EngineBase._prepare_body(str(missing))

        assert isinstance(exc_info.value.__cause__, FileNotFoundError)
        assert exc_info.value.status_code == 404

    def test_temporary_uploaded_file_read_via_temporary_file_path(self):
        # TemporaryUploadedFile subclasses UploadedFile — the ladder checks it
        # first and reads it via temporary_file_path() (a real file on disk)
        upload = TemporaryUploadedFile(
            name="payload.bin",
            content_type="application/octet-stream",
            size=len(b"temp payload"),
            charset="utf-8",
        )
        try:
            upload.file.write(b"temp payload")
            upload.file.flush()

            result = S3EngineBase._prepare_body(upload)

            assert result == b"temp payload"
        finally:
            upload.close()

    def test_borrowed_stream_passthrough_never_closed(self):
        # File-like with .read() is the caller's property: returned as-is, never closed
        stream = io.BytesIO(b"borrowed")

        result = S3EngineBase._prepare_body(stream)

        assert result is stream
        assert not stream.closed
        assert result.read() == b"borrowed"

    def test_unsupported_type_raises_invalid_param_type(self):
        with pytest.raises(InvalidParamTypeError) as exc_info:
            S3EngineBase._prepare_body(12345)

        assert exc_info.value.status_code == 400


@pytest.mark.asyncio
class TestPrepareBodyAsync:
    """AsyncS3Engine._prepare_body_async — async ladder: path-like via aiofiles,
    everything else delegates to the sync ladder"""

    async def test_str_path_read_into_bytes(self, tmp_path):
        target = tmp_path / "payload.bin"
        target.write_bytes(b"async file payload")

        result = await AsyncS3Engine._prepare_body_async(str(target))

        assert result == b"async file payload"

    async def test_pathlib_path_read_into_bytes(self, tmp_path):
        target = tmp_path / "payload.bin"
        target.write_bytes(b"async path payload")

        result = await AsyncS3Engine._prepare_body_async(target)

        assert result == b"async path payload"

    async def test_missing_path_raises_not_exist_from_file_not_found(self, tmp_path):
        missing = tmp_path / "missing.bin"

        with pytest.raises(NotExistError) as exc_info:
            await AsyncS3Engine._prepare_body_async(str(missing))

        assert isinstance(exc_info.value.__cause__, FileNotFoundError)

    async def test_temporary_uploaded_file_read_via_temporary_file_path(self):
        upload = TemporaryUploadedFile(
            name="payload.bin",
            content_type="application/octet-stream",
            size=len(b"temp payload"),
            charset="utf-8",
        )
        try:
            upload.file.write(b"temp payload")
            upload.file.flush()

            result = await AsyncS3Engine._prepare_body_async(upload)

            assert result == b"temp payload"
        finally:
            upload.close()

    async def test_bytes_delegates_to_sync_ladder(self):
        assert await AsyncS3Engine._prepare_body_async(b"raw") == b"raw"

    async def test_bytearray_converted_to_bytes(self):
        # explicit async-side pin: if the ladder ever stops delegating buffer
        # types to the sync implementation, this test fails instead of drifting
        result = await AsyncS3Engine._prepare_body_async(bytearray(b"abc"))

        assert result == b"abc"
        assert type(result) is bytes

    async def test_memoryview_converted_to_bytes(self):
        result = await AsyncS3Engine._prepare_body_async(memoryview(b"abc"))

        assert result == b"abc"
        assert type(result) is bytes

    async def test_borrowed_stream_passthrough_never_closed(self):
        stream = io.BytesIO(b"borrowed")

        result = await AsyncS3Engine._prepare_body_async(stream)

        assert result is stream
        assert not stream.closed

    async def test_unsupported_type_raises_invalid_param_type(self):
        with pytest.raises(InvalidParamTypeError):
            await AsyncS3Engine._prepare_body_async(object())


class TestS3EnginePutObjectBody:
    """S3Engine.put_object — body normalization before the single client call"""

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")
        self.engine = S3Engine(config=self.config)

    @patch.object(S3Engine, "_sync_client")
    def test_str_path_body_read_into_bytes(self, mock_sync_client, tmp_path):
        target = tmp_path / "payload.bin"
        target.write_bytes(b"file body")
        mock_sync_client.put_object.return_value = {"ETag": '"etag-file"'}

        result = self.engine.put_object(
            body=str(target), path="/folder/file.bin/", file_type="application/octet-stream"
        )

        assert result == "etag-file"
        mock_sync_client.put_object.assert_called_once_with(
            Bucket="test-bucket",
            ACL="public-read",
            Body=b"file body",
            Key="folder/file.bin",
            ContentType="application/octet-stream",
        )

    @patch.object(S3Engine, "_sync_client")
    def test_uploaded_file_body_read_from_eof(self, mock_sync_client):
        upload = UploadedFile(file=io.BytesIO(b"upload body"), name="f.txt")
        upload.seek(len(b"upload body"))  # cursor at EOF — the seek(0) fix
        mock_sync_client.put_object.return_value = {"ETag": '"etag-upload"'}

        result = self.engine.put_object(body=upload, path="folder/f.txt", file_type="text/plain")

        assert result == "etag-upload"
        assert mock_sync_client.put_object.call_args[1]["Body"] == b"upload body"

    @patch.object(S3Engine, "_sync_client")
    def test_missing_file_type_sent_as_empty_string(self, mock_sync_client):
        mock_sync_client.put_object.return_value = {"ETag": '"e"'}

        self.engine.put_object(body=b"x", path="folder/x")

        assert mock_sync_client.put_object.call_args[1]["ContentType"] == ""

    @patch.object(S3Engine, "_sync_client")
    def test_missing_path_body_raises_not_exist_before_client_call(self, mock_sync_client, tmp_path):
        missing = tmp_path / "nope.bin"

        with pytest.raises(NotExistError) as exc_info:
            self.engine.put_object(body=str(missing), path="folder/x.bin")

        assert isinstance(exc_info.value.__cause__, FileNotFoundError)
        mock_sync_client.put_object.assert_not_called()

    @patch.object(S3Engine, "_sync_client")
    def test_unsupported_body_raises_before_client_call(self, mock_sync_client):
        with pytest.raises(InvalidParamTypeError):
            self.engine.put_object(body=object(), path="folder/x")

        mock_sync_client.put_object.assert_not_called()


class TestS3EngineBulkPutObjects:
    """S3Engine.bulk_put_objects — sequential upload, best-effort rollback, lamb-error pass-through"""

    BULK_FAILURE_MESSAGE = "Failed to upload batch: successfully uploaded objects were deleted"

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")
        self.engine = S3Engine(config=self.config)

    @staticmethod
    def _items():
        return [
            Mock(path="bulk/1.txt", data=b"d1", mime_type="text/plain"),
            Mock(path="bulk/2.txt", data=b"d2", mime_type="text/plain"),
            Mock(path="/bulk/3.txt/", data=b"d3", mime_type=None),
        ]

    @patch.object(S3Engine, "_sync_client")
    def test_success_uploads_all_items(self, mock_sync_client):
        mock_sync_client.put_object.side_effect = [
            {"ETag": '"e1"'},
            {"ETag": '"e2"'},
            {"ETag": '"e3"'},
        ]

        self.engine.bulk_put_objects(self._items())

        assert mock_sync_client.put_object.call_count == 3
        calls = mock_sync_client.put_object.call_args_list
        # keys normalized; mime_type None -> ContentType ""
        assert [call[1]["Key"] for call in calls] == ["bulk/1.txt", "bulk/2.txt", "bulk/3.txt"]
        assert [call[1]["ContentType"] for call in calls] == ["text/plain", "text/plain", ""]
        mock_sync_client.delete_object.assert_not_called()

    @patch.object(S3Engine, "_sync_client")
    def test_empty_iterable_makes_no_calls(self, mock_sync_client):
        self.engine.bulk_put_objects([])

        mock_sync_client.put_object.assert_not_called()
        mock_sync_client.delete_object.assert_not_called()

    @patch.object(S3Engine, "_sync_client")
    def test_mixed_body_types_in_one_batch(self, mock_sync_client, tmp_path):
        # every supported body type in a single batch: bytes, str path,
        # pathlib.Path, TemporaryUploadedFile, UploadedFile (EOF cursor),
        # borrowed stream
        str_file = tmp_path / "from_str.txt"
        str_file.write_bytes(b"from-str")
        path_file = tmp_path / "from_path.txt"
        path_file.write_bytes(b"from-path")

        temp_upload = TemporaryUploadedFile(
            name="temp.txt",
            content_type="text/plain",
            size=len(b"from-temp"),
            charset="utf-8",
        )
        try:
            temp_upload.file.write(b"from-temp")
            temp_upload.file.flush()

            eof_upload = UploadedFile(file=io.BytesIO(b"from-uploaded"), name="uploaded.txt", content_type="text/plain")
            eof_upload.seek(len(b"from-uploaded"))  # cursor left at EOF

            borrowed = io.BytesIO(b"from-borrowed")

            items = [
                Mock(path="bulk/bytes.txt", data=b"raw-bytes", mime_type="text/plain"),
                Mock(path="bulk/str.txt", data=str(str_file), mime_type="text/plain"),
                Mock(path="bulk/path.txt", data=path_file, mime_type="text/plain"),
                Mock(path="bulk/temp.txt", data=temp_upload, mime_type="text/plain"),
                Mock(path="bulk/uploaded.txt", data=eof_upload, mime_type="text/plain"),
                Mock(path="bulk/borrowed.txt", data=borrowed, mime_type="text/plain"),
            ]

            self.engine.bulk_put_objects(items)

            bodies = [call[1]["Body"] for call in mock_sync_client.put_object.call_args_list]
            assert bodies == [
                b"raw-bytes",
                b"from-str",
                b"from-path",
                b"from-temp",
                b"from-uploaded",
                borrowed,  # borrowed stream passed through as-is (identity)
            ]
        finally:
            temp_upload.close()

    @patch.object(S3Engine, "_sync_client")
    def test_failure_rolls_back_and_passes_lamb_error_through(self, mock_sync_client, caplog):
        # client-level ClientError is wrapped by put_object into ExternalServiceError
        # (a lamb ApiError) — bulk must re-raise it as-is after the rollback
        boom = ClientError({"Error": {"Code": "InternalError"}}, "PutObject")
        mock_sync_client.put_object.side_effect = [
            {"ETag": '"e1"'},
            boom,
            {"ETag": '"e3"'},  # never reached — the loop aborts on first failure
        ]

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.bulk_put_objects(self._items())

        err = exc_info.value
        # put_object's wrapping, not the batch literal; no error_details (details must not leak)
        assert err.message == "Failed to upload object: bulk/2.txt"
        assert err.error_details is None
        assert err.status_code == 502
        # __cause__ is the original ClientError
        assert err.__cause__ is boom
        # rollback deletes only the already-uploaded first key
        mock_sync_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="bulk/1.txt")
        # failure details logged with the class prefix
        assert any("S3Engine. bulk_put_objects:" in record.getMessage() for record in caplog.records)

    @patch.object(S3Engine, "_sync_client")
    def test_non_lamb_failure_wrapped_with_batch_message(self, mock_sync_client):
        # Design A: put_object wraps every client failure itself, so bulk's
        # wrap branch catches a non-ApiError failure from put_object itself
        # (simulated here by replacing put_object)
        boom = RuntimeError("boom")
        self.engine.put_object = Mock(side_effect=[None, boom])

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.bulk_put_objects(self._items())

        err = exc_info.value
        assert err.message == self.BULK_FAILURE_MESSAGE
        assert err.error_details is None
        assert err.status_code == 502
        assert err.__cause__ is boom
        mock_sync_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="bulk/1.txt")

    @patch.object(S3Engine, "_sync_client")
    def test_client_runtime_error_wrapped_by_put_passed_through_bulk(self, mock_sync_client):
        # Design A closed surface: a client-level RuntimeError is caught by
        # put_object's catch-all (per-object ExternalServiceError) — bulk
        # passes the ApiError through unchanged
        boom = RuntimeError("boom")
        mock_sync_client.put_object.side_effect = [
            {"ETag": '"e1"'},
            boom,
        ]

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.bulk_put_objects(self._items())

        err = exc_info.value
        assert err.message == "Failed to upload object: bulk/2.txt"
        assert err.__cause__ is boom
        mock_sync_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="bulk/1.txt")

    @patch.object(S3Engine, "_sync_client")
    def test_rollback_errors_logged_never_raised(self, mock_sync_client, caplog):
        boom = ClientError({"Error": {"Code": "InternalError"}}, "PutObject")
        mock_sync_client.put_object.side_effect = [
            {"ETag": '"e1"'},
            boom,
        ]
        mock_sync_client.delete_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "DeleteObject")

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.bulk_put_objects(self._items())

        # put_object wrapped the ClientError (ApiError) — passed through unchanged
        assert exc_info.value.__cause__ is boom
        mock_sync_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="bulk/1.txt")
        assert any("rollback failed" in record.getMessage() for record in caplog.records)


@pytest.mark.asyncio
class TestAsyncS3EnginePutObjectBody:
    """AsyncS3Engine.put_object — normalization (aiofiles for path-like) before the single client call"""

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")

    async def test_str_path_body_read_via_aiofiles(self, tmp_path):
        client = AsyncMock()
        client.put_object.return_value = {"ETag": '"async-etag"'}
        engine = AsyncS3Engine(config=self.config, client=client)
        target = tmp_path / "payload.bin"
        target.write_bytes(b"async file body")

        result = await engine.put_object(path="/folder/a.bin/", body=str(target), file_type="application/octet-stream")

        assert result == "async-etag"
        client.put_object.assert_awaited_once_with(
            Bucket="test-bucket",
            ACL="public-read",
            Body=b"async file body",
            Key="folder/a.bin",
            ContentType="application/octet-stream",
        )

    async def test_file_type_has_no_default(self):
        # pre-existing quirk: async put_object requires file_type (no default)
        client = AsyncMock()
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(TypeError):
            engine.put_object(path="folder/a.bin", body=b"x")

    async def test_missing_path_body_raises_not_exist_before_client_call(self, tmp_path):
        client = AsyncMock()
        engine = AsyncS3Engine(config=self.config, client=client)
        missing = tmp_path / "nope.bin"

        with pytest.raises(NotExistError) as exc_info:
            await engine.put_object(path="folder/a.bin", body=str(missing), file_type=None)

        assert isinstance(exc_info.value.__cause__, FileNotFoundError)
        client.put_object.assert_not_awaited()

    async def test_unsupported_body_raises_before_client_call(self):
        client = AsyncMock()
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(InvalidParamTypeError):
            await engine.put_object(path="folder/a.bin", body=object(), file_type=None)

        client.put_object.assert_not_awaited()


@pytest.mark.asyncio
class TestAsyncS3EngineBulkPutObjects:
    """AsyncS3Engine.bulk_put_objects — gather(return_exceptions=True), best-effort rollback, lamb-error pass-through"""

    BULK_FAILURE_MESSAGE = "Failed to upload batch: successfully uploaded objects were deleted"

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")

    @staticmethod
    def _items():
        return [
            Mock(path="bulk/a1.txt", data=b"d1", mime_type="text/plain"),
            Mock(path="bulk/a2.txt", data=b"d2", mime_type="text/plain"),
            Mock(path="bulk/a3.txt", data=b"d3", mime_type="text/plain"),
        ]

    async def test_success_uploads_all_items(self):
        client = AsyncMock()
        client.put_object.return_value = {"ETag": '"e"'}
        engine = AsyncS3Engine(config=self.config, client=client)

        await engine.bulk_put_objects(self._items())

        assert client.put_object.await_count == 3
        client.delete_object.assert_not_awaited()

    async def test_empty_iterable_makes_no_calls(self):
        client = AsyncMock()
        engine = AsyncS3Engine(config=self.config, client=client)

        await engine.bulk_put_objects([])

        client.put_object.assert_not_awaited()
        client.delete_object.assert_not_awaited()

    async def test_mixed_body_types_in_one_batch(self, tmp_path):
        # every supported body type in a single async batch: bytes, str path
        # (via aiofiles), pathlib.Path, TemporaryUploadedFile, UploadedFile
        # (EOF cursor), borrowed sync stream (delegated to the sync ladder)
        str_file = tmp_path / "from_str.txt"
        str_file.write_bytes(b"from-str")
        path_file = tmp_path / "from_path.txt"
        path_file.write_bytes(b"from-path")

        temp_upload = TemporaryUploadedFile(
            name="temp.txt",
            content_type="text/plain",
            size=len(b"from-temp"),
            charset="utf-8",
        )
        try:
            temp_upload.file.write(b"from-temp")
            temp_upload.file.flush()

            eof_upload = UploadedFile(file=io.BytesIO(b"from-uploaded"), name="uploaded.txt", content_type="text/plain")
            eof_upload.seek(len(b"from-uploaded"))  # cursor left at EOF

            borrowed = io.BytesIO(b"from-borrowed")

            items = [
                Mock(path="bulk/bytes.txt", data=b"raw-bytes", mime_type="text/plain"),
                Mock(path="bulk/str.txt", data=str(str_file), mime_type="text/plain"),
                Mock(path="bulk/path.txt", data=path_file, mime_type="text/plain"),
                Mock(path="bulk/temp.txt", data=temp_upload, mime_type="text/plain"),
                Mock(path="bulk/uploaded.txt", data=eof_upload, mime_type="text/plain"),
                Mock(path="bulk/borrowed.txt", data=borrowed, mime_type="text/plain"),
            ]

            client = AsyncMock()
            client.put_object.return_value = {"ETag": '"e"'}
            engine = AsyncS3Engine(config=self.config, client=client)
            await engine.bulk_put_objects(items)

            # gather is concurrent — call order is not deterministic; compare
            # per-key payloads instead (borrowed stream compared by identity)
            calls = {call[1]["Key"]: call[1]["Body"] for call in client.put_object.await_args_list}
            assert calls == {
                "bulk/bytes.txt": b"raw-bytes",
                "bulk/str.txt": b"from-str",
                "bulk/path.txt": b"from-path",
                "bulk/temp.txt": b"from-temp",
                "bulk/uploaded.txt": b"from-uploaded",
                "bulk/borrowed.txt": borrowed,
            }
        finally:
            temp_upload.close()

    async def test_first_lamb_failure_raised_unchanged(self, caplog):
        client = AsyncMock()
        boom_first = InvalidParamTypeError("bad first")
        boom_third = NotExistError("bad third")
        client.put_object.side_effect = [boom_first, {"ETag": '"e2"'}, boom_third]
        engine = AsyncS3Engine(config=self.config, client=client)

        # first failure in input order is a lamb error — re-raised as-is, not wrapped
        with pytest.raises(InvalidParamTypeError) as exc_info:
            await engine.bulk_put_objects(self._items())

        assert exc_info.value is boom_first
        # rollback deletes only the successfully uploaded second key
        client.delete_object.assert_awaited_once_with(Bucket="test-bucket", Key="bulk/a2.txt")
        assert any("AsyncS3Engine. bulk_put_objects:" in record.getMessage() for record in caplog.records)

    async def test_non_lamb_failure_wrapped_with_batch_message(self):
        # Design A: put_object wraps every client failure itself, so bulk's
        # wrap branch catches a non-ApiError failure from put_object itself
        # (simulated here by replacing put_object)
        boom = RuntimeError("boom")
        client = AsyncMock()
        engine = AsyncS3Engine(config=self.config, client=client)
        engine.put_object = AsyncMock(side_effect=[None, boom, None])

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.bulk_put_objects(self._items())

        err = exc_info.value
        assert err.message == self.BULK_FAILURE_MESSAGE
        assert err.error_details is None
        assert err.status_code == 502
        assert err.__cause__ is boom
        # rollback deletes both successfully uploaded keys (gather: all items ran)
        deleted_keys = {call[1]["Key"] for call in client.delete_object.await_args_list}
        assert deleted_keys == {"bulk/a1.txt", "bulk/a3.txt"}

    async def test_client_runtime_error_wrapped_by_put_passed_through_bulk(self):
        # Design A closed surface: a client-level RuntimeError is caught by
        # put_object's catch-all (per-object ExternalServiceError) — bulk
        # passes the ApiError through unchanged
        boom = RuntimeError("boom")
        client = AsyncMock()
        client.put_object.side_effect = [
            {"ETag": '"e1"'},
            boom,
            {"ETag": '"e3"'},
        ]
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.bulk_put_objects(self._items())

        err = exc_info.value
        assert err.message == "Failed to upload object: bulk/a2.txt"
        assert err.__cause__ is boom
        deleted_keys = {call[1]["Key"] for call in client.delete_object.await_args_list}
        assert deleted_keys == {"bulk/a1.txt", "bulk/a3.txt"}

    async def test_rollback_errors_logged_never_raised(self):
        boom = ClientError({"Error": {"Code": "InternalError"}}, "PutObject")
        client = AsyncMock()
        client.put_object.side_effect = [
            {"ETag": '"e1"'},
            boom,
            {"ETag": '"e3"'},
        ]
        client.delete_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "DeleteObject")
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.bulk_put_objects(self._items())

        # put_object wrapped the ClientError (ApiError) — passed through unchanged
        assert exc_info.value.__cause__ is boom
        # both uploaded keys (a1, a3) attempted for rollback despite delete failures
        assert client.delete_object.await_count == 2


class TestS3EngineErrorSurface:
    """S3Engine — unified error wrapping around client calls (sync)"""

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")
        self.engine = S3Engine(config=self.config)

    @staticmethod
    def _client_error(code, operation="PutObject"):
        return ClientError({"Error": {"Code": code}}, operation)

    @patch.object(S3Engine, "_sync_client")
    def test_put_object_client_error_wrapped(self, mock_sync_client):
        boom = self._client_error("InternalError")
        mock_sync_client.put_object.side_effect = boom

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.put_object(body=b"x", path="folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "Failed to upload object: folder/x"

    @patch.object(S3Engine, "_sync_client")
    def test_put_object_oserror_wrapped(self, mock_sync_client):
        boom = PermissionError("denied")
        mock_sync_client.put_object.side_effect = boom

        with pytest.raises(ServerError) as exc_info:
            self.engine.put_object(body=b"x", path="folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 500

    @patch.object(S3Engine, "_sync_client")
    def test_put_object_file_not_found_mapped(self, mock_sync_client):
        boom = FileNotFoundError("gone")
        mock_sync_client.put_object.side_effect = boom

        with pytest.raises(NotExistError) as exc_info:
            self.engine.put_object(body=b"x", path="folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 404

    @patch.object(S3Engine, "_sync_client")
    def test_get_object_client_error_wrapped(self, mock_sync_client):
        boom = self._client_error("AccessDenied", "GetObject")
        mock_sync_client.get_object.side_effect = boom

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "S3 request failed: folder/x"

    @patch.object(S3Engine, "_sync_client")
    def test_get_object_malformed_error_wrapped(self, mock_sync_client):
        # Design A closed surface: the re-raise guard is gone — a malformed
        # ClientError (no Error.Code) is wrapped with the original as __cause__
        boom = ClientError({}, "GetObject")
        mock_sync_client.get_object.side_effect = boom

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "S3 request failed: folder/x"

    @patch.object(S3Engine, "_sync_client")
    def test_get_object_body_read_oserror_wrapped(self, mock_sync_client):
        body = Mock()
        body.read.side_effect = OSError("read failed")
        mock_sync_client.get_object.return_value = {"Body": body}

        with pytest.raises(ServerError) as exc_info:
            self.engine.get_object("folder/x")

        assert exc_info.value.status_code == 500
        assert isinstance(exc_info.value.__cause__, OSError)

    @patch.object(S3Engine, "_sync_client")
    def test_delete_object_not_found_mapped(self, mock_sync_client):
        boom = self._client_error("NoSuchKey", "DeleteObject")
        mock_sync_client.delete_object.side_effect = boom

        with pytest.raises(NotExistError) as exc_info:
            self.engine.delete_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 404

    @patch.object(S3Engine, "_sync_client")
    def test_head_object_client_error_wrapped(self, mock_sync_client):
        boom = self._client_error("InternalError", "HeadObject")
        mock_sync_client.head_object.side_effect = boom

        with pytest.raises(ExternalServiceError) as exc_info:
            self.engine.head_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502


@pytest.mark.asyncio
class TestAsyncS3EngineErrorSurface:
    """AsyncS3Engine — unified error wrapping around client calls (async)"""

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")

    @staticmethod
    def _client_error(code, operation="PutObject"):
        return ClientError({"Error": {"Code": code}}, operation)

    async def test_put_object_client_error_wrapped(self):
        boom = self._client_error("InternalError")
        client = AsyncMock()
        client.put_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.put_object(path="folder/x", body=b"x", file_type=None)

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "Failed to upload object: folder/x"

    async def test_put_object_oserror_wrapped(self):
        boom = PermissionError("denied")
        client = AsyncMock()
        client.put_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ServerError) as exc_info:
            await engine.put_object(path="folder/x", body=b"x", file_type=None)

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 500

    async def test_put_object_file_not_found_mapped(self):
        boom = FileNotFoundError("gone")
        client = AsyncMock()
        client.put_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(NotExistError) as exc_info:
            await engine.put_object(path="folder/x", body=b"x", file_type=None)

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 404

    async def test_get_object_not_found_mapped(self):
        boom = self._client_error("NoSuchKey", "GetObject")
        client = AsyncMock()
        client.get_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(NotExistError) as exc_info:
            await engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 404

    async def test_head_object_keeps_cause_chain(self):
        # former bare `raise FileNotFoundError` asymmetry is fixed: __cause__ preserved
        boom = self._client_error("404", "HeadObject")
        client = AsyncMock()
        client.head_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(NotExistError) as exc_info:
            await engine.head_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 404

    async def test_get_object_body_read_oserror_wrapped(self):
        body = AsyncMock()
        body.read.side_effect = OSError("read failed")
        client = AsyncMock()
        client.get_object.return_value = {"Body": body}
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ServerError) as exc_info:
            await engine.get_object("folder/x")

        assert exc_info.value.status_code == 500
        assert isinstance(exc_info.value.__cause__, OSError)

    async def test_object_exists_false_on_not_exist(self):
        client = AsyncMock()
        client.head_object.side_effect = self._client_error("404", "HeadObject")
        engine = AsyncS3Engine(config=self.config, client=client)

        assert await engine.object_exists("folder/x") is False


class TestS3EngineClosedSurface:
    """Design A: nothing raw escapes the engine — every client-side failure
    (BotoCoreError family, transport, streaming, malformed responses) is
    wrapped into a lamb ApiError with ``__cause__`` preserved."""

    def setup_method(self):
        self.config = S3BucketConfig(bucket_name="test-bucket", region_name="us-west-2")

    # --- sync ---

    @patch.object(S3Engine, "_sync_client")
    def test_boto_core_connection_error_wrapped(self, mock_sync_client):
        boom = EndpointConnectionError(endpoint_url="https://test-bucket.s3.amazonaws.com")
        mock_sync_client.get_object.side_effect = boom
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "S3 request failed: folder/x"

    @patch.object(S3Engine, "_sync_client")
    def test_boto_core_credentials_error_wrapped(self, mock_sync_client):
        boom = NoCredentialsError()
        mock_sync_client.put_object.side_effect = boom
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.put_object(path="folder/x", body=b"x", file_type=None)

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "Failed to upload object: folder/x"

    @patch.object(S3Engine, "_sync_client")
    def test_response_streaming_error_on_body_read_wrapped(self, mock_sync_client):
        boom = ResponseStreamingError(error="stream broke")
        body = Mock()
        body.read.side_effect = boom
        mock_sync_client.get_object.return_value = {"Body": body}
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "Failed to read S3 object body: folder/x"

    @patch.object(S3Engine, "normalize_path", side_effect=RuntimeError("bad path"))
    def test_normalize_path_failure_inside_try_wrapped(self, _mock_normalize):
        # normalize_path moved inside try: even an exotic failure there is wrapped
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.head_object("folder/x")

        assert exc_info.value.status_code == 502
        assert isinstance(exc_info.value.__cause__, RuntimeError)

    @patch.object(S3Engine, "_sync_client")
    def test_client_error_response_none_wrapped(self, mock_sync_client):
        # edge: e.response is None → e.response["Error"] raises TypeError inside
        # _client_error_code — suppressed there, so the closed surface still
        # wraps it (botocore's constructor rejects None, so the attribute is
        # overwritten after a valid construction — the helper duck-types)
        boom = ClientError({"Error": {"Code": "InternalError"}}, "GetObject")
        boom.response = None
        mock_sync_client.get_object.side_effect = boom
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "S3 request failed: folder/x"

    # --- async ---

    async def test_async_malformed_client_error_wrapped(self):
        boom = ClientError({}, "GetObject")
        client = AsyncMock()
        client.get_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502

    async def test_async_boto_core_connection_error_wrapped(self):
        boom = EndpointConnectionError(endpoint_url="https://test-bucket.s3.amazonaws.com")
        client = AsyncMock()
        client.delete_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.delete_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "S3 request failed: folder/x"

    async def test_async_response_streaming_error_on_body_read_wrapped(self):
        boom = ResponseStreamingError(error="stream broke")
        body = AsyncMock()
        body.read.side_effect = boom
        client = AsyncMock()
        client.get_object.return_value = {"Body": body}
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "Failed to read S3 object body: folder/x"

    async def test_async_normalize_path_failure_inside_try_wrapped(self):
        # normalize_path moved inside try: even an exotic failure there is wrapped
        with patch.object(AsyncS3Engine, "normalize_path", side_effect=RuntimeError("bad path")):
            engine = AsyncS3Engine(config=self.config, client=AsyncMock())

            with pytest.raises(ExternalServiceError) as exc_info:
                await engine.head_object("folder/x")

        assert exc_info.value.status_code == 502
        assert isinstance(exc_info.value.__cause__, RuntimeError)

    async def test_async_client_error_response_none_wrapped(self):
        # edge: e.response is None → TypeError from e.response["Error"] is
        # suppressed in _client_error_code — still wrapped, no raw escape
        # (botocore's constructor rejects None; attribute overwritten after
        # a valid construction — the helper duck-types)
        boom = ClientError({"Error": {"Code": "InternalError"}}, "GetObject")
        boom.response = None
        client = AsyncMock()
        client.get_object.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=client)

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.get_object("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == "S3 request failed: folder/x"

    @patch.object(AsyncS3Engine, "head_object")
    async def test_async_head_object_hash_missing_etag(self, mock_head_object):
        # standard extraction route (dpath_value + v_opt_string): missing key
        # converges to None → explicit raise, no __cause__ to chain
        mock_head_object.return_value = {"ContentLength": 100}
        engine = AsyncS3Engine(config=self.config, client=AsyncMock())

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            await engine.head_object_hash("folder/x")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(AsyncS3Engine, "head_object")
    async def test_async_head_object_hash_etag_none_raises(self, mock_head_object):
        # ETag present but None → None via v_opt_string → 502, no raw escape
        mock_head_object.return_value = {"ETag": None}
        engine = AsyncS3Engine(config=self.config, client=AsyncMock())

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            await engine.head_object_hash("folder/x")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(AsyncS3Engine, "head_object")
    async def test_async_head_object_hash_etag_non_string_raises(self, mock_head_object):
        # ETag present but non-string → dpath default swallows v_opt_string's
        # InvalidParamTypeError → None → 502 (no raw AttributeError/400 escape)
        mock_head_object.return_value = {"ETag": 123}
        engine = AsyncS3Engine(config=self.config, client=AsyncMock())

        with pytest.raises(ExternalServiceError, match="Unable to fetch file hash from received response") as exc_info:
            await engine.head_object_hash("folder/x")

        assert exc_info.value.status_code == 502
        assert exc_info.value.__cause__ is None

    @patch.object(S3Engine, "_sync_client")
    def test_put_object_directory_body_oserror_wrapped(self, mock_sync_client, tmp_path):
        # body preparation moved inside try: opening a directory raises
        # IsADirectoryError (⊂ OSError) → ServerError (500), no raw escape
        engine = S3Engine(config=self.config)

        with pytest.raises(ServerError) as exc_info:
            engine.put_object(path="folder/x", body=tmp_path, file_type=None)

        assert exc_info.value.status_code == 500
        assert isinstance(exc_info.value.__cause__, IsADirectoryError)
        mock_sync_client.put_object.assert_not_called()

    async def test_async_put_object_directory_body_oserror_wrapped(self, tmp_path):
        # async counterpart: aiofiles.open on a directory → IsADirectoryError
        # → ServerError (500)
        engine = AsyncS3Engine(config=self.config, client=AsyncMock())

        with pytest.raises(ServerError) as exc_info:
            await engine.put_object(path="folder/x", body=tmp_path, file_type=None)

        assert exc_info.value.status_code == 500
        assert isinstance(exc_info.value.__cause__, IsADirectoryError)

    @patch.object(S3Engine, "_sync_client")
    def test_presigned_url_boto_core_error_wrapped(self, mock_sync_client):
        # closed surface: presigning failures beyond ClientError (BotoCoreError)
        # are wrapped too — NoCredentialsError → ExternalServiceError (502)
        boom = NoCredentialsError()
        mock_sync_client.generate_presigned_url.side_effect = boom
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.generate_presigned_url("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502

    @patch.object(AsyncS3Engine, "_sync_client")
    async def test_async_presigned_url_boto_core_error_wrapped(self, mock_base_sync_client):
        # AsyncS3Engine inherits the base generate_presigned_url — previously
        # it had NO wrapping at all; now BotoCoreError → ExternalServiceError
        boom = NoCredentialsError()
        mock_base_sync_client.generate_presigned_url.side_effect = boom
        engine = AsyncS3Engine(config=self.config, client=AsyncMock())

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.generate_presigned_url("folder/x")

        assert exc_info.value.__cause__ is boom
        assert exc_info.value.status_code == 502

    @patch.object(S3Engine, "normalize_path", side_effect=RuntimeError("bad path"))
    def test_presigned_url_normalize_path_failure_wrapped(self, _mock_normalize):
        # nit 1: sync override keeps normalize_path inside the try — a
        # pathological failure there is wrapped, not raw (baseline symmetry)
        engine = S3Engine(config=self.config)

        with pytest.raises(ExternalServiceError) as exc_info:
            engine.generate_presigned_url("folder/x")

        assert exc_info.value.status_code == 502
        assert isinstance(exc_info.value.__cause__, RuntimeError)

    @patch.object(AsyncS3Engine, "normalize_path", side_effect=RuntimeError("bad path"))
    async def test_async_presigned_url_normalize_path_failure_wrapped(self, _mock_normalize):
        # nit 1: base generate_presigned_url (inherited by AsyncS3Engine) —
        # normalize_path moves inside the try (symmetry with the sync
        # override), so a pathological failure there is wrapped too
        engine = AsyncS3Engine(config=self.config, client=AsyncMock())

        with pytest.raises(ExternalServiceError) as exc_info:
            await engine.generate_presigned_url("folder/x")

        assert exc_info.value.status_code == 502
        assert isinstance(exc_info.value.__cause__, RuntimeError)
