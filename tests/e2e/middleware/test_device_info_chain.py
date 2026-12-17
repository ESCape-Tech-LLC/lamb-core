"""E2E device info chain: client headers → middleware → PostgreSQL → fresh-session read → response.

Full-consistency verification of the stakeholder requirement: device information
is passed from the client, the middleware accepts it, stores it in the DB, and
returns this data in the response / in the next request (to avoid SQLAlchemy
caching).

Chain under test:

1. The client sends ``X-Lamb-Device-*`` headers.
2. ``LambDeviceInfoMiddleware.before_request`` parses them into
   ``request.lamb_device_info`` via ``device_info_factory``.
3. The ``DeviceStoreView`` view attaches the device info to a
   ``LambExecutionTimeMetric`` row and commits (the DB middleware never commits).
4. The ``DeviceReadView`` view reads the row back in the NEXT request's session -
   every HTTP request gets a fresh pooled session with a clean identity map, so
   the data is guaranteed to be loaded from PostgreSQL, not from SQLAlchemy
   caches.

``Client``/``AsyncClient`` instances are created INSIDE the tests: the handlers
build the middleware chain lazily on the first request (``load_middleware``,
async variant via ``load_middleware(is_async=True)``) and cache it on the
instance (django/test/client.py), so a client created before ``override_settings``
would not see the overridden ``MIDDLEWARE``.
"""

import json

import pytest
import sqlalchemy as sa
from django.test import AsyncClient, Client, override_settings

from lamb.db.context import lamb_db_context
from lamb.db.session import get_engine
from lamb.execution_time.model import LambExecutionTimeMetric
from lamb.types.device_info_type import DeviceInfo
from lamb.types.locale_type import LambLocale

# Full MIDDLEWARE list from tests/settings.py duplicated here: override_settings
# replaces MIDDLEWARE WHOLESALE. LambDeviceInfoMiddleware is inserted BEFORE
# LambSQLAlchemyMiddleware and LambRestApiJsonMiddleware - the canonical order
# puts DeviceInfo at the "Top" (docs/core/middleware.md:46-60).
_MIDDLEWARE_WITH_DEVICE_INFO = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "lamb.middleware.device_info.LambDeviceInfoMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
]

# Client device headers - PLAIN HTTP names (not WSGI META names), passed via
# the ``headers=`` kwarg so BOTH clients normalize per mode: the sync client
# maps them through HttpHeaders.to_wsgi_names (X-Lamb-Device-Locale ->
# HTTP_X_LAMB_DEVICE_LOCALE, django/test/client.py generic()), the async client
# through to_asgi_names + ASGI scope headers (x-lamb-device-locale ->
# HTTP_X_LAMB_DEVICE_LOCALE, django/core/handlers/asgi.py). WSGI-style HTTP_*
# keys would double-prefix under the async client (HTTP_HTTP_X_*), headers
# containing underscores are dropped outright (asgi.py spoofing guard), and
# **extra would land RAW in the sync WSGI environ (no HTTP_ mapping) - the
# headers= form is the only mode-symmetric one. "normal" locales baseline only.
DEVICE_HEADERS = {
    "X-Lamb-Device-Locale": "ru_RU",
    "X-Lamb-Device-Family": "iPhone",
    "X-Lamb-Device-Platform": "iOS",
    "X-Lamb-App-Build": "42",
    "X-Lamb-App-Version": "1.0.0",
}

# POST kwargs for the device_store calls: a BODYLESS POST with a non-multipart
# content type. The DeviceStore view ignores the body (device info comes from
# the headers), so the request is kept minimal and production-realistic:
#
# 1. A body-less client.post() with the DEFAULT multipart content type emits a
#    degenerate ~21-byte body (the closing boundary alone) - a test-client
#    artifact no real client produces - and LambRestApiJsonMiddleware.
#    after_response touches request.POST, whose multipart parser then trips
#    over the test client's FakePayload read bounds.
# 2. Historical (WSGI sync client): a non-empty body used to put a shrinking
#    FakePayload into META["wsgi.input"], which the dpath engine behind
#    dpath_value consumed (make_walkable re-evaluates len() per element) and
#    silently dropped the FIRST device header (device_family). Structurally
#    impossible under the ASGI scope: ASGIRequest.META carries no wsgi.input
#    (the body is the request stream, django/core/handlers/asgi.py).
#
# A bodyless POST adds NEITHER content-type NOR body to the ASGI scope
# ("if data:" is falsy for b"", django/test/client.py) - request.POST then
# short-circuits to an empty QueryDict without reading any stream
# (django/http/request.py _load_post_and_files). (data=b"" requires a
# non-multipart content_type: the default one would run encode_multipart over
# bytes.)
DEVICE_STORE_KWARGS = {"data": b"", "content_type": "application/json"}


