"""
Tests for lamb/exc.py
Covers: Custom exception classes
"""

import pytest

from lamb.exc import (
    AlreadyExistError,
    ApiError,
    AuthCredentialsInvalidError,
    AuthForbiddenError,
    AuthTokenExpiredError,
    AuthTokenInvalidError,
    AuthTokenNotProvidedError,
    BusinessLogicError,
    ClientError,
    DatabaseError,
    ExternalServiceError,
    HumanFriendlyError,
    HumanFriendlyMultipleError,
    ImproperlyConfiguredError,
    InvalidBodyStructureError,
    InvalidParamTypeError,
    InvalidParamValueError,
    LambExceptionCodes,
    NotAllowedMethodError,
    NotExistError,
    NotRealizedMethodError,
    ProgrammingError,
    RequestBodyTooBigError,
    RequestRangeError,
    ServerError,
    ThrottlingError,
    UpdateRequiredError,
    UserBlockedError,
)

# exact subclass relations from lamb/exc.py — one issubclass matrix instead of raise-in-raises tautologies
EXCEPTION_HIERARCHY = [
    (ApiError, Exception),
    (ServerError, ApiError),
    (ClientError, ApiError),
    # server-side branch
    (NotRealizedMethodError, ServerError),
    (ExternalServiceError, ServerError),
    (ImproperlyConfiguredError, ServerError),
    (DatabaseError, ServerError),
    (ProgrammingError, ServerError),
    # client-side branch
    (NotAllowedMethodError, ClientError),
    (InvalidBodyStructureError, ClientError),
    (InvalidParamValueError, ClientError),
    (InvalidParamTypeError, ClientError),
    (NotExistError, ClientError),
    (AlreadyExistError, ClientError),
    (AuthTokenNotProvidedError, ClientError),
    (AuthTokenInvalidError, ClientError),
    (AuthTokenExpiredError, ClientError),
    (AuthForbiddenError, ClientError),
    (AuthCredentialsInvalidError, ClientError),
    (ThrottlingError, ClientError),
    (UserBlockedError, ClientError),
    (UpdateRequiredError, ClientError),
    (HumanFriendlyError, ClientError),
    (RequestBodyTooBigError, ClientError),
    (RequestRangeError, ClientError),
    (BusinessLogicError, ClientError),
    # human-friendly sub-branch
    (HumanFriendlyMultipleError, HumanFriendlyError),
]

# (class, default status_code, default app_error_code, default message) — class-level defaults from lamb/exc.py
EXCEPTION_DEFAULTS = [
    (ApiError, 500, LambExceptionCodes.Unknown, None),
    (ServerError, 500, LambExceptionCodes.Unknown, "Unknown server side error"),
    (ClientError, 400, LambExceptionCodes.Unknown, "Unknown client side error"),
    (
        NotRealizedMethodError,
        501,
        LambExceptionCodes.NotRealized,
        "Required method or service declared but not realized or temporary disabled on server",
    ),
    (ExternalServiceError, 502, LambExceptionCodes.ExternalService, "Failed to communicate with external system"),
    (ImproperlyConfiguredError, 500, LambExceptionCodes.Unknown, "Improperly configured server side call"),
    (DatabaseError, 500, LambExceptionCodes.Database, "Database error occurred"),
    (ProgrammingError, 500, LambExceptionCodes.Programming, "Improperly implemented server side call"),
    (NotAllowedMethodError, 405, LambExceptionCodes.NotAllowed, "HTTP method not allowed on this endpoint"),
    (InvalidBodyStructureError, 400, LambExceptionCodes.InvalidStructure, "Invalid body structure"),
    (InvalidParamValueError, 400, LambExceptionCodes.InvalidParamValue, "Invalid param value"),
    (InvalidParamTypeError, 400, LambExceptionCodes.InvalidParamType, "Invalid param type"),
    (NotExistError, 404, LambExceptionCodes.NotExist, "Object not exist"),
    (AlreadyExistError, 400, LambExceptionCodes.AlreadyExist, "Object already exist"),
    (
        AuthTokenNotProvidedError,
        401,
        LambExceptionCodes.AuthTokenNotProvided,
        "User auth token is not provided. You must be logged for this request.",
    ),
    (
        AuthTokenInvalidError,
        401,
        LambExceptionCodes.AuthTokenInvalid,
        "User auth token is not valid. You must be logged for this request.",
    ),
    (
        AuthTokenExpiredError,
        401,
        LambExceptionCodes.AuthTokenExpired,
        "Provided user auth token has expired. Please renew it.",
    ),
    (AuthForbiddenError, 403, LambExceptionCodes.AuthForbidden, "You have not access to this resource"),
    (AuthCredentialsInvalidError, 401, LambExceptionCodes.AuthCredentialsInvalid, "Invalid auth credentials"),
    (ThrottlingError, 429, LambExceptionCodes.Throttling, "Too many requests"),
    (UserBlockedError, 403, LambExceptionCodes.UserBlocked, "User profile is blocked"),
    (UpdateRequiredError, 400, LambExceptionCodes.UpdateRequired, "Client version deprecated, update required"),
    (HumanFriendlyError, 400, LambExceptionCodes.HumanFriendly, None),
    (HumanFriendlyMultipleError, 400, LambExceptionCodes.HumanFriendlyMultiple, None),
    (RequestBodyTooBigError, 400, LambExceptionCodes.RequestBodyTooBig, "Request data too big"),
    (RequestRangeError, 416, LambExceptionCodes.RequestRange, "Requested Range Not Satisfiable"),
    (
        BusinessLogicError,
        400,
        LambExceptionCodes.BusinessLogic,
        "Requested action/resource is illegal for business logic",
    ),
]


