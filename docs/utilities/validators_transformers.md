# Validators & Transformers

Utilities for validating and transforming input data. Validators ensure data meets specific criteria and may normalize values, while transformers convert data between different representations or types.

In real-world applications, you'll often need to validate user inputs (checking if an email is properly formatted, ensuring a string isn't too long) and transform data (converting string representations to proper types, parsing dates). These utilities provide a consistent way to handle such operations throughout your application.

## Module Structure

**Validators** (`lamb.utils.validators`):
- Validate and normalize input values
- Raise exceptions on invalid data
- Examples: `validate_email`, `validate_length`, `validate_range`

**Transformers** (`lamb.utils.transformers`):
- Convert values between types/representations
- Return transformed values or raise exceptions
- Examples: `transform_boolean`, `transform_uuid`, `transform_datetime_*`

> ⚠️ **v4 Notice:** In Lamb v4, validators and transformers will be unified into a single consistent interface with standardized signatures and behavior.

## Related Utilities

- **[Filters](collections.md#filters)** — Query filtering with `response_filtered()`
- **[dpath](dpath.md)** — Safe nested dictionary access with validation support

---

## Validators

Validate and normalize input values.

```python
from lamb.utils.validators import (
    validate_email,
    validate_length as validate_string,
    validate_range as validate_int,
    validate_range as validate_float,
    validate_not_empty,
    v_opt_uuid as validate_uuid,
)
from django.core.validators import ValidationError
```

### Examples

```python
# Required field (use validate_not_empty for required fields)
user_id = validate_not_empty(data.get("user_id"), key="user_id")

# String with constraints
name = validate_string(data.get("name"), min_length=1, max_length=100, key="name")

# Integer with range
age = validate_int(data.get("age"), min_value=0, max_value=150, key="age")

# Float with range
score = validate_float(data.get("score"), min_value=0.0, max_value=100.0, key="score")

# Email format
email = validate_email(data.get("email"))

# UUID format
session_id = validate_uuid(data.get("session_id"), key="session_id")
```

### With dpath_value

```python
from lamb.utils import dpath_value

username = dpath_value(
    json_body,
    "username",
    str,
    transform=validate_string,
    transform_kwargs={"min_length": 3, "max_length": 50, "key": "username"},
)
```

---

## Transformers

Convert values to expected types.

```python
from lamb.utils.transformers import (
    transform_string_enum,
    transform_boolean,
    transform_uuid,
    transform_datetime_seconds_int,
    transform_datetime_iso_milliseconds_zulu,
    tf_list_int,
    tf_list_string,
)
```

### Examples

```python
# Enum transformation
from modules.core.models import UserStatus

status = transform_string_enum("active", UserStatus)

# Boolean
is_active = transform_boolean("true")  # True
is_active = transform_boolean("0")  # False

# UUID
user_id = transform_uuid("550e8400-e29b-41d4-a716-446655440000")

# Datetime
ts = transform_datetime_seconds_int(1704067200)

# List from comma-separated string
ids = tf_list_int("1,2,3")  # [1, 2, 3]
tags = tf_list_string("a,b,c")  # ["a", "b", "c"]
```

### With dpath_value

```python
from functools import partial
from lamb.utils import dpath_value
from lamb.utils.transformers import transform_string_enum

# Pre-configured transformer
transform_user_status = partial(transform_string_enum, enum_class=UserStatus)

status = dpath_value(
    json_body,
    "status",
    str,
    transform=transform_user_status,
    default=UserStatus.ACTIVE,
)
```

---

## Custom Validators and Transformers

For application-specific validation logic, you can create custom validators and transformers. Here's an example of a custom validator that ensures a string matches a specific pattern:

**Best Practice Organization:**
```
src/
├── common/
│   ├── __init__.py
│   ├── validators.py     # Custom validators
│   └── transformers.py   # Custom transformers
└── modules/
    └── users/
        ├── validators.py
        └── transformers.py
```

**Example Custom Validator:**
```python
# src/common/validators.py
import re
from lamb.utils.validators import validate_length
from lamb.exc import InvalidParamValueError


def validate_slug(value: str, key: str = "slug") -> str:
    """Validate that a string is a valid slug (alphanumeric + hyphens/underscores)"""
    # First validate basic properties
    value = validate_length(value, min_length=1, max_length=50, key=key)

    # Check slug pattern
    if not re.match(r"^[a-z0-9_-]+$", value):
        raise InvalidParamValueError(
            f"{key} must contain only lowercase letters, numbers, hyphens, and underscores", error_details=key
        )

    return value


def validate_coordinates(value: str) -> tuple[float, float]:
    """Validate geographic coordinates"""
    try:
        components = value.split(",")
        latitude = float(components[0])
        longitued = float(components[1])
    except Exception:
        raise InvalidParamValueError
    if not -90 <= latitude <= 90:
        raise InvalidParamValueError("Latitude must be between -90 and 90")

    if not -180 <= longitude <= 180:
        raise InvalidParamValueError("Longitude must be between -180 and 180")

    return (latitude, longitude)
```

**Example Custom Transformer:**
```python
# src/common/transformers.py
from enum import Enum
from typing import TypeVar
from lamb.exc import InvalidParamValueError
from lamb.utils.transformers import transform_string_enum


def tf_user_role(value: str) -> UserRole:
    return transform_string_enum(value, enum_class=UserRole)


def transform_percentage(value: str | float) -> float:
    """Transform various percentage representations to a float (0.0 - 1.0)"""
    if isinstance(value, str):
        value = value.strip()
        if value.endswith("%"):
            value = float(value[:-1]) / 100
        else:
            value = float(value)

    # Validate range
    if not 0 <= value <= 100:
        raise InvalidParamValueError("Percentage must be between 0 and 100")

    return value / 100 if value > 1 else value  # Handle both 0-100 and 0-1 formats
```