@pytest.fixture(scope="function")
def execution_time_metric_model():
    """Create, clean and drop the ``lamb_execution_time_metric`` table around a test.

    Reuses the production model: its ``device_info`` column (DeviceInfoType →
    JSONB on PostgreSQL) is the storage under test. The table lives in a
    metadata SHARED with contrib models, so ``create_all`` is scoped to this
    single table via ``tables=`` - a bare ``metadata.create_all()`` would try
    to create every registered table. The hypertable event listener is inert
    (LAMB_EXECUTION_TIME_TIMESCALE=False). Function scope with explicit DROP
    gives per-test isolation without relying on test order
    (tests/TESTING.md "Database Tests").
    """
    engine = get_engine(db_key="default", pooled=False, sync=True)
    table = LambExecutionTimeMetric.__table__
    table.metadata.create_all(bind=engine, tables=[table])
    try:
        with engine.begin() as conn:
            conn.execute(sa.text("DELETE FROM lamb_execution_time_metric"))
        yield LambExecutionTimeMetric
    finally:
        table.drop(bind=engine, checkfirst=True)


# NOTE: the plan asked for CLASS-LEVEL @override_settings, but Django only
# allows that on SimpleTestCase subclasses (django/test/utils.py::decorate_class
# raises ValueError otherwise), and pytest does not inject fixtures into
# unittest-style classes (the table fixture below needs them). The repo's test
# style is plain pytest classes (see tests/e2e/middleware/
# test_error_chain.py), so the overrides are applied at METHOD level - same
# scope semantics: active for the whole test, including client creation inside
# the test body.
@pytest.mark.e2e
class TestDeviceInfoChainE2E:
    """End-to-end device info chain with deterministic IP/GEO collection disabled.

    The COLLECT_IP/COLLECT_GEO flags are read at parse time
    (device_info_type.py:117,122), so the override makes ip_address/ip_routable/
    geoip2_info None deterministically. LAMB_DEVICE_INFO_CLASS and
    LAMB_DEVICE_INFO_DEFAULT_LOCALE are NOT overridden: the module-level caches
    (_cached_device_info_class, _DEFAULT_LOCALE) are import-time constants that
    override_settings cannot reset.
    """

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_headers_echoed_in_response(self):
        """Client device headers are parsed by the middleware and echoed in the response

        Note: ``parse_request`` lowercases ``device_platform``
        (device_info_type.py:167-168), so "iOS" comes back as "ios".
        """
        # Arrange - AsyncClient created inside the test: the async middleware
        # chain is built lazily on the first request and cached on the instance
        client = AsyncClient()

        # Act
        response = await client.get("/device_echo/", headers=DEVICE_HEADERS)

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["device_locale"] == "ru-RU"
        assert data["device_family"] == "iPhone"
        assert data["device_platform"] == "ios"  # lowercased by parse_request
        assert data["app_build"] == 42
        assert data["app_version"] == "1.0.0"
        # IP/GEO collection is disabled, and response_encode hides these fields anyway
        assert "ip_address" not in data
        assert "ip_routable" not in data
        assert "geoip2_info" not in data

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_no_headers_defaults_locale(self):
        """Request without device headers falls back to the default locale

        ``convert_locale_or_default(None)`` returns ``LAMB_DEVICE_INFO_DEFAULT_LOCALE``
        (en_US); the setting is deliberately not overridden (see the class
        docstring - module-level caches ignore override_settings).
        """
        # Arrange
        client = AsyncClient()

        # Act
        response = await client.get("/device_echo/")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["device_locale"] == "en-US"
        assert data["device_family"] is None
        assert data["device_platform"] is None
        assert data["app_build"] is None
        assert data["app_version"] is None

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_store_then_read_fresh_session_roundtrip(self, execution_time_metric_model):
        """Store device info via POST, read it back via the NEXT request.

        Stakeholder scenario: the middleware accepts the client headers, the
        view saves the device info to PostgreSQL (explicit commit - the DB
        middleware never commits), and the read happens in the NEXT request's
        session: every HTTP request gets a fresh pooled session with a clean
        identity map, so the data is guaranteed to be loaded from the DB, not
        from SQLAlchemy caches ("to avoid SQLAlchemy caching").
        """
        # Arrange
        client = AsyncClient()

        # Act - store via POST (bodyless: see DEVICE_STORE_KWARGS note)
        store_response = await client.post("/device_store/", headers=DEVICE_HEADERS, **DEVICE_STORE_KWARGS)
        assert store_response.status_code == 200
        metric_id = store_response.json()["metric_id"]

        # Act - read via the next request (fresh session, clean identity map)
        read_response = await client.get("/device_read/", query_params={"metric_id": metric_id})
        assert read_response.status_code == 200
        data = read_response.json()
        assert data["device_locale"] == "ru-RU"
        assert data["device_family"] == "iPhone"
        assert data["device_platform"] == "ios"  # lowercased by parse_request
        assert data["app_build"] == 42
        assert data["app_version"] == "1.0.0"

        # Assert - extra: DB content directly via a separate non-pooled session
        async with lamb_db_context(pooled=False, db_key="default") as session:
            stmt = sa.select(execution_time_metric_model).where(execution_time_metric_model.metric_id == metric_id)
            result = await session.execute(stmt)
            metric = result.scalar_one_or_none()
            assert metric is not None
            assert isinstance(metric.device_info, DeviceInfo)
            assert isinstance(metric.device_info.device_locale, LambLocale)
            assert str(metric.device_info.device_locale) == "ru-RU"

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_cross_mode_store_sync_read_async(self, execution_time_metric_model):
        """Cross-mode: store via the SYNC (WSGI) chain, read via the ASYNC (ASGI) chain.

        Proves the storage layer is mode-agnostic: the sync chain's sync Session
        commits the device info, and the NEXT request's ASGI chain (AsyncSession,
        fresh pooled session / clean identity map) reads it back from PostgreSQL.
        """
        # Arrange - sync client stores via the WSGI chain (sync Session, bodyless POST)
        sync_client = Client()
        store_response = sync_client.post("/device_store_sync/", headers=DEVICE_HEADERS, **DEVICE_STORE_KWARGS)
        assert store_response.status_code == 200
        metric_id = store_response.json()["metric_id"]

        # Act - async client reads via the ASGI chain in the NEXT request
        async_client = AsyncClient()
        read_response = await async_client.get("/device_read/", query_params={"metric_id": metric_id})
        assert read_response.status_code == 200
        data = read_response.json()
        assert data["device_locale"] == "ru-RU"
        assert data["device_family"] == "iPhone"
        assert data["device_platform"] == "ios"  # lowercased by parse_request
        assert data["app_build"] == 42
        assert data["app_version"] == "1.0.0"

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_invalid_stored_locale_read_falls_back_to_default(self, execution_time_metric_model):
        """Characterization of the new graceful read contract (breaking-guard re-audit).

        A row whose STORED device_locale is an invalid string is read through
        the full chain WITHOUT a 500: ``DeviceInfoType.process_result_value``
        rebuilds DeviceInfo from the stored mapping, and ``__post_init__`` now
        degrades gracefully (``convert_locale_or_default``: ERROR log + default
        locale) instead of raising ServerError - DeviceRead answers 200 with
        the DEFAULT locale in the JSON.
        """
        # Arrange - INSERT via raw SQL through a direct (non-pooled) session:
        # bypasses DeviceInfoType.process_bind_param AND DeviceInfo.__post_init__
        # (either would normalize the locale BEFORE storage, defeating the
        # scenario). Unique locale string: convert_locale_or_default is
        # lru_cached across the whole pytest session. lamb_db_context closes
        # without committing (lamb/db/context.py:41-45) - commit explicitly.
        invalid_locale = "invalid_locale_e2e_777"
        async with lamb_db_context(pooled=False, db_key="default") as session:
            insert_result = await session.execute(
                sa.text(
                    "INSERT INTO lamb_execution_time_metric (device_info, http_method, status_code) "
                    "VALUES (CAST(:payload AS JSONB), 'POST', 200) "
                    "RETURNING metric_id"
                ),
                {"payload": json.dumps({"device_family": "iPhone", "device_locale": invalid_locale})},
            )
            metric_id = insert_result.scalar_one()
            await session.commit()

        # Act - read via the full chain (the request's fresh session)
        client = AsyncClient()
        read_response = await client.get("/device_read/", query_params={"metric_id": metric_id})

        # Assert - graceful contract: 200 (not 500), locale = default
        assert read_response.status_code == 200
        data = read_response.json()
        assert data["device_locale"] == "en-US"  # LAMB_DEVICE_INFO_DEFAULT_LOCALE in tests
        assert data["device_family"] == "iPhone"
        assert data["device_platform"] is None

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_corrupted_object_locale_read_falls_back_to_default(self, execution_time_metric_model):
        """Characterization of the storage-corruption guard, end-to-end (audit F4 scenario).

        A row whose STORED device_locale is a JSON OBJECT (corrupted JSONB
        value, unhashable) is read through the full chain WITHOUT a 500 and
        WITHOUT a TypeError from the lru_cache'd helper: process_result_value
        rebuilds DeviceInfo from the stored mapping, the __post_init__ guard
        replaces the unsupported type with the default locale (WARNING-
        logged), and DeviceRead answers 200 with the DEFAULT locale.
        """
        # Arrange - same raw-SQL INSERT pattern as the invalid-string test
        # above, but the stored locale value is a nested JSON object; bypasses
        # DeviceInfoType.process_bind_param AND DeviceInfo.__post_init__
        # (either would normalize the value BEFORE storage). lamb_db_context
        # closes without committing (lamb/db/context.py:41-45) - commit
        # explicitly.
        async with lamb_db_context(pooled=False, db_key="default") as session:
            insert_result = await session.execute(
                sa.text(
                    "INSERT INTO lamb_execution_time_metric (device_info, http_method, status_code) "
                    "VALUES (CAST(:payload AS JSONB), 'POST', 200) "
                    "RETURNING metric_id"
                ),
                {
                    "payload": json.dumps(
                        {"device_family": "iPhone", "device_locale": {"nested": "corrupted"}, "app_build": 7}
                    )
                },
            )
            metric_id = insert_result.scalar_one()
            await session.commit()

        # Act - read via the full chain (the request's fresh session)
        client = AsyncClient()
        read_response = await client.get("/device_read/", query_params={"metric_id": metric_id})

        # Assert - guard contract: 200 (not 500, not TypeError), locale = default;
        # the rest of the stored payload survives
        assert read_response.status_code == 200
        data = read_response.json()
        assert data["device_locale"] == "en-US"  # LAMB_DEVICE_INFO_DEFAULT_LOCALE in tests
        assert data["device_family"] == "iPhone"
        assert data["app_build"] == 7

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    async def test_device_info_ru_cy_class_header_store_read_roundtrip(self, execution_time_metric_model):
        """AP-009 §H success metric #3: the motivating ru-CY class round-trips cleanly.

        Under the pre-AP-009 babel engine a ``ru-CY``-class tag hit the
        nondeterministic coverage refusal and SILENTLY degraded to the default
        locale; under langcodes (structural parse, no CLDR coverage model) the
        tag parses, stores in normalized BCP 47 form and hydrates without
        errors - no silent degradation, no 500.
        """
        # Arrange - client sends the motivating ru-CY-class locale header
        client = AsyncClient()
        headers = {**DEVICE_HEADERS, "X-Lamb-Device-Locale": "ru-CY"}

        # Act - store via the async chain (bodyless POST: see DEVICE_STORE_KWARGS)
        store_response = await client.post("/device_store/", headers=headers, **DEVICE_STORE_KWARGS)
        assert store_response.status_code == 200
        metric_id = store_response.json()["metric_id"]

        # Act - read via the NEXT request (fresh session, clean identity map)
        read_response = await client.get("/device_read/", query_params={"metric_id": metric_id})
        assert read_response.status_code == 200
        data = read_response.json()
        assert data["device_locale"] == "ru-CY"  # normalized BCP 47 form, NOT the default locale
        assert data["device_family"] == "iPhone"

        # Assert - DB content: the normalized tag hydrates without errors
        async with lamb_db_context(pooled=False, db_key="default") as session:
            stmt = sa.select(execution_time_metric_model).where(execution_time_metric_model.metric_id == metric_id)
            result = await session.execute(stmt)
            metric = result.scalar_one_or_none()
            assert metric is not None
            assert isinstance(metric.device_info, DeviceInfo)
            assert isinstance(metric.device_info.device_locale, LambLocale)
            assert str(metric.device_info.device_locale) == "ru-CY"


