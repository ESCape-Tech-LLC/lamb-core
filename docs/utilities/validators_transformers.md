# Validators & Transformers

Utilities for validating and transforming input data. Validators ensure data meets specific criteria and may normalize values, while transformers convert data between different representations or types.

In real-world applications, you'll often need to validate user inputs (checking if an email is properly formatted, ensuring a string isn't too long) and transform data (converting string representations to proper types, parsing dates). These utilities provide a consistent way to handle such operations throughout your application.

## Module Structure

**Validators** (`lamb.utils.validators`):
- Validate and normalize input values
- Raise exceptions on invalid data
- Examples: `validate_email`, `validate_length`, `validate_range`, `validate_json`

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
    validate_json,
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

### Error Details

`validate_length` and `validate_not_empty` (a pure delegator — inherits the same details) report failures via dict-shaped `error_details` `{"key", "reason"}`:

| `reason` | Failure | Message |
|----------|---------|---------|
| `empty_value` | `str`/`bytes` empty after trimming | `"Field ... have invalid length. Could not be empty"` |
| `type_mismatch` | value has no length info (`len()` unsupported) | `"Invalid param type for ..., that not support length info"` |
| `too_short` | length below `min_length` | `"Field ... have invalid length. Minimum = N"` |
| `too_long` | length above `max_length` | `"Field ... have invalid length. Maximum = N"` |

Messages are unchanged plain strings; `reason` is the machine-readable discriminator. `str` and `bytes` values are trimmed symmetrically — whitespace-only `b"   "` behaves exactly like `"   "` (→ `empty_value`, or `None` with `allow_none=True`).

### JSON Validation

`validate_json` parses JSON strings or bytes from request fields (e.g., `config_json`, `metadata`, `extra_data`) and optionally validates them against a JSON Schema.

**Signature:**

```python
def validate_json(
    value: str | bytes,
    schema: dict | None = None,
    key: str | None = None,
    allow_none: bool = False,
) -> dict | list | str | int | float | bool | None:
```

| Parameter | Type | Description |
|-----------|------|-------------|
| `value` | str or bytes | JSON string or bytes to parse — `json.loads` handles bytes natively (UTF-8/16/32 BOM sniffing); non-empty non-`str`/`bytes` values raise `InvalidParamTypeError`, empty values with `allow_none=False` raise `InvalidParamValueError` via `validate_length` |
| `schema` | dict or None | Optional JSON Schema for validation |
| `key` | str or None | Field name used in error messages |
| `allow_none` | bool | If True, `None` and empty input (`""` / `b""`) return `None` |

**Returns:** Parsed JSON value (`dict`, `list`, or primitive).

**Raises:**
- `InvalidParamValueError` — invalid JSON, failed schema validation, or invalid schema definition (`reason: "invalid_schema"`, `__cause__` = `jsonschema.SchemaError`); empty/None paths delegate to `validate_length` with dict-shaped `error_details`
- `InvalidParamTypeError` — `value` is not `str`/`bytes`, or the `schema` argument is not a `Mapping`/`bool` (`reason: "schema_type_mismatch"`, no `__cause__`)

**Basic parsing:**

```python
from lamb.utils.validators import validate_json

data = validate_json(request_body["config_json"])
# → {"name": "Alice", "age": 30}
```

**With schema validation:**

```python
schema = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "age": {"type": "integer", "minimum": 0}},
    "required": ["name"],
}

data = validate_json(request_body["config_json"], schema=schema)
```

**Optional fields:** pass `allow_none=True` to return `None` for `None` or empty input (`""` / `b""`).

**With dpath_value** — use `functools.partial`, not lambdas (clearer intent, reusable, no call overhead):

```python
from functools import partial
from lamb.utils import dpath_value
from lamb.utils.validators import validate_json

# Simple parsing
data = dpath_value(request_body, "config_json", transform=validate_json)

# With schema validation — reusable transformer for multiple fields
json_transformer = partial(validate_json, schema=my_schema)
data1 = dpath_value(request_body, "field1", transform=json_transformer)
data2 = dpath_value(request_body, "field2", transform=json_transformer)
```

**Error handling** — four distinct variants:

| Situation | Exception | Message | `error_details` |
|-----------|-----------|---------|-----------------|
| Malformed JSON string | `InvalidParamValueError` | `"Invalid JSON format"` | `{"key": ..., "reason": "invalid_json"}` |
| Valid JSON, instance fails schema | `InvalidParamValueError` | `"Validation failed for field '...'"` | `{"key": ..., "reason": "schema_validation_failed"}` |
| Invalid schema definition (dict violates meta-schema) | `InvalidParamValueError` | `"Invalid JSON schema for field '...'"` | `{"key": ..., "reason": "invalid_schema"}` |
| Invalid schema argument type (not `Mapping`/`bool`) | `InvalidParamTypeError` | `"Invalid JSON schema for field '...'"` | `{"key": ..., "reason": "schema_type_mismatch"}` |

The definition variant chains `__cause__` = `jsonschema.SchemaError` (internal debugging only); the argument-type variant raises without `__cause__` — nothing is caught on that path.

```python
from lamb.exc import InvalidParamTypeError, InvalidParamValueError

try:
    data = validate_json(request_body["config_json"], schema=schema)
except InvalidParamValueError as e:
    print(e)  # "Validation failed for field 'config_json'" — abstract, no sensitive data
    print(e.error_details)  # {"key": "config_json", "reason": "schema_validation_failed"}
    print(e.__cause__)  # jsonschema.ValidationError — internal debugging only, never exposed to clients
# Invalid schema definition → also InvalidParamValueError (reason "invalid_schema");
# invalid schema argument type → InvalidParamTypeError (reason "schema_type_mismatch") — see table above
```

**Security model:**
- Public messages are abstract; full details (value snippets, schema, instance) logged at DEBUG only
- `error_details` carry only safe metadata (`key`, `reason`) on every path — empty/None failure paths delegate to `validate_length`, which reports dict-shaped details too
- Original exception preserved in `__cause__` for internal debugging, never exposed to clients
- Input contract is `str | bytes`: non-empty `list`/`dict` raise `InvalidParamTypeError` (`reason: "type_mismatch"`); `int`/`None` raise `InvalidParamTypeError` ("not support length info"); empty `[]`/`{}` raise `InvalidParamValueError` ("Minimum = 1"), empty `""`/`b""` with `allow_none=False` raise `InvalidParamValueError` ("Could not be empty")
- Internal whitespace is preserved — the original value reaches `json.loads` unchanged

### JSON Schema Examples

**Simple object:**

```python
schema = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer", "minimum": 0, "maximum": 150},
        "email": {"type": "string", "format": "email"},
    },
    "required": ["name", "email"],
    "additionalProperties": False,
}

data = validate_json(json_string, schema=schema)
```

**Array:**

```python
schema = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"id": {"type": "integer"}, "name": {"type": "string"}},
        "required": ["id", "name"],
    },
    "minItems": 1,
    "maxItems": 100,
}

data = validate_json(json_string, schema=schema)
```

Other keywords compose the same way — e.g. enum constraints inline: `"status": {"type": "string", "enum": ["pending", "active", "completed"]}`.

Nested objects, patterns, and the full set of schema keywords are documented in the [jsonschema library docs](https://python-jsonschema.readthedocs.io/).

> **See also:** [dpath](dpath.md) — composing `validate_json` into extraction pipelines via `transform`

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
