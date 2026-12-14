from __future__ import annotations

import ipaddress
import json
import logging
import uuid
from collections.abc import Mapping
from typing import TypeVar

import django.core.exceptions as django_exc
import jsonschema
from django.core.validators import EmailValidator, URLValidator
from sqlalchemy_utils import PhoneNumber

from lamb.exc import (
    InvalidParamTypeError,
    InvalidParamValueError,
    ServerError,
)
from lamb.utils.transformers import transform_uuid

logger = logging.getLogger(__name__)

__all__ = [
    "v_opt_string",
    "v_opt_uuid",
    "validate_email",
    "validate_ip_address",
    "validate_json",
    "validate_length",
    "validate_not_empty",
    "validate_phone_number",
    "validate_port",
    "validate_range",
    "validate_timeout",
    "validate_url",
]

VT = TypeVar("VT")


def validate_range[VT](
    value: VT | None,
    min_value: VT | None = None,
    max_value: VT | None = None,
    key: str | None = None,
    allow_none: bool = False,
) -> VT | None:
    """Value within interval validator.

    Args:
        value: Value to be checked
        min_value: Interval bottom limit
        max_value: Interval top limit
        key: Optional key to include in exception description as details
        allow_none: Flag to make None value valid returning None

    Returns:
        Value within the interval, or None when allow_none=True and value is None

    Raises:
        InvalidParamValueError: In case of value out of interval
        InvalidParamTypeError: In case of any other exception
    """
    if value is None and allow_none:
        return value

    try:
        if (min_value is not None and min_value > value) or (max_value is not None and max_value < value):
            raise InvalidParamValueError(
                f"Invalid param {key} value or type, should be between {min_value} and {max_value}", error_details=key
            )
        return value
    except InvalidParamValueError:
        raise
    except Exception as e:
        raise InvalidParamTypeError(f"Invalid param type for {key}", error_details=key) from e


def validate_length[VT](
    value: VT | None,
    min_length: int | None = None,
    max_length: int | None = None,
    key: str | None = None,
    allow_none: bool = False,
    trimming: bool = True,
    empty_as_none: bool = True,
) -> VT | None:
    """Validate value of Sized datatype for min/max length.

    Args:
        value: value to be checked
        min_length: minimal length (None - skip check)
        max_length: maximum length (None - skip check)
        key: optional key to include in exception description as details
        allow_none: flag to make None value valid returning None
        trimming: flag to trim string values (removes whitespace symbols)
        empty_as_none: flag to return empty string as None

    Returns:
        validated value

    Raises:
        InvalidParamValueError: In case of value out of min/max interval or empty;
            error_details is dict-shaped {"key", "reason"} ("empty_value"/"too_short"/"too_long")
        InvalidParamTypeError: In case of value without length info (reason "type_mismatch");
            error_details is dict-shaped {"key", "reason"}
        ServerError: In case of invalid call (min_length > max_length) or any other exception
    """
    # early return
    if value is None and allow_none:
        return None

    # pre-patch
    if isinstance(value, (str, bytes)) and trimming:
        separator = b" " if isinstance(value, bytes) else " "
        value = separator.join(value.split())
        if len(value) == 0 and empty_as_none:
            value = None
        if value is None:
            if allow_none:
                return value
            else:
                raise InvalidParamValueError(
                    f"Field {key or ''} have invalid length. Could not be empty",
                    error_details={"key": key, "reason": "empty_value"},
                )

    # check data type
    try:
        length = len(value)
    except Exception as e:
        raise InvalidParamTypeError(
            f"Invalid param type for {key}, that not support length info",
            error_details={"key": key, "reason": "type_mismatch"},
        ) from e

    # check length
    if min_length and max_length and min_length > max_length:
        logger.warning(f"validate_length invalid call: [value = {value}, min={min_length}, max={max_length}]")
        raise ServerError("Invalid length check call")
    if min_length is not None and length < min_length:
        raise InvalidParamValueError(
            f"Field {key} have invalid length. Minimum = {min_length}",
            error_details={"key": key, "reason": "too_short"},
        )
    if max_length is not None and length > max_length:
        raise InvalidParamValueError(
            f"Field {key} have invalid length. Maximum = {max_length}",
            error_details={"key": key, "reason": "too_long"},
        )

    return value


