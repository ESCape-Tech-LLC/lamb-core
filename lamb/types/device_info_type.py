from __future__ import annotations

import dataclasses
import json
import logging
from functools import lru_cache
from typing import Any, TypeVar

from django.conf import settings
from ipware import get_client_ip
from sqlalchemy import types
from sqlalchemy.dialects.postgresql import JSONB

from lamb import exc
from lamb.ext.geoip import get_asn_info, get_city_info, get_country_info
from lamb.json.encoder import JsonEncoder
from lamb.json.mixins import ResponseEncodableMixin
from lamb.types.locale_type import LambLocale
from lamb.utils import LambRequest, dpath_value
from lamb.utils.core import import_by_name
from lamb.utils.validators import v_opt_string

__all__ = ["DeviceInfo", "DeviceInfoType", "device_info_factory", "get_device_info_class"]

logger = logging.getLogger(__name__)

_DEFAULT_LOCALE = LambLocale.parse(settings.LAMB_DEVICE_DEFAULT_LOCALE)


@lru_cache
def convert_locale_or_default(locale: str | None):
    """Normalize a locale string (or ``None``) into a ``LambLocale``.

    ``None`` maps to ``_DEFAULT_LOCALE``. Locale strings that fail to parse
    are logged at ERROR level and fall back to ``_DEFAULT_LOCALE`` as well.

    Args:
        locale: Raw locale string (e.g. from client headers or storage), or
            ``None``.

    Returns:
        Parsed ``LambLocale``, or ``_DEFAULT_LOCALE`` for ``None`` input and
        for any parse failure.

    Raises:
        Nothing — parse failures are fully contained by the ``try``/``except``
        (graceful degradation by contract), so callers always receive a
        usable ``LambLocale``.

    Note:
        Results are memoized via ``functools.lru_cache`` keyed on the
        argument value. Bare ``@lru_cache`` uses the default ``maxsize=128``
        (bounded LRU): repeated lookups are cheap, and a large number of
        unique locale strings causes cache churn (evictions) rather than
        unbounded growth. Callers pass only hashable ``str``/``None`` values
        (``DeviceInfo.__post_init__`` guards unsupported types before this
        call), so unhashable inputs — which would raise ``TypeError`` at the
        cache layer before the internal ``try`` — never reach the cache.
    """
    if locale is None:
        return _DEFAULT_LOCALE
    try:
        return LambLocale.parse(locale)
    except Exception as e:
        logger.error(f"get_locale. parsing failed: {locale=}, {e=}")
        return _DEFAULT_LOCALE


