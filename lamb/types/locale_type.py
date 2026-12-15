import logging

import babel
from django.conf import settings
from sqlalchemy import types
from sqlalchemy_utils.types.scalar_coercible import ScalarCoercible

from lamb.exc import InvalidParamValueError, ServerError
from lamb.json.mixins import ResponseEncodableMixin

__all__ = ["LambLocale", "LambLocaleType"]

logger = logging.getLogger(__name__)


# info class
class LambLocale(ResponseEncodableMixin, babel.Locale):
    @classmethod
    def parse(cls, identifier, sep="_", resolve_likely_subtags=True):
        """Parse a locale identifier trying multiple separators.

        Delegates to ``babel.Locale.parse`` with the given ``sep`` and every
        separator from ``settings.LAMB_DEVICE_INFO_LOCALE_VALID_SEPS`` (the
        union ``{sep, *LAMB_DEVICE_INFO_LOCALE_VALID_SEPS}``), returning the
        first successful parse. If all variants fail, the FIRST caught
        exception is re-raised.

        Args:
            identifier: Locale string to parse (e.g. "en_US", "en-US").
            sep: Primary separator tried alongside the configured ones.
            resolve_likely_subtags: Passed through to ``babel.Locale.parse``.

        Returns:
            Parsed ``LambLocale`` instance.

        Raises:
            ValueError: Invalid locale tag syntax (e.g. empty identifier or
                unexpected characters) — when it is the first exception
                caught across the separator variants.
            babel.core.UnknownLocaleError: No CLDR data for the tag — under
                the same first-caught rule. Since the separators are
                iterated as a set, which of the two types escapes is
                nondeterministic.
        """
        exceptions = []
        seps = {sep, *settings.LAMB_DEVICE_INFO_LOCALE_VALID_SEPS}
        for _sep in seps:
            try:
                return super().parse(identifier=identifier, sep=_sep, resolve_likely_subtags=resolve_likely_subtags)
            except Exception as e:
                exceptions.append(e)
        if exceptions:
            logger.debug(f"Can not parse Device Locale with seps: {seps} cause {exceptions[0]}")
            raise exceptions[0]

    def response_encode(self, request=None):
        """Serialize the locale for REST responses.

        Args:
            request: Unused — accepted for ``ResponseEncodableMixin`` API
                compatibility.

        Returns:
            String representation of the locale (e.g. "en_US").
        """
        return str(self)


# database storage suport
class LambLocaleType(types.TypeDecorator, ScalarCoercible):
    """LambLocaleType based on sqlalchemy_utils LocaleType data field"""

    impl = types.Unicode(10)
    python_type = LambLocale

    def process_bind_param(self, value, dialect):
        """Coerce a locale value for database storage.

        Args:
            value: ``None``, a string, or a locale object (e.g.
                ``LambLocale``).
            dialect: The SQLAlchemy dialect in use.

        Returns:
            ``None`` and strings pass through unchanged; other values are
            stored as ``str(value)``.

        Raises:
            ServerError: If ``str(value)`` fails (message "Invalid object
                type received for store as locale"; __cause__ = the original
                exception).
        """
        if value is None or isinstance(value, str):
            return value

        try:
            return str(value)
        except Exception as e:
            raise ServerError("Invalid object type received for store as locale") from e

    def process_result_value(self, value, dialect):
        """Rebuild a ``LambLocale`` from the stored string.

        Args:
            value: The stored locale string or ``None``.
            dialect: The SQLAlchemy dialect in use.

        Returns:
            ``None`` for NULL columns; otherwise a parsed ``LambLocale``.

        Raises:
            ServerError: If the stored value cannot be parsed (message
                "Locale fields configured invalid"; __cause__ =
                ``ValueError`` or ``babel.UnknownLocaleError``).
        """
        if value is None:
            return None

        try:
            return LambLocale.parse(value)
        except (ValueError, babel.UnknownLocaleError) as e:
            raise ServerError("Locale fields configured invalid") from e

    def _coerce(self, value):
        """Coerce a value into a ``LambLocale`` (ScalarCoercible hook).

        Args:
            value: ``None``, a ``LambLocale``, or a locale string.

        Returns:
            The value unchanged when ``None`` or already a ``LambLocale``;
            otherwise a parsed ``LambLocale``.

        Raises:
            InvalidParamValueError: If the value is an unknown or unsupported
                locale (message "Unknown or unsupported locale value {value}";
                __cause__ = ``ValueError`` or ``babel.UnknownLocaleError``).
        """
        if value is None or isinstance(value, LambLocale):
            return value

        try:
            return LambLocale.parse(value)
        except (ValueError, babel.UnknownLocaleError) as e:
            raise InvalidParamValueError(f"Unknown or unsupported locale value {value}") from e

    def process_literal_param(self, value, dialect):
        """Render the value as a SQL literal string.

        Args:
            value: The value to render.
            dialect: The SQLAlchemy dialect in use.

        Returns:
            String representation of ``value`` (used for literal/explain
            rendering of SQL statements).
        """
        return str(value)
