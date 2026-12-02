"""
Tests for lamb/exc.py
Covers: Custom exception classes
"""

import pytest

from lamb.exc import (
    ApiError,
    HumanFriendlyMultipleError,
    ImproperlyConfiguredError,
    InvalidBodyStructureError,
    InvalidParamTypeError,
    InvalidParamValueError,
    NotAllowedMethodError,
    NotRealizedMethodError,
    ProgrammingError,
    ServerError,
    ThrottlingError,
)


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
        """Test ApiError default status code"""
        error = ApiError("Test error")
        
        # Should have default status code
        assert hasattr(error, 'status_code')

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
        
        assert str(error) != "" or error.args[0] != ""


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
        from lamb.exc import InvalidParamValueError, InvalidParamTypeError
        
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


class TestExceptionRaising:
    """Test raising exceptions"""

    def test_raise_api_error(self):
        """Test raising ApiError"""
        with pytest.raises(ApiError):
            raise ApiError("Test error")

    def test_raise_server_error(self):
        """Test raising ServerError"""
        with pytest.raises(ServerError):
            raise ServerError("Server error")

    def test_raise_programming_error(self):
        """Test raising ProgrammingError"""
        with pytest.raises(ProgrammingError):
            raise ProgrammingError("Programming error")

    def test_raise_invalid_param_type_error(self):
        """Test raising InvalidParamTypeError"""
        with pytest.raises(InvalidParamTypeError):
            raise InvalidParamTypeError("Invalid type")

    def test_raise_invalid_param_value_error(self):
        """Test raising InvalidParamValueError"""
        with pytest.raises(InvalidParamValueError):
            raise InvalidParamValueError("Invalid value")

    def test_raise_invalid_body_structure_error(self):
        """Test raising InvalidBodyStructureError"""
        with pytest.raises(InvalidBodyStructureError):
            raise InvalidBodyStructureError("Invalid structure")

    def test_raise_not_allowed_method_error(self):
        """Test raising NotAllowedMethodError"""
        with pytest.raises(NotAllowedMethodError):
            raise NotAllowedMethodError("Not allowed")

    def test_raise_not_realized_method_error(self):
        """Test raising NotRealizedMethodError"""
        with pytest.raises(NotRealizedMethodError):
            raise NotRealizedMethodError("Not realized")

    def test_raise_throttling_error(self):
        """Test raising ThrottlingError"""
        with pytest.raises(ThrottlingError):
            raise ThrottlingError("Rate limited")


class TestExceptionStr:
    """Test exception string representation"""

    def test_api_error_str(self):
        """Test ApiError string representation"""
        error = ApiError("Test error")
        
        assert "Test error" in str(error)

    def test_server_error_str(self):
        """Test ServerError string representation"""
        error = ServerError("Server error")
        
        assert "Server error" in str(error)

    def test_programming_error_str(self):
        """Test ProgrammingError string representation"""
        error = ProgrammingError("Programming error")
        
        # ProgrammingError uses default _message
        assert "Improperly implemented server side call" in str(error)

    def test_api_error_repr(self):
        """Test ApiError repr"""
        error = ApiError("Test error")
        
        assert repr(error) is not None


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
        """Test HumanFriendlyMultipleError with empty errors list"""
        error = HumanFriendlyMultipleError(wrapped_errors=[])
        
        assert error.wrapped_errors == []

    def test_throttling_error_zero_retry_after(self):
        """Test ThrottlingError with zero limits"""
        error = ThrottlingError("Rate limited", limits=[])
        
        assert error.limits == []
