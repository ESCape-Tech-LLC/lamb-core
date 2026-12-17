# Custom Types

Lamb provides a type system for common data structures with automatic validation and serialization.

## DeviceInfo

Device information extracted from HTTP headers by `LambDeviceInfoMiddleware`.

**Location:** `lamb.types.device_info_type.DeviceInfo`

### HTTP Headers

DeviceInfo is automatically populated from these headers:

| Header | Field | Example |
|--------|-------|---------|
| `X-LAMB-DEVICE-FAMILY` | `device_family` | `iPhone`, `Android`, `Web` |
| `X-LAMB-DEVICE-PLATFORM` | `device_platform` | `iOS`, `Android`, `Windows` |
| `X-LAMB-DEVICE-OS-VERSION` | `device_os` | `17.0`, `14`, `10.0.19042` |
| `X-LAMB-DEVICE-LOCALE` | `device_locale` | `en-US`, `ru_RU` (both wire forms accepted) |
| `X-LAMB-APP-VERSION` | `app_version` | `2.1.0`, `1.0.45` |
| `X-LAMB-APP-BUILD` | `app_build` | `42`, `105` |
| `X-LAMB-APP-ID` | `app_id` | `com.example.app` |

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `device_family` | `str | None` | Device family/type |
| `device_platform` | `str | None` | Operating system |
| `device_os` | `str | None` | OS version |
| `device_locale` | `LambLocale | None` | Device locale — a usable `LambLocale` after construction (see notes below) |
| `app_version` | `str | None` | Application version |
| `app_build` | `int | None` | Application build number |
| `app_id` | `str | None` | Application identifier |
| `ip_address` | `str | None` | Client IP address |
| `ip_routable` | `bool | None` | Whether IP is routable |
| `geoip2_info` | `dict | None` | GeoIP data (if enabled) |

### Usage in Views

```python
from lamb.rest.views import RestView
from lamb.rest.decorators import a_rest_allowed_http_methods


@a_rest_allowed_http_methods(["GET"])
class UserProfileView(RestView):
    async def get(self, request):
        # Access via request attribute (set by middleware)
        device_info = request.lamb_device_info
        
        platform = device_info.device_platform  # "ios"
        locale = device_info.device_locale  # LambLocale object
        app_version = device_info.app_version  # "2.1.0"
        
        # Use for analytics, feature flags, etc.
        if device_info.device_platform == "ios":
            # iOS-specific logic
            pass
        
        return {"device_platform": platform, "device_locale": str(locale)}  # "en-US" (BCP 47 hyphen form)
```

### Manual Creation

```python
from lamb.types import DeviceInfo

device_info = DeviceInfo(
    device_family="iPhone",
    device_platform="iOS",
    device_os="17.0",
    device_locale="en_US",
    app_version="2.1.0",
    app_build=42,
    app_id="com.example.app",
)
```

> **Note:** A string `device_locale` (e.g. `"en_US"`) is accepted — `DeviceInfo.__post_init__` re-parses it into a `LambLocale`. An invalid string, `None`, or an unsupported value type falls back to the configured default locale (`LAMB_DEVICE_INFO_DEFAULT_LOCALE`).

### GeoIP Integration

When GeoIP is enabled, additional fields are populated:

```python
# Access GeoIP data
if device_info.geoip2_info:
    country = device_info.geoip2_info.get("country")
    city = device_info.geoip2_info.get("city")
    asn = device_info.geoip2_info.get("asn")
```

### Notes

> **Note:** `device_locale` is always a usable `LambLocale` after `DeviceInfo` construction — normalization is symmetric across the request and database paths; missing, invalid, or unsupported values fall back to the configured default locale (parse failures are logged at ERROR level).

> **Note:** Subclasses of `DeviceInfo` (including custom classes set via `LAMB_DEVICE_INFO_CLASS`) that override `__post_init__` must call `super().__post_init__()` — otherwise the normalization of the string `device_locale` (including restoration from the database) is silently lost. See [Custom Locale Types](../guides/custom-locale-types.md) for the subclass recipe.

