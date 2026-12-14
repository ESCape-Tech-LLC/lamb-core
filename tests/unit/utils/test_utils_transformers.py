"""
Tests for lamb/utils/transformers.py
Covers: Data transformation utilities
"""

import uuid
from datetime import date, datetime

import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError, ProgrammingError
from lamb.utils.transformers import (
    transform_boolean,
    transform_date,
    transform_datetime,
    transform_datetime_iso,
    transform_datetime_iso_auto,
    transform_string_enum,
    transform_uuid,
)


class TestTransformDate:
    """Test transform_date function"""

    def test_transform_date_from_string(self):
        """Test transforming date from string"""
        result = transform_date("2024-01-15", __format="%Y-%m-%d")
        
        assert isinstance(result, date)
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_transform_date_from_date(self):
        """Test transforming date from date object"""
        input_date = date(2024, 1, 15)
        result = transform_date(input_date)
        
        assert result == input_date  # Use == for value comparison, not 'is'
        assert isinstance(result, date)

    def test_transform_date_from_datetime(self):
        """Test transforming date from datetime object"""
        input_datetime = datetime(2024, 1, 15, 10, 30)
        result = transform_date(input_datetime)
        
        assert isinstance(result, date)
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_transform_date_invalid_format(self):
        """Test transforming date with invalid format raises error"""
        # transform_date raises InvalidParamValueError for invalid format
        with pytest.raises(InvalidParamValueError):
            transform_date("2024/01/15", __format="%Y-%m-%d")

    def test_transform_date_none(self):
        """Test transforming None raises error"""
        # transform_date does not handle None
        with pytest.raises(InvalidParamTypeError):
            transform_date(None)


class TestTransformDatetime:
    """Test transform_datetime function"""

    def test_transform_datetime_from_string(self):
        """Test transforming datetime from string"""
        result = transform_datetime("2024-01-15 10:30:45", __format="%Y-%m-%d %H:%M:%S")
        
        assert isinstance(result, datetime)
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 10
        assert result.minute == 30
        assert result.second == 45

    def test_transform_datetime_from_datetime(self):
        """Test transforming datetime from datetime object"""
        input_datetime = datetime(2024, 1, 15, 10, 30)
        result = transform_datetime(input_datetime)
        
        assert result is input_datetime
        assert isinstance(result, datetime)

    def test_transform_datetime_from_date(self):
        """Test transforming datetime from date object"""
        input_date = date(2024, 1, 15)
        result = transform_datetime(input_date)
        
        assert isinstance(result, datetime)
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 0
        assert result.minute == 0

    def test_transform_datetime_invalid_format(self):
        """Test transforming datetime with invalid format raises error"""
        # transform_datetime raises InvalidParamValueError for invalid format
        with pytest.raises(InvalidParamValueError):
            transform_datetime("2024/01/15 10:30", __format="%Y-%m-%d %H:%M:%S")

    def test_transform_datetime_none(self):
        """Test transforming None raises error"""
        # transform_datetime does not handle None
        with pytest.raises(InvalidParamTypeError):
            transform_datetime(None)


class TestTransformDatetimeISO:
    """Test transform_datetime_iso function"""

    def test_transform_datetime_iso_from_datetime(self):
        """Test transforming datetime to ISO string"""
        input_datetime = datetime(2024, 1, 15, 10, 30)
        result = transform_datetime_iso(input_datetime)
        
        # transform_datetime_iso returns ISO format string with seconds
        assert isinstance(result, str)
        assert result == "2024-01-15T10:30:00"

    def test_transform_datetime_iso_none(self):
        """Test transforming None raises error"""
        # transform_datetime_iso expects datetime, not None
        with pytest.raises(AttributeError):
            transform_datetime_iso(None)


