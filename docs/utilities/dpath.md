# dpath_value Utility

Safe nested dictionary access with type conversion, validation, and transformation.

## Signature

```python
def dpath_value(
    obj: dict | os._Environ | settings,
    path: str | list[str],
    req_type: type,
    default: Any = None,
    transform: Callable | None = None,
    transform_kwargs: dict | None = None,
    allow_none: bool = False,
) -> Any
```

## Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `obj` | dict, os.environ, settings | Source object |
| `path` | str or list[str] | Access path (e.g., `'user.profile.name'`) |
| `req_type` | type | Expected type (str, int, float, bool, UUID, etc.) |
| `default` | Any | Default value if path not found |
| `transform` | Callable | Optional transformation function |
| `transform_kwargs` | dict | Keyword arguments for transform |
| `allow_none` | bool | Allow `None` values |

## Supported Objects

- **dict**: Nested dictionaries
- **os.environ**: Environment variables (with Docker secrets support)
- **Django settings**: `django.conf.settings`
- **request.META**: HTTP headers

---

## Examples

### Nested Dict Access

```python
data = {"user": {"profile": {"name": "Alice", "age": 30}}}

name = dpath_value(data, "user.profile.name", str)  # "Alice"
age = dpath_value(data, "user.profile.age", int)  # 30
email = dpath_value(data, "user.profile.email", str, default="unknown@unknown.com")
```

### Environment Variables

```python
import os

api_key = dpath_value(os.environ, "API_KEY", str, default="default_key")
```

### Docker Secrets (`_FILE` Pattern)

For sensitive data (passwords, API keys, secrets), `dpath_value` supports the **Docker secrets pattern** where a secret value is read from a file:

**Mechanism:**
- If `KEY` is not found but `KEY_FILE` exists in environment
- The value of `KEY_FILE` is treated as a **file path**
- The file content is read and used as the value for `KEY`
- The environment is **monkey-patched** with the loaded value

**Use Cases:**
- Docker Swarm secrets (`/run/secrets/secret_name`)
- Kubernetes secrets mounted as files
- HashiCorp Vault sidecar injections
- Any secret management system that mounts files

**Basic Example:**

```python
import os
from lamb.utils import dpath_value

# Environment:
# SECRET_KEY_FILE=/run/secrets/secret_key
# (SECRET_KEY is not set directly)

# Automatically reads from file
secret_key = dpath_value(os.environ, "SECRET_KEY", str)
# Result: reads /run/secrets/secret_key and returns its content
```

**Docker Compose Example:**

```yaml
# docker-compose.yml
services:
  web:
    image: myapp:latest
    secrets:
      - db_password
      - api_key
    
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
      API_KEY_FILE: /run/secrets/api_key

secrets:
  db_password:
    external: true
  api_key:
    external: true
```

```python
# settings.py
from lamb.utils import dpath_value

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": dpath_value(os.environ, "DB_NAME", str),
        "USER": dpath_value(os.environ, "DB_USER", str),
        # Password loaded from /run/secrets/db_password
        "PASSWORD": dpath_value(os.environ, "DB_PASSWORD", str),
        "HOST": dpath_value(os.environ, "DB_HOST", str),
        "PORT": dpath_value(os.environ, "DB_PORT", str, default="5432"),
    }
}
```

**Kubernetes Example:**

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp
spec:
  template:
    spec:
      containers:
      - name: web
        image: myapp:latest
        volumeMounts:
        - name: secrets
          mountPath: /run/secrets
          readOnly: true
        env:
        - name: API_KEY_FILE
          value: /run/secrets/api_key
        - name: JWT_SECRET_FILE
          value: /run/secrets/jwt_secret
      volumes:
      - name: secrets
        secret:
          secretName: myapp-secrets
```

```python
# settings.py
SECRET_KEY = dpath_value(os.environ, "SECRET_KEY", str)
# If SECRET_KEY not set but SECRET_KEY_FILE=/run/secrets/secret_key exists,
# the file content will be loaded automatically
```

**Behavior Details:**

| Scenario | Behavior |
|----------|----------|
| `KEY` exists | Returns `KEY` value (file not checked) |
| `KEY` missing, `KEY_FILE` exists | Reads file, patches env, returns content |
| Both `KEY` and `KEY_FILE` exist | Returns `KEY` value (file not checked) |
| Both missing | Returns `default` or raises error |
| `KEY_FILE` points to invalid file | Raises `InvalidBodyStructureError` |

**Important Notes:**

- ⚠️ Keys ending with `_FILE` (e.g., `CONFIG_FILE`) bypass this logic and return the value directly
- ⚠️ File content is **stripped** of leading/trailing whitespace
- ⚠️ Environment is **monkey-patched**: subsequent access uses cached value
- ⚠️ A warning is logged when file-based loading occurs

**Error Handling:**

```python
from lamb.exc import InvalidBodyStructureError

try:
    secret = dpath_value(os.environ, "API_SECRET", str)
except InvalidBodyStructureError as e:
    # File could not be read (non-existent, permission denied, etc.)
    logger.error(f"Failed to load secret from file: {e}")
    raise
```

---

### Django Settings

```python
from django.conf import settings

debug_mode = dpath_value(
    settings,
    "DEBUG",
    bool,
    transform=transform_boolean,
    default=False,
)
```

### HTTP Headers (request.META)

```python
device_family = dpath_value(
    request.META,
    "HTTP_X_LAMB_DEVICE_FAMILY",
    str,
    default=None,
)
```

### With Transformation

```python
# List from comma-separated string
tags = dpath_value(
    request.GET,
    "tags",
    str,
    transform=tf_list_string,
    default=[],
)

# UUID with validation
user_id = dpath_value(
    json_body,
    "user.id",
    str,
    transform=validate_uuid,
)
```

### With Validation and Transform

```python
from lamb.utils.validators import validate_string
from lamb.utils.transformers import transform_string_enum
from modules.core.models import UserStatus


username = dpath_value(
    json_body,
    "username",
    str,
    transform=validate_string,
    transform_kwargs={"min_length": 3, "max_length": 50},
)

status = dpath_value(
    json_body,
    "status",
    str,
    transform=transform_string_enum,
    transform_kwargs={"enum_class": UserStatus},
    default=UserStatus.ACTIVE,
)
```

---

## Error Handling

By default, raises `InvalidParamTypeError` or `InvalidParamValueError` on validation failure:

```python
from lamb.exc import InvalidParamTypeError

try:
    age = dpath_value(data, "age", int)
except InvalidParamTypeError as e:
    # Handle error
    pass
```

Custom error class:

```python
from lamb.exc import InvalidBodyStructureError

user_id = dpath_value(
    json_body,
    "user.id",
    str,
    transform=validate_uuid,
    error_cls=InvalidBodyStructureError,
)
```

---


