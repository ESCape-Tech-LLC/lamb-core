"""
AWS S3/MinIO integration test fixtures.

Provides fixtures for S3Engine and AsyncS3Engine testing.
"""

import pytest


@pytest.fixture(scope="function")
def s3_engine(s3_config_dict):
    """S3Engine fixture for sync S3 operations.
    
    Creates S3Engine with test bucket configuration.
    
    Usage::
    
        def test_s3_ops(s3_engine):
            s3_engine.put_object(body=b"data", path="test.txt")
    """
    from lamb.service.aws.config import S3BucketConfig
    from lamb.service.aws.s3engine import S3Engine
    
    config = S3BucketConfig(
        endpoint_url=s3_config_dict["endpoint_url"],
        access_key=s3_config_dict["access_key"],
        secret_key=s3_config_dict["secret_key"],
        region_name=s3_config_dict["region_name"],
        bucket_name=s3_config_dict["bucket_name"],
        connect_timeout=s3_config_dict.get("connect_timeout", 30.0),
        read_timeout=s3_config_dict.get("read_timeout", 60.0),
    )
    engine = S3Engine(config=config)
    yield engine


@pytest.fixture(scope="function")
async def async_s3_engine(s3_config_dict):
    """AsyncS3Engine fixture for async S3 operations.
    
    Creates AsyncS3Engine with test bucket configuration.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_s3_ops(async_s3_engine):
            await async_s3_engine.put_object(body=b"data", path="test.txt")
    """
    from lamb.service.aws.config import S3BucketConfig
    from lamb.service.aws.s3engine import AsyncS3Engine
    
    config = S3BucketConfig(
        endpoint_url=s3_config_dict["endpoint_url"],
        access_key=s3_config_dict["access_key"],
        secret_key=s3_config_dict["secret_key"],
        region_name=s3_config_dict["region_name"],
        bucket_name=s3_config_dict["bucket_name"],
        connect_timeout=s3_config_dict.get("connect_timeout", 30.0),
        read_timeout=s3_config_dict.get("read_timeout", 60.0),
    )
    engine = AsyncS3Engine(config=config)
    yield engine
    # Cleanup if needed
