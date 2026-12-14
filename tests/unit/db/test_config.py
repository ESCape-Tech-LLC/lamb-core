"""
Tests for lamb/db/config.py
Covers: LambDbConfig class, connection_string_ method,
database dialect support, multi-host configurations
"""

import pytest

from lamb.db.config import InvalidDatabaseConfigError, LambDbConfig


class TestLambDbConfig:
    def test_connection_string_sync_pooled(self):
        """Test connection_string_ method for sync pooled connection"""
        config = LambDbConfig(
            driver="postgresql+psycopg2",
            async_driver="postgresql+asyncpg",
            host="localhost",
            port=5432,
            db_name="testdb",
            username="user",
            password="pass",
        )
        result = config.connection_string_(sync=True, pooled=True)
        expected = "postgresql+psycopg2://user:pass@localhost:5432/testdb"
        assert result == expected

    def test_connection_string_async_non_pooled(self):
        """Test connection_string_ method for async non-pooled connection"""
        config = LambDbConfig(
            driver="postgresql+psycopg2",
            async_driver="postgresql+asyncpg",
            host="localhost",
            port=5432,
            db_name="testdb",
            username="user",
            password="pass",
        )
        result = config.connection_string_(sync=False, pooled=False)
        expected = "postgresql+asyncpg://user:pass@localhost:5432/testdb"
        assert result == expected

    def test_invalid_driver(self):
        """Test that invalid driver raises InvalidDatabaseConfigError"""
        config = LambDbConfig(driver=None, async_driver=None)
        with pytest.raises(InvalidDatabaseConfigError):
            config.connection_string_(sync=True, pooled=True)

    # Parameterized tests for all supported database dialects
    @pytest.mark.parametrize("driver,async_driver,expected_sync_prefix,expected_async_prefix", [
        # PostgreSQL drivers
        ("postgresql+psycopg", "postgresql+psycopg", "postgresql+psycopg://", "postgresql+psycopg://"),
        ("postgresql+psycopg2", "postgresql+asyncpg", "postgresql+psycopg2://", "postgresql+asyncpg://"),
        ("postgresql", "postgresql+asyncpg", "postgresql://", "postgresql+asyncpg://"),
        
        # MySQL drivers
        ("mysql+pymysql", "mysql+aiomysql", "mysql+pymysql://", "mysql+aiomysql://"),
        ("mysql+mysqldb", "mysql+aiomysql", "mysql+mysqldb://", "mysql+aiomysql://"),
        ("mysql", "mysql+aiomysql", "mysql://", "mysql+aiomysql://"),
        
        # SQLite drivers
        ("sqlite+pysqlite", "sqlite+aiosqlite", "sqlite+pysqlite://", "sqlite+aiosqlite://"),
        ("sqlite", "sqlite+aiosqlite", "sqlite://", "sqlite+aiosqlite://"),
        
        # Oracle drivers
        ("oracle+cx_oracle", "oracle+oracledb", "oracle+cx_oracle://", "oracle+oracledb://"),
        ("oracle", "oracle+oracledb", "oracle://", "oracle+oracledb://"),
        
        # Microsoft SQL Server drivers
        ("mssql+pyodbc", "mssql+aioodbc", "mssql+pyodbc://", "mssql+aioodbc://"),
        ("mssql+pymssql", "mssql+aioodbc", "mssql+pymssql://", "mssql+aioodbc://"),
    ])
    def test_dialect_sync_async(self, driver, async_driver, expected_sync_prefix, expected_async_prefix):
        """Test all supported database dialects for both sync and async"""

            
        config = LambDbConfig(
            driver=driver,
            async_driver=async_driver,
            host="localhost",
            port=5432 if "postgresql" in driver else (3306 if "mysql" in driver else 1433),
            db_name="testdb",
            username="user",
            password="pass",
        )
        
        # Sync connection should use the specified sync driver
        sync_result = config.connection_string_(sync=True, pooled=True)
        assert sync_result.startswith(expected_sync_prefix)
        assert "user:pass@" in sync_result
        
        # Async connection should use the specified async driver
        async_result = config.connection_string_(sync=False, pooled=True)
        assert async_result.startswith(expected_async_prefix)
        assert "user:pass@" in async_result

    @pytest.mark.parametrize("driver,async_driver,port", [
        ("postgresql+psycopg2", "postgresql+asyncpg", 5432),
        ("mysql+pymysql", "mysql+aiomysql", 3306),
    ])
    def test_multihost_support(self, driver, async_driver, port):
        """Test multi-host configuration support for different databases"""
        config = LambDbConfig(
            driver=driver,
            async_driver=async_driver,
            host=["host1", "host2"],
            port=[port, port + 1],
            db_name="testdb",
            username="user",
            password="pass",
        )
        
        # For databases that support multi-host, it should be included in connection string
        sync_result = config.connection_string_(sync=True, pooled=True)
        # Should contain hosts in connection string
        assert "host1" in sync_result or "host=host1" in sync_result
        
        async_result = config.connection_string_(sync=False, pooled=True)
        assert "host1" in async_result or "host=host1" in async_result

    def test_sqlite_special_cases(self):
        """Test SQLite special cases"""
        # In-memory database
        config = LambDbConfig(
            driver="sqlite+pysqlite",
            async_driver="sqlite+aiosqlite",
            db_name=":memory:",
        )
        result = config.connection_string_(sync=True, pooled=False)
        # SQLite in-memory will have @ due to username patching
        assert ":memory:" in result
        assert "@/" in result or ":@" in result  # Empty username case
        
        # Regular file
        config = LambDbConfig(
            driver="sqlite+pysqlite",
            async_driver="sqlite+aiosqlite",
            db_name="/tmp/test.db",
        )
        result = config.connection_string_(sync=True, pooled=True)
        assert "/tmp/test.db" in result
        assert "@/tmp/test.db" in result  # Empty username case

    def test_unsupported_multihost_database(self):
        """Test that databases not supporting multi-host are handled gracefully"""
        # SQLite doesn't support multi-host in the traditional sense, 
        # but the config should still work (it will be handled by the underlying driver)
        config = LambDbConfig(
            driver="sqlite+pysqlite",
            async_driver="sqlite+aiosqlite",
            host=["host1", "host2"],  # This is unusual but should not crash
            db_name="test.db",
        )
        # This should work without error
        result = config.connection_string_(sync=True, pooled=True)
        # SQLite connection strings with multiple hosts would be invalid
        # but our config doesn't validate this - it's up to the driver
        assert "sqlite+pysqlite://" in result