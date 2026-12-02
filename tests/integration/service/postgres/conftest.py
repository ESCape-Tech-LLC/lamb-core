"""
PostgreSQL integration test fixtures.

Provides fixtures for asyncpg and psycopg drivers.
"""

import pytest


@pytest.fixture(scope="function")
async def asyncpg_connection(postgres_config_dict):
    """Asyncpg connection fixture.
    
    Creates a connection using asyncpg driver.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_asyncpg_ops(asyncpg_connection):
            await asyncpg_connection.execute("SELECT 1")
    """
    try:
        import asyncpg
    except ImportError:
        pytest.skip("asyncpg not installed")
    
    try:
        conn = await asyncpg.connect(
            host=postgres_config_dict["host"],
            port=postgres_config_dict["port"],
            user=postgres_config_dict["username"],
            password=postgres_config_dict["password"],
            database=postgres_config_dict["db_name"],
        )
        yield conn
        await conn.close()
    except (OSError, ConnectionRefusedError) as e:
        pytest.skip(f"PostgreSQL not available: {e}")


@pytest.fixture(scope="function")
async def asyncpg_pool(postgres_config_dict):
    """Asyncpg connection pool fixture.
    
    Creates a connection pool with min_size=1, max_size=5.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_pool_ops(asyncpg_pool):
            async with asyncpg_pool.acquire() as conn:
                await conn.execute("SELECT 1")
    """
    try:
        import asyncpg
    except ImportError:
        pytest.skip("asyncpg not installed")
    
    try:
        pool = await asyncpg.create_pool(
            host=postgres_config_dict["host"],
            port=postgres_config_dict["port"],
            user=postgres_config_dict["username"],
            password=postgres_config_dict["password"],
            database=postgres_config_dict["db_name"],
            min_size=1,
            max_size=5,
        )
        yield pool
        await pool.close()
    except (OSError, ConnectionRefusedError) as e:
        pytest.skip(f"PostgreSQL not available: {e}")


@pytest.fixture(scope="function")
async def psycopg_connection(postgres_config_dict):
    """Psycopg (psycopg3) async connection fixture.
    
    Creates a connection using psycopg async driver.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_psycopg_ops(psycopg_connection):
            async with psycopg_connection.cursor() as cur:
                await cur.execute("SELECT 1")
    """
    try:
        import psycopg
    except ImportError:
        pytest.skip("psycopg not installed")
    
    try:
        conn = await psycopg.AsyncConnection.connect(
            host=postgres_config_dict["host"],
            port=postgres_config_dict["port"],
            user=postgres_config_dict["username"],
            password=postgres_config_dict["password"],
            dbname=postgres_config_dict["db_name"],
        )
        yield conn
        await conn.close()
    except (OSError, ConnectionRefusedError) as e:
        pytest.skip(f"PostgreSQL not available: {e}")


@pytest.fixture(scope="function")
async def psycopg_pool(postgres_config_dict):
    """Psycopg async connection pool fixture.
    
    Creates a connection pool using psycopg_pool.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_pool_ops(psycopg_pool):
            async with psycopg_pool.connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("SELECT 1")
    """
    try:
        from psycopg_pool import AsyncConnectionPool
    except ImportError:
        pytest.skip("psycopg_pool not installed")
    
    try:
        pool = AsyncConnectionPool(
            host=postgres_config_dict["host"],
            port=postgres_config_dict["port"],
            user=postgres_config_dict["username"],
            password=postgres_config_dict["password"],
            dbname=postgres_config_dict["db_name"],
            min_size=1,
            max_size=5,
        )
        await pool.open()
        yield pool
        await pool.close()
    except (OSError, ConnectionRefusedError) as e:
        pytest.skip(f"PostgreSQL not available: {e}")
