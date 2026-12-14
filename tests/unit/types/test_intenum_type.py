"""
Tests for lamb/types/intenum_type.py
Covers: IntEnumType SQLAlchemy type for integer enums
"""

from enum import IntEnum

import pytest

from lamb.exc import InvalidParamValueError
from lamb.types.intenum_type import IntEnumType


class StatusEnum(IntEnum):
    """Test enum for testing"""
    ACTIVE = 1
    INACTIVE = 2
    PENDING = 3


class TestIntEnumTypeBasic:
    """Test basic IntEnumType functionality"""

    def test_type_creation(self):
        """Test creating IntEnumType instance"""
        enum_type = IntEnumType(StatusEnum)
        
        assert enum_type is not None
        assert enum_type._enum_type == StatusEnum

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_bind_param(None, dialect=None)
        
        assert result is None

    def test_process_bind_param_enum_member(self):
        """Test process_bind_param with enum member"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_bind_param(StatusEnum.ACTIVE, dialect=None)
        
        assert result == 1
        assert isinstance(result, int)

    def test_process_bind_param_int(self):
        """Test process_bind_param with integer"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_bind_param(2, dialect=None)
        
        assert result == 2

    def test_process_bind_param_invalid_int(self):
        """Test process_bind_param with invalid integer"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_bind_param(999, dialect=None)
        
        # Should return the int value (validation happens on result)
        assert result == 999


class TestIntEnumTypeResultValue:
    """Test process_result_value method"""

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_result_value(None, dialect=None)
        
        assert result is None

    def test_process_result_value_valid_int(self):
        """Test process_result_value with valid integer"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_result_value(1, dialect=None)
        
        assert result == StatusEnum.ACTIVE
        assert isinstance(result, StatusEnum)

    def test_process_result_value_enum_member(self):
        """Test process_result_value with enum member"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type.process_result_value(StatusEnum.PENDING, dialect=None)
        
        assert result == StatusEnum.PENDING
        assert isinstance(result, StatusEnum)

    def test_process_result_value_invalid_int(self):
        """Test process_result_value with invalid integer"""
        enum_type = IntEnumType(StatusEnum)
        
        with pytest.raises(InvalidParamValueError):
            enum_type.process_result_value(999, dialect=None)




class TestIntEnumTypeCoerce:
    """Test _coerce method"""

    def test_coerce_none(self):
        """Test _coerce with None"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type._coerce(None)
        
        assert result is None

    def test_coerce_enum_member(self):
        """Test _coerce with enum member"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type._coerce(StatusEnum.ACTIVE)
        
        assert result is StatusEnum.ACTIVE

    def test_coerce_valid_int(self):
        """Test _coerce with valid integer"""
        enum_type = IntEnumType(StatusEnum)
        
        result = enum_type._coerce(2)
        
        assert result == StatusEnum.INACTIVE

    def test_coerce_invalid_int(self):
        """Test _coerce with invalid integer"""
        enum_type = IntEnumType(StatusEnum)
        
        with pytest.raises(InvalidParamValueError):
            enum_type._coerce(999)



    def test_coerce_invalid_string(self):
        """Test _coerce with invalid string"""
        enum_type = IntEnumType(StatusEnum)
        
        with pytest.raises((InvalidParamValueError, ValueError)):
            enum_type._coerce("invalid")


class TestIntEnumTypeDialects:
    """Test IntEnumType with different SQL dialects"""





    def test_compare_values(self):
        """Test compare_values method"""
        enum_type = IntEnumType(StatusEnum)
        
        assert enum_type.compare_values(StatusEnum.ACTIVE, StatusEnum.ACTIVE) is True
        assert enum_type.compare_values(StatusEnum.ACTIVE, StatusEnum.INACTIVE) is False
        assert enum_type.compare_values(1, 1) is True
        assert enum_type.compare_values(1, 2) is False


class TestIntEnumTypeIntegration:
    """Test integration scenarios"""

    def test_roundtrip_conversion(self):
        """Test roundtrip: enum -> DB -> enum"""
        enum_type = IntEnumType(StatusEnum)
        original = StatusEnum.ACTIVE
        
        # Bind param (to DB)
        db_value = enum_type.process_bind_param(original, dialect=None)
        assert db_value == 1
        
        # Result value (from DB)
        result = enum_type.process_result_value(db_value, dialect=None)
        
        assert result == original
        assert isinstance(result, StatusEnum)

    def test_int_roundtrip(self):
        """Test roundtrip: int -> DB -> enum"""
        enum_type = IntEnumType(StatusEnum)
        original_int = 2
        
        # Bind param
        db_value = enum_type.process_bind_param(original_int, dialect=None)
        assert db_value == 2
        
        # Result value
        result = enum_type.process_result_value(db_value, dialect=None)
        
        assert result == StatusEnum.INACTIVE
        assert isinstance(result, StatusEnum)


class TestIntEnumTypeEdgeCases:
    """Test edge cases"""

    def test_zero_value(self):
        """Test enum with zero value"""
        class ZeroEnum(IntEnum):
            NONE = 0
            ONE = 1
        
        enum_type = IntEnumType(ZeroEnum)
        
        result = enum_type.process_result_value(0, dialect=None)
        assert result == ZeroEnum.NONE

    def test_negative_values(self):
        """Test enum with negative values"""
        class NegativeEnum(IntEnum):
            LOW = -1
            MEDIUM = 0
            HIGH = 1
        
        enum_type = IntEnumType(NegativeEnum)
        
        result = enum_type.process_result_value(-1, dialect=None)
        assert result == NegativeEnum.LOW

    def test_large_values(self):
        """Test enum with large integer values"""
        class LargeEnum(IntEnum):
            SMALL = 1
            LARGE = 999999999
        
        enum_type = IntEnumType(LargeEnum)
        
        result = enum_type.process_result_value(999999999, dialect=None)
        assert result == LargeEnum.LARGE

    def test_enum_with_names(self):
        """Test enum access by name"""
        
        # Should be able to get enum member by name
        assert StatusEnum["ACTIVE"] == StatusEnum.ACTIVE
        assert StatusEnum["INACTIVE"] == StatusEnum.INACTIVE

    def test_enum_iteration(self):
        """Test iterating over enum members"""
        
        members = list(StatusEnum)
        
        assert len(members) == 3
        assert StatusEnum.ACTIVE in members
        assert StatusEnum.INACTIVE in members
        assert StatusEnum.PENDING in members

    def test_enum_by_value(self):
        """Test getting enum member by value"""
        
        member = StatusEnum(1)
        
        assert member == StatusEnum.ACTIVE
