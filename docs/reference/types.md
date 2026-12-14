# Custom Types

Lamb provides a type system for common data structures with automatic validation and serialization.

## DeviceInfo

Device information extracted from HTTP headers by `LambDeviceInfoMiddleware`.

**Location:** `lamb.types.device_info_type.DeviceInfo`

### HTTP Headers

DeviceInfo is automatically populated from these headers:

| Header | Field | Example |
|--------|-------|---------|
| `X-LAMB-DEVICE-FAMILY` | `family` | `iPhone`, `Android`, `Web` |
| `X-LAMB-DEVICE-PLATFORM` | `platform` | `iOS`, `Android`, `Windows` |
| `X-LAMB-DEVICE-OS-VERSION` | `os_version` | `17.0`, `14`, `10.0.19042` |
| `X-LAMB-DEVICE-LOCALE` | `locale` | `en_US`, `ru_RU` |
| `X-LAMB-APP-VERSION` | `app_version` | `2.1.0`, `1.0.45` |
| `X-LAMB-APP-BUILD` | `app_build` | `42`, `105` |
| `X-LAMB-APP-ID` | `app_id` | `com.example.app` |

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `family` | `str | None` | Device family/type |
| `platform` | `str | None` | Operating system |
| `os_version` | `str | None` | OS version |
| `locale` | `LambLocale | None` | Device locale (validated) |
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
        
        platform = device_info.platform  # "iOS"
        locale = device_info.locale  # LambLocale object
        app_version = device_info.app_version  # "2.1.0"
        
        # Use for analytics, feature flags, etc.
        if device_info.platform == "iOS":
            # iOS-specific logic
            pass
        
        return {"platform": platform, "locale": str(locale)}
```

### Manual Creation

```python
from lamb.types import DeviceInfo

device_info = DeviceInfo(
    family="iPhone",
    platform="iOS",
    os_version="17.0",
    locale="en_US",
    app_version="2.1.0",
    app_build=42,
    app_id="com.example.app",
)
```

### GeoIP Integration

When GeoIP is enabled, additional fields are populated:

```python
# Access GeoIP data
if device_info.geoip2_info:
    country = device_info.geoip2_info.get("country")
    city = device_info.geoip2_info.get("city")
    asn = device_info.geoip2_info.get("asn")
```

> **See also:** [Middleware — LambDeviceInfoMiddleware](../core/middleware.md#lambdevicemiddlemiddleware)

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
