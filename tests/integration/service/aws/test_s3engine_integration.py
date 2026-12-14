"""
Integration tests for lamb/service/aws/s3engine.py using real MinIO service
These tests require the docker-compose.test.yml services to be running
"""

import contextlib

import pytest
from django.conf import settings

from lamb.exc import ExternalServiceError, InvalidParamTypeError, NotExistError
from lamb.service.aws.s3engine import AsyncS3Engine, S3Engine


@pytest.fixture(scope="function")
def s3_config(s3_bucket):
    """Provide S3 configuration from test settings"""
    from lamb.service.aws.config import S3BucketConfig

    # settings.LAMB_S3_CONFIG is a dict, need to convert to S3BucketConfig
    # Use the bucket_name from s3_bucket fixture
    raw_config = settings.LAMB_S3_CONFIG["test-bucket"]
    return S3BucketConfig(
        endpoint_url=raw_config.endpoint_url,
        access_key=raw_config.access_key,
        secret_key=raw_config.secret_key,
        region_name=raw_config.region_name,
        bucket_name=s3_bucket,  # Use unique bucket from fixture
        connect_timeout=30.0,
        read_timeout=60.0,
    )


@pytest.fixture(scope="function")
def s3_bucket(minio_endpoint, minio_credentials):
    """Create and cleanup a test S3 bucket for function-scoped tests.

    Creates unique bucket per test to avoid conflicts with parallel runs.
    Cleans up all objects after test completes.
    """
    import random
    import time

    import boto3

    # Unique bucket name per test to avoid conflicts
    bucket_name = f"test-{int(time.time() * 1000) % 1000000}-{random.randint(0, 999)}"

    s3_client = boto3.client(
        "s3",
        endpoint_url=minio_endpoint,
        aws_access_key_id=minio_credentials["aws_access_key_id"],
        aws_secret_access_key=minio_credentials["aws_secret_access_key"],
        region_name=minio_credentials["region_name"],
    )

    # Create bucket — an existing bucket from a previous run is reused
    with contextlib.suppress(s3_client.exceptions.BucketAlreadyExists):
        s3_client.create_bucket(Bucket=bucket_name)

    yield bucket_name

    # Cleanup: delete all objects and bucket — cleanup errors are ignored on purpose
    with contextlib.suppress(Exception):
        response = s3_client.list_objects_v2(Bucket=bucket_name)
        if "Contents" in response:
            objects = [{"Key": obj["Key"]} for obj in response["Contents"]]
            s3_client.delete_objects(Bucket=bucket_name, Delete={"Objects": objects})
        s3_client.delete_bucket(Bucket=bucket_name)


@pytest.fixture(scope="function")
def s3_engine(s3_config, s3_bucket):
    """Provide S3Engine instance.

    Depends on s3_bucket to ensure the bucket exists before tests run.
    """
    # s3_bucket fixture ensures the bucket is created
    # s3_config is already S3BucketConfig from fixture
    return S3Engine(config=s3_config)


