"""
Tests for lamb/service/aws/s3engine.py
Covers: S3EngineBase, S3Engine, AsyncS3Engine classes
"""

import pathlib
from unittest.mock import Mock, patch

import pytest
from botocore.exceptions import ClientError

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
        config = S3BucketConfig(
            bucket_name="test-bucket",
            bucket_url="https://cdn.example.com/test-bucket/"
        )
        engine = S3EngineBase(config)
        
        assert engine.bucket_url == "https://cdn.example.com/test-bucket/"

    def test_bucket_url_property_with_region(self):
        """Test bucket_url property with region specified"""
        config = S3BucketConfig(
            bucket_name="test-bucket",
            region_name="us-west-2"
        )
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

    @patch('lamb.service.aws.s3engine.settings')
    def test_aws_s3_parse_url_with_custom_bucket_url(self, mock_settings):
        """Test aws_s3_parse_url with custom bucket URL from settings"""
        mock_settings.LAMB_AWS_BUCKET_URL = "https://cdn.example.com"
        
        _region, _bucket, path = S3EngineBase.aws_s3_parse_url(
            "https://cdn.example.com/folder/file.txt"
        )
        assert path == "folder/file.txt"
        # Region and bucket would be None in this case since it's a custom URL

    def test_aws_s3_parse_url_invalid_format(self):
        """Test aws_s3_parse_url with invalid URL format raises ValueError"""
        with pytest.raises(ValueError, match="No S3 url match found"):
            S3EngineBase.aws_s3_parse_url("https://invalid-url.com")


class TestS3Engine:
    def setup_method(self):
        """Setup method for tests"""
        self.config = S3BucketConfig(
            bucket_name="test-bucket",
            region_name="us-west-2"
        )
        self.engine = S3Engine(config=self.config)

    @patch('lamb.service.aws.s3engine.boto3.client')
    def test_construct_sync_client_basic(self, mock_boto3_client):
        """Test construct_sync_client method basic functionality"""
        mock_client = Mock()
        mock_boto3_client.return_value = mock_client
        
        config = S3BucketConfig(
            region_name="us-west-2",
            access_key="access_key",
            secret_key="secret_key",
            endpoint_url="https://s3.example.com"
        )
        
        result = S3Engine.construct_sync_client(config)
        
        assert result == mock_client
        mock_boto3_client.assert_called_once_with(
            "s3",
            region_name="us-west-2",
            config=mock_boto3_client.call_args[1]['config'],  # Config object
            aws_access_key_id="access_key",
            aws_secret_access_key="secret_key",
            endpoint_url="https://s3.example.com"
        )

    @patch('lamb.service.aws.s3engine.boto3.client')
    @patch('lamb.service.aws.s3engine.logger')
    def test_construct_sync_client_with_signature_host(self, mock_logger, mock_boto3_client):
        """Test construct_sync_client method with signature_host"""
        mock_client = Mock()
        mock_boto3_client.return_value = mock_client
        
        config = S3BucketConfig(
            region_name="us-west-2",
            access_key="access_key",
            secret_key="secret_key",
            signature_host="s3.example.com"
        )
        
        result = S3Engine.construct_sync_client(config)
        
        assert result == mock_client
        # Should register event handler for signature host
        mock_client.meta.events.register.assert_called_once()
        assert "before-sign.s3.GetObject" in mock_client.meta.events.register.call_args[0]
        mock_logger.warning.assert_called()

    def test_generate_public_url_with_bucket_url(self):
        """Test generate_public_url method with bucket_url"""
        config = S3BucketConfig(
            bucket_name="test-bucket",
            bucket_url="https://cdn.example.com/test-bucket/"
        )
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
        self.config = S3BucketConfig(
            bucket_name="test-bucket",
            region_name="us-west-2"
        )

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

    @patch('lamb.service.aws.s3engine.aioboto3.Session')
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
            read_timeout=60.0
        )
        
        AsyncS3Engine.construct_async_creator(config)
        
        # Should create a session with correct parameters
        mock_session_class.assert_called_once_with(
            aws_access_key_id="access_key",
            aws_secret_access_key="secret_key"
        )


