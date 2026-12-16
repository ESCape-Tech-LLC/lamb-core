"""
Tests for PostgreSQL driver selection
Covers: asyncpg vs psycopg (async) backends
"""

import pytest


@pytest.mark.skipif(not __import__("asyncpg", fromlist=[""]), reason="asyncpg not installed")
class TestAsyncpgDriver:
    """Test asyncpg PostgreSQL driver"""

    @pytest.mark.asyncio
    async def test_asyncpg_connection_attempt(self, postgres_config_dict):
        """Test asyncpg connects to the live PostgreSQL service and answers a real query"""
        import asyncpg

        try:
            conn = await asyncpg.connect(
                host=postgres_config_dict["host"],
                port=postgres_config_dict["port"],
                user=postgres_config_dict["username"],
                password=postgres_config_dict["password"],
                database=postgres_config_dict["db_name"],
            )
        except (OSError, TimeoutError) as e:
            pytest.skip(f"PostgreSQL not available for connection test: {e}")

        # a live service must answer a real query; asyncpg surfaces auth/config
        # failures as non-OSError exceptions, which must FAIL here, not skip
        version = await conn.fetchval("SELECT version()")
        await conn.close()
        assert "PostgreSQL" in version

    @pytest.mark.asyncio
    async def test_asyncpg_pool_creation(self, postgres_config_dict):
        """Test asyncpg connection pool creation"""
        import asyncpg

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

            assert pool is not None
            await pool.close()
        except (OSError, ConnectionRefusedError) as e:
            pytest.skip(f"PostgreSQL not available for pool test: {e}")


@pytest.mark.skipif(not __import__("psycopg", fromlist=[""]), reason="psycopg async not installed")
class TestPsycopgAsyncDriver:
    """Test psycopg (psycopg3) async PostgreSQL driver"""

    @pytest.mark.asyncio
    async def test_psycopg_async_connection_attempt(self, postgres_config_dict):
        """Test psycopg async connects to the live PostgreSQL service and answers a real query"""
        import psycopg

        try:
            conn = await psycopg.AsyncConnection.connect(
                host=postgres_config_dict["host"],
                port=postgres_config_dict["port"],
                user=postgres_config_dict["username"],
                password=postgres_config_dict["password"],
                dbname=postgres_config_dict["db_name"],
            )
        except (OSError, TimeoutError, psycopg.OperationalError) as e:
            # psycopg wraps socket-level connection failures in OperationalError
            pytest.skip(f"PostgreSQL not available for connection test: {e}")

        # a live service must answer a real query; DatabaseError/ProgrammingError
        # and assertion failures must FAIL here, not skip
        async with conn, conn.cursor() as cur:
            await cur.execute("SELECT version()")
            version = await cur.fetchone()

        assert "PostgreSQL" in version[0]


@pytest.mark.skipif(
    not (__import__("asyncpg", fromlist=[""]) and __import__("psycopg", fromlist=[""])),
    reason="Both drivers required for comparison",
)
class TestDriverComparison:
    """Compare asyncpg and psycopg async drivers"""

    def test_connection_api_contract(self):
        """Test the distinct driver connection APIs — real signature surface"""
        import inspect

        import asyncpg
        import psycopg

        # asyncpg exposes create_pool() with pool sizing keywords
        pool_params = inspect.signature(asyncpg.create_pool).parameters
        assert {"min_size", "max_size"} <= set(pool_params)

        # psycopg builds a connection from a conninfo string or keyword parameters
        connect_params = inspect.signature(psycopg.AsyncConnection.connect).parameters
        assert "conninfo" in connect_params or any(
            p.kind is inspect.Parameter.VAR_KEYWORD for p in connect_params.values()
        )
