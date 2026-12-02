"""
Integration service fixtures for lamb-core.

Provides base fixtures for Redis, PostgreSQL, Kafka, and S3/MinIO services.
"""


import pytest

# =============================================================================
# Redis Fixtures (Integration Service Level)
# =============================================================================


@pytest.fixture(scope="session")
def redis_config_dict():
    """Redis configuration dict for integration tests.
    
    Returns connection parameters for Valkey bundle on port 36379.
    """
    return {
        "host": "localhost",
        "port": 36379,
        "password": "testpass123",
        "db": 0,
    }


@pytest.fixture(scope="session")
def redis_sentinel_config_dict():
    """Redis Sentinel configuration dict for integration tests.
    
    Returns connection parameters for Valkey Sentinel on port 36382.
    """
    return {
        "host": "localhost",
        "port": 36382,
        "password": "testpass123",
        "sentinel_service_name": "mymaster",
    }


@pytest.fixture(scope="session")
def redis_cluster_config_dict():
    """Redis Cluster configuration dict for integration tests.
    
    Returns connection parameters for Valkey Cluster on ports 36390-36392.
    Redis Cluster requires startup_nodes list for proper cluster discovery.
    """
    return {
        "startup_nodes": [
            {"host": "localhost", "port": 36390},
            {"host": "localhost", "port": 36391},
            {"host": "localhost", "port": 36392},
        ],
        "password": "testpass123",
    }


# =============================================================================
# PostgreSQL Fixtures (Integration Service Level)
# =============================================================================


@pytest.fixture(scope="session")
def postgres_config_dict():
    """PostgreSQL configuration dict for integration tests.
    
    Returns connection parameters for PostgreSQL 18 with TimescaleDB on port 35432.
    """
    return {
        "host": "localhost",
        "port": 35432,
        "db_name": "lamb_test",
        "username": "lamb_test",
        "password": "lamb_test_pass",
    }


@pytest.fixture(scope="function")
async def postgres_connection(postgres_config_dict):
    """Async PostgreSQL connection fixture.
    
    Creates a connection to PostgreSQL for integration tests.
    Does NOT create tables — use postgres_table fixture for that.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_something(postgres_connection):
            await postgres_connection.execute("SELECT 1")
    """
    try:
        import asyncpg
    except ImportError:
        pytest.skip("asyncpg not installed")
    
    conn = await asyncpg.connect(
        host=postgres_config_dict["host"],
        port=postgres_config_dict["port"],
        user=postgres_config_dict["username"],
        password=postgres_config_dict["password"],
        database=postgres_config_dict["db_name"],
    )
    yield conn
    await conn.close()


@pytest.fixture(scope="function")
async def postgres_table(postgres_connection):
    """Create test table and cleanup after test.
    
    Creates a simple test table before test and drops it after.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_with_table(postgres_table):
            await postgres_table.execute("INSERT INTO test_table (name) VALUES ('test')")
    """
    await postgres_connection.execute("""
        CREATE TABLE IF NOT EXISTS test_driver_table (
            id SERIAL PRIMARY KEY,
            name TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await postgres_connection.execute("TRUNCATE TABLE test_driver_table RESTART IDENTITY")
    yield postgres_connection
    await postgres_connection.execute("DROP TABLE IF EXISTS test_driver_table")


# =============================================================================
# Kafka Fixtures (Integration Service Level)
# =============================================================================


@pytest.fixture(scope="session")
def kafka_config_dict():
    """Kafka configuration dict for integration tests.
    
    Returns connection parameters for Kafka 3.9 on port 39092.
    """
    return {
        "bootstrap_servers": ["localhost:39092"],
        "security_protocol": "PLAINTEXT",
    }


@pytest.fixture(scope="function")
def kafka_topic(kafka_config_dict):
    """Create and cleanup a test Kafka topic.
    
    Creates 'test-topic' with 3 partitions before test,
    deletes it after test.
    
    Usage::
    
        def test_with_topic(kafka_topic):
            # kafka_topic is the topic name
            producer.send(kafka_topic, {"key": "value"})
    """
    import subprocess
    
    topic_name = "test-topic"
    
    # Create topic
    try:
        subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                "docker-compose.test.yml",
                "exec",
                "-T",
                "kafka",
                "kafka-topics.sh",
                "--bootstrap-server",
                "localhost:9092",
                "--create",
                "--topic",
                topic_name,
                "--partitions",
                "3",
                "--replication-factor",
                "1",
            ],
            capture_output=True,
            timeout=10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pytest.skip("Kafka not available or docker not running")
    
    yield topic_name
    
    # Delete topic
    try:
        subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                "docker-compose.test.yml",
                "exec",
                "-T",
                "kafka",
                "kafka-topics.sh",
                "--bootstrap-server",
                "localhost:9092",
                "--delete",
                "--topic",
                topic_name,
            ],
            capture_output=True,
            timeout=10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass  # Ignore cleanup errors


# =============================================================================
# S3/MinIO Fixtures (Integration Service Level)
# =============================================================================


@pytest.fixture(scope="session")
def s3_config_dict():
    """S3/MinIO configuration dict for integration tests.
    
    Returns connection parameters for MinIO on port 39000.
    """
    return {
        "endpoint_url": "http://localhost:39000",
        "access_key": "minio",
        "secret_key": "minio123",
        "region_name": "us-east-1",
        "bucket_name": "test-bucket",
        "connect_timeout": 30.0,
        "read_timeout": 60.0,
    }


@pytest.fixture(scope="function")
def s3_bucket(s3_config_dict):
    """Create and cleanup a test S3 bucket.
    
    Creates bucket before test and deletes all objects after.
    
    Usage::
    
        def test_with_bucket(s3_bucket, s3_client):
            s3_client.put_object(Bucket=s3_bucket, Key="test.txt", Body=b"data")
    """
    import boto3
    from botocore.exceptions import ClientError
    
    bucket_name = f"test-bucket-{os.urandom(4).hex()}"
    
    # Create bucket
    s3_client = boto3.client(
        "s3",
        endpoint_url=s3_config_dict["endpoint_url"],
        aws_access_key_id=s3_config_dict["access_key"],
        aws_secret_access_key=s3_config_dict["secret_key"],
        region_name=s3_config_dict["region_name"],
    )
    
    try:
        s3_client.create_bucket(Bucket=bucket_name)
    except ClientError as e:
        if e.response["Error"]["Code"] == "BucketAlreadyOwnedByYou":
            pass  # Bucket already exists
        else:
            pytest.skip(f"MinIO not available: {e}")
    
    yield bucket_name
    
    # Cleanup: delete all objects and the bucket
    try:
        objects = s3_client.list_objects_v2(Bucket=bucket_name)
        if "Contents" in objects:
            for obj in objects["Contents"]:
                s3_client.delete_object(Bucket=bucket_name, Key=obj["Key"])
        s3_client.delete_bucket(Bucket=bucket_name)
    except Exception:
        pass  # Ignore cleanup errors


@pytest.fixture(scope="function")
def s3_client(s3_config_dict):
    """S3 client (boto3) fixture for integration tests.
    
    Usage::
    
        def test_s3_operations(s3_client, s3_bucket):
            s3_client.put_object(Bucket=s3_bucket, Key="test.txt", Body=b"data")
    """
    import boto3
    
    client = boto3.client(
        "s3",
        endpoint_url=s3_config_dict["endpoint_url"],
        aws_access_key_id=s3_config_dict["access_key"],
        aws_secret_access_key=s3_config_dict["secret_key"],
        region_name=s3_config_dict["region_name"],
    )
    yield client