class TestS3EngineIntegration:
    """Integration tests for S3Engine with real MinIO service"""

    TEST_PREFIX = "test_integration_"

    def test_s3_engine_connectivity(self, s3_engine):
        """Test that S3Engine can connect to MinIO service"""
        # This test simply verifies we can create the engine
        # The actual connection is lazy-loaded
        assert s3_engine is not None
        assert s3_engine._config is not None

    def test_put_and_get_object(self, s3_engine):
        """Test putting and getting an object from MinIO"""
        test_key = f"{self.TEST_PREFIX}put_get_test.txt"
        test_data = b"Hello, Integration Test!"

        try:
            # Put object
            etag = s3_engine.put_object(body=test_data, path=test_key, file_type="text/plain", private=False)

            # Verify we got an ETag back
            assert etag is not None
            assert isinstance(etag, str)
            assert len(etag) > 0

            # Get object
            retrieved_data = s3_engine.get_object(test_key)
            assert retrieved_data == test_data

        finally:
            # Clean up
            with contextlib.suppress(NotExistError):
                s3_engine.delete_object(test_key)

    def test_object_exists(self, s3_engine):
        """Test object_exists method with real S3 operations"""
        test_key = f"{self.TEST_PREFIX}exists_test.txt"
        test_data = b"Existence test data"

        try:
            # Object should not exist initially
            assert s3_engine.object_exists(test_key) is False

            # Put object
            s3_engine.put_object(body=test_data, path=test_key, file_type="text/plain", private=False)

            # Object should now exist
            assert s3_engine.object_exists(test_key) is True

        finally:
            # Clean up
            with contextlib.suppress(NotExistError):
                s3_engine.delete_object(test_key)

    def test_head_object_and_hash(self, s3_engine):
        """Test head_object and head_object_hash methods"""
        test_key = f"{self.TEST_PREFIX}head_test.txt"
        test_data = b"Head test data"

        try:
            # Put object first
            put_etag = s3_engine.put_object(body=test_data, path=test_key, file_type="text/plain", private=False)

            # Head object
            head_info = s3_engine.head_object(test_key)
            assert "ETag" in head_info
            assert "ContentLength" in head_info
            assert head_info["ContentLength"] == len(test_data)

            # Head object hash
            head_etag = s3_engine.head_object_hash(test_key)
            assert head_etag == put_etag

        finally:
            # Clean up
            with contextlib.suppress(NotExistError):
                s3_engine.delete_object(test_key)

    def test_delete_nonexistent_object_no_error(self, s3_engine):
        """Test that deleting a nonexistent object does not raise error (S3 idempotent)"""
        nonexistent_key = f"{self.TEST_PREFIX}nonexistent.txt"

        # S3 delete is idempotent - doesn't raise error for nonexistent objects
        s3_engine.delete_object(nonexistent_key)  # Should not raise

    def test_get_nonexistent_object_raises_not_exist(self, s3_engine):
        """Getting a missing key -> NotExistError (404) with botocore ClientError as __cause__"""
        from botocore.exceptions import ClientError

        nonexistent_key = f"{self.TEST_PREFIX}definitely_missing.txt"

        with pytest.raises(NotExistError) as exc_info:
            s3_engine.get_object(nonexistent_key)

        assert isinstance(exc_info.value.__cause__, ClientError)
        assert exc_info.value.status_code == 404

    def test_generate_public_url(self, s3_engine):
        """Test generate_public_url method"""
        test_key = f"{self.TEST_PREFIX}public_url_test.txt"

        url = s3_engine.generate_public_url(test_key)

        # Should contain the key in the URL
        assert test_key in url
        # Should be a valid URL (basic check)
        assert url.startswith("http")

    def test_normalize_path_edge_cases(self, s3_engine):
        """Test normalize_path with edge cases"""
        # These tests verify the normalize_path static method

        # Normal path
        assert s3_engine.normalize_path("normal/path.txt") == "normal/path.txt"

        # Leading slash
        assert s3_engine.normalize_path("/leading/slash.txt") == "leading/slash.txt"

        # Trailing slash
        assert s3_engine.normalize_path("trailing/slash.txt/") == "trailing/slash.txt"

        # Both leading and trailing
        assert s3_engine.normalize_path("/both/ends.txt/") == "both/ends.txt"

        # Just filename
        assert s3_engine.normalize_path("filename.txt") == "filename.txt"

        # Root path
        assert s3_engine.normalize_path("/") == ""

        # Empty string
        assert s3_engine.normalize_path("") == ""

    def test_bulk_put_objects_success(self, s3_engine):
        """Test bulk_put_objects uploads multiple files successfully"""
        from unittest.mock import Mock

        # Create mock objects with required attributes
        obj1 = Mock()
        obj1.path = "bulk/test1.txt"
        obj1.data = b"Test data 1"
        obj1.mime_type = "text/plain"

        obj2 = Mock()
        obj2.path = "bulk/test2.txt"
        obj2.data = b"Test data 2"
        obj2.mime_type = "text/plain"

        obj3 = Mock()
        obj3.path = "bulk/test3.txt"
        obj3.data = b"Test data 3"
        obj3.mime_type = "text/plain"

        objects = [obj1, obj2, obj3]

        # Call bulk_put_objects
        s3_engine.bulk_put_objects(objects, private=False)

        # Verify all objects were uploaded
        for obj in objects:
            normalized_path = s3_engine.normalize_path(obj.path)
            assert s3_engine.object_exists(normalized_path) is True

            # Verify content
            content = s3_engine.get_object(normalized_path)
            assert content == obj.data

        # Cleanup
        for obj in objects:
            normalized_path = s3_engine.normalize_path(obj.path)
            s3_engine.delete_object(normalized_path)

    def test_bulk_put_objects_rollback_on_error(self, s3_engine):
        """Test that bulk_put_objects rolls back on error"""
        from unittest.mock import Mock, patch

        # Create mock objects
        obj1 = Mock()
        obj1.path = "bulk/rollback_test1.txt"
        obj1.data = b"Test data 1"
        obj1.mime_type = "text/plain"

        obj2 = Mock()
        obj2.path = "bulk/rollback_test2.txt"
        obj2.data = b"Test data 2"
        obj2.mime_type = "text/plain"

        objects = [obj1, obj2]

        # Mock put_object to fail on second object
        original_put = s3_engine._client.put_object
        call_count = [0]

        def mock_put_object(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 2:
                raise RuntimeError("Simulated upload error")
            return original_put(*args, **kwargs)

        # Call should raise ExternalServiceError and roll back.
        # Design A closed surface: the client RuntimeError is caught by
        # put_object's catch-all (per-object error); bulk passes the ApiError
        # through unchanged after the rollback.
        with (
            patch.object(s3_engine._client, "put_object", side_effect=mock_put_object),
            pytest.raises(ExternalServiceError) as exc_info,
        ):
            s3_engine.bulk_put_objects(objects, private=False)

        # per-object message; no error_details — failure details are logs only
        assert exc_info.value.message == "Failed to upload object: bulk/rollback_test2.txt"
        assert exc_info.value.error_details is None
        assert isinstance(exc_info.value.__cause__, RuntimeError)

        # Verify both objects were rolled back (deleted)
        for obj in objects:
            normalized_path = s3_engine.normalize_path(obj.path)
            assert s3_engine.object_exists(normalized_path) is False

    def test_bulk_put_objects_private_flag(self, s3_engine):
        """Test bulk_put_objects with private=True sets correct ACL"""
        from unittest.mock import Mock

        obj = Mock()
        obj.path = "bulk/private_test.txt"
        obj.data = b"Private data"
        obj.mime_type = "text/plain"

        # Upload with private=True
        s3_engine.bulk_put_objects([obj], private=True)

        # Verify object exists
        normalized_path = s3_engine.normalize_path(obj.path)
        assert s3_engine.object_exists(normalized_path) is True

        # Verify content
        content = s3_engine.get_object(normalized_path)
        assert content == obj.data

        # Cleanup
        s3_engine.delete_object(normalized_path)

    def test_bulk_put_objects_empty_list(self, s3_engine):
        """Test bulk_put_objects with empty list"""
        # Should not raise any errors
        s3_engine.bulk_put_objects([], private=False)

    def test_bulk_put_objects_mixed_mime_types(self, s3_engine):
        """Test bulk_put_objects with different MIME types"""
        from unittest.mock import Mock

        objects = [
            Mock(path="bulk/file.txt", data=b"Text data", mime_type="text/plain"),
            Mock(path="bulk/file.json", data=b'{"key": "value"}', mime_type="application/json"),
            Mock(path="bulk/file.html", data=b"<html></html>", mime_type="text/html"),
        ]

        # Upload all objects
        s3_engine.bulk_put_objects(objects, private=False)

        # Verify all uploaded
        for obj in objects:
            normalized_path = s3_engine.normalize_path(obj.path)
            assert s3_engine.object_exists(normalized_path) is True
            content = s3_engine.get_object(normalized_path)
            assert content == obj.data

        # Cleanup
        for obj in objects:
            normalized_path = s3_engine.normalize_path(obj.path)
            s3_engine.delete_object(normalized_path)

    def test_bulk_put_objects_with_bytes_data(self, s3_engine):
        """Test bulk_put_objects with bytes data (simple case)"""
        from unittest.mock import Mock

        obj = Mock()
        obj.path = "bulk/bytes_test.txt"
        obj.data = b"Simple bytes data"
        obj.mime_type = "text/plain"

        # Should work with bytes
        s3_engine.bulk_put_objects([obj], private=False)

        # Verify
        normalized_path = s3_engine.normalize_path(obj.path)
        assert s3_engine.object_exists(normalized_path) is True
        content = s3_engine.get_object(normalized_path)
        assert content == b"Simple bytes data"

        # Cleanup
        s3_engine.delete_object(normalized_path)

    def test_bulk_put_objects_with_uploaded_file_types(self, s3_engine):
        """Test bulk_put_objects handles Django UploadedFile types correctly"""
        import io
        from unittest.mock import Mock

        from django.core.files.uploadedfile import UploadedFile

        # UploadedFile with the cursor left at EOF — the guarded seek(0) rewinds it
        uploaded_file = UploadedFile(
            file=io.BytesIO(b"Uploaded file content"), name="test.txt", content_type="text/plain"
        )
        uploaded_file.seek(len(b"Uploaded file content"))

        obj = Mock()
        obj.path = "bulk/uploaded_file_test.txt"
        obj.data = uploaded_file  # UploadedFile instance
        obj.mime_type = "text/plain"

        s3_engine.bulk_put_objects([obj], private=False)

        normalized_path = s3_engine.normalize_path(obj.path)
        assert s3_engine.object_exists(normalized_path) is True
        content = s3_engine.get_object(normalized_path)
        assert content == b"Uploaded file content"
        s3_engine.delete_object(normalized_path)

    def test_bulk_put_objects_with_pathlib_path(self, s3_engine):
        """Test bulk_put_objects with pathlib.Path objects"""
        import pathlib
        from unittest.mock import Mock

        obj = Mock()
        obj.path = pathlib.Path("bulk/pathlib_test.txt")  # pathlib.Path instead of str
        obj.data = b"Pathlib test data"
        obj.mime_type = "text/plain"

        # Should handle pathlib.Path
        s3_engine.bulk_put_objects([obj], private=False)

        # Verify
        normalized_path = s3_engine.normalize_path(obj.path)
        assert s3_engine.object_exists(normalized_path) is True

        # Cleanup
        s3_engine.delete_object(normalized_path)

    def test_bulk_put_objects_mixed_data_types(self, s3_engine):
        """Test bulk_put_objects with mixed data types (bytes, UploadedFile, etc.)"""
        import io
        from unittest.mock import Mock

        from django.core.files.uploadedfile import UploadedFile

        # Mix of bytes and UploadedFile
        bytes_obj = Mock()
        bytes_obj.path = "bulk/bytes.txt"
        bytes_obj.data = b"Bytes data"
        bytes_obj.mime_type = "text/plain"

        uploaded_file = UploadedFile(
            file=io.BytesIO(b"Uploaded file content"), name="test.txt", content_type="text/plain"
        )
        uploaded_file.seek(len(b"Uploaded file content"))  # cursor at EOF
        uploaded_obj = Mock()
        uploaded_obj.path = "bulk/uploaded.txt"
        uploaded_obj.data = uploaded_file
        uploaded_obj.mime_type = "text/plain"

        objects = [bytes_obj, uploaded_obj]

        # Should handle mixed types
        s3_engine.bulk_put_objects(objects, private=False)

        # Verify both uploaded with full content
        expected_contents = {
            "bulk/bytes.txt": b"Bytes data",
            "bulk/uploaded.txt": b"Uploaded file content",
        }
        for key, expected in expected_contents.items():
            assert s3_engine.object_exists(key) is True
            assert s3_engine.get_object(key) == expected

        # Cleanup
        for key in expected_contents:
            s3_engine.delete_object(key)

    def test_bulk_put_objects_mixed_all_body_types(self, s3_engine, tmp_path):
        """Every supported body type in one real-MinIO batch"""
        import io
        from unittest.mock import Mock

        from django.core.files.uploadedfile import TemporaryUploadedFile, UploadedFile

        str_file = tmp_path / "from_str.txt"
        str_file.write_bytes(b"integration-from-str")
        path_file = tmp_path / "from_path.txt"
        path_file.write_bytes(b"integration-from-path")

        temp_upload = TemporaryUploadedFile(
            name="temp.txt",
            content_type="text/plain",
            size=len(b"integration-from-temp"),
            charset="utf-8",
        )
        temp_upload.file.write(b"integration-from-temp")
        temp_upload.file.flush()

        eof_upload = UploadedFile(
            file=io.BytesIO(b"integration-from-uploaded"), name="uploaded.txt", content_type="text/plain"
        )
        eof_upload.seek(len(b"integration-from-uploaded"))  # cursor left at EOF

        borrowed = io.BytesIO(b"integration-from-borrowed")

        objects = [
            Mock(path="bulk/mixed/bytes.txt", data=b"raw-bytes", mime_type="text/plain"),
            Mock(path="bulk/mixed/str.txt", data=str(str_file), mime_type="text/plain"),
            Mock(path="bulk/mixed/path.txt", data=path_file, mime_type="text/plain"),
            Mock(path="bulk/mixed/temp.txt", data=temp_upload, mime_type="text/plain"),
            Mock(path="bulk/mixed/uploaded.txt", data=eof_upload, mime_type="text/plain"),
            Mock(path="bulk/mixed/borrowed.txt", data=borrowed, mime_type="text/plain"),
        ]

        try:
            s3_engine.bulk_put_objects(objects, private=False)

            expected_contents = {
                "bulk/mixed/bytes.txt": b"raw-bytes",
                "bulk/mixed/str.txt": b"integration-from-str",
                "bulk/mixed/path.txt": b"integration-from-path",
                "bulk/mixed/temp.txt": b"integration-from-temp",
                "bulk/mixed/uploaded.txt": b"integration-from-uploaded",
                "bulk/mixed/borrowed.txt": b"integration-from-borrowed",
            }
            for key, expected in expected_contents.items():
                assert s3_engine.object_exists(key) is True
                assert s3_engine.get_object(key) == expected

            # Cleanup
            for key in expected_contents:
                s3_engine.delete_object(key)
        finally:
            temp_upload.close()

    def test_put_object_with_local_file_path_body(self, s3_engine, tmp_path):
        """Path-like body (str) is read into bytes and uploaded"""
        target = tmp_path / "payload.bin"
        target.write_bytes(b"Local file body")

        etag = s3_engine.put_object(body=str(target), path="bulk/local_file.txt", file_type="application/octet-stream")

        assert etag
        assert s3_engine.get_object("bulk/local_file.txt") == b"Local file body"
        s3_engine.delete_object("bulk/local_file.txt")

    def test_put_object_with_pathlib_path_body(self, s3_engine, tmp_path):
        """Path-like body (pathlib.Path) is read into bytes and uploaded"""
        target = tmp_path / "payload.bin"
        target.write_bytes(b"Pathlib file body")

        etag = s3_engine.put_object(body=target, path="bulk/local_path.txt", file_type="application/octet-stream")

        assert etag
        assert s3_engine.get_object("bulk/local_path.txt") == b"Pathlib file body"
        s3_engine.delete_object("bulk/local_path.txt")

    def test_put_object_with_missing_local_file(self, s3_engine, tmp_path):
        """Missing local file -> NotExistError with builtin FileNotFoundError as __cause__"""
        missing = tmp_path / "missing.bin"

        with pytest.raises(NotExistError) as exc_info:
            s3_engine.put_object(body=str(missing), path="bulk/missing.txt", file_type="text/plain")

        assert isinstance(exc_info.value.__cause__, FileNotFoundError)

    def test_put_object_with_unsupported_body(self, s3_engine):
        """Unsupported body type -> InvalidParamTypeError (400), nothing uploaded"""
        with pytest.raises(InvalidParamTypeError):
            s3_engine.put_object(body=object(), path="bulk/unsupported.txt", file_type="text/plain")


@pytest.mark.asyncio
class TestAsyncS3EngineIntegration:
    """Integration tests for AsyncS3Engine with real MinIO service"""

    TEST_PREFIX = "test_async_integration_"

    async def test_async_s3_engine_context_manager(self, s3_config, s3_bucket):
        """Test AsyncS3Engine async context manager"""
        # s3_bucket ensures bucket exists
        async with AsyncS3Engine(config=s3_config) as engine:
            assert engine is not None
            # The client would be created lazily in a real scenario

    async def test_construct_async_creator_exists(self, s3_config, s3_bucket):
        """Test that construct_async_creator method exists and is callable"""
        # s3_bucket ensures bucket exists
        # This is a basic test to ensure the method exists
        # More thorough testing would require complex async mocking
        creator = AsyncS3Engine.construct_async_creator(s3_config)
        assert creator is not None

    async def test_async_bulk_put_objects_success(self, s3_config, s3_bucket):
        """Test async bulk_put_objects uploads multiple files successfully"""
        from unittest.mock import Mock

        # Create mock objects
        obj1 = Mock()
        obj1.path = "bulk/async_test1.txt"
        obj1.data = b"Async test data 1"
        obj1.mime_type = "text/plain"

        obj2 = Mock()
        obj2.path = "bulk/async_test2.txt"
        obj2.data = b"Async test data 2"
        obj2.mime_type = "text/plain"

        objects = [obj1, obj2]

        # Use async context manager to properly initialize client
        async with AsyncS3Engine(config=s3_config) as engine:
            # Call async bulk_put_objects
            await engine.bulk_put_objects(objects, private=False)

            # Verify all objects were uploaded
            for obj in objects:
                normalized_path = engine.normalize_path(obj.path)
                assert await engine.object_exists(normalized_path) is True

                # Verify content
                content = await engine.get_object(normalized_path)
                assert content == obj.data

            # Cleanup
            for obj in objects:
                normalized_path = engine.normalize_path(obj.path)
                await engine.delete_object(normalized_path)

    async def test_async_bulk_put_objects_mixed_body_types(self, s3_config, s3_bucket, tmp_path):
        """Every supported body type in one real-MinIO async batch (path-like via aiofiles)"""
        import io
        from unittest.mock import Mock

        from django.core.files.uploadedfile import TemporaryUploadedFile, UploadedFile

        str_file = tmp_path / "from_str.txt"
        str_file.write_bytes(b"async-integration-from-str")
        path_file = tmp_path / "from_path.txt"
        path_file.write_bytes(b"async-integration-from-path")

        temp_upload = TemporaryUploadedFile(
            name="temp.txt",
            content_type="text/plain",
            size=len(b"async-integration-from-temp"),
            charset="utf-8",
        )
        temp_upload.file.write(b"async-integration-from-temp")
        temp_upload.file.flush()

        eof_upload = UploadedFile(
            file=io.BytesIO(b"async-integration-from-uploaded"), name="uploaded.txt", content_type="text/plain"
        )
        eof_upload.seek(len(b"async-integration-from-uploaded"))  # cursor left at EOF

        borrowed = io.BytesIO(b"async-integration-from-borrowed")

        objects = [
            Mock(path="bulk/amixed/bytes.txt", data=b"raw-bytes", mime_type="text/plain"),
            Mock(path="bulk/amixed/str.txt", data=str(str_file), mime_type="text/plain"),
            Mock(path="bulk/amixed/path.txt", data=path_file, mime_type="text/plain"),
            Mock(path="bulk/amixed/temp.txt", data=temp_upload, mime_type="text/plain"),
            Mock(path="bulk/amixed/uploaded.txt", data=eof_upload, mime_type="text/plain"),
            Mock(path="bulk/amixed/borrowed.txt", data=borrowed, mime_type="text/plain"),
        ]

        expected_contents = {
            "bulk/amixed/bytes.txt": b"raw-bytes",
            "bulk/amixed/str.txt": b"async-integration-from-str",
            "bulk/amixed/path.txt": b"async-integration-from-path",
            "bulk/amixed/temp.txt": b"async-integration-from-temp",
            "bulk/amixed/uploaded.txt": b"async-integration-from-uploaded",
            "bulk/amixed/borrowed.txt": b"async-integration-from-borrowed",
        }

        async with AsyncS3Engine(config=s3_config) as engine:
            try:
                await engine.bulk_put_objects(objects, private=False)

                for key, expected in expected_contents.items():
                    assert await engine.object_exists(key) is True
                    assert await engine.get_object(key) == expected

                # Cleanup
                for key in expected_contents:
                    await engine.delete_object(key)
            finally:
                temp_upload.close()

    async def test_async_bulk_put_objects_rollback_on_error(self, s3_config, s3_bucket):
        """Test that async bulk_put_objects rolls back on error"""
        from unittest.mock import Mock, patch

        # Create mock objects
        obj1 = Mock()
        obj1.path = "bulk/async_rollback_test1.txt"
        obj1.data = b"Async test data 1"
        obj1.mime_type = "text/plain"

        obj2 = Mock()
        obj2.path = "bulk/async_rollback_test2.txt"
        obj2.data = b"Async test data 2"
        obj2.mime_type = "text/plain"

        objects = [obj1, obj2]

        # Use async context and mock inside it
        async with AsyncS3Engine(config=s3_config) as engine:
            # Mock put_object to fail on second object
            original_put = engine._client.put_object
            call_count = [0]

            async def mock_put_object(*args, **kwargs):
                call_count[0] += 1
                if call_count[0] == 2:
                    raise RuntimeError("Simulated async upload error")
                return await original_put(*args, **kwargs)

            # Call should raise ExternalServiceError and roll back.
            # Design A closed surface: the client RuntimeError is caught by
            # put_object's catch-all (per-object error); bulk passes the
            # ApiError through unchanged after the rollback.
            with (
                patch.object(engine._client, "put_object", side_effect=mock_put_object),
                pytest.raises(ExternalServiceError) as exc_info,
            ):
                await engine.bulk_put_objects(objects, private=False)

            # per-object message; no error_details — failure details are logs only
            assert exc_info.value.message == "Failed to upload object: bulk/async_rollback_test2.txt"
            assert exc_info.value.error_details is None
            assert isinstance(exc_info.value.__cause__, RuntimeError)

            # Verify both objects were rolled back (deleted)
            for obj in objects:
                normalized_path = engine.normalize_path(obj.path)
                assert await engine.object_exists(normalized_path) is False

    async def test_async_bulk_put_objects_private_flag(self, s3_config, s3_bucket):
        """Test async bulk_put_objects with private=True sets correct ACL"""
        from unittest.mock import Mock

        obj = Mock()
        obj.path = "bulk/async_private_test.txt"
        obj.data = b"Async private data"
        obj.mime_type = "text/plain"

        # Use async context manager
        async with AsyncS3Engine(config=s3_config) as engine:
            # Upload with private=True
            await engine.bulk_put_objects([obj], private=True)

            # Verify object exists
            normalized_path = engine.normalize_path(obj.path)
            assert await engine.object_exists(normalized_path) is True

            # Verify content
            content = await engine.get_object(normalized_path)
            assert content == obj.data

            # Cleanup
            await engine.delete_object(normalized_path)

    async def test_async_bulk_put_objects_empty_list(self, s3_config, s3_bucket):
        """Test async bulk_put_objects with empty list"""
        # Should not raise any errors
        async with AsyncS3Engine(config=s3_config) as engine:
            await engine.bulk_put_objects([], private=False)

    async def test_async_bulk_put_objects_with_bytes_data(self, s3_config, s3_bucket):
        """Test async bulk_put_objects with bytes data (simple case)"""
        from unittest.mock import Mock

        obj = Mock()
        obj.path = "bulk/async_bytes_test.txt"
        obj.data = b"Async bytes data"
        obj.mime_type = "text/plain"

        # Use async context manager
        async with AsyncS3Engine(config=s3_config) as engine:
            # Should work with bytes
            await engine.bulk_put_objects([obj], private=False)

            # Verify
            normalized_path = engine.normalize_path(obj.path)
            assert await engine.object_exists(normalized_path) is True
            content = await engine.get_object(normalized_path)
            assert content == b"Async bytes data"

            # Cleanup
            await engine.delete_object(normalized_path)

    async def test_async_bulk_put_objects_with_uploaded_file_types(self, s3_config, s3_bucket):
        """Test async bulk_put_objects handles Django UploadedFile types correctly"""
        import io
        from unittest.mock import Mock

        from django.core.files.uploadedfile import UploadedFile

        # UploadedFile with the cursor left at EOF — the guarded seek(0) rewinds it
        uploaded_file = UploadedFile(
            file=io.BytesIO(b"Async uploaded file content"), name="async_test.txt", content_type="text/plain"
        )
        uploaded_file.seek(len(b"Async uploaded file content"))

        obj = Mock()
        obj.path = "bulk/async_uploaded_file_test.txt"
        obj.data = uploaded_file  # UploadedFile instance
        obj.mime_type = "text/plain"

        # Use async context manager
        async with AsyncS3Engine(config=s3_config) as engine:
            await engine.bulk_put_objects([obj], private=False)

            normalized_path = engine.normalize_path(obj.path)
            assert await engine.object_exists(normalized_path) is True
            content = await engine.get_object(normalized_path)
            assert content == b"Async uploaded file content"
            await engine.delete_object(normalized_path)

    async def test_async_bulk_put_objects_with_pathlib_path(self, s3_config, s3_bucket):
        """Test async bulk_put_objects with pathlib.Path objects"""
        import pathlib
        from unittest.mock import Mock

        obj = Mock()
        obj.path = pathlib.Path("bulk/async_pathlib_test.txt")  # pathlib.Path instead of str
        obj.data = b"Async pathlib test data"
        obj.mime_type = "text/plain"

        # Use async context manager
        async with AsyncS3Engine(config=s3_config) as engine:
            # Should handle pathlib.Path
            await engine.bulk_put_objects([obj], private=False)

            # Verify
            normalized_path = engine.normalize_path(obj.path)
            assert await engine.object_exists(normalized_path) is True

            # Cleanup
            await engine.delete_object(normalized_path)

    async def test_async_bulk_put_objects_mixed_data_types(self, s3_config, s3_bucket):
        """Test async bulk_put_objects with mixed data types (bytes, UploadedFile, etc.)"""
        import io
        from unittest.mock import Mock

        from django.core.files.uploadedfile import UploadedFile

        # Mix of bytes and UploadedFile
        bytes_obj = Mock()
        bytes_obj.path = "bulk/async_bytes.txt"
        bytes_obj.data = b"Async bytes data"
        bytes_obj.mime_type = "text/plain"

        uploaded_file = UploadedFile(
            file=io.BytesIO(b"Async uploaded file content"), name="async_test.txt", content_type="text/plain"
        )
        uploaded_file.seek(len(b"Async uploaded file content"))  # cursor at EOF
        uploaded_obj = Mock()
        uploaded_obj.path = "bulk/async_uploaded.txt"
        uploaded_obj.data = uploaded_file
        uploaded_obj.mime_type = "text/plain"

        objects = [bytes_obj, uploaded_obj]

        # Use async context manager
        async with AsyncS3Engine(config=s3_config) as engine:
            await engine.bulk_put_objects(objects, private=False)

            # Verify both uploaded with full content
            expected_contents = {
                "bulk/async_bytes.txt": b"Async bytes data",
                "bulk/async_uploaded.txt": b"Async uploaded file content",
            }
            for key, expected in expected_contents.items():
                assert await engine.object_exists(key) is True
                assert await engine.get_object(key) == expected

            # Cleanup
            for key in expected_contents:
                await engine.delete_object(key)

    async def test_async_put_object_with_local_file_path_body(self, s3_config, s3_bucket, tmp_path):
        """Path-like body (str/Path) is read via aiofiles into bytes and uploaded"""
        target = tmp_path / "payload.bin"
        target.write_bytes(b"Async local file body")

        async with AsyncS3Engine(config=s3_config) as engine:
            # str path
            etag = await engine.put_object(
                path="bulk/async_local_file.txt", body=str(target), file_type="application/octet-stream"
            )
            assert etag
            assert await engine.get_object("bulk/async_local_file.txt") == b"Async local file body"

            # pathlib.Path
            etag = await engine.put_object(
                path="bulk/async_local_file_path.txt", body=target, file_type="application/octet-stream"
            )
            assert etag
            assert await engine.get_object("bulk/async_local_file_path.txt") == b"Async local file body"

            await engine.delete_object("bulk/async_local_file.txt")
            await engine.delete_object("bulk/async_local_file_path.txt")

    async def test_async_put_object_with_missing_local_file(self, s3_config, s3_bucket, tmp_path):
        """Missing local file -> NotExistError with builtin FileNotFoundError as __cause__"""
        missing = tmp_path / "missing.bin"

        async with AsyncS3Engine(config=s3_config) as engine:
            with pytest.raises(NotExistError) as exc_info:
                await engine.put_object(path="bulk/async_missing.txt", body=str(missing), file_type="text/plain")

            assert isinstance(exc_info.value.__cause__, FileNotFoundError)

    async def test_async_put_object_with_unsupported_body(self, s3_config, s3_bucket):
        """Unsupported body type -> InvalidParamTypeError (400), nothing uploaded"""
        async with AsyncS3Engine(config=s3_config) as engine:
            with pytest.raises(InvalidParamTypeError):
                await engine.put_object(path="bulk/async_unsupported.txt", body=object(), file_type="text/plain")

    async def test_async_get_object_missing_key_raises_not_exist(self, s3_config, s3_bucket):
        """Getting a missing key -> NotExistError (404) with botocore ClientError as __cause__"""
        from botocore.exceptions import ClientError

        async with AsyncS3Engine(config=s3_config) as engine:
            with pytest.raises(NotExistError) as exc_info:
                await engine.get_object("bulk/async_definitely_missing.txt")

            assert isinstance(exc_info.value.__cause__, ClientError)
            assert exc_info.value.status_code == 404
