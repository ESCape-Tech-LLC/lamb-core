"""
Integration tests for lamb/types/device_info_type.py on SQLite (aiosqlite).

Companion to test_device_info_types.py (PostgreSQL JSONB round-trips): covers
the NON-postgresql storage branch of DeviceInfoType - load_dialect_impl picks
the VARCHAR impl and process_bind_param stores the device info as a JSON
string (device_info_type.py:355-400).

Requires: aiosqlite (dev dependency). SQLite is in-process - no Docker service.
"""

import json
import os

import django
import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
django.setup()

from lamb.types.device_info_type import DeviceInfo, DeviceInfoType
from lamb.types.locale_type import LambLocale

# Shared-cache in-memory SQLite - the approach the SQLAlchemy sqlite dialect
# docs recommend for async/multi-connection in-memory use (pysqlite.py
# "Using a Shared-Cache Memory Database"): the file:-URI form is treated as
# file-based, so QueuePool + check_same_thread=False come automatically (NO
# StaticPool - the docs mark it an older single-connection approach without
# concurrency support). The dialect lifts "uri" out of the URL query and
# re-attaches the remaining params (mode, cache) to the filename as the SQLite
# URI query string (pysqlite.py create_connect_args). The URI name scopes the
# shared database: every engine using this URL shares the SAME in-memory DB,
# which is what lets the READ engine (a separate engine/session) see the WRITE
# engine's committed row. The DB lives while at least one pooled connection is
# open; both engines are disposed at teardown, so each test starts fresh.
_SQLITE_SHARED_CACHE_URL = "sqlite+aiosqlite:///file:device_info_sqlite_roundtrip?mode=memory&cache=shared&uri=true"

# Dedicated minimal table for the SQLite round-trip (isolated metadata keeps
# create/drop scoped to this table only) - mirrors test_device_info_types.py.
_device_info_sqlite_metadata = sa.MetaData()

_device_info_sqlite = sa.Table(
    "test_device_info_sqlite_roundtrip",
    _device_info_sqlite_metadata,
    sa.Column("record_id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("device_info", DeviceInfoType, nullable=True),
)


@pytest.fixture(scope="function")
async def sqlite_shared_cache_engines():
    """Yield TWO independent async engines over ONE shared-cache in-memory DB.

    The second engine backs the fresh-session read (bypasses the identity map,
    mirroring the PostgreSQL round-trip tests); function scope + dispose at
    teardown give per-test isolation without test-order reliance.
    """
    write_engine = create_async_engine(_SQLITE_SHARED_CACHE_URL)
    read_engine = create_async_engine(_SQLITE_SHARED_CACHE_URL)
    try:
        yield write_engine, read_engine
    finally:
        await write_engine.dispose()
        await read_engine.dispose()


class TestDeviceInfoSqliteRoundtrip:
    """Test DeviceInfoType round-trip through real SQLite (aiosqlite, async)"""

    @pytest.mark.parametrize("locale", ["en_US", "ru_RU", "pt_BR"])
    async def test_device_info_sqlite_roundtrip_preserves_locale_fresh_engine(
        self, sqlite_shared_cache_engines, locale
    ):
        """VARCHAR branch: JSON-string storage + locale round-trip via __post_init__.

        The row is read back in a FRESH session on a SECOND engine (shared-cache
        in-memory DB) to bypass SQLAlchemy identity map / session caches - the
        stored locale string is re-parsed by ``DeviceInfo.__post_init__``
        (fix 0a9eb03), the same regression contract as the PostgreSQL tests.
        """
        write_engine, read_engine = sqlite_shared_cache_engines

        # Assert - VARCHAR branch of load_dialect_impl on the REAL sqlite dialect
        # (postgresql would yield JSONB; device_info_type.py:365-368)
        impl = DeviceInfoType().load_dialect_impl(write_engine.dialect)
        impl_cls = impl if isinstance(impl, type) else type(impl)
        assert issubclass(impl_cls, sa.types.VARCHAR)

        # Arrange - real DDL through run_sync (Table DDL is sync SQLAlchemy)
        async with write_engine.begin() as conn:
            await conn.run_sync(_device_info_sqlite.create, checkfirst=True)

        original = DeviceInfo(
            device_locale=locale,
            device_family="iPhone",
            device_platform="ios",
            app_build=42,
        )

        # Act - store via AsyncSession on the write engine (process_bind_param
        # -> JSON string on the non-postgresql branch, device_info_type.py:398-399)
        async with AsyncSession(write_engine) as session:
            await session.execute(sa.insert(_device_info_sqlite).values(device_info=original))
            await session.commit()

        # Act + Assert - read back in a FRESH session on the SECOND engine
        async with AsyncSession(read_engine) as session:
            # Raw column read (cast to String bypasses the DeviceInfoType result
            # processor): proves the VARCHAR branch stored a JSON string
            raw_result = await session.execute(sa.select(sa.cast(_device_info_sqlite.c.device_info, sa.String)))
            raw_stored = raw_result.scalar_one()
            assert isinstance(raw_stored, str)
            assert json.loads(raw_stored)["device_locale"] == locale.replace("_", "-")  # BCP 47 wire form (AP-009)

            # Typed read: process_result_value -> json.loads -> DeviceInfo(...)
            # with __post_init__ re-parsing the stored locale string
            result = await session.execute(sa.select(_device_info_sqlite.c.device_info))
            stored = result.scalar_one()

        assert isinstance(stored, DeviceInfo)
        assert isinstance(stored.device_locale, LambLocale)
        assert str(stored.device_locale) == locale.replace("_", "-")  # BCP 47 wire form (AP-009)
        assert stored.device_family == "iPhone"
        assert stored.device_platform == "ios"
        assert stored.app_build == 42
