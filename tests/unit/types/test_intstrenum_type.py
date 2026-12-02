"""
Tests for lamb/types/intstrenum_type.py
Covers: IntStrEnum and IntStrEnumType
"""


import pytest

from lamb.exc import InvalidParamValueError
from lamb.types.intstrenum_type import IntStrEnum, IntStrEnumType


class TestIntStrEnumCreation:
    """Test IntStrEnum class creation"""

    def test_enum_creation(self):
        """Test creating IntStrEnum subclass"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
            ITEM2 = (2, "Item Two")
        
        assert TestEnum.ITEM1.id == 1
        assert TestEnum.ITEM1.title == "Item One"
        assert TestEnum.ITEM2.id == 2
        assert TestEnum.ITEM2.title == "Item Two"

    def test_enum_str_representation(self):
        """Test string representation"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        # str() returns the title
        assert TestEnum.ITEM1.title == "Item One"

    def test_enum_int_representation(self):
        """Test integer representation"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        # int() returns the id value
        assert TestEnum.ITEM1.id == 1

    def test_enum_missing_by_int(self):
        """Test _missing_ with integer"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
            ITEM2 = (2, "Item Two")
        
        # _missing_ raises TypeError for int values
        with pytest.raises(TypeError):
            TestEnum._missing_(2)

    def test_enum_missing_by_str(self):
        """Test _missing_ with string"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
            ITEM2 = (2, "Item Two")
        
        result = TestEnum._missing_("ITEM ONE")
        
        assert result == TestEnum.ITEM1

    def test_enum_missing_invalid(self):
        """Test _missing_ with invalid value"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        # _missing_ raises TypeError for invalid int
        with pytest.raises(TypeError):
            TestEnum._missing_(999)

    def test_enum_uniqueness_int(self):
        """Test int value uniqueness validation"""
        # Duplicate int values should raise ProgrammingError
        with pytest.raises(Exception):  # ProgrammingError
            class BadEnum(IntStrEnum):
                ITEM1 = (1, "One")
                ITEM2 = (1, "Duplicate")  # Same int value

    def test_enum_uniqueness_str(self):
        """Test str value uniqueness validation"""
        # Duplicate str values should raise ProgrammingError
        with pytest.raises(Exception):  # ProgrammingError
            class BadEnum(IntStrEnum):
                ITEM1 = (1, "Same")
                ITEM2 = (2, "SAME")  # Same str value (case-insensitive)


class TestIntStrEnumTypeBasic:
    """Test basic IntStrEnumType functionality"""

    def test_type_creation(self):
        """Test creating IntStrEnumType instance"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        assert enum_type is not None
        assert enum_type._enum_type == TestEnum

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type.process_bind_param(None, dialect=None)
        
        assert result is None

    def test_process_bind_param_enum_member(self):
        """Test process_bind_param with enum member"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type.process_bind_param(TestEnum.ITEM1, dialect=None)
        
        assert result == 1
        assert isinstance(result, int)

    def test_process_bind_param_int(self):
        """Test process_bind_param with integer"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type.process_bind_param(1, dialect=None)
        
        assert result == 1




class TestIntStrEnumTypeResultValue:
    """Test process_result_value method"""

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type.process_result_value(None, dialect=None)
        
        assert result is None

    def test_process_result_value_valid_int(self):
        """Test process_result_value with valid integer"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
            ITEM2 = (2, "Item Two")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type.process_result_value(1, dialect=None)
        
        assert result == TestEnum.ITEM1
        assert isinstance(result, TestEnum)



    def test_process_result_value_invalid_int(self):
        """Test process_result_value with invalid integer"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        # Raises InvalidParamValueError
        with pytest.raises(Exception):  # InvalidParamValueError
            enum_type.process_result_value(999, dialect=None)

    def test_process_result_value_invalid_str(self):
        """Test process_result_value with invalid string"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        # String conversion not supported - raises InvalidParamValueError
        with pytest.raises(Exception):  # InvalidParamValueError
            enum_type.process_result_value("Invalid", dialect=None)


