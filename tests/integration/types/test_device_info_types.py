"""
Integration tests for lamb/types/device_info_type.py
Requires: PostgreSQL
"""

import os

import django
import pytest
import sqlalchemy as sa

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
django.setup()

from lamb.db.context import lamb_db_context
from lamb.db.session import get_engine
from lamb.types.device_info_type import DeviceInfo, DeviceInfoType
from lamb.types.locale_type import LambLocale


class TestDeviceInfoTypeIntegration:
    """Test DeviceInfoType with real PostgreSQL JSONB"""

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        device_type = DeviceInfoType()

        result = device_type.process_bind_param(None, dialect=None)

        assert result is None

    def test_process_bind_param_device_info(self):
        """Test process_bind_param with DeviceInfo object"""
        device_type = DeviceInfoType()
        device_info = DeviceInfo(device_family="iPhone", device_platform="iOS")

        # Use PostgreSQL dialect
        dialect = type("obj", (object,), {"name": "postgresql"})()
        result = device_type.process_bind_param(device_info, dialect=dialect)

        # Should serialize to dict (PostgreSQL)
        assert isinstance(result, dict)
        assert result.get("device_family") == "iPhone"

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        device_type = DeviceInfoType()

        result = device_type.process_result_value(None, dialect=None)

        assert result is None

    def test_process_result_value_json_string(self):
        """Test process_result_value with JSON string"""
        device_type = DeviceInfoType()
        json_str = '{"device_family": "iPhone", "device_platform": "iOS", "device_os": "iOS 17"}'

        # Use non-PostgreSQL dialect to trigger JSON parsing
        dialect = type("obj", (object,), {"name": "sqlite"})()
        result = device_type.process_result_value(json_str, dialect=dialect)

        # Should deserialize to DeviceInfo object
        assert result is not None
        assert isinstance(result, DeviceInfo)
        assert result.device_family == "iPhone"

    def test_compare_values(self):
        """Test compare_values method"""
        device_type = DeviceInfoType()

        info1 = DeviceInfo(device_family="Chrome")
        info2 = DeviceInfo(device_family="Chrome")
        info3 = DeviceInfo(device_family="Firefox")

        # Should compare serialized values
        assert device_type.compare_values(info1, info2) is True
        assert device_type.compare_values(info1, info3) is False


# Dedicated minimal table for DeviceInfoType round-trip tests: UUID-free int pk +
# device_info JSONB column (DeviceInfoType maps to JSONB on PostgreSQL).
# Isolated metadata keeps create/drop scoped to this table only.
_device_info_roundtrip_metadata = sa.MetaData()

_device_info_roundtrip = sa.Table(
    "test_device_info_roundtrip",
    _device_info_roundtrip_metadata,
    sa.Column("record_id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("device_info", DeviceInfoType, nullable=True),
)


@pytest.fixture(scope="function")
async def device_info_roundtrip_table():
    """Create a dedicated table for DeviceInfoType round-trip tests.

    Creates the table (CREATE TABLE IF NOT EXISTS) before the test and drops it
    (DROP TABLE IF EXISTS) afterwards - explicit cleanup, no reliance on test
    order (tests/TESTING.md "Database Tests"). The DDL runs on the ASYNC engine
    (run_sync bridges the sync Table DDL onto the async connection) so the
    round-trip tests stay fully async (TEST-004); NullPool (pooled=False) keeps
    no connection alive across the per-test event loops.
    """
    engine = get_engine(db_key="default", pooled=False, sync=False)
    async with engine.begin() as conn:
        await conn.run_sync(_device_info_roundtrip.create, checkfirst=True)
    try:
        yield _device_info_roundtrip
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(_device_info_roundtrip.drop, checkfirst=True)


class TestDeviceInfoTypeRoundtrip:
    """Test DeviceInfoType round-trip through a real PostgreSQL database"""

    async def test_device_info_roundtrip_preserves_locale_fresh_session(
        self, async_db_context, device_info_roundtrip_table
    ):
        """Test DeviceInfo round-trip through real PostgreSQL preserves the parsed locale.

        The row is read back in a FRESH session (lamb_db_context(pooled=False)) to
        bypass SQLAlchemy identity map / session caches - a stakeholder requirement
        for this regression test (fix 0a9eb03: DeviceInfo.__post_init__ re-parses
        the locale string stored in the database).
        """
        # Arrange
        original = DeviceInfo(
            device_locale="ru_RU",
            device_family="iPhone",
            device_platform="ios",
            app_build=42,
        )

        # Act - store via async_db_context (process_bind_param -> JSONB)
        await async_db_context.execute(sa.insert(device_info_roundtrip_table).values(device_info=original))
        await async_db_context.commit()

        # Act - read back in a fresh session (fresh session excludes SQLAlchemy caching)
        async with lamb_db_context(pooled=False, db_key="default") as fresh_session:
            result = await fresh_session.execute(sa.select(device_info_roundtrip_table.c.device_info))
            row = result.one()
        stored = row[0]

        # Assert
        assert isinstance(stored, DeviceInfo)
        assert isinstance(stored.device_locale, LambLocale)
        assert str(stored.device_locale) == "ru_RU"
        assert stored.device_family == "iPhone"
        assert stored.device_platform == "ios"
        assert stored.app_build == 42

    async def test_device_info_roundtrip_null_column(self, async_db_context, device_info_roundtrip_table):
        """Test a row with NULL device_info reads back as None (process_result_value None branch)"""
        # Arrange - a row without device info
        # Act - store NULL via async_db_context
        await async_db_context.execute(sa.insert(device_info_roundtrip_table).values(device_info=None))
        await async_db_context.commit()

        # Act - read back in a fresh session
        async with lamb_db_context(pooled=False, db_key="default") as fresh_session:
            result = await fresh_session.execute(sa.select(device_info_roundtrip_table.c.device_info))
            row = result.one()

        # Assert
        assert row[0] is None
