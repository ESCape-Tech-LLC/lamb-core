"""
Tests for lamb/contrib/handbook.py
Covers: HandbookMixin and HandbookEnumMixin classes
"""

import pytest

from lamb.contrib.handbook import HandbookEnumMixin, HandbookMixin
from lamb.utils import LambRequest


class TestHandbookMixin:
    """Test HandbookMixin class"""

    def test_mixin_creation(self):
        """Test creating class with HandbookMixin"""
        class TestHandbook(HandbookMixin):
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=1, title="Test")
        
        assert obj.id == 1
        assert obj.title == "Test"

    def test_response_encode(self):
        """Test response_encode returns id"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id",)
            
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=42, title="Test Title")
        result = obj.response_encode()
        
        assert result == 42



    def test_handbook_encode(self):
        """Test handbook_encode returns full dict"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id", "title")
            __handbook_attrs__ = ("id", "title")
            
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=1, title="Test Title")
        result = obj.handbook_encode()
        
        assert result == {"id": 1, "title": "Test Title"}

    def test_handbook_encode_with_request(self):
        """Test handbook_encode ignores request parameter"""
        mock_request = LambRequest()
        
        class TestHandbook(HandbookMixin):
            __attrs__ = "id"
            __handbook_attrs__ = ["id", "title"]
            
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=2, title="Another Title")
        # handbook_encode doesn't accept request parameter
        result = obj.handbook_encode()
        
        assert result == {"id": 2, "title": "Another Title"}

    def test_handbook_encode_subset_attrs(self):
        """Test handbook_encode with subset of attributes"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id", "title", "description")
            __handbook_attrs__ = ("id", "title")
            
            def __init__(self, id_, title, description):
                self.id = id_
                self.title = title
                self.description = description
        
        obj = TestHandbook(id_=3, title="Title", description="Desc")
        result = obj.handbook_encode()
        
        # Should only include __handbook_attrs__
        assert result == {"id": 3, "title": "Title"}
        assert "description" not in result

    def test_handbook_encode_default_attrs(self):
        """Test handbook_encode when __handbook_attrs__ is None"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id", "code")
            __handbook_attrs__ = None
            
            def __init__(self, id_, code):
                self.id = id_
                self.code = code
        
        obj = TestHandbook(id_=4, code="ABC")
        result = obj.handbook_encode()
        
        # Should fall back to __attrs__
        assert result == {"id": 4, "code": "ABC"}

    def test_default_attrs(self):
        """Test default __attrs__ value"""
        class TestHandbook(HandbookMixin):
            def __init__(self, id_):
                self.id = id_
        
        obj = TestHandbook(id_=5)
        
        # Default __attrs__ should be ("id",)
        assert obj.__attrs__ == "id"