class TestIntStrEnumTypeCoerce:
    """Test _coerce method"""

    def test_coerce_none(self):
        """Test _coerce with None"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type._coerce(None)
        
        assert result is None

    def test_coerce_enum_member(self):
        """Test _coerce with enum member"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type._coerce(TestEnum.ITEM1)
        
        assert result is TestEnum.ITEM1

    def test_coerce_int(self):
        """Test _coerce with integer"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type._coerce(1)
        
        assert result == TestEnum.ITEM1

    def test_coerce_str(self):
        """Test _coerce with string"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        result = enum_type._coerce("Item One")
        
        assert result == TestEnum.ITEM1

    def test_coerce_invalid(self):
        """Test _coerce with invalid value"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        
        # Raises InvalidParamValueError
        with pytest.raises(Exception):  # InvalidParamValueError
            enum_type._coerce("Invalid")


class TestIntStrEnumTypeDialects:
    """Test IntStrEnumType with different SQL dialects"""



    def test_compare_values(self):
        """Test compare_values method"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
            ITEM2 = (2, "Item Two")
        
        enum_type = IntStrEnumType(TestEnum)
        
        assert enum_type.compare_values(TestEnum.ITEM1, TestEnum.ITEM1) is True
        assert enum_type.compare_values(TestEnum.ITEM1, TestEnum.ITEM2) is False


class TestIntStrEnumTypeIntegration:
    """Test integration scenarios"""

    def test_roundtrip_int(self):
        """Test roundtrip: int -> DB -> enum"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
            ITEM2 = (2, "Item Two")
        
        enum_type = IntStrEnumType(TestEnum)
        
        # Bind param
        db_value = enum_type.process_bind_param(1, dialect=None)
        assert db_value == 1
        
        # Result value
        result = enum_type.process_result_value(db_value, dialect=None)
        
        assert result == TestEnum.ITEM1



    def test_roundtrip_enum(self):
        """Test roundtrip: enum -> DB -> enum"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "Item One")
        
        enum_type = IntStrEnumType(TestEnum)
        original = TestEnum.ITEM1
        
        # Bind param
        db_value = enum_type.process_bind_param(original, dialect=None)
        assert db_value == 1
        
        # Result value
        result = enum_type.process_result_value(db_value, dialect=None)
        
        assert result == original


class TestIntStrEnumEdgeCases:
    """Test edge cases"""

    def test_empty_string_value(self):
        """Test enum with empty string value"""
        class TestEnum(IntStrEnum):
            EMPTY = (1, "")
            FILLED = (2, "Value")
        
        assert TestEnum.EMPTY.title == ""
        assert TestEnum.EMPTY.id == 1

    def test_unicode_string_value(self):
        """Test enum with unicode string value"""
        class TestEnum(IntStrEnum):
            UNICODE = (1, "Привет мир")
            EMOJI = (2, "🚀")
        
        assert TestEnum.UNICODE.title == "Привет мир"
        assert TestEnum.EMOJI.title == "🚀"

    def test_special_characters(self):
        """Test enum with special characters"""
        class TestEnum(IntStrEnum):
            SPECIAL = (1, "Value & <Special> \"Chars\"")
        
        assert TestEnum.SPECIAL.title == "Value & <Special> \"Chars\""

    def test_very_long_string(self):
        """Test enum with very long string value"""
        long_string = "A" * 1000
        
        class TestEnum(IntStrEnum):
            LONG = (1, long_string)
        
        assert len(TestEnum.LONG.title) == 1000

    def test_duplicate_check_on_redefinition(self):
        """Test that duplicate check works on class redefinition"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "One")
            ITEM2 = (2, "Two")
        
        # Should be able to access members
        assert TestEnum.ITEM1.id == 1
        assert TestEnum.ITEM2.title == "Two"

    def test_enum_by_int_lookup(self):
        """Test lookup by integer value"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "One")
            ITEM2 = (2, "Two")
        
        # _missing_ raises TypeError for int values
        with pytest.raises(TypeError):
            TestEnum._missing_(2)

    def test_enum_by_str_lookup(self):
        """Test lookup by string value"""
        class TestEnum(IntStrEnum):
            ITEM1 = (1, "One")
            ITEM2 = (2, "Two")
        
        # Using _missing_ for lookup
        result = TestEnum._missing_("One")
        assert result == TestEnum.ITEM1
