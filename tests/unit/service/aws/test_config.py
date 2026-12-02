"""
Tests for lamb/service/aws/config.py
Covers: S3BucketConfig class
"""

import json

from lamb.service.aws.config import S3BucketConfig


class TestS3BucketConfig:
    def test_s3_bucket_config_creation_with_all_params(self):
        """Test S3BucketConfig creation with all parameters"""
        config = S3BucketConfig(
            bucket_name="test-bucket",
            region_name="us-west-2",
            access_key="test-access-key",
            secret_key="test-secret-key",
            endpoint_url="https://s3.example.com",
            connect_timeout=30.0,
            read_timeout=60.0,
            bucket_url="https://cdn.example.com/test-bucket/",
            signature_host="s3.example.com"
        )
        
        assert config.bucket_name == "test-bucket"
        assert config.region_name == "us-west-2"
        assert config.access_key == "test-access-key"
        assert config.secret_key == "test-secret-key"
        assert config.endpoint_url == "https://s3.example.com"
        assert config.connect_timeout == 30.0
        assert config.read_timeout == 60.0
        assert config.bucket_url == "https://cdn.example.com/test-bucket/"
        assert config.signature_host == "s3.example.com"
        assert config.check_buckets_list is False  # default value

    def test_s3_bucket_config_with_defaults(self):
        """Test S3BucketConfig creation with default values"""
        config = S3BucketConfig()
        
        assert config.bucket_name is None
        assert config.region_name is None
        assert config.access_key is None
        assert config.secret_key is None
        assert config.endpoint_url is None
        assert config.connect_timeout is None
        assert config.read_timeout is None
        assert config.bucket_url is None
        assert config.signature_host is None
        assert config.check_buckets_list is False

    def test_s3_bucket_config_response_encode_masks_sensitive_data(self):
        """Test that response_encode masks sensitive data"""
        config = S3BucketConfig(
            bucket_name="test-bucket",
            access_key="real-access-key",
            secret_key="real-secret-key"
        )
        
        encoded = config.response_encode()
        
        assert encoded["bucket_name"] == "test-bucket"
        assert encoded["access_key"] != "real-access-key"
        assert encoded["secret_key"] != "real-secret-key"
        # Check that sensitive fields are masked
        assert len(encoded["access_key"]) > 0  # Should not be empty
        assert len(encoded["secret_key"]) > 0  # Should not be empty
        assert encoded["access_key"] == "*****"
        assert encoded["secret_key"] == "*****"

    def test_s3_bucket_config_str_and_repr(self):
        """Test __str__ and __repr__ methods return JSON with masked data"""
        config = S3BucketConfig(
            bucket_name="test-bucket",
            access_key="real-access-key",
            secret_key="real-secret-key"
        )
        
        str_result = str(config)
        repr_result = repr(config)
        
        # Both should be the same
        assert str_result == repr_result
        
        # Should be valid JSON
        parsed = json.loads(str_result)
        
        assert parsed["bucket_name"] == "test-bucket"
        assert parsed["access_key"] == "*****"
        assert parsed["secret_key"] == "*****"

    def test_s3_bucket_config_check_buckets_list_deprecated_field(self):
        """Test the deprecated check_buckets_list field"""
        config = S3BucketConfig(check_buckets_list=True)
        
        assert config.check_buckets_list is True
        
        # In response_encode it should still be present
        encoded = config.response_encode()
        assert encoded["check_buckets_list"] is True