class TestApiError:
    """Test ApiError class"""

    def test_api_error_creation(self):
        """Test creating ApiError"""
        error = ApiError("Test error")

        assert str(error) == "Test error"
        assert isinstance(error, Exception)

    def test_api_error_with_status_code(self):
        """Test ApiError with status code"""
        error = ApiError("Not found", status_code=404)

        assert error.status_code == 404

    def test_api_error_with_app_error_code(self):
        """Test ApiError with app error code"""
        from lamb.exc import LambExceptionCodes

        error = ApiError("Error", app_error_code=LambExceptionCodes.InvalidParamValue)

        assert error.app_error_code == LambExceptionCodes.InvalidParamValue

    def test_api_error_default_status_code(self):
        """Test ApiError default status code — real defaults from class-level _status_code / _app_error_code (lamb/exc.py:79-80)"""
        error = ApiError("Test error")

        assert error.status_code == 500
        assert error.app_error_code == LambExceptionCodes.Unknown
        assert error.message == "Test error"
        assert error.error_details is None

    def test_api_error_with_details(self):
        """Test ApiError with error details"""
        details = {"field": "value"}
        error = ApiError("Error", error_details=details)

        assert error.error_details == details


class TestServerError:
    """Test ServerError class"""

    def test_server_error_creation(self):
        """Test creating ServerError"""
        error = ServerError("Server error")

        assert str(error) == "Server error"
        assert isinstance(error, Exception)

    def test_server_error_default_message(self):
        """Test ServerError default message"""
        error = ServerError()

        # falls back to the class _message when no explicit message is given
        assert str(error) == "Unknown server side error"
        assert error.message == "Unknown server side error"


class TestProgrammingError:
    """Test ProgrammingError class"""

    def test_programming_error_creation(self):
        """Test creating ProgrammingError"""
        error = ProgrammingError("Programming error")

        # ProgrammingError uses default _message, ignoring passed message
        assert "Improperly implemented server side call" in str(error)

    def test_programming_error_default_message(self):
        """Test ProgrammingError default message"""
        error = ProgrammingError()

        assert "Improperly implemented server side call" in str(error)


class TestImproperlyConfiguredError:
    """Test ImproperlyConfiguredError class"""

    def test_improperly_configured_error_creation(self):
        """Test creating ImproperlyConfiguredError"""
        error = ImproperlyConfiguredError("Configuration error")

        assert str(error) == "Configuration error"


class TestInvalidParamTypeError:
    """Test InvalidParamTypeError class"""

    def test_invalid_param_type_error_creation(self):
        """Test creating InvalidParamTypeError"""
        error = InvalidParamTypeError("Invalid type")

        assert str(error) == "Invalid type"

    def test_invalid_param_type_error_with_details(self):
        """Test InvalidParamTypeError with details"""
        error = InvalidParamTypeError("Invalid type", error_details={"param": "value"})

        assert error.error_details == {"param": "value"}


class TestInvalidParamValueError:
    """Test InvalidParamValueError class"""

    def test_invalid_param_value_error_creation(self):
        """Test creating InvalidParamValueError"""
        error = InvalidParamValueError("Invalid value")

        assert str(error) == "Invalid value"

    def test_invalid_param_value_error_with_details(self):
        """Test InvalidParamValueError with details"""
        error = InvalidParamValueError("Invalid value", error_details={"param": "value"})

        assert error.error_details == {"param": "value"}


