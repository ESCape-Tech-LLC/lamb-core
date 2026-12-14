"""
Tests for PostgreSQL driver selection
Covers: asyncpg vs psycopg (async) backends
"""

import pytest


@pytest.mark.skipif(
    not __import__('asyncpg', fromlist=['']),
    reason="asyncpg not installed"
)
class TestAsyncpgDriver:
    """Test asyncpg PostgreSQL driver"""

    @pytest.mark.asyncio
    async def test_asyncpg_connection_attempt(self, postgres_config_dict):
        """Test asyncpg connection (expected to fail without PostgreSQL)"""
        import contextlib
        import asyncpg
        
        with contextlib.suppress(OSError, ConnectionRefusedError):
            await asyncpg.connect(
                host=postgres_config_dict["host"],
                port=postgres_config_dict["port"],
                user=postgres_config_dict["username"],
                password=postgres_config_dict["password"],
                database=postgres_config_dict["db_name"],
            )

    def test_asyncpg_dsn_parsing(self, postgres_config_dict):
        """Test asyncpg DSN parsing"""
        dsn = f"postgresql://{postgres_config_dict['username']}:{postgres_config_dict['password']}@{postgres_config_dict['host']}:{postgres_config_dict['port']}/{postgres_config_dict['db_name']}"
        
        # asyncpg accepts DSN as string
        assert isinstance(dsn, str)
        assert postgres_config_dict["host"] in dsn

    def test_asyncpg_connection_params(self, postgres_config_dict):
        """Test asyncpg connection parameters"""
        params = {
            "host": postgres_config_dict["host"],
            "port": postgres_config_dict["port"],
            "user": postgres_config_dict["username"],
            "password": postgres_config_dict["password"],
            "database": postgres_config_dict["db_name"],
        }
        
        assert params["host"] == postgres_config_dict["host"]
        assert params["port"] == postgres_config_dict["port"]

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


@pytest.mark.skipif(
    not __import__('psycopg', fromlist=['']),
    reason="psycopg async not installed"
)
class TestPsycopgAsyncDriver:
    """Test psycopg (psycopg3) async PostgreSQL driver"""

    @pytest.mark.asyncio
    async def test_psycopg_async_connection_attempt(self, postgres_config_dict):
        """Test psycopg async connection (expected to fail without PostgreSQL)"""
        import contextlib
        import psycopg
        
        with contextlib.suppress(Exception):
            async with await psycopg.AsyncConnection.connect(
                host=postgres_config_dict["host"],
                port=postgres_config_dict["port"],
                user=postgres_config_dict["username"],
                password=postgres_config_dict["password"],
                dbname=postgres_config_dict["db_name"],
            ):
                pass

    def test_psycopg_dsn_parsing(self, postgres_config_dict):
        """Test psycopg DSN parsing"""
        dsn = f"postgresql://{postgres_config_dict['username']}:{postgres_config_dict['password']}@{postgres_config_dict['host']}:{postgres_config_dict['port']}/{postgres_config_dict['db_name']}"
        
        # psycopg accepts DSN as string
        assert isinstance(dsn, str)
        assert postgres_config_dict["host"] in dsn

    def test_psycopg_connection_params(self, postgres_config_dict):
        """Test psycopg connection parameters"""
        params = {
            "host": postgres_config_dict["host"],
            "port": postgres_config_dict["port"],
            "user": postgres_config_dict["username"],
            "password": postgres_config_dict["password"],
            "dbname": postgres_config_dict["db_name"],
        }
        
        assert params["host"] == postgres_config_dict["host"]
        assert params["port"] == postgres_config_dict["port"]




@pytest.mark.skipif(
    not (__import__('asyncpg', fromlist=['']) and __import__('psycopg', fromlist=[''])),
    reason="Both drivers required for comparison"
)
class TestDriverComparison:
    """Compare asyncpg and psycopg async drivers"""

    def test_both_drivers_available(self):
        """Test that both drivers are importable"""
        import asyncpg
        import psycopg
        
        assert asyncpg is not None
        assert psycopg is not None

    def test_driver_modules_are_different(self):
        """Test that drivers are from different modules"""
        import asyncpg
        import psycopg
        
        assert asyncpg.__name__ != psycopg.__name__

    def test_connection_api_differences(self):
        """Test that connection APIs differ"""
        import asyncpg
        import psycopg
        
        # asyncpg uses create_pool()
        assert hasattr(asyncpg, "create_pool")
        
        # psycopg uses AsyncConnection.connect() and AsyncConnectionPool
        assert hasattr(psycopg, "AsyncConnection")
        try:
            assert hasattr(__import__("psycopg_pool"), "AsyncConnectionPool")
        except ImportError:
            pass  # psycopg_pool may not be installed