@pytest.mark.e2e
class TestDeviceInfoChainSyncE2E:
    """Sync mirror of the async E2E matrix: WSGI chain -> sync Session.

    Under ``django.test.Client`` the handler loads the middleware chain in sync
    mode; ``LambSQLAlchemyMiddleware`` attaches a sync ``Session``
    (lamb/middleware/base.py:59 - async mode is detected from the next-layer
    callable; lamb/db/context.py:21-26 - sync context). The device info contract
    (headers -> middleware -> DB -> fresh-session read -> response) must hold
    identically in both modes.
    """

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    def test_device_info_sync_headers_echoed_in_response(self):
        """Sync mirror of the async echo test: headers -> middleware -> response.

        The sync chain parses the same ``X-Lamb-Device-*`` headers (passed via
        ``headers=`` - normalized to WSGI META names by the sync client);
        ``parse_request`` lowercases ``device_platform``, so "iOS" comes back
        as "ios".
        """
        # Arrange - Client created inside the test: the sync middleware chain
        # is built lazily on the first request and cached on the instance
        client = Client()

        # Act
        response = client.get("/device_echo_sync/", headers=DEVICE_HEADERS)

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["device_locale"] == "ru-RU"
        assert data["device_family"] == "iPhone"
        assert data["device_platform"] == "ios"  # lowercased by parse_request
        assert data["app_build"] == 42
        assert data["app_version"] == "1.0.0"

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    @override_settings(LAMB_DEVICE_INFO_COLLECT_IP=False, LAMB_DEVICE_INFO_COLLECT_GEO=False)
    def test_device_info_sync_store_then_read_fresh_session_roundtrip(self, execution_time_metric_model):
        """Sync mirror: store via the WSGI chain, read back via the NEXT request.

        The read still happens in the NEXT request's fresh session (clean
        identity map) - the "no SQLAlchemy caching" contract holds in both
        modes. The direct DB assert uses a separate non-pooled session.
        """
        # Arrange - Client created inside the test (lazy chain caching)
        client = Client()

        # Act - store via POST (bodyless: see DEVICE_STORE_KWARGS note)
        store_response = client.post("/device_store_sync/", headers=DEVICE_HEADERS, **DEVICE_STORE_KWARGS)
        assert store_response.status_code == 200
        metric_id = store_response.json()["metric_id"]

        # Act - read via the next request (fresh session, clean identity map)
        read_response = client.get("/device_read_sync/", query_params={"metric_id": metric_id})
        assert read_response.status_code == 200
        data = read_response.json()
        assert data["device_locale"] == "ru-RU"
        assert data["device_family"] == "iPhone"
        assert data["device_platform"] == "ios"  # lowercased by parse_request
        assert data["app_build"] == 42
        assert data["app_version"] == "1.0.0"

        # Assert - extra: DB content directly via a separate non-pooled session
        with lamb_db_context(pooled=False, db_key="default") as session:
            stmt = sa.select(execution_time_metric_model).where(execution_time_metric_model.metric_id == metric_id)
            metric = session.execute(stmt).scalar_one_or_none()
            assert metric is not None
            assert isinstance(metric.device_info, DeviceInfo)
            assert isinstance(metric.device_info.device_locale, LambLocale)
            assert str(metric.device_info.device_locale) == "ru-RU"