def validate_phone_number(
    phone_number: str | None,
    region: str | None = None,
    allow_none: bool = False,
    check_valid: bool = True,
) -> PhoneNumber | None:
    """Validate value as a valid phone number.

    Args:
        phone_number: Phone number string (or PhoneNumber instance) to validate
        region: Optional region code (e.g. "US") used when parsing local numbers
        allow_none: If True, return None for None or empty input
        check_valid: If True, verify the parsed number is valid for the region

    Returns:
        PhoneNumber instance, or None when allow_none=True and input is None/empty

    Raises:
        InvalidParamValueError: If the phone number cannot be parsed
            ("Phone number validation failed", __cause__ = original parse error),
            is not valid for the region ("Phone number is not valid"), or the
            input is empty (delegated to validate_length: reason "empty_value",
            dict-shaped error_details {"key", "reason"})
    """
    # early return
    if isinstance(phone_number, str):
        phone_number = validate_length(phone_number, allow_none=allow_none)
    if phone_number is None and allow_none:
        return None

    if isinstance(phone_number, PhoneNumber):
        return phone_number

    # parse
    try:
        if region is not None:
            region = region.upper()
        phone_number = PhoneNumber(phone_number, region)
        is_valid = phone_number.is_valid_number() if check_valid else True
    except Exception as e:
        raise InvalidParamValueError("Phone number validation failed") from e

    if not is_valid:
        raise InvalidParamValueError("Phone number is not valid")
    return phone_number


def validate_email(value: str | None, allow_none: bool = False) -> str | None:
    """Validate value as a valid email address.

    Args:
        value: Email address string to validate
        allow_none: If True, return None for None input

    Returns:
        Validated email string, or None

    Raises:
        InvalidParamValueError: If email format is invalid
            (__cause__ = django ValidationError)
    """
    # early return
    if value is None and allow_none:
        return value

    # parse value
    try:
        EmailValidator()(value)
        return value
    except django_exc.ValidationError as e:
        raise InvalidParamValueError("Invalid email format") from e


def validate_url(value: str | None, allow_none: bool = False, schemes: list[str] | None = None) -> str | None:
    """Validate value as a valid URL.

    Args:
        value: URL string to validate
        allow_none: If True, return None for None input
        schemes: Allowed URL schemes (default: ["https", "http"])

    Returns:
        Validated URL string, or None

    Raises:
        InvalidParamValueError: If URL format is invalid or its scheme is not
            allowed (__cause__ = django ValidationError)
    """
    # early return
    if value is None and allow_none:
        return value

    # parse value
    schemes = schemes or ["https", "http"]
    try:
        URLValidator(schemes=schemes)(value)
        return value
    except django_exc.ValidationError as e:
        raise InvalidParamValueError("Invalid URL format") from e


