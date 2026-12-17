# Custom Locale Types

Lamb ships exactly one opinionated locale type (`LambLocale`) and no extension abstraction in core. Hosts that need a different locale model — babel-backed display names, project-specific normalization, richer validation, or a custom DB-level storage form — declare their own type and attach it to their own `DeviceInfo` subclass via the existing `LAMB_DEVICE_INFO_CLASS` hook. A full babel-based worked example is at the end: [Bringing Back the Babel Engine](#bringing-back-the-babel-engine-host-side).

## When You Need a Custom Type

- You need the babel surface removed in v3.8 (`display_name`, `.modifier`, `negotiate`) — wrap `babel` in your own type ([worked example](#bringing-back-the-babel-engine-host-side)).
- You normalize or validate locales differently from structural BCP 47 parsing (likely-subtag expansion, alias tables, distance-based resolution).
- You need a different DB-level contract — e.g. keeping the legacy `ru_RU` form in storage.

## Recipe

Three steps:

1. **Declare your own locale type** — any implementation (a babel subclass, a plain dataclass, a wrapper).
2. **Subclass `DeviceInfo`**, redeclare the `device_locale` field with your type, converting in `__post_init__`.
3. **Point `LAMB_DEVICE_INFO_CLASS`** (dotted path) at your subclass — the existing hook, no new machinery.

```python
# myapp/device_info.py
from lamb.types.device_info_type import DeviceInfo
from lamb.types.locale_type import LambLocaleType


class ProjectLocale:
    def __init__(self, tag: str) -> None:
        self.tag = tag  # host-defined normalization/parsing here

    def __str__(self) -> str:
        return self.tag

    def response_encode(self, request=None) -> str:
        # required: DeviceInfo.to_json() calls it on device_locale
        return self.tag


class ProjectLambLocaleType(LambLocaleType):
    # storage customization: the TypeDecorator subclass IS the extension point

    def process_bind_param(self, value, dialect):
        stored = super().process_bind_param(value, dialect)
        return stored.replace("-", "_") if isinstance(stored, str) else stored


class ProjectDeviceInfo(DeviceInfo):
    device_locale: ProjectLocale | None = None

    def __post_init__(self) -> None:
        # base normalization FIRST (graceful fallback for raw strings/None)
        super().__post_init__()
        # then convert into the host type
        if self.device_locale is not None:
            self.device_locale = ProjectLocale(self.device_locale.tag)
```

Attach the hook:

```python
# settings.py
LAMB_DEVICE_INFO_CLASS = "myapp.device_info.ProjectDeviceInfo"
```

Notes:

- **`super().__post_init__()` matters.** It is what keeps string restoration from the database and the graceful fallback to the default locale working. Subclasses that override `__post_init__` without calling it silently lose normalization (see [types reference](../reference/types.md)).
- **`response_encode` is required** on the custom locale type if instances are stored via `DeviceInfoType` or serialized in REST responses — `DeviceInfo.to_json()` calls it on `device_locale`.
- Import path: `lamb.types.locale_type` — `LambLocale` / `LambLocaleType` are not re-exported from the `lamb.types` package.

## Storage Format Customization

Which knob controls the stored locale string depends on the column type:

| Column | Storage knob |
|--------|--------------|
| Standalone `LambLocaleType` column | Subclass `LambLocaleType`, override `process_bind_param` / `process_result_value` (snippet above) |
| `DeviceInfoType` column (JSONB / VARCHAR) | The locale string comes from the custom locale type's `response_encode()` (or an overridden `DeviceInfo.to_json()`) — control the form there |

Read paths accept both wire forms during the re-roll (no data migration needed) — details in the [migration guide](migration-v3.8.md).

## Immutability Note

`LambLocale` is immutable **by design** (no public mutators), not runtime-enforced: the declared `__slots__` is ineffective (the base class provides a `__dict__`), so attribute assignment succeeds. Treat instances as read-only **by convention** — the same applies to any host-side type.

## Nearest-Match Resolution (Recipe)

Lamb ships no first-party nearest-match helper. Use `langcodes` primitives directly with a host-provided target set — the target set is host policy (a setting, Django's `LANGUAGES`, or an explicit argument):

```python
from langcodes import Language, closest_supported_match

SUPPORTED_LOCALES = ["en-US", "ru-RU", "de-DE"]  # your application's target set


def resolve_supported(tag: str) -> str | None:
    """Closest supported locale for *tag*, or None (max distance 25)."""
    return closest_supported_match(tag, SUPPORTED_LOCALES)


def lookup_chain(tag: str, supported: set[str]) -> str | None:
    """RFC 4647-style lookup: most-specific -> general until a match."""
    for broader in Language.get(tag).broader_tags():
        if broader in supported:
            return broader
    return None


# Examples:
# resolve_supported("ru-CY")                            # "ru-RU"
# lookup_chain("ru-CY", {"en-US", "ru", "de-DE"})       # "ru"
# lookup_chain("en-GB-oxendict", {"en-GB", "de-DE"})    # "en-GB" (variant dropped by the chain)
```

Available primitives (see the `langcodes` documentation for details):

- `closest_supported_match(desired, supported, max_distance=25)` → tag or `None` — CLDR distance; `max_distance` beyond 25 can match significantly the wrong language.
- `Language.broader_tags()` (UTR 35 chain, `ru-CY → ru → und` style), `langcodes.tag_distance(a, b)` (asymmetric 0..134), `Language.maximize()` (likely-subtag expansion, e.g. `zh-TW` → `zh-Hant-TW`).

## Declaring babel Yourself

v3.8 removed `babel` from lamb's dependency set. If your custom type needs it (display names, formatting, negotiation):

```bash
uv add babel
```

Hosts that previously relied on transitive `babel` (never declared it) must add it explicitly — otherwise imports break at upgrade.

## Bringing Back the Babel Engine (Host-Side)

> **Note:** host-side customization — the framework `LambLocale` contract is untouched ([immutability](#immutability-note): by design, not enforced); everything below is your own code.

lamb no longer ships babel — declare it in your own project first: `uv add babel` (see [Declaring babel Yourself](#declaring-babel-yourself) and [migration guide — Dependencies](migration-v3.8.md#dependencies)).

### The Wrapper: `BabelLocale`

```python
# myapp/locales.py — host-side babel locale stack (lamb >= 3.8, babel >= 2.19)
import dataclasses

from babel.core import Locale, UnknownLocaleError
from django.conf import settings
from lamb.exc import InvalidParamValueError, ServerError
from lamb.types.device_info_type import DeviceInfo
from lamb.types.locale_type import LambLocaleType


class BabelLocale:
    __slots__ = ("_locale",)

    def __init__(self, identifier: str, **parse_kwargs) -> None:
        # sep-strict: "ru-RU" parses only with sep="-" (mismatch raises ValueError)
        self._locale = Locale.parse(identifier, **parse_kwargs)

    @property
    def locale(self) -> Locale:
        return self._locale

    @property
    def display_name(self) -> str | None:
        return self._locale.display_name

    @property
    def language(self) -> str | None:
        return self._locale.language

    @property
    def script(self) -> str | None:
        return self._locale.script

    @property
    def territory(self) -> str | None:
        return self._locale.territory

    @property
    def variant(self) -> str | None:
        return self._locale.variant

    def __str__(self) -> str:
        return str(self._locale)

    def __repr__(self) -> str:
        return f"BabelLocale({str(self._locale)!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BabelLocale):
            return NotImplemented
        return self._locale == other._locale

    def __hash__(self) -> int:
        return hash(self._locale)

    def response_encode(self, request=None) -> str:
        # required: DeviceInfo.to_json() calls it on device_locale
        return str(self._locale).replace("_", "-")


class BabelLambLocaleType(LambLocaleType):
    python_type = BabelLocale
    legacy_underscore: bool = False  # False → hyphen (ru-RU), True → legacy (ru_RU)

    def process_bind_param(self, value, dialect):
        stored = super().process_bind_param(value, dialect)
        if not isinstance(stored, str):
            return stored
        return stored.replace("-", "_") if self.legacy_underscore else stored.replace("_", "-")

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return BabelLocale(value, sep="_" if self.legacy_underscore else "-")
        except (ValueError, UnknownLocaleError) as e:
            raise ServerError("Locale fields configured invalid") from e

    def _coerce(self, value):
        if value is None or isinstance(value, BabelLocale):
            return value
        try:
            return BabelLocale(value, sep="_" if self.legacy_underscore else "-")
        except (ValueError, UnknownLocaleError) as e:
            raise InvalidParamValueError(f"Unknown or unsupported locale value {value}") from e


@dataclasses.dataclass
class BabelDeviceInfo(DeviceInfo):
    device_locale: BabelLocale | None = None

    def __post_init__(self) -> None:
        # unwrap ready host instances first — base normalization only knows LambLocale
        if isinstance(self.device_locale, BabelLocale):
            self.device_locale = str(self.device_locale)
        super().__post_init__()
        try:
            self.device_locale = BabelLocale(str(self.device_locale), sep="-")
        except ValueError, UnknownLocaleError:
            self.device_locale = BabelLocale(settings.LAMB_DEVICE_INFO_DEFAULT_LOCALE.replace("-", "_"))
```

### Storage Forms: `BabelLambLocaleType`

The subclass above is the extension point for standalone `LambLocaleType` columns (one knob — `legacy_underscore`); for `DeviceInfoType` columns the stored form comes from `BabelLocale.response_encode()` — see [Storage Format Customization](#storage-format-customization).

### Attaching It: `BabelDeviceInfo` + `LAMB_DEVICE_INFO_CLASS`

Attach the hook (same mechanism as the Recipe):

```python
# settings.py
LAMB_DEVICE_INFO_CLASS = "myapp.locales.BabelDeviceInfo"
```

`get_device_info_class()` resolves the dotted path **once** (module-level cache — restart after changing the setting); both the request path and database restoration construct through it.

### Behavior Notes

- **Separator strictness:** babel matches the identifier's separator against `sep` (`ru-RU` parses only with `sep="-"`; a mismatch raises `ValueError`) — hence the type passes the configured stored form's `sep` on every read path.
- **Variant/script degradation:** babel drops variant/script when CLDR has no data for the full identifier (`en-GB-oxendict` → `en_GB`, `.variant` is `None`); likely-subtag expansion (`zh_TW` → `zh_Hant_TW`) is on by default — pass `resolve_likely_subtags=False` for structural parsing.
- **Exceptions:** malformed tags → `ValueError`; unknown locales → `babel.core.UnknownLocaleError` (⊂ `Exception`, **not** `ValueError`); the decorators wrap both into the framework's `ServerError`/`InvalidParamValueError` messages.
- **`C`/`POSIX`:** babel maps those stems to `en_US_POSIX` internally — see the [migration guide](migration-v3.8.md#behavior-notes) for the framework's `en-US-posix` rendering.
- **babel 2.19 surface:** `display_name`/`language_name` are properties (not methods); `Locale.negotiate(preferred, available, sep=...)` is available for negotiation.

## Related Documentation

- [Migration guide: v3.8](migration-v3.8.md) — all v3.8 changes in numbered blocks; Block 1 — locale handling
- [Types reference](../reference/types.md) — `LambLocale` / `LambLocaleType` / `DeviceInfo` contract
- [Settings reference](../reference/settings.md) — `LAMB_DEVICE_INFO_CLASS`, `LAMB_DEVICE_INFO_DEFAULT_LOCALE`