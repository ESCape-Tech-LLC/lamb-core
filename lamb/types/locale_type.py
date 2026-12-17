from langcodes import Language
from langcodes.tag_parser import LanguageTagError
from sqlalchemy import types
from sqlalchemy_utils.types.scalar_coercible import ScalarCoercible

from lamb.exc import InvalidParamValueError, ServerError
from lamb.json.mixins import ResponseEncodableMixin

__all__ = ["LambLocale", "LambLocaleType"]

# Compatibility shim for the C/POSIX locale identifiers (AP-009 F.4): BCP 47
# has no representation for them, so they map to this pinned POSIX marker tag.
# ``en-US-posix`` is the canonical langcodes form — variant subtags keep the
# parser's lowercased shape (langcodes restores case for script/territory
# only), so legacy ``en_US_POSIX`` rows converge on the same tag.
_POSIX_STEMS = ("c", "posix")
_POSIX_TAG = "en-US-posix"


def _apply_compat_shim(identifier: str) -> str:
    """Prepare a locale identifier for ``langcodes`` parsing.

    Strips any encoding suffix (``locale.encoding`` form, e.g.
    ``en_US.UTF-8`` → ``en_US``), then maps the bare ``C``/``POSIX`` stems
    (case- and separator-insensitive) to the pinned POSIX marker tag.

    Args:
        identifier: Raw locale identifier (e.g. "en_US", "C.UTF-8", "POSIX").

    Returns:
        Encoding suffix stripped; or the pinned POSIX tag for C/POSIX stems;
        otherwise the identifier unchanged (langcodes normalizes case and
        separators during parsing).
    """
    tag = identifier.split(".", 1)[0] if "." in identifier else identifier
    stem = tag.replace("_", "-").lower()
    if stem in _POSIX_STEMS:
        return _POSIX_TAG
    return tag


# info class
class LambLocale(ResponseEncodableMixin):
    """Locale value object wrapping a ``langcodes`` ``Language`` (AP-009).

    Immutable: the constructor is the single deterministic parse path —
    shim normalization plus ``langcodes`` structural parsing with
    normalization (deprecated codes mapped: ``iw``→``he``, ``in``→``id``).
    No CLDR coverage model: structurally valid BCP 47 tags always parse
    (e.g. ``ru-CY``), and likely-subtag expansion is NOT applied (``zh-TW``
    stays ``zh-TW``).

    Wire form is BCP 47 with hyphens (``str()``/``.tag``/JSON); ``.posix``
    renders the legacy underscore form (``ru_RU``).
    """

    __slots__ = ("_language",)

    def __init__(self, identifier: str):
        """Parse a locale identifier into a canonical ``langcodes`` tag.

        Applies the C/POSIX compatibility shim and an encoding-suffix strip
        (see :func:`_apply_compat_shim`), then delegates to
        ``langcodes.Language.get`` with normalization.

        Args:
            identifier: Locale string to parse (e.g. "en_US", "en-US",
                "C", "POSIX", "en_US.UTF-8").

        Raises:
            LanguageTagError: If the identifier is not a structurally valid
                BCP 47 tag after shim application (e.g. "", "en-",
                "zh-tw-hant"). Subclasses ``ValueError``.
            TypeError: For non-string, non-container input (e.g. ``None``,
                ``12345``; outside the ``str`` contract) — the shim's
                containment check (``"." in identifier``) rejects them
                before any string method runs; propagates unwrapped.
            AttributeError: For container non-string input (e.g.
                ``["en_US"]``; outside the ``str`` contract) — the
                containment check passes, then the shim's ``.replace``
                call fails because containers lack string methods;
                propagates unwrapped.
        """
        self._language = Language.get(_apply_compat_shim(identifier), normalize=True)

    @property
    def language(self) -> str | None:
        """Primary language subtag (e.g. "en"), or ``None`` for unspecified tags ("und")."""
        return self._language.language

    @property
    def script(self) -> str | None:
        """Script subtag (e.g. "Hant"), or ``None`` when absent."""
        return self._language.script

    @property
    def territory(self) -> str | None:
        """Territory subtag (e.g. "US"), or ``None`` when absent."""
        return self._language.territory

    @property
    def variants(self) -> tuple[str, ...]:
        """Variant subtags as a tuple (e.g. ("1901",) for "de-DE-1901")."""
        return tuple(self._language.variants or ())

    @property
    def tag(self) -> str:
        """Canonical BCP 47 tag with hyphens (e.g. "en-US") — the wire form."""
        return self._language.to_tag()

    @property
    def posix(self) -> str:
        """Legacy underscore rendering of the canonical tag (e.g. "en_US")."""
        return self.tag.replace("-", "_")

    def __str__(self) -> str:
        """Canonical hyphen tag — the storage/JSON wire form."""
        return self.tag

    def __repr__(self) -> str:
        """Debug representation naming the canonical tag."""
        return f"LambLocale({self.tag!r})"

    def __eq__(self, other: object) -> bool:
        """Compare by canonical tag; ``False`` for non-``LambLocale`` objects."""
        if not isinstance(other, LambLocale):
            return False
        return self.tag == other.tag

    def __hash__(self) -> int:
        """Hash by canonical tag (consistent with :meth:`__eq__`)."""
        return hash(self.tag)

    def response_encode(self, request=None):
        """Serialize the locale for REST responses.

        Args:
            request: Unused — accepted for ``ResponseEncodableMixin`` API
                compatibility.

        Returns:
            Canonical hyphen tag string (e.g. "en-US") — the BCP 47 wire
            form (AP-009 F.4).
        """
        return self.tag


# database storage suport
class LambLocaleType(types.TypeDecorator, ScalarCoercible):
    """LambLocaleType based on sqlalchemy_utils LocaleType data field"""

    impl = types.Unicode()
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
                ``LanguageTagError``).
        """
        if value is None:
            return None

        try:
            return LambLocale(value)
        except LanguageTagError as e:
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
                __cause__ = ``LanguageTagError``).
        """
        if value is None or isinstance(value, LambLocale):
            return value

        try:
            return LambLocale(value)
        except LanguageTagError as e:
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
