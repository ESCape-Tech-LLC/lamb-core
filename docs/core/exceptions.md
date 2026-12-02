# Exceptions

Guide to raising and handling exceptions in Lamb. For complete error codes reference, see [Error Codes Reference](../reference/error-codes.md).

## Error Response Format

### Default

```json
{
  "error_code": 10,
  "error_message": "Object not exist",
  "error_details": {
    "object_id": 123
  }
}
```

### Custom (camelCase)

```python
# settings.py
def custom_error_serializer(exception, request):
    return {
        "errorCode": exception.app_error_code,
        "errorMessage": exception.message,
        "errorDetails": exception.error_details,
    }, exception.status_code


LAMB_RESPONSE_EXCEPTION_SERIALIZER = custom_error_serializer
```

Response:

```json
{
  "errorCode": 10,
  "errorMessage": "Object not exist",
  "errorDetails": {
    "object_id": 123
  }
}
```

## Raising Exceptions

```python
from lamb.exc import NotExistError, BusinessLogicError


async def get(self, request, user_id):
    user = await self._find_user(user_id)
    if not user:
        raise NotExistError(f"User {user_id} not found")

    if user.is_blocked:
        raise UserBlockedError("User account is blocked")
```

### ThrottlingError with Rate Limits

`ThrottlingError` (code 101, HTTP 429) supports optional `limits` parameter to provide detailed rate limit information.

**Basic usage:**

```python
from lamb.exc import ThrottlingError


async def post(self, request):
    if current_count >= limit:
        raise ThrottlingError(
            "Rate limit exceeded: 100 requests per minute",
            limits=[
                {"limit": 100, "period": 60, "remaining": 0},
            ],
        )
```

**Response:**
```json
{
  "error_code": 101,
  "error_message": "Rate limit exceeded",
  "error_details": {
    "limits": [
      {"limit": 100, "period": 60, "remaining": 0}
    ]
  }
}
```

---

#### Redis-Based Throttling

Lamb provides comprehensive Redis-based rate limiting with support for multiple time windows, atomic operations, and automatic cleanup.

**Quick example:**

```python
from lamb.service.redis.throttling import redis_rate_check_lua

try:
    redis_rate_check_lua(
        conn=redis_conn,
        bucket_name_base="api:user_create",
        limits=[
            (10, 60),  # 10 requests per minute
            (100, 3600),  # 100 requests per hour
            (1000, 86400),  # 1000 requests per day
        ],
    )
except ThrottlingError as e:
    # e.error_details['limits'] contains _RateLimit objects
    raise
```

**For complete documentation, see [Redis Throttling](../advanced/redis-throttling.md).**

**Topics covered:**
- `redis_rate_check_lua()` — Atomic rate limiting with Lua scripting
- `redis_rate_check_pipelined()` — Simple rate limiting with pipelines
- `redis_rate_clear_lua()` — Utility to clear throttling buckets
- `_RateLimit` dataclass structure
- Bucket naming and time slot logic
- Usage patterns and best practices

---

## Custom Error Codes

For complete reference on error codes and response formats, see [Error Codes Reference](../reference/error-codes.md).

### Quick Example

```python
# modules/core/errors.py
from lamb.exc import LambExceptionCodes, ClientError


class AppErrorCodes(LambExceptionCodes):
    BOOK_UNAVAILABLE = 1001  # Start from 1000 to avoid conflicts


class BookUnavailableError(ClientError):
    _app_error_code = AppErrorCodes.BOOK_UNAVAILABLE
    _status_code = 400
    _message = "Book is currently unavailable"
```

```python
# views/book_view.py
from modules.core.errors import BookUnavailableError


async def post(self, request, book_id):
    book = await self._find_book(book_id)
    if not book.is_available:
        raise BookUnavailableError()
```

---

## Real-World Examples

### Account Authentication Errors

```python
from lamb.exc import ApiError


class AppErrorCodes:
    AccountSuspended = 1001
    ActivationRequired = 1002
    PasswordExpired = 1003


class AccountSuspendedError(ApiError):
    _status_code = 403
    _message = "Your account is suspended"
    _app_error_code = AppErrorCodes.AccountSuspended


class ActivationRequiredError(ApiError):
    _status_code = 401
    _message = "Activation required"
    _app_error_code = AppErrorCodes.ActivationRequired


class PasswordExpiredError(ApiError):
    _status_code = 401
    _message = "Password has expired"
    _app_error_code = AppErrorCodes.PasswordExpired
```

**Usage in authentication view:**

```python
@a_rest_allowed_http_methods(["POST"])
class LoginView(RestView):
    async def post(self, request):
        user = await self._find_user(request)

        if not user.is_activated:
            raise ActivationRequiredError()

        if user.is_suspended:
            raise AccountSuspendedError()

        if user.password_expired:
            raise PasswordExpiredError()

        return {"token": user.token}
```

**Response format:**

```json
{
  "error_code": 1001,
  "error_message": "Your account is suspended",
  "error_details": null
}
```

### Business Logic Errors

```python
from lamb.exc import BusinessLogicError


class AppErrorCodes:
    InsufficientBalance = 2001
    DailyLimitExceeded = 2002
    FeatureDisabled = 2003


class InsufficientBalanceError(BusinessLogicError):
    _app_error_code = AppErrorCodes.InsufficientBalance
    _message = "Insufficient balance"


class DailyLimitExceededError(BusinessLogicError):
    _app_error_code = AppErrorCodes.DailyLimitExceeded
    _message = "Daily transaction limit exceeded"
```

**Usage:**

```python
async def post(self, request):
    amount = dpath_value(self.parsed_body, "amount", float)

    if await self._get_balance() < amount:
        raise InsufficientBalanceError()

    if await self._daily_total() + amount > DAILY_LIMIT:
        raise DailyLimitExceededError()
```

---

## Related Documentation

- [Error Codes Reference](../reference/error-codes.md) — Complete list of standard error codes
- [Redis Throttling](../advanced/redis-throttling.md) — Rate limiting implementation details



