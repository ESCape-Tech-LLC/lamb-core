"""
Pytest fixtures for lamb-core test suite.

Provides fixtures for database, Redis, Kafka, and MinIO/S3 services.
"""

import os

import django
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
django.setup()

from lamb.db.context import lamb_db_context

# =============================================================================
# Database Fixtures
# =============================================================================


@pytest.fixture(scope="session")
def db_config_dict():
    """Database configuration dict for tests.

    Returns connection parameters for PostgreSQL 18 with TimescaleDB.
    """
    return {
        "host": "localhost",
        "port": 35432,
        "db_name": "lamb_test",
        "username": "lamb_test",
        "password": "lamb_test_pass",
    }


@pytest.fixture(scope="function")
async def async_db_context(db_config_dict):
    """Async database context fixture using lamb_db_context.

    Usage::

        @pytest.mark.asyncio
        async def test_something(async_db_context):
            await async_db_context.execute(...)
            await async_db_context.commit()
    """
    import os

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")

    import django

    django.setup()

    ctx = lamb_db_context(pooled=False, db_key="default")
    async with ctx as session:
        yield session


# =============================================================================
# MinIO / S3 Fixtures
# =============================================================================


@pytest.fixture(scope="session")
def minio_endpoint() -> str:
    """MinIO endpoint for tests."""
    return "http://localhost:39000"


@pytest.fixture(scope="session")
def minio_credentials() -> dict:
    """MinIO credentials for tests.

    Returns credentials for MinIO access.
    """
    return {
        "aws_access_key_id": "minio",
        "aws_secret_access_key": "minio123",
        "region_name": "us-east-1",
    }


# =============================================================================
# Dpath Engine Fixtures
# =============================================================================


# =============================================================================
# Test Helpers
# =============================================================================


@pytest.fixture
def anyio_backend():
    """Enable async tests with anyio asyncio backend."""
    return "asyncio"
