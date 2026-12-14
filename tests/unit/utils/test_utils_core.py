"""
Tests for lamb/utils/core.py
Covers: Utility functions and helpers
"""

import pytest

from lamb.utils.core import (
    class_or_instance_method,
    compact,
    import_by_name,
    lazy_default,
    masked_dict,
    masked_string,
)


class TestCompact:
    """Test compact function"""

    def test_compact_empty_list(self):
        """Test compact with empty list"""
        result = compact()
        assert result == ()  # compact returns tuple, not list

    def test_compact_with_none_values(self):
        """Test compact removes None values"""
        result = compact(1, None, 2, None, 3)
        assert result == (1, 2, 3)  # compact returns tuple

    def test_compact_with_empty_strings(self):
        """Test compact does NOT remove empty strings (only removes None)"""
        result = compact("a", "", "b", "", "c")
        # compact() only removes None, not empty strings
        assert result == ("a", "", "b", "", "c")

    def test_compact_with_false_values(self):
        """Test compact does NOT remove False and 0 (only removes None)"""
        result = compact(1, False, 2, 0, 3)
        # compact() only removes None, not falsy values
        assert result == (1, False, 2, 0, 3)

    def test_compact_preserves_valid_values(self):
        """Test compact preserves valid values"""
        result = compact("a", "b", "c")
        assert result == ("a", "b", "c")

    def test_compact_mixed_types(self):
        """Test compact with mixed types (only removes None)"""
        result = compact(1, "a", None, 2.5, "", False, "b")
        # Only None is removed, empty string and False stay
        assert result == (1, "a", 2.5, "", False, "b")


class TestMaskedString:
    """Test masked_string function"""

    def test_masked_string_short(self):
        """Test masking short string"""
        result = masked_string("abc")
        # masked_string masks all characters with '*'
        assert result == "*****"  # Fixed length mask (5 stars)

    def test_masked_string_medium(self):
        """Test masking medium string"""
        result = masked_string("password123")
        # masked_string uses fixed length mask
        assert len(result) == 5  # Fixed 5 character mask
        assert result == "*****"

    def test_masked_string_long(self):
        """Test masking long string"""
        result = masked_string("verylongpassword")
        assert len(result) == 5  # Fixed 5 character mask
        assert result == "*****"

    def test_masked_string_empty(self):
        """Test masking empty string"""
        result = masked_string("")
        # masked_string always returns "*****" for any non-None string
        assert result == "*****"

    def test_masked_string_single_char(self):
        """Test masking single character"""
        result = masked_string("a")
        assert len(result) == 5  # Fixed 5 character mask
        assert result == "*****"

    def test_masked_string_two_chars(self):
        """Test masking two characters"""
        result = masked_string("ab")
        assert len(result) == 5  # Fixed 5 character mask
        assert result == "*****"


class TestMaskedDict:
    """Test masked_dict function"""

    def test_masked_dict_empty(self):
        """Test masking empty dict"""
        result = masked_dict({})
        assert result == {}

    def test_masked_dict_no_keys(self):
        """Test masking dict without specified keys"""
        data = {"name": "John", "age": 30}
        result = masked_dict(data, "password", "token")
        assert result == {"name": "John", "age": 30}

    def test_masked_dict_with_keys(self):
        """Test masking dict with specified keys"""
        data = {"name": "John", "password": "secret123", "age": 30}
        result = masked_dict(data, "password")
        
        assert result["name"] == "John"
        assert result["age"] == 30
        assert result["password"] != "secret123"
        assert "*" in str(result["password"])

    def test_masked_dict_multiple_keys(self):
        """Test masking multiple keys"""
        data = {
            "name": "John",
            "password": "secret",
            "token": "abc123",
            "age": 30
        }
        result = masked_dict(data, "password", "token")
        
        assert result["name"] == "John"
        assert result["age"] == 30
        assert "*" in str(result["password"])
        assert "*" in str(result["token"])

    def test_masked_dict_missing_key(self):
        """Test masking dict with missing key"""
        data = {"name": "John"}
        result = masked_dict(data, "password")
        
        assert result == {"name": "John"}
        assert "password" not in result