class TestS3EngineMethods:
    """Test individual methods of S3Engine with mocked clients"""
    
    def setup_method(self):
        """Setup method for tests"""
        self.config = S3BucketConfig(
            bucket_name="test-bucket",
            region_name="us-west-2"
        )
        self.engine = S3Engine(config=self.config)

    @patch.object(S3Engine, '_sync_client')
    def test_put_object_with_bytes_data(self, mock_sync_client):
        """Test put_object method with bytes data"""
        mock_sync_client.put_object.return_value = {"ETag": '"abc123"'}
        
        result = self.engine.put_object(
            body=b"test data",
            path="folder/file.txt",
            file_type="text/plain",
            private=False
        )
        
        assert result == "abc123"
        mock_sync_client.put_object.assert_called_once_with(
            Bucket="test-bucket",
            ACL="public-read",
            Body=b"test data",
            Key="folder/file.txt",
            ContentType="text/plain"
        )

    @patch.object(S3Engine, '_sync_client')
    def test_put_object_with_private_flag(self, mock_sync_client):
        """Test put_object method with private flag set to True"""
        mock_sync_client.put_object.return_value = {"ETag": '"xyz789"'}
        
        result = self.engine.put_object(
            body=b"private data",
            path="folder/private.txt",
            file_type="text/plain",
            private=True
        )
        
        assert result == "xyz789"
        mock_sync_client.put_object.assert_called_once_with(
            Bucket="test-bucket",
            ACL="private",
            Body=b"private data",
            Key="folder/private.txt",
            ContentType="text/plain"
        )

    @patch.object(S3Engine, '_sync_client')
    def test_get_object_success(self, mock_sync_client):
        """Test get_object method success case"""
        mock_body = Mock()
        mock_body.read.return_value = b"retrieved data"
        mock_sync_client.get_object.return_value = {"Body": mock_body}
        
        result = self.engine.get_object("folder/file.txt")
        
        assert result == b"retrieved data"
        mock_sync_client.get_object.assert_called_once_with(
            Bucket="test-bucket",
            Key="folder/file.txt"
        )

    @patch.object(S3Engine, '_sync_client')
    def test_get_object_not_found(self, mock_sync_client):
        """Test get_object method raises FileNotFoundError when object not found"""
        # Create a proper ClientError
        mock_error = ClientError(
            error_response={"Error": {"Code": "NoSuchKey"}},
            operation_name="GetObject"
        )
        mock_sync_client.get_object.side_effect = mock_error
        
        with pytest.raises(FileNotFoundError):
            self.engine.get_object("folder/nonexistent.txt")

    @patch.object(S3Engine, '_sync_client')
    def test_delete_object_success(self, mock_sync_client):
        """Test delete_object method success case"""
        self.engine.delete_object("folder/file.txt")
        
        mock_sync_client.delete_object.assert_called_once_with(
            Bucket="test-bucket",
            Key="folder/file.txt"
        )

    @patch.object(S3Engine, '_sync_client')
    def test_head_object_success(self, mock_sync_client):
        """Test head_object method success case"""
        mock_response = {"ETag": '"abc123"', "ContentLength": 100}
        mock_sync_client.head_object.return_value = mock_response
        
        result = self.engine.head_object("folder/file.txt")
        
        assert result == mock_response
        mock_sync_client.head_object.assert_called_once_with(
            Bucket="test-bucket",
            Key="folder/file.txt"
        )

    @patch.object(S3Engine, '_sync_client')
    def test_head_object_not_found(self, mock_sync_client):
        """Test head_object method raises FileNotFoundError when object not found"""
        # Create a proper ClientError
        mock_error = ClientError(
            error_response={"Error": {"Code": "404"}},
            operation_name="HeadObject"
        )
        mock_sync_client.head_object.side_effect = mock_error
        
        with pytest.raises(FileNotFoundError):
            self.engine.head_object("folder/nonexistent.txt")

    @patch.object(S3Engine, 'head_object')
    def test_head_object_hash_success(self, mock_head_object):
        """Test head_object_hash method success case"""
        mock_head_object.return_value = {"ETag": '"abc123"'}
        
        result = self.engine.head_object_hash("folder/file.txt")
        
        assert result == "abc123"

    @patch.object(S3Engine, 'head_object')
    def test_head_object_hash_missing_etag(self, mock_head_object):
        """Test head_object_hash method raises LookupError when ETag missing"""
        mock_head_object.return_value = {"ContentLength": 100}
        
        with pytest.raises(LookupError, match="Unable to fetch file hash from received response"):
            self.engine.head_object_hash("folder/file.txt")

    @patch.object(S3Engine, 'head_object_hash')
    def test_object_exists_true(self, mock_head_object_hash):
        """Test object_exists method when object exists"""
        mock_head_object_hash.return_value = "abc123"
        
        result = self.engine.object_exists("folder/file.txt")
        
        assert result is True

    @patch.object(S3Engine, 'head_object_hash')
    def test_object_exists_false(self, mock_head_object_hash):
        """Test object_exists method when object does not exist"""
        mock_head_object_hash.side_effect = FileNotFoundError()
        
        result = self.engine.object_exists("folder/nonexistent.txt")
        
        assert result is False

    @patch.object(S3Engine, '_sync_client')
    def test_generate_presigned_url_success(self, mock_sync_client):
        """Test generate_presigned_url method success case"""
        mock_sync_client.generate_presigned_url.return_value = "https://presigned-url.example.com"
        
        config = S3BucketConfig(
            bucket_name="test-bucket",
            bucket_url="https://cdn.example.com/"
        )
        engine = S3Engine(config=config)
        
        result = engine.generate_presigned_url("folder/file.txt", expires_in=3600)
        
        assert result == "https://presigned-url.example.com"
        mock_sync_client.generate_presigned_url.assert_called_once_with(
            ClientMethod="get_object",
            Params={"Bucket": "test-bucket", "Key": "folder/file.txt"},
            ExpiresIn=3600
        )