class TestInvalidBodyStructureError:
    """Test InvalidBodyStructureError class"""

    def test_invalid_body_structure_error_creation(self):
        """Test creating InvalidBodyStructureError"""
        error = InvalidBodyStructureError("Invalid structure")

        assert str(error) == "Invalid structure"

    def test_invalid_body_structure_error_with_details(self):
        """Test InvalidBodyStructureError with details"""
        error = InvalidBodyStructureError("Invalid structure", error_details={"field": "value"})

        assert error.error_details == {"field": "value"}


class TestNotAllowedMethodError:
    """Test NotAllowedMethodError class"""

    def test_not_allowed_method_error_creation(self):
        """Test creating NotAllowedMethodError"""
        error = NotAllowedMethodError("Method not allowed")

        assert str(error) == "Method not allowed"

    def test_not_allowed_method_error_with_allowed_methods(self):
        """Test NotAllowedMethodError with allowed methods"""
        # NotAllowedMethodError doesn't have allowed_methods attribute
        # It uses error_details for additional info
        error = NotAllowedMethodError("Not allowed", error_details={"allowed_methods": ["GET", "POST"]})

        assert error.error_details == {"allowed_methods": ["GET", "POST"]}


class TestNotRealizedMethodError:
    """Test NotRealizedMethodError class"""

    def test_not_realized_method_error_creation(self):
        """Test creating NotRealizedMethodError"""
        error = NotRealizedMethodError("Method not realized")

        assert str(error) == "Method not realized"


class TestThrottlingError:
    """Test ThrottlingError class"""

    def test_throttling_error_creation(self):
        """Test creating ThrottlingError"""
        error = ThrottlingError("Too many requests")

        assert str(error) == "Too many requests"

    def test_throttling_error_with_limits(self):
        """Test ThrottlingError with limits"""
        error = ThrottlingError("Rate limited", limits=[100, 60])

        assert error.limits == [100, 60]


class TestHumanFriendlyMultipleError:
    """Test HumanFriendlyMultipleError class"""

    def test_multiple_error_creation(self):
        """Test creating HumanFriendlyMultipleError"""
        # HumanFriendlyMultipleError uses wrapped_errors, not message
        from lamb.exc import InvalidParamValueError

        errors = [InvalidParamValueError("error1"), InvalidParamValueError("error2")]
        error = HumanFriendlyMultipleError(wrapped_errors=errors)

        assert len(error.wrapped_errors) == 2

    def test_multiple_error_with_errors_list(self):
        """Test HumanFriendlyMultipleError with errors list"""
        from lamb.exc import InvalidParamTypeError, InvalidParamValueError

        errors = [InvalidParamValueError("error1"), InvalidParamTypeError("error2")]
        error = HumanFriendlyMultipleError(wrapped_errors=errors)

        assert len(error.wrapped_errors) == 2
        assert isinstance(error.wrapped_errors[0], InvalidParamValueError)


class TestExceptionInheritance:
    """Test exception inheritance"""

    def test_api_error_is_exception(self):
        """Test ApiError is Exception"""
        error = ApiError("Test")

        assert isinstance(error, Exception)

    def test_server_error_is_exception(self):
        """Test ServerError is Exception"""
        error = ServerError("Test")

        assert isinstance(error, Exception)

    def test_programming_error_is_exception(self):
        """Test ProgrammingError is Exception"""
        error = ProgrammingError("Test")

        assert isinstance(error, Exception)

    def test_api_error_hierarchy(self):
        """Test ApiError inheritance hierarchy"""
        error = ApiError("Test")

        assert isinstance(error, BaseException)
        assert isinstance(error, Exception)


class TestExceptionHierarchy:
    """Exact subclass relations of the exception hierarchy — parametrized issubclass matrix"""

    @pytest.mark.parametrize("child,parent", EXCEPTION_HIERARCHY)
    def test_subclass_relation(self, child, parent):
        """Each exception class sits exactly on its declared hierarchy branch"""
        assert issubclass(child, parent)

    def test_server_and_client_error_branches_are_disjoint(self):
        """Server-side and client-side branches never intersect"""
        assert not issubclass(ClientError, ServerError)
        assert not issubclass(ServerError, ClientError)