def validate_json(
    value: str | bytes,
    schema: dict | None = None,
    key: str | None = None,
    allow_none: bool = False,
) -> dict | list | str | int | float | bool | None:
    """Parse JSON string and optionally validate against JSON Schema.

    Security: public error messages are abstract (no sensitive data);
    full details logged at DEBUG level.

    Args:
        value: JSON string or bytes to parse
        schema: Optional JSON Schema dict for validation
        key: Optional key name for error messages
        allow_none: If True, return None for None or empty input

    Returns:
        Parsed JSON value (dict, list, or primitive)

    Raises:
        InvalidParamValueError: If JSON is invalid, fails schema validation, or
            the schema definition violates the meta-schema (reason "invalid_schema";
            __cause__ = SchemaError). Empty/None inputs with allow_none=False raise
            via validate_length (delegated to validate_not_empty predicate) with
            its own messages and dict-shaped error_details ({"key", "reason"}).
        InvalidParamTypeError: If value is not a string or bytes, or has no length info, or
            the schema argument is not a Mapping/bool (reason "schema_type_mismatch";
            no __cause__ on this path).

    Examples:
        # Basic parsing
        data = validate_json('{"name": "Alice", "age": 30}')
        # -> {"name": "Alice", "age": 30}

        # With schema validation
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer", "minimum": 0},
            },
            "required": ["name"],
        }
        data = validate_json(json_string, schema=schema)

        # Use with dpath_value
        data = dpath_value(request_body, "json_field", transform=validate_json)

        # Use with schema validation (prefer functools.partial over lambda)
        from functools import partial
        data = dpath_value(
            request_body, "json_field",
            transform=partial(validate_json, schema=my_schema),
        )
    """
    # The predicate result is discarded on purpose: trimming collapses internal
    # whitespace — the original value must reach json.loads unchanged.
    if validate_not_empty(value, key=key, trimming=True, allow_none=allow_none) is None:
        return None

    if not isinstance(value, (str, bytes)):
        logger.debug(
            f"JSON type check failed: key={key!r}, expected=str|bytes, actual={type(value).__name__}, value={value!r}"
        )
        raise InvalidParamTypeError(
            f"Invalid type for field '{key or 'unknown'}'", error_details={"key": key, "reason": "type_mismatch"}
        )

    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as e:
        value_snippet = value[:100] + "..." if len(value) > 100 else value
        logger.debug(f"JSON parsing failed: key={key!r}, error={e}, value_snippet={value_snippet!r}")
        raise InvalidParamValueError("Invalid JSON format", error_details={"key": key, "reason": "invalid_json"}) from e

    if schema is not None:
        # `bool` is an explicit allowlist member: JSON Schema permits boolean schemas
        # (`True` = accept all, `False` = reject all); `bool` is not a `Mapping`
        # subclass, so without it valid schema=True/False would be wrongly rejected.
        if not isinstance(schema, (Mapping, bool)):
            logger.debug(
                f"JSON schema argument type invalid: key={key!r}, expected=dict|bool|None, "
                f"actual={type(schema).__name__}, value={schema!r}"
            )
            raise InvalidParamTypeError(
                f"Invalid JSON schema for field '{key or 'unknown'}'",
                error_details={"key": key, "reason": "schema_type_mismatch"},
            )
        try:
            jsonschema.validate(instance=parsed, schema=schema)
        except jsonschema.ValidationError as e:
            logger.debug(
                f"JSON Schema validation failed: key={key!r}, path={list(e.path)}, message={e.message}, "
                f"schema={schema!r}, instance={parsed!r}"
            )
            raise InvalidParamValueError(
                f"Validation failed for field '{key or 'unknown'}'",
                error_details={"key": key, "reason": "schema_validation_failed"},
            ) from e
        except jsonschema.SchemaError as e:
            logger.debug(f"JSON Schema definition invalid: key={key!r}, error={e}, schema={schema!r}")
            raise InvalidParamValueError(
                f"Invalid JSON schema for field '{key or 'unknown'}'",
                error_details={"key": key, "reason": "invalid_schema"},
            ) from e

    return parsed


def validate_positive_int[AnyStr: (bytes, str)](
    value: int | AnyStr | None,
    allow_none: bool = False,
    min_value: int = 1,
    max_value: int | None = None,
) -> int | None:
    """Validate value as an integer within the given bounds.

    Args:
        value: Integer, str, or bytes castable to int, to validate
        allow_none: If True, return None for None input
        min_value: Minimum allowed value (inclusive, default: 1)
        max_value: Optional maximum allowed value (inclusive)

    Returns:
        Validated integer, or None

    Raises:
        InvalidParamTypeError: If value cannot be cast to int
        InvalidParamValueError: If value is out of the [min_value, max_value]
            interval (delegated to validate_range)
    """
    # early return
    if value is None and allow_none:
        return value

    # convert
    try:
        value = int(value)
    except Exception as e:
        raise InvalidParamTypeError("Invalid value for int casting") from e

    return validate_range(value, min_value=min_value, max_value=max_value)


def validate_port[AnyStr: (bytes, str)](value: int | AnyStr | None, allow_none: bool = False) -> int | None:
    """Validate value as a network port (integer 1-65535).

    Args:
        value: Port number (int, str, or bytes castable to int) to validate
        allow_none: If True, return None for None input

    Returns:
        Validated port integer, or None

    Raises:
        InvalidParamTypeError: If value cannot be cast to int
        InvalidParamValueError: If value is out of the 1-65535 interval
            (delegated to validate_positive_int/validate_range)
    """
    return validate_positive_int(value=value, allow_none=allow_none, min_value=1, max_value=65535)