@pytest.mark.e2e
class TestDeviceInfoChainGeoipCharacterization:
    """Characterization: IP/GEO collection stays at the DEFAULTS (True/True) here.

    Documents the graceful-degradation contract of the GeoIP lookups: with no
    GeoIP2 databases configured, ``parse_request`` degrades every lookup to
    None (device_info_type.py:125-160) and stores
    ``{"country": None, "city": None, "asn": None}`` instead of failing the
    request.
    """

    @override_settings(MIDDLEWARE=_MIDDLEWARE_WITH_DEVICE_INFO)
    async def test_device_info_geoip_defaults_degrade_gracefully(self, execution_time_metric_model):
        """POST without device headers: IP is collected, geoip degrades to nulls

        No device headers → default locale en-US. The stored metric is read via
        a separate non-pooled session because ``response_encode`` hides the
        ip/geo fields from the HTTP response.
        """
        # Arrange
        client = AsyncClient()

        # Act - store without device headers (COLLECT_IP/COLLECT_GEO default True)
        # bodyless POST: see DEVICE_STORE_KWARGS note
        response = await client.post("/device_store/", **DEVICE_STORE_KWARGS)
        assert response.status_code == 200
        metric_id = response.json()["metric_id"]

        # Act - read the stored metric via a separate non-pooled session
        async with lamb_db_context(pooled=False, db_key="default") as session:
            stmt = sa.select(execution_time_metric_model).where(execution_time_metric_model.metric_id == metric_id)
            result = await session.execute(stmt)
            metric = result.scalar_one_or_none()
            assert metric is not None
            device_info = metric.device_info

        # Assert
        # AsyncClient ASGI scope: scope["client"] = ["127.0.0.1", 0] ->
        # META["REMOTE_ADDR"] = "127.0.0.1" (django/core/handlers/asgi.py)
        assert device_info.ip_address == "127.0.0.1"
        assert device_info.geoip2_info == {"country": None, "city": None, "asn": None}
        assert isinstance(device_info.device_locale, LambLocale)
        assert str(device_info.device_locale) == "en-US"  # default locale, no headers