# info class
@dataclasses.dataclass()
class DeviceInfo(ResponseEncodableMixin):
    """A device info class"""

    device_family: str | None = None
    device_platform: str | None = None
    device_os: str | None = None
    # Contract A: always a usable LambLocale after construction — see __post_init__
    # and docs/reference/types.md
    device_locale: LambLocale | None = None
    app_version: str | None = None
    app_build: int | None = None
    app_id: str | None = None
    ip_address: str | None = None
    ip_routable: bool | None = None
    geoip2_info: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        """Normalize ``device_locale`` into a ``LambLocale``.

        Any non-``LambLocale`` value — a raw locale string restored from
        string storage (e.g. the value rebuilt by
        ``DeviceInfoType.process_result_value`` from a stored JSON row) or
        ``None`` — is normalized through ``convert_locale_or_default``:
        invalid strings are logged at ERROR level and fall back to
        ``_DEFAULT_LOCALE``; ``None`` maps to ``_DEFAULT_LOCALE`` directly.
        Any other type (e.g. a corrupted non-string object restored from
        JSONB) is guarded here: it is logged at WARNING level with its type
        and replaced with ``_DEFAULT_LOCALE``, so unhashable values never
        reach the ``lru_cache``-decorated helper. Ready ``LambLocale``
        instances pass through untouched.

        Consequence for the manual API: ``device_locale`` is never ``None``
        after construction — even ``DeviceInfo()`` yields the default
        ``LambLocale`` instead of keeping the field default.

        Raises:
            Nothing — normalization is unconditional and fully graceful:
            invalid/missing locales are contained by
            ``convert_locale_or_default`` (always returns a usable
            ``LambLocale``), and the guard replaces unsupported types with
            ``_DEFAULT_LOCALE`` before that call — only hashable ``str``/
            ``None`` arguments ever enter the cached helper, so its
            ``TypeError`` for unhashable inputs is unreachable here.
        """
        if not isinstance(self.device_locale, LambLocale):
            if isinstance(self.device_locale, str) or self.device_locale is None:
                self.device_locale = convert_locale_or_default(self.device_locale)
            else:
                # Guard: keep contract A for corrupted storage values instead of
                # raising, and never pass unhashable types to the lru_cache'd helper.
                logger.warning(
                    f"<{self.__class__.__name__}> Unsupported device_locale type={type(self.device_locale)}, falling back to default"
                )
                self.device_locale = _DEFAULT_LOCALE

    @classmethod
    def parse_request(cls, request: LambRequest) -> dict[str, Any]:
        """Extract device fields from ``request.META`` using the configured headers.

        Reads the device headers named by the ``settings.LAMB_DEVICE_INFO_HEADER_*``
        settings, optionally collects client IP (``LAMB_DEVICE_INFO_COLLECT_IP``)
        and GeoIP2 data (``LAMB_DEVICE_INFO_COLLECT_GEO``), and normalizes the
        locale through ``convert_locale_or_default`` (invalid/missing locales
        fall back to ``LAMB_DEVICE_DEFAULT_LOCALE``).

        Args:
            request: The Django request to parse device headers from.

        Returns:
            Dict of ``DeviceInfo`` field names to values, ready to be unpacked
            into the constructor (``device_family``, ``device_platform``,
            ``device_os``, ``device_locale``, ``app_version``, ``app_build``,
            ``app_id``, ``ip_address``, ``ip_routable``, ``geoip2_info``).
            GeoIP lookups degrade gracefully: when a GeoIP2 database is
            missing or a lookup fails, the corresponding ``geoip2_info``
            sub-value is ``None`` (``geoip2_info`` itself is ``None`` when
            collection is disabled or no IP was resolved).

        Raises:
            Nothing — this is an intentional part of the contract: any
            exception raised while parsing is logged (``logger.exception``)
            and an empty dict is returned instead, so callers never see a
            parsing failure.
        """
        try:
            # extract fields
            device_family = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_FAMILY,
                str,
                transform=v_opt_string,
                default=None,
            )
            device_platform = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_PLATFORM,
                str,
                transform=v_opt_string,
                default=None,
            )
            device_os_version = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_OS_VERSION,
                str,
                transform=v_opt_string,
                default=None,
            )
            device_locale = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_LOCALE,
                str,
                transform=v_opt_string,
                default=None,
            )
            app_version = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_APP_VERSION,
                str,
                transform=v_opt_string,
                default=None,
            )
            app_build = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_APP_BUILD,
                int,
                default=None,
            )
            app_id = dpath_value(
                request.META,
                settings.LAMB_DEVICE_INFO_HEADER_APP_ID,
                str,
                default=None,
            )

            # ip/geo fields
            if settings.LAMB_DEVICE_INFO_COLLECT_IP:
                ip_address, ip_routable = get_client_ip(request)
            else:
                ip_address, ip_routable, geoip2_info = None, None, None

            if ip_address is not None and settings.LAMB_DEVICE_INFO_COLLECT_GEO:
                geoip2_info = {}

                try:
                    country_info = get_country_info(ip_address)
                    geoip2_info["country"] = (
                        {"gid": country_info.country.geoname_id, "name": country_info.country.name}
                        if country_info is not None
                        else None
                    )
                except Exception as e:
                    logger.debug(f"device_info geoip2 country parsing failed: {e}")
                    geoip2_info["country"] = None

                try:
                    city_info = get_city_info(ip_address)
                    geoip2_info["city"] = (
                        {
                            "gid": city_info.city.geoname_id,
                            "name": city_info.city.name,
                            "confidence": city_info.city.confidence,
                        }
                        if city_info is not None
                        else None
                    )
                except Exception as e:
                    logger.debug(f"device_info geoip2 city parsing failed: {e}")
                    geoip2_info["city"] = None

                try:
                    asn_info = get_asn_info(ip_address)
                    geoip2_info["asn"] = (
                        {"number": asn_info.autonomous_system_number, "org": asn_info.autonomous_system_organization}
                        if asn_info is not None
                        else None
                    )
                except Exception as e:
                    logger.debug(f"device_info geoip2 asn parsing failed: {e}")
                    geoip2_info["asn"] = None
            else:
                geoip2_info = None

            # normalize values
            device_locale = convert_locale_or_default(device_locale)

            if device_platform is not None:
                device_platform = device_platform.lower()

            # construct and store device info
            result = {
                "device_family": device_family,
                "device_platform": device_platform,
                "device_os": device_os_version,
                "device_locale": device_locale,
                "app_version": app_version,
                "app_build": app_build,
                "app_id": app_id,
                "ip_address": ip_address,
                "ip_routable": ip_routable,
                "geoip2_info": geoip2_info,
            }
        except Exception:
            logger.exception("DeviceInfo. parsing failed")
            result = {}

        return result

    # serialize
    def to_json(self, request=None) -> dict:
        """Base encoding method - serialize all data"""
        result = dataclasses.asdict(self)
        if self.device_locale is not None:
            result["device_locale"] = self.device_locale.response_encode(request)
        else:
            result["device_locale"] = None

        return result

    def response_encode(self, request=None) -> dict:
        """REST support serialize - include fields hiding"""
        result = self.to_json(request)
        result.pop("ip_address", None)
        result.pop("ip_routable", None)
        result.pop("geoip2_info", None)
        return result