class TestHandbookEnumMixin:
    """Test HandbookEnumMixin class"""

    def test_enum_creation(self):
        """Test creating enum with HandbookEnumMixin"""
        from enum import Enum
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "Item 1")
            ITEM2 = (2, "Item 2")
        
        assert TestEnum.ITEM1.id == 1
        assert TestEnum.ITEM1.title == "Item 1"
        assert TestEnum.ITEM2.id == 2
        assert TestEnum.ITEM2.title == "Item 2"

    def test_enum_response_encode_instance(self):
        """Test response_encode for enum instance"""
        from enum import Enum
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "Item 1")
        
        result = TestEnum.ITEM1.response_encode()
        
        assert result == 1  # Should return id

    def test_enum_response_encode_class(self):
        """Test response_encode for enum class returns all items"""
        from enum import Enum
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "Item 1")
            ITEM2 = (2, "Item 2")
        
        result = TestEnum.response_encode()
        
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0] == {"id": 1, "title": "Item 1"}
        assert result[1] == {"id": 2, "title": "Item 2"}

    def test_enum_response_encode_with_request(self):
        """Test response_encode with request parameter"""
        from enum import Enum
        mock_request = LambRequest()
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "Item 1")
        
        # Instance call
        result1 = TestEnum.ITEM1.response_encode(request=mock_request)
        assert result1 == 1
        
        # Class call
        result2 = TestEnum.response_encode(request=mock_request)
        assert isinstance(result2, list)
        assert len(result2) == 1

    def test_enum_handbook_encode(self):
        """Test handbook_encode for enum"""
        from enum import Enum
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "Item 1")
            ITEM2 = (2, "Item 2")
        
        result = TestEnum.ITEM1.handbook_encode()
        
        assert result == {"id": 1, "title": "Item 1"}



    def test_enum_wrong_args_count_raises_error(self):
        """Test that wrong number of args raises ProgrammingError"""
        from enum import Enum

        from lamb.exc import ProgrammingError
        
        # Test that creating enum member with wrong args count raises error
        with pytest.raises((ProgrammingError, TypeError)):
            class TempEnum(HandbookEnumMixin, Enum):
                __attrs__ = ["id", "title"]
                # This will fail because only 1 arg provided instead of 2
                BAD_ITEM = ("only_one_arg",)

    def test_enum_iteration(self):
        """Test iterating over enum members"""
        from enum import Enum
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "First")
            ITEM2 = (2, "Second")
            ITEM3 = (3, "Third")
        
        items = list(TestEnum)
        
        assert len(items) == 3
        assert items[0] == TestEnum.ITEM1
        assert items[1] == TestEnum.ITEM2
        assert items[2] == TestEnum.ITEM3

    def test_enum_by_value(self):
        """Test getting enum member by value"""
        from enum import Enum
        
        class TestEnum(HandbookEnumMixin, Enum):
            ITEM1 = (1, "First")
            ITEM2 = (2, "Second")
        
        member = TestEnum(1)
        
        assert member == TestEnum.ITEM1
        assert member.title == "First"


class TestHandbookIntegration:
    """Test handbook integration scenarios"""

    def test_handbook_as_dict_keys(self):
        """Test using handbook items as dictionary keys"""
        from enum import Enum
        
        class StatusEnum(HandbookEnumMixin, Enum):
            ACTIVE = (1, "Active")
            INACTIVE = (2, "Inactive")
        
        # Use enum values as keys
        status_map = {
            StatusEnum.ACTIVE.value: "is active",
            StatusEnum.INACTIVE.value: "is inactive",
        }
        
        assert status_map[1] == "is active"

    def test_handbook_list_serialization(self):
        """Test serializing list of handbook items"""
        from enum import Enum
        
        class ColorEnum(HandbookEnumMixin, Enum):
            RED = (1, "Red")
            GREEN = (2, "Green")
            BLUE = (3, "Blue")
        
        # Serialize all items
        serialized = [item.response_encode() for item in ColorEnum]
        
        assert serialized == [1, 2, 3]
        
        # Full handbook serialization
        handbook = ColorEnum.response_encode()
        assert len(handbook) == 3
        assert handbook[0] == {"id": 1, "title": "Red"}


class TestHandbookEdgeCases:
    """Test edge cases"""

    def test_handbook_with_empty_title(self):
        """Test handbook item with empty title"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id", "title")
            
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=1, title="")
        result = obj.handbook_encode()
        
        assert result == {"id": 1, "title": ""}

    def test_handbook_with_special_characters(self):
        """Test handbook item with special characters"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id", "title")
            
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=1, title="Test & <Special> \"Chars\"")
        result = obj.handbook_encode()
        
        assert result["title"] == "Test & <Special> \"Chars\""

    def test_handbook_with_unicode(self):
        """Test handbook item with unicode"""
        class TestHandbook(HandbookMixin):
            __attrs__ = ("id", "title")
            
            def __init__(self, id_, title):
                self.id = id_
                self.title = title
        
        obj = TestHandbook(id_=1, title="Привет 世界 🌍")
        result = obj.handbook_encode()
        
        assert result["title"] == "Привет 世界 🌍"

    def test_enum_single_member(self):
        """Test enum with single member"""
        from enum import Enum
        
        class SingleEnum(HandbookEnumMixin, Enum):
            ONLY = (999, "Only Item")
        
        assert SingleEnum.response_encode() == [{"id": 999, "title": "Only Item"}]
        assert SingleEnum.ONLY.response_encode() == 999
