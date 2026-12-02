# Error Codes Reference

Complete list of Lamb error codes with HTTP status mappings.

## Standard Error Codes

| Code | Exception | HTTP Status | Description |
|------|-----------|-------------|-------------|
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
| 14 | RequestBodyTooBigError | 413 | Request body too large (⚠️ Code uses 400, should be 413 — will be fixed in future release) |
| 15 | AuthCredentialsInvalidError | 401 | Invalid credentials |
| 16 | RequestRangeError | 416 | Invalid range request |
| 17 | ProgrammingError | 500 | Programming/configuration error |
| 101 | ThrottlingError | 429 | Rate limit exceeded |
| 201 | UpdateRequiredError | 400 | Client update required |
| 202 | HumanFriendlyError | 400 | Human-readable error |
| 203 | HumanFriendlyMultipleError | 400 | Multiple human-readable errors |
| 211 | UserBlockedError | 403 | User account blocked |
| 221 | BusinessLogicError | 400 | Business logic violation |

## Custom Error Codes

Define application-specific codes starting from 1000:

```python
# modules/core/errors.py
from lamb.exc import LambExceptionCodes


class AppErrorCodes(LambExceptionCodes):
    # Start from 1000 to avoid conflicts with built-in codes
    BOOK_UNAVAILABLE = 1001
    BOOK_ALREADY_RESERVED = 1002
    USER_NOT_VERIFIED = 1003
```

Create custom exceptions:

```python
# modules/core/errors.py
from lamb.exc import ClientError


class BookUnavailableError(ClientError):
    _app_error_code = AppErrorCodes.BOOK_UNAVAILABLE
    _status_code = 400
    _message = "Book is currently unavailable"


class BookAlreadyReservedError(ClientError):
    _app_error_code = AppErrorCodes.BOOK_ALREADY_RESERVED
    _status_code = 400
    _message = "Book is already reserved by another user"


class UserNotVerifiedError(ClientError):
    _app_error_code = AppErrorCodes.USER_NOT_VERIFIED
    _status_code = 403
    _message = "User account requires verification"
```

Use in views:

```python
# views/book_view.py
from modules.core.errors import BookUnavailableError, BookAlreadyReservedError


async def post(self, request, book_id):
    book = await self._find_book(book_id)
    if not book.is_available:
        raise BookUnavailableError()

    if await self._is_reserved(book_id):
        raise BookAlreadyReservedError()
```

## Error Response Format

### Default Format

The default error response uses snake_case field names:

```json
{
  "error_code": 10,
  "error_message": "Object not found",
  "error_details": {
    "object_id": 123
  }
}
```

### Custom Serializer

To customize error response format, define a serializer function and reference it by path in settings:

```python
# modules/core/serializers.py
def custom_error_serializer(exception, request):
    return {
        "errorCode": exception.app_error_code,
        "errorMessage": exception.message,
        "errorDetails": exception.error_details,
    }, exception.status_code
```

Reference the serializer by its import path in settings:

```python
# settings.py
LAMB_RESPONSE_EXCEPTION_SERIALIZER = "modules.core.serializers.custom_error_serializer"
```

**Note:** The serializer function reference will be cached after the first import. If you modify the serializer function, you'll need to restart the application for changes to take effect.

Example custom response:

```json
{
  "errorCode": 1001,
  "errorMessage": "Book is currently unavailable",
  "errorDetails": {
    "book_id": "abc-123"
  }
}
```

---

## Related Documentation

- [Exceptions](../core/exceptions.md) — Guide to raising and handling exceptions
- [Redis Throttling](../advanced/redis-throttling.md) — Rate limiting with ThrottlingError