class TestExceptionDefaults:
    """Default status_code / app_error_code / message per class — constructed without arguments"""

    @pytest.mark.parametrize("cls, status_code, app_error_code, message", EXCEPTION_DEFAULTS)
    def test_defaults(self, cls, status_code, app_error_code, message):
        """Bare construction yields the class-level defaults (no constructor overrides)"""
        error = cls()

        assert error.status_code == status_code
        assert error.app_error_code == app_error_code
        assert error.message == message


class TestExceptionStr:
    """Test exception string representation — exact formats from lamb/exc.py"""

    def test_api_error_str(self):
        """Test ApiError string representation — Exception.__str__ over the single message arg (lamb/exc.py:99)"""
        error = ApiError("Test error")

        assert str(error) == "Test error"

    def test_server_error_str(self):
        """Test ServerError string representation"""
        error = ServerError("Server error")

        assert str(error) == "Server error"

    def test_programming_error_str(self):
        """Test ProgrammingError string representation"""
        error = ProgrammingError("Programming error")

        # message_override=True (lamb/exc.py:165-170) replaces the passed message with the class default
        assert str(error) == "Improperly implemented server side call"

    def test_api_error_repr(self):
        """Test ApiError repr — exact template from lamb/exc.py:101-106"""
        error = ApiError("Test error")

        assert repr(error) == (
            f"<ApiError: code={LambExceptionCodes.Unknown}, status=500, msg='Test error', details=None, wrapped=None>"
        )


class TestApiErrorCauseWrapping:
    """__cause__ support in ApiError repr (lamb/exc.py:101-106) — exception-chain tracking, architecture/overview.md §A.2"""

    def test_repr_without_cause_renders_wrapped_none(self):
        """No __cause__ set — the wrapped slot renders None"""
        error = ApiError("Test error")

        assert repr(error).endswith("wrapped=None>")

    def test_cause_preserved_via_raise_from(self):
        """raise ... from cause — the original exception stays reachable via __cause__"""
        cause = ValueError("boom")

        with pytest.raises(ApiError) as exc_info:
            raise ApiError("wrapped error") from cause

        assert exc_info.value.__cause__ is cause

    def test_repr_includes_wrapped_cause_class_and_message(self):
        """repr embeds the cause's class name and message in the wrapped slot — exact format"""
        cause = ValueError("boom")

        with pytest.raises(ApiError) as exc_info:
            raise ApiError("wrapped error") from cause

        error = exc_info.value
        assert repr(error) == (
            f"<ApiError: code={LambExceptionCodes.Unknown}, status=500, msg='wrapped error', "
            "details=None, wrapped={'exc_cls': 'ValueError', 'msg': 'boom'}>"
        )

    def test_repr_wrapped_api_error_cause(self):
        """An ApiError cause (e.g. InvalidParamValueError) renders with its own class name"""
        inner = InvalidParamValueError("inner failure")

        with pytest.raises(ApiError) as exc_info:
            raise ApiError("outer failure") from inner

        assert "'exc_cls': 'InvalidParamValueError'" in repr(exc_info.value)
        assert "'msg': 'inner failure'" in repr(exc_info.value)

    def test_repr_wrapped_slot_carries_no_traceback(self):
        """The wrapped slot carries only class name + message — no traceback/details of the cause"""
        cause = RuntimeError("inner failure")

        # raise ... from cause sets __cause__ without requiring the cause to have been raised
        with pytest.raises(ApiError) as exc_info:
            raise ApiError("outer") from cause

        error = exc_info.value
        wrapped_part = repr(error).split("wrapped=")[1]
        assert "'exc_cls': 'RuntimeError'" in wrapped_part
        assert "'msg': 'inner failure'" in wrapped_part
        assert "Traceback" not in repr(error)


class TestExceptionEdgeCases:
    """Test edge cases"""

    def test_api_error_unicode_message(self):
        """Test ApiError with unicode message"""
        error = ApiError("Привет мир")

        assert "Привет" in str(error)

    def test_api_error_with_none_details(self):
        """Test ApiError with None details"""
        error = ApiError("Error", error_details=None)

        assert error.error_details is None

    def test_multiple_error_empty_errors_list(self):
        """Test HumanFriendlyMultipleError with empty errors list — __init__ always builds error_details (lamb/exc.py:341-344)"""
        error = HumanFriendlyMultipleError(wrapped_errors=[])

        assert error.wrapped_errors == []
        assert error.error_details == {"wrapped_messages": [], "wrapped_details": []}

    def test_throttling_error_zero_retry_after(self):
        """Test ThrottlingError with zero limits"""
        error = ThrottlingError("Rate limited", limits=[])

        assert error.limits == []
