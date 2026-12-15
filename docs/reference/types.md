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
| `X-LAMB-DEVICE-LOCALE` | `device_locale` | `en_US`, `ru_RU` |
| `X-LAMB-APP-VERSION` | `app_version` | `2.1.0`, `1.0.45` |
| `X-LAMB-APP-BUILD` | `app_build` | `42`, `105` |
| `X-LAMB-APP-ID` | `app_id` | `com.example.app` |

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `device_family` | `str | None` | Device family/type |
| `device_platform` | `str | None` | Operating system |
| `device_os` | `str | None` | OS version |
| `device_locale` | `LambLocale | None` | Device locale (validated) |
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
        
        return {"device_platform": platform, "device_locale": str(locale)}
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

> **Note:** A string `device_locale` (e.g. `"en_US"`) is accepted — `DeviceInfo.__post_init__` re-parses it into a `LambLocale`. An invalid string, `None`, or an unsupported value type falls back to the configured default locale (`LAMB_DEVICE_DEFAULT_LOCALE`).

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

> **Note:** Subclasses of `DeviceInfo` (including custom classes set via `LAMB_DEVICE_INFO_CLASS`) that override `__post_init__` must call `super().__post_init__()` — otherwise the normalization of the string `device_locale` (including restoration from the database) is silently lost.

> **Note:** Reading `DeviceInfo` from the database re-parses the stored locale string into a `LambLocale`; a stored locale that is `NULL` or cannot be parsed falls back to the configured default locale (`LAMB_DEVICE_DEFAULT_LOCALE`) — consistent with the request path; previously the raw string was silently kept in the field. The asymmetry is intentional: the write path (`process_bind_param`) remains fail-fast, raising `ServerError` when the stored value is neither `None` nor a `DeviceInfo` instance, while the read path degrades gracefully to the default locale (validate-on-write, degrade-on-read).

> **See also:** [Middleware — LambDeviceInfoMiddleware](../core/middleware.md#lambdeviceinfomiddleware)

---

---

## LocaleType

Locale type with Babel integration for validation and normalization.

```python
from lamb.types import LocaleType

locale = LocaleType("en_US")  # Validated and normalized
```

**Features:**
- Validates locale format (language territory)
- Normalizes using Babel (e.g., `en` → `en_US`)
- Supports separators: `_` and `-`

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
| `LAMB_DEVICE_DEFAULT_LOCALE` | Default locale | `"en_US"` |
| `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS` | Valid locale separators | `("_", "-")` |

---

## See Also

- [DeviceInfo Middleware](../core/middleware.md#lambdeviceinfomiddleware)
- [Validators](../utilities/validators.md)
- [Transformers](../utilities/validators.md#transformers)