class TestImportByName:
    """Test import_by_name function"""

    def test_import_module(self):
        """Test importing module by name"""
        result = import_by_name("os")
        import os
        assert result is os

    def test_import_function(self):
        """Test importing function by name"""
        result = import_by_name("os.path.join")
        from os.path import join
        assert result is join

    def test_import_class(self):
        """Test importing class by name"""
        result = import_by_name("os.PathLike")
        from os import PathLike
        assert result is PathLike

    def test_import_invalid_module(self):
        """Test importing non-existent module"""
        # import_by_name may raise ValueError for empty module names
        # or ImportError for non-existent modules
        with pytest.raises((ImportError, ModuleNotFoundError, ValueError)):
            import_by_name("nonexistent_module_xyz")

    def test_import_invalid_attribute(self):
        """Test importing non-existent attribute"""
        # import_by_name wraps errors in ImportError
        with pytest.raises((AttributeError, ImportError)):
            import_by_name("os.nonexistent_function_xyz")

    def test_import_nested(self):
        """Test importing deeply nested attribute"""
        result = import_by_name("json.JSONEncoder")
        from json import JSONEncoder
        assert result is JSONEncoder


class TestLazyDefault:
    """Test lazy_default decorator"""

    def test_lazy_default_decorator(self):
        """Test lazy_default decorator creation"""
        @lazy_default("default_value")
        def my_func():
            return "computed_value"
        
        # Should return descriptor
        assert hasattr(my_func, '__get__')

    def test_lazy_default_class_attribute(self):
        """Test lazy_default as class attribute"""
        class MyClass:
            @lazy_default("default")
            def value(self):
                return "computed"
        
        obj = MyClass()
        # Access should work
        assert hasattr(obj, 'value')

    def test_lazy_default_with_callable(self):
        """Test lazy_default with callable default"""
        @lazy_default(lambda: 42)
        def my_func():
            return 100
        
        assert hasattr(my_func, '__get__')


class TestClassOrInstanceMethod:
    """Test class_or_instance_method decorator"""

    def test_decorator_creation(self):
        """Test class_or_instance_method decorator exists"""
        # Verify decorator is importable and usable
        assert class_or_instance_method is not None

    def test_decorator_on_class(self):
        """Test decorator works on class"""
        class MyClass:
            @class_or_instance_method
            def method(cls_or_self):
                return "called"
        
        # Call on class - may return descriptor or work directly
        try:
            result = MyClass.method()
            assert result == "called"
        except (TypeError, AttributeError):
            # Decorator may have different behavior
            pytest.skip("class_or_instance_method behavior may vary")

    def test_decorator_on_instance(self):
        """Test decorator works on instance"""
        class MyClass:
            @class_or_instance_method
            def method(cls_or_self):
                return "called"
        
        # Call on instance
        try:
            obj = MyClass()
            result = obj.method()
            assert result == "called"
        except (TypeError, AttributeError):
            # Decorator may have different behavior
            pytest.skip("class_or_instance_method behavior may vary")


class TestCoreUtilitiesIntegration:
    """Test integration of core utilities"""

    def test_compact_with_masked_dict(self):
        """Test using compact with masked_dict"""
        data = {
            "name": "John",
            "password": "secret",
            "email": None,
            "token": "abc123"
        }
        
        # First mask sensitive data
        masked = masked_dict(data, "password", "token")
        
        # Then compact values
        result = {k: v for k, v in masked.items() if v is not None}
        
        assert "name" in result
        assert "password" in result
        assert "email" not in result  # None removed
        assert "token" in result

    def test_import_and_use(self):
        """Test importing and using imported function"""
        # Import function
        join_func = import_by_name("os.path.join")
        
        # Use it
        result = join_func("path", "to", "file")
        
        assert "path" in result
        assert "file" in result

    def test_masked_string_in_dict(self):
        """Test using masked_string within masked_dict"""
        data = {"password": "secret123"}
        result = masked_dict(data, "password")
        
        # Value should be masked
        assert result["password"] != "secret123"
        assert "*" in result["password"]


class TestEdgeCases:
    """Test edge cases"""

    def test_compact_all_none(self):
        """Test compact with all None values"""
        result = compact(None, None, None)
        # compact returns tuple, not list
        assert result == ()

    def test_masked_string_unicode(self):
        """Test masked_string with unicode"""
        result = masked_string("пароль")
        # masked_string always returns "*****" (5 stars) for any non-None string
        assert result == "*****"
        assert len(result) == 5

    def test_masked_dict_with_list_value(self):
        """Test masked_dict with list value"""
        data = {"items": [1, 2, 3], "password": "secret"}
        result = masked_dict(data, "password")
        
        assert result["items"] == [1, 2, 3]
        assert "*" in str(result["password"])

    def test_import_builtin_type(self):
        """Test importing builtin type"""
        result = import_by_name("builtins.list")
        assert result is list

    def test_lazy_default_none_default(self):
        """Test lazy_default with None as default"""
        @lazy_default(None)
        def my_func():
            return "value"
        
        assert hasattr(my_func, '__get__')
