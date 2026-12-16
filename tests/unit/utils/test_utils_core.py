"""
Tests for lamb/utils/core.py
Covers: Utility functions and helpers
"""

import pytest

from lamb.utils.core import (
    class_or_instance_method,
    compact,
    import_by_name,
    lazy,
    lazy_default,
    lazy_default_ro,
    lazy_ro,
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
        data = {"name": "John", "password": "secret", "token": "abc123", "age": 30}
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
    """Behavioral tests for lazy_default (lamb/utils/core.py:352-420) — memoization, per-instance cache, default fallback"""

    def test_lazy_default_memoizes_after_first_success(self):
        """Factory runs exactly once; repeated access returns the memoized value"""
        calls = 0

        class MyClass:
            @lazy_default("default_value")
            def value(self):
                nonlocal calls
                calls += 1
                return "computed_value"

        obj = MyClass()

        assert obj.value == "computed_value"
        assert obj.value == "computed_value"
        assert obj.value == "computed_value"
        assert calls == 1

    def test_lazy_default_caches_per_instance(self):
        """Two instances compute independently — the cache lives in the instance __dict__"""
        calls = 0

        class MyClass:
            @lazy_default("default")
            def value(self):
                nonlocal calls
                calls += 1
                return f"computed-{calls}"

        first = MyClass()
        second = MyClass()

        assert first.value == "computed-1"
        assert second.value == "computed-2"
        # first access is NOT re-computed — per-instance memoization
        assert first.value == "computed-1"
        assert calls == 2

    def test_lazy_default_writes_success_value_to_instance_dict(self):
        """Successful value lands in inst.__dict__; direct dict overwrite is visible to the accessor"""
        calls = 0

        class MyClass:
            @lazy_default("default")
            def value(self):
                nonlocal calls
                calls += 1
                return "computed"

        obj = MyClass()
        assert "value" not in obj.__dict__

        assert obj.value == "computed"
        assert obj.__dict__["value"] == "computed"
        assert calls == 1

        # lazy is a non-data descriptor: direct __dict__ assignment shadows the factory
        obj.__dict__["value"] = "overwritten"
        assert obj.value == "overwritten"
        assert calls == 1

    def test_lazy_default_set_and_delete_recompute(self):
        """Attribute assignment shadows the value; delete drops the memo and re-computes on next access"""
        calls = 0

        class MyClass:
            @lazy_default("default")
            def value(self):
                nonlocal calls
                calls += 1
                return "computed"

        obj = MyClass()
        assert obj.value == "computed"

        obj.value = 12  # no __set__ on lazy — lands in instance __dict__
        assert obj.value == 12
        assert calls == 1

        del obj.value  # memo dropped
        assert obj.value == "computed"  # re-computed
        assert calls == 2

    def test_lazy_default_returns_default_on_exception_without_propagation(self):
        """Factory exception does NOT escape the accessor — default is returned (lamb/utils/core.py:411-414)"""

        class MyClass:
            @lazy_default("fallback")
            def value(self):
                raise ValueError("boom")

        obj = MyClass()

        assert obj.value == "fallback"

    def test_lazy_default_does_not_memoize_on_exception(self):
        """Characterization: on factory exception NOTHING is written to instance __dict__ —
        every access re-invokes the factory and returns default again (lamb/utils/core.py:409-414).
        Pins the real (non-memoizing-failure) behavior: a persistently failing factory costs
        one call per access until it starts succeeding."""
        calls = 0

        class MyClass:
            @lazy_default("fallback")
            def value(self):
                nonlocal calls
                calls += 1
                raise ValueError("boom")

        obj = MyClass()

        assert obj.value == "fallback"
        assert obj.value == "fallback"
        assert calls == 2
        assert "value" not in obj.__dict__

    def test_lazy_default_recovers_after_transient_failures(self):
        """Mirrors the docstring example: factory fails while a threshold is not reached,
        then succeeds — the success is memoized and all later accesses are free"""
        calls = 0

        class MyClass:
            _val = 0

            @lazy_default(default=-1)
            def some_val(self):
                nonlocal calls
                calls += 1
                self._val += 1
                if self._val >= 5:
                    return self._val
                raise ValueError

        obj = MyClass()

        assert [obj.some_val for _ in range(4)] == [-1, -1, -1, -1]
        assert obj.some_val == 5  # first success
        assert obj.some_val == 5  # memoized — no further factory calls
        assert obj.some_val == 5
        assert calls == 5

    def test_lazy_default_callable_default_is_returned_as_is(self):
        """Characterization: default is NEVER invoked — a callable default is returned as the callable itself"""
        sentinel = lambda: 42

        class MyClass:
            @lazy_default(sentinel)
            def value(self):
                raise ValueError("boom")

        obj = MyClass()

        assert obj.value is sentinel

    def test_lazy_default_none_default(self):
        """None default with a failing factory — accessor returns None, no propagation"""

        class MyClass:
            @lazy_default(None)
            def value(self):
                raise ValueError("boom")

        obj = MyClass()

        assert obj.value is None

    def test_lazy_default_class_access_returns_descriptor(self):
        """Access via the class (inst is None) returns the descriptor itself; instance access computes"""

        class MyClass:
            @lazy_default("default")
            def value(self):
                return "computed"

        assert isinstance(MyClass.value, lazy)

        obj = MyClass()
        assert obj.value == "computed"


class TestLazyDefaultRo:
    """Behavioral tests for lazy_default_ro (lamb/utils/core.py:423-491) — same lazy semantics, read-only surface"""

    def test_lazy_default_ro_memoizes_and_swallows_exception(self):
        """Transient failures return default; the first success is memoized"""
        calls = 0

        class MyClass:
            @lazy_default_ro("fallback")
            def value(self):
                nonlocal calls
                calls += 1
                if calls < 3:
                    raise ValueError("boom")
                return "computed"

        obj = MyClass()

        assert obj.value == "fallback"
        assert obj.value == "fallback"
        assert obj.value == "computed"
        assert obj.value == "computed"  # memoized
        assert calls == 3

    def test_lazy_default_ro_set_is_silent_noop(self):
        """lazy_ro.__set__ is a no-op — assignment raises nothing and the memoized value survives"""

        class MyClass:
            @lazy_default_ro("fallback")
            def value(self):
                return "computed"

        obj = MyClass()
        assert obj.value == "computed"

        obj.value = 12  # no AttributeError — silently ignored
        assert obj.value == "computed"

    def test_lazy_default_ro_delete_is_silent_noop(self):
        """lazy_ro.__delete__ is a no-op — deletion raises nothing and the memoized value survives"""

        class MyClass:
            @lazy_default_ro("fallback")
            def value(self):
                return "computed"

        obj = MyClass()
        assert obj.value == "computed"

        del obj.value  # no AttributeError — silently ignored
        assert obj.value == "computed"

    def test_lazy_default_ro_class_access_returns_descriptor(self):
        """Class access returns the descriptor; it is a lazy_ro subclass (read-only branch)"""

        class MyClass:
            @lazy_default_ro("default")
            def value(self):
                return "computed"

        assert isinstance(MyClass.value, lazy)
        assert isinstance(MyClass.value, lazy_ro)

        obj = MyClass()
        assert obj.value == "computed"


class TestClassOrInstanceMethod:
    """Test class_or_instance_method decorator"""

    def test_decorator_creation(self):
        """Test class_or_instance_method decorator — real binding smoke: classmethod on class, instancemethod on instance"""

        class MyClass:
            @class_or_instance_method
            def method(cls_or_self):
                return cls_or_self

        # on the class — classmethod binding: receives the class itself
        assert MyClass.method() is MyClass
        # on the instance — instancemethod binding: receives the instance itself
        obj = MyClass()
        assert obj.method() is obj

    def test_decorator_on_class(self):
        """Test decorator on class — classmethod binding: the class itself is passed (deterministic, no skip masking)"""

        class MyClass:
            @class_or_instance_method
            def method(cls_or_self):
                return cls_or_self

        # class access — super().__get__ binds as classmethod (lamb/utils/core.py:208)
        assert MyClass.method() is MyClass

    def test_decorator_on_instance(self):
        """Test decorator on instance — instancemethod binding: the instance itself is passed (deterministic, no skip masking)"""

        class MyClass:
            @class_or_instance_method
            def method(cls_or_self):
                return cls_or_self

        obj = MyClass()
        # instance access — self.__func__.__get__ binds as instancemethod (lamb/utils/core.py:208-209)
        assert obj.method() is obj


class TestCoreUtilitiesIntegration:
    """Test integration of core utilities"""

    def test_compact_with_masked_dict(self):
        """Test using compact with masked_dict"""
        data = {"name": "John", "password": "secret", "email": None, "token": "abc123"}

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