def validate_ip_address(value: str | None, version: int | None = None, allow_none: bool = False) -> str | None:
    """Validate value as an IP address.

    Args:
        value: IP address string (IPv4 or IPv6) to validate
        version: Optional IP version to require (4 or 6)
        allow_none: If True, return None for None input

    Returns:
        Validated IP address string, or None

    Raises:
        InvalidParamValueError: If value is not a valid IP address, or the
            version check fails (actual vs requested version)
    """
    # early return
    if value is None and allow_none:
        return value

    try:
        ip = ipaddress.ip_address(value)
    except ValueError as e:
        raise InvalidParamValueError("Invalid ip address") from e
    if version is not None and ip.version != version:
        raise InvalidParamValueError(
            f"Invalid ip address. Version check failed. Actual: {ip.version}, requested: {version}."
        )
    return value


# sugar
def validate_timeout(value: float) -> float:
    """Validate value as a non-negative timeout.

    Args:
        value: Timeout value (seconds); must be >= 0.0

    Returns:
        Validated timeout value

    Raises:
        InvalidParamValueError: If value is below 0.0
        InvalidParamTypeError: If value is not comparable (delegated to validate_range)
    """
    return validate_range(value, min_value=0.0)


def validate_not_empty[VT](value: VT | None, min_length=1, **kwargs) -> VT:
    """Ensure value is non-empty; pure delegator to validate_length.

    Args:
        value: Value to check (any Sized type; str/bytes are whitespace-trimmed
            when trimming is enabled)
        min_length: Minimum required length (default: 1)
        **kwargs: Passed through to validate_length (key, allow_none, trimming,
            empty_as_none, min_length, max_length)

    Returns:
        The validated non-empty value

    Raises:
        InvalidParamValueError: If value is empty (reason "empty_value") or
            shorter than min_length (reason "too_short"); error_details is
            dict-shaped {"key", "reason"}
        InvalidParamTypeError: If value has no length info (reason "type_mismatch");
            error_details is dict-shaped {"key", "reason"}
        ServerError: If min_length > max_length is requested
    """
    if "min_length" not in kwargs:
        kwargs["min_length"] = min_length
    if "value" not in kwargs:
        kwargs["value"] = value
    return validate_length(**kwargs)


def v_opt_uuid(value: str | None, key: str | None = None) -> uuid.UUID | None:
    """Validate an optional UUID value (str, UUID instance, or None).

    Args:
        value: UUID string, uuid.UUID instance, or None
        key: Optional key name for error messages

    Returns:
        uuid.UUID instance, or None for None/empty input

    Raises:
        InvalidParamTypeError: If value is neither None, str, nor uuid.UUID
        InvalidParamValueError: If the UUID string is malformed
            (delegated to transform_uuid)
    """
    if value is None:
        return None
    elif isinstance(value, uuid.UUID):
        return value
    elif isinstance(value, str):
        value = validate_length(value, trimming=True, empty_as_none=True, allow_none=True)
        if value is None:
            return None
    else:
        if key is not None:
            raise InvalidParamTypeError(f"Invalid param type for UUID on key {key}")
        else:
            raise InvalidParamTypeError("Invalid param type for UUID")

    return transform_uuid(value, key=key)


def v_opt_string(value: str | None, key: str | None = None, **kwargs) -> str | None:
    """Validate an optional string value (None or str, with trimming).

    Args:
        value: String value or None
        key: Optional key name for error messages
        **kwargs: Passed through to validate_length (trimming, empty_as_none,
            allow_none, min_length, max_length)

    Returns:
        Trimmed string, or None for None/empty input

    Raises:
        InvalidParamTypeError: If value is neither None nor str
        InvalidParamValueError: If caller-supplied length constraints
            (min_length/max_length via kwargs) are violated (delegated to
            validate_length; error_details dict-shaped {"key", "reason"})
    """
    if value is None:
        return None
    if not isinstance(value, str):
        if key is not None:
            raise InvalidParamTypeError(f"Invalid param type for string on key {key}")
        else:
            raise InvalidParamTypeError("Invalid param type for string")

    return validate_length(value=value, trimming=True, empty_as_none=True, allow_none=True, key=key, **kwargs)