> **Note:** Reading `DeviceInfo` from the database re-parses the stored locale string into a `LambLocale`; a stored locale that is `NULL` or cannot be parsed falls back to the configured default locale (`LAMB_DEVICE_INFO_DEFAULT_LOCALE`) — consistent with the request path; previously the raw string was silently kept in the field. The asymmetry is intentional: the write path (`process_bind_param`) remains fail-fast, raising `ServerError` when the stored value is neither `None` nor a `DeviceInfo` instance, while the read path degrades gracefully to the default locale (validate-on-write, degrade-on-read).

> **See also:** [Middleware — LambDeviceInfoMiddleware](../core/middleware.md#lambdeviceinfomiddleware)

---

## LambLocale

BCP 47 locale value object — a thin wrapper over the `langcodes` language-tag parser. Structural parsing only: no CLDR-coverage validation, deterministic separator handling, canonical BCP 47 serialization.

**Location:** `lamb.types.locale_type.LambLocale`

> **Import note:** `LambLocale` and `LambLocaleType` live in `lamb.types.locale_type` and are **not** re-exported from the `lamb.types` package — import from the module path.

### Construction

```python
from lamb.types.locale_type import LambLocale

locale = LambLocale("ru-RU")  # BCP 47 hyphen form
locale = LambLocale("ru_RU")  # legacy POSIX form parses too
```

The constructor is the single parse path. Parse-time behavior:

- **Structural only** — any well-formed BCP 47 tag parses, including tags absent from CLDR locale data (e.g. `ru-CY`); malformed tags raise `LanguageTagError`.
- **Normalization** — underscores → hyphens; legacy codes canonicalized (`iw` → `he`, `in` → `id`, territory `QU` → `EU`, grandfathered `en-gb-oed` → `en-GB-oxendict`).
- **Compat shim** — encoding suffixes stripped (`en_US.UTF-8` → `en-US`); `C` / `POSIX` stems map to the pinned marker tag `en-US-posix` (legacy `en_US_POSIX` rows converge on the same tag).
- **No likely-subtag expansion** — `zh-TW` stays `zh-TW` (use `langcodes`' `Language.maximize()` in a custom type if expansion is needed).
- **Unspecified tags parse** — `und` (and `root`, which normalizes to it): `.language` is `None`, `.tag == "und"`.

### Components and String Forms

| Member | Returns | Example (`LambLocale("de-DE-1901")`) |
|--------|---------|--------------------------------------|
| `.language` | `str \| None` — `None` for unspecified tags (`und`) | `"de"` |
| `.script` | `str \| None` | `None` |
| `.territory` | `str \| None` | `"DE"` |
| `.variants` | `tuple[str, ...]` | `("1901",)` |
| `.tag` | `str` — canonical BCP 47 tag (**the wire form**) | `"de-DE-1901"` |
| `.posix` | `str` — legacy underscore rendering | `"de_DE_1901"` |
| `str(locale)` | Same as `.tag` | `"de-DE-1901"` |

### Equality and Hashing

Equality and hash are by canonical tag: `LambLocale("en_US") == LambLocale("en-US")` → `True`. Comparison against non-`LambLocale` objects returns `False`.

> **Immutability note:** `LambLocale` is immutable **by design** (no public mutators) — not runtime-enforced; attribute assignment is not blocked. Treat instances as read-only by convention. Details: [Custom Locale Types](../guides/custom-locale-types.md#immutability-note).

### Serialization

`response_encode()` returns the canonical hyphen tag — the REST/JSON wire form is `ru-RU`. `DeviceInfo.to_json()` serializes `device_locale` through it. Use `.posix` when the legacy underscore form is required.

### Errors

| Input | Raises | Notes |
|-------|--------|-------|
| Malformed tag (e.g. `"en-"`, `"zh-tw-hant"`) | `langcodes.tag_parser.LanguageTagError` | Subclass of `ValueError` — existing `except ValueError` blocks keep working |
| Non-string, non-container (e.g. `None`, `12345`) | `TypeError` | Outside the `str` contract; propagates unwrapped |
| Container non-string (e.g. `["en_US"]`) | `AttributeError` | Outside the `str` contract; propagates unwrapped |

Graceful paths (`convert_locale_or_default`, `DeviceInfo.__post_init__`) contain all failures and fall back to the default locale — see the DeviceInfo notes above.

> **See also:** [Migration guide — v3.8](../guides/migration-v3.8.md) (Block 1 — locale handling: babel → langcodes engine switch, wire-format flip, settings rename).

---

## LambLocaleType

SQLAlchemy `TypeDecorator` for `LambLocale` columns.

**Location:** `lamb.types.locale_type.LambLocaleType`

```python
from lamb.types.locale_type import LambLocaleType


class User(Base):
    locale: Mapped[LambLocale] = mapped_column(LambLocaleType)
```

**Features:**
- Unbounded `Unicode` storage — long BCP tags fit (`en-GB-oxendict` = 14 chars); dialect divergence: SQLite ignores VARCHAR length, PostgreSQL enforces it
- `process_bind_param` — `None` and strings pass through unchanged (a raw string is stored as-is); other values are stored as `str(value)` (canonical hyphen form); raises `ServerError` when `str()` fails
- `process_result_value` — rebuilds a `LambLocale` from the stored string; legacy underscore rows remain readable; raises `ServerError` (message "Locale fields configured invalid", `__cause__` = `LanguageTagError`) on malformed values
- Scalar coercion — raises `InvalidParamValueError` (message "Unknown or unsupported locale value {value}", `__cause__` = `LanguageTagError`)

Hosts needing a different DB-level contract (e.g. keeping the legacy `ru_RU` form in storage) subclass `LambLocaleType` (bind/result override) — see [Custom Locale Types](../guides/custom-locale-types.md#storage-format-customization).

---

## IntEnum

Integer enum type for SQLAlchemy with automatic validation.

```python
from lamb.types import IntEnumType
from enum import IntEnum


class UserStatus(IntEnum):
    ACTIVE = 1
    INACTIVE = 2
    BLOCKED = 3


class User(Base):
    status: Mapped[UserStatus] = mapped_column(IntEnumType(UserStatus))
```

**Features:**
- Automatic integer ↔ enum conversion
- Validation on insert/update
- Type-safe queries

---

## IntStrEnum

String/integer enum type for SQLAlchemy.

```python
from lamb.types import IntStrEnumType
from enum import IntEnum


class UserRole(IntEnum):
    ADMIN = ("admin", 1)
    USER = ("user", 2)


class User(Base):
    role: Mapped[UserRole] = mapped_column(IntStrEnumType(UserRole))
```

**Features:**
- Stores as string or integer
- Automatic conversion
- Type-safe validation

---

## ImageType

Image type for handling image uploads and slices.

```python
from lamb.types import ImageSlice, SliceRule

# Define slice rules
rules = [
    SliceRule(title="thumbnail", mode="crop", width=100, height=100),
    SliceRule(title="medium", mode="resize", width=400, height=400),
]

# Create image slice
image_slice = ImageSlice(
    title="avatar",
    rules=rules,
    width=800,
    height=800,
)
```

**Features:**
- Automatic image resizing
- Multiple slice rules
- Quality control

---

## JSONType

JSON type for SQLAlchemy with automatic serialization.

```python
from lamb.types import JSONType


class User(Base):
    metadata: Mapped[dict] = mapped_column(JSONType)
```

**Features:**
- Automatic JSON serialization/deserialization
- PostgreSQL JSONB support
- Type validation

---

## PhoneNumber

Phone number type with libphonenumbers validation.

```python
from lamb.types import PhoneNumber

phone = PhoneNumber("+12025551234")  # E.164 format
```

**Features:**
- E.164 format validation
- Country code detection
- Formatting options

---

## Settings Reference

| Setting | Purpose | Default |
|---------|---------|---------|
| `LAMB_DEVICE_INFO_CLASS` | DeviceInfo class path | `"lamb.types.device_info_type.DeviceInfo"` |
| `LAMB_DEVICE_INFO_DEFAULT_LOCALE` | Default locale | `"en_US"` |

---

## See Also

- [DeviceInfo Middleware](../core/middleware.md#lambdeviceinfomiddleware)
- [Migration guide — v3.8](../guides/migration-v3.8.md)
- [Custom Locale Types](../guides/custom-locale-types.md)
- [Validators](../utilities/validators_transformers.md)
- [Transformers](../utilities/validators_transformers.md#transformers)