# dynamic factory
DT = TypeVar("DT", bound=DeviceInfo)

_cached_device_info_class = None


def get_device_info_class() -> type[DT]:
    """Return the configured device info class, resolving it only once.

    Imports ``settings.LAMB_DEVICE_INFO_CLASS`` through ``import_by_name`` on
    first call and caches the result in ``_cached_device_info_class``.

    Returns:
        The configured ``DeviceInfo`` subclass.

    Raises:
        ImportError: If the configured dotted path cannot be imported or
            resolved (raised by ``import_by_name``; __cause__ = AttributeError).
    """
    global _cached_device_info_class

    if _cached_device_info_class is None:
        _cached_device_info_class = import_by_name(settings.LAMB_DEVICE_INFO_CLASS)
        logger.info(f"get_device_info_class. Device info class would be used: {_cached_device_info_class}")

    return _cached_device_info_class


def device_info_factory(request: LambRequest) -> DeviceInfo:
    """Build a device info instance from a request.

    Resolves the configured class via ``get_device_info_class`` and unpacks
    the ``parse_request`` output into its constructor.

    Args:
        request: The Django request to parse device info from.

    Returns:
        A ``DeviceInfo`` (or configured subclass) instance.

    Raises:
        Whatever ``get_device_info_class`` raises (``ImportError`` for an
            unresolvable ``LAMB_DEVICE_INFO_CLASS``) and whatever the class
            constructor raises — the standard ``DeviceInfo.__post_init__``
            degrades gracefully (invalid/missing/unsupported values fall
            back to the default instead of raising), so constructor
            failures here mainly concern custom subclasses with their own
            validation logic.
    """
    di_class = get_device_info_class()
    result = di_class(**di_class.parse_request(request))
    return result


# database storage support
# TODO: reduce JSON key_size
# TODO: support for protocol versions
# TODO: check for possible cache_ok=True
class DeviceInfoType(types.TypeDecorator):
    """Database storage"""

    impl = types.VARCHAR
    python_type = DeviceInfo
    cache_ok = False

    def __init__(self, *args, encoder_class=JsonEncoder, **kwargs):
        """Initialize the type decorator with a JSON encoder class.

        Args:
            *args: Forwarded to ``sqlalchemy.types.TypeDecorator``.
            encoder_class: JSON encoder class used to serialize device info
                into a string on non-postgresql dialects (default:
                ``JsonEncoder``); applied by ``process_bind_param``.
            **kwargs: Forwarded to ``sqlalchemy.types.TypeDecorator``.
        """
        self._encoder_class = encoder_class
        super().__init__(*args, **kwargs)

    def load_dialect_impl(self, dialect):
        """Select the underlying storage type for the dialect.

        Args:
            dialect: The SQLAlchemy dialect in use.

        Returns:
            ``JSONB`` type descriptor on postgresql; otherwise the ``VARCHAR``
            ``impl`` descriptor (device info stored as a JSON-encoded string).
        """
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        else:
            return dialect.type_descriptor(self.impl)

    def process_bind_param(self, value, dialect):
        """Serialize a ``DeviceInfo`` for database storage.

        Args:
            value: A ``DeviceInfo`` instance or ``None``.
            dialect: The SQLAlchemy dialect in use.

        Returns:
            ``None`` passes through unchanged. Otherwise the dict from
            ``DeviceInfo.to_json()`` is returned as-is on postgresql (stored
            in JSONB), and JSON-encoded into a string (via ``encoder_class``)
            on other dialects.

        Raises:
            ServerError: If ``value`` is neither ``None`` nor a ``DeviceInfo``
                (message "Invalid data type to store as device info"; no
                __cause__ — the invalid value is logged at WARNING level).
        """
        # check params
        if value is None:
            return value

        if not isinstance(value, DeviceInfo):
            logger.warning(f"Invalid data type to store as device info: {value}")
            raise exc.ServerError("Invalid data type to store as device info")

        # store data
        result = value.to_json()
        if dialect.name != "postgresql":
            result = json.dumps(result, cls=self._encoder_class)
        return result

    def process_result_value(self, value, dialect):
        """Rebuild a ``DeviceInfo`` instance from stored data.

        Args:
            value: The stored value — ``None``, a dict (postgresql JSONB,
                already deserialized) or a JSON string (other dialects).
            dialect: The SQLAlchemy dialect in use.

        Returns:
            ``None`` for NULL columns; otherwise an instance of the class
            from ``get_device_info_class()`` built from the stored mapping.

        Raises:
            json.JSONDecodeError: On non-postgresql dialects when the stored
                string is not valid JSON.
        """
        if value is None:
            return None

        result = json.loads(value) if dialect.name != "postgresql" else value
        result = get_device_info_class()(**result)
        return result

    def process_literal_param(self, value, dialect):
        """Render the value as a SQL literal string.

        Args:
            value: The value to render.
            dialect: The SQLAlchemy dialect in use.

        Returns:
            String representation of ``value``.
        """
        return str(value)