class TestTransformDatetimeISOAuto:
    """Test transform_datetime_iso_auto function"""

    def test_transform_datetime_iso_auto_from_datetime(self):
        """Test transforming datetime to ISO string"""
        input_datetime = datetime(2024, 1, 15, 10, 30, 45)
        result = transform_datetime_iso_auto(input_datetime)
        
        # transform_datetime_iso_auto returns ISO format string
        assert isinstance(result, str)
        assert "2024-01-15" in result

    def test_transform_datetime_iso_auto_none(self):
        """Test transforming None raises error"""
        # transform_datetime_iso_auto expects datetime, not None
        with pytest.raises(AttributeError):
            transform_datetime_iso_auto(None)


class TestTransformBoolean:
    """Test transform_boolean function"""

    def test_transform_boolean_true_string(self):
        """Test transforming 'true' string"""
        result = transform_boolean("true")
        
        assert result is True

    def test_transform_boolean_false_string(self):
        """Test transforming 'false' string"""
        result = transform_boolean("false")
        
        assert result is False

    def test_transform_boolean_true_bool(self):
        """Test transforming True bool"""
        result = transform_boolean(True)
        
        assert result is True

    def test_transform_boolean_false_bool(self):
        """Test transforming False bool"""
        result = transform_boolean(False)
        
        assert result is False

    def test_transform_boolean_int(self):
        """Test transforming int"""
        result = transform_boolean(1)
        
        assert result is True

    def test_transform_boolean_zero(self):
        """Test transforming 0"""
        result = transform_boolean(0)
        
        assert result is False


class TestTransformUUID:
    """Test transform_uuid function"""

    def test_transform_uuid_from_string(self):
        """Test transforming UUID from string"""
        result = transform_uuid("12345678-1234-5678-1234-567812345678")
        
        assert isinstance(result, uuid.UUID)
        assert str(result) == "12345678-1234-5678-1234-567812345678"

    def test_transform_uuid_from_uuid(self):
        """Test transforming UUID from UUID object"""
        import uuid
        input_uuid = uuid.UUID("12345678-1234-5678-1234-567812345678")
        result = transform_uuid(input_uuid)
        
        assert result is input_uuid

    def test_transform_uuid_invalid(self):
        """Test transforming invalid UUID"""
        # transform_uuid raises InvalidParamValueError for invalid UUID
        with pytest.raises(InvalidParamValueError):
            transform_uuid("not-a-uuid")

    def test_transform_uuid_none(self):
        """Test transforming None raises error"""
        # transform_uuid does not handle None
        with pytest.raises(InvalidParamValueError):
            transform_uuid(None)


class TestTransformStringEnum:
    """Test transform_string_enum function"""

    def test_transform_string_enum_valid(self):
        """Test transforming string to enum"""
        from enum import Enum
        
        class ColorEnum(str, Enum):
            RED = "red"
            GREEN = "green"
            BLUE = "blue"
        
        result = transform_string_enum("red", ColorEnum)
        
        assert result == ColorEnum.RED

    def test_transform_string_enum_invalid(self):
        """Test transforming invalid string to enum"""
        from enum import Enum
        
        class ColorEnum(str, Enum):
            RED = "red"
        
        # transform_string_enum raises InvalidParamValueError for invalid value
        with pytest.raises(InvalidParamValueError):
            transform_string_enum("blue", ColorEnum)

    def test_transform_string_enum_none(self):
        """Test transforming None raises error"""
        from enum import Enum
        
        class ColorEnum(str, Enum):
            RED = "red"
        
        # transform_string_enum does not handle None - raises ProgrammingError or InvalidParamTypeError
        with pytest.raises((ProgrammingError, InvalidParamTypeError)):
            transform_string_enum(None, ColorEnum)


class TestTransformersEdgeCases:
    """Test edge cases"""



    def test_transform_boolean_mixed_case(self):
        """Test transforming boolean with mixed case"""
        result = transform_boolean("TRUE")
        
        assert result is True

    def test_transform_uuid_uppercase(self):
        """Test transforming UUID with uppercase"""
        result = transform_uuid("12345678-1234-5678-1234-567812345678".upper())
        
        assert isinstance(result, uuid.UUID)
