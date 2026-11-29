# Exceptions

## Error Codes

| Code | Exception | HTTP | Description |
|------|-----------|------|-------------|
| 0 | Unknown | 500 | Unknown error |
| 1 | NotAllowedMethodError | 405 | HTTP method not allowed |
| 2 | NotRealizedMethodError | 501 | Method not implemented |
| 3 | InvalidBodyStructureError | 400 | Invalid JSON structure |
| 4 | InvalidParamValueError | 400 | Invalid parameter value |
| 5 | InvalidParamTypeError | 400 | Invalid parameter type |
| 6 | AuthTokenNotProvidedError | 401 | Auth token not provided |
| 7 | AuthTokenInvalidError | 401 | Auth token invalid |
| 8 | AuthTokenExpiredError | 401 | Auth token expired |
| 9 | AuthForbiddenError | 403 | Access forbidden |
| 10 | NotExistError | 404 | Object not found |
| 11 | ExternalServiceError | 502 | External service error |
| 12 | DatabaseError | 500 | Database error |
| 13 | AlreadyExistError | 400 | Object already exists |
| 14 | RequestBodyTooBigError | 400 | Request body too large |
| 15 | AuthCredentialsInvalidError | 401 | Invalid credentials |
| 16 | RequestRangeError | 416 | Invalid range request |
| 17 | ProgrammingError | 500 | Programming error |
| 101 | ThrottlingError | 429 | Rate limit exceeded |
| 201 | UpdateRequiredError | 400 | Client update required |
| 202 | HumanFriendlyError | 400 | Human-readable error |
| 203 | HumanFriendlyMultipleError | 400 | Multiple errors |
| 211 | UserBlockedError | 403 | User blocked |
| 221 | BusinessLogicError | 400 | Business logic violation |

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

## Custom Error Codes

### Define Application Codes

```python
# modules/core/errors.py
from lamb.exc import LambExceptionCodes


class AppErrorCodes(LambExceptionCodes):
    # Start from 1000 to avoid conflicts with built-in codes
    BOOK_UNAVAILABLE = 1001
    BOOK_ALREADY_RESERVED = 1002
    USER_NOT_VERIFIED = 1003
```

### Create Custom Exception

```python
# modules/core/errors.py
from lamb.exc import ClientError


class BookUnavailableError(ClientError):
    _app_error_code = AppErrorCodes.BOOK_UNAVAILABLE
    _status_code = 400
    _message = "Book is currently unavailable"
```

### Use in View

```python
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



