"""
Tests for lamb/types/json_type.py
Covers: JSONType SQLAlchemy type for JSON storage
"""

import json
from unittest.mock import Mock

import pytest

from lamb.types.json_type import JSONType


def _create_mock_dialect(name="sqlite"):
    """Create a mock SQLAlchemy dialect for testing"""
    dialect = Mock()
    dialect.name = name
    return dialect


class TestJSONTypeBasic:
    """Test basic JSONType functionality"""

    def test_type_creation(self):
        """Test creating JSONType instance"""
        json_type = JSONType()
        
        assert json_type is not None
        assert hasattr(json_type, 'impl')

    def test_process_bind_param_none(self):
        """Test process_bind_param with None"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        
        result = json_type.process_bind_param(None, dialect)
        
        assert result is None

    def test_process_bind_param_dict(self):
        """Test process_bind_param with dict"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {"key": "value", "number": 42}
        
        result = json_type.process_bind_param(data, dialect)
        
        # Should serialize to JSON string
        assert isinstance(result, str)
        parsed = json.loads(result)
        assert parsed == data

    def test_process_bind_param_list(self):
        """Test process_bind_param with list"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = [1, 2, 3, "test"]
        
        result = json_type.process_bind_param(data, dialect)
        
        assert isinstance(result, str)
        parsed = json.loads(result)
        assert parsed == data

    def test_process_bind_param_nested(self):
        """Test process_bind_param with nested structure"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {
            "user": {
                "name": "John",
                "addresses": [
                    {"city": "NYC", "zip": "10001"},
                    {"city": "LA", "zip": "90001"}
                ]
            }
        }
        
        result = json_type.process_bind_param(data, dialect)
        
        assert isinstance(result, str)
        parsed = json.loads(result)
        assert parsed == data



    def test_process_bind_param_invalid_type(self):
        """Test process_bind_param with non-serializable type"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        
        # Functions are not JSON serializable
        def func():
            pass
        
        with pytest.raises(Exception):  # ServerError
            json_type.process_bind_param(func, dialect)


class TestJSONTypeResultValue:
    """Test process_result_value method"""

    def test_process_result_value_none(self):
        """Test process_result_value with None"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        
        result = json_type.process_result_value(None, dialect)
        
        assert result is None

    def test_process_result_value_json_string(self):
        """Test process_result_value with JSON string"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        json_string = '{"key": "value", "number": 42}'
        
        result = json_type.process_result_value(json_string, dialect)
        
        assert isinstance(result, dict)
        assert result == {"key": "value", "number": 42}

    def test_process_result_value_list(self):
        """Test process_result_value with JSON array"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        json_string = '[1, 2, 3, "test"]'
        
        result = json_type.process_result_value(json_string, dialect)
        
        assert isinstance(result, list)
        assert result == [1, 2, 3, "test"]

    def test_process_result_value_nested(self):
        """Test process_result_value with nested JSON"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        json_string = '{"user": {"name": "John", "age": 30}}'
        
        result = json_type.process_result_value(json_string, dialect)
        
        assert isinstance(result, dict)
        assert result["user"]["name"] == "John"
        assert result["user"]["age"] == 30

    def test_process_result_value_invalid_json(self):
        """Test process_result_value with invalid JSON"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        invalid_json = '{"key": value}'  # Missing quotes
        
        with pytest.raises((json.JSONDecodeError, ValueError)):
            json_type.process_result_value(invalid_json, dialect)


class TestJSONTypeDialects:
    """Test JSONType with different SQL dialects"""

    def test_process_literal_param(self):
        """Test process_literal_param"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {"key": "value"}
        
        result = json_type.process_literal_param(data, dialect)
        
        # Should return SQL literal representation
        assert isinstance(result, str)
        assert "key" in result
        assert "value" in result

    def test_compare_values(self):
        """Test compare_values method"""
        json_type = JSONType()
        
        value1 = {"key": "value"}
        value2 = {"key": "value"}
        value3 = {"key": "different"}
        
        # Should compare serialized values
        assert json_type.compare_values(value1, value2) is True
        assert json_type.compare_values(value1, value3) is False


class TestJSONTypeEdgeCases:
    """Test edge cases"""

    def test_empty_dict(self):
        """Test with empty dictionary"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        
        result = json_type.process_bind_param({}, dialect)
        assert isinstance(result, str)
        assert result == "{}"
        
        back = json_type.process_result_value(result, dialect)
        assert back == {}

    def test_empty_list(self):
        """Test with empty list"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        
        result = json_type.process_bind_param([], dialect)
        assert isinstance(result, str)
        assert result == "[]"
        
        back = json_type.process_result_value(result, dialect)
        assert back == []

    def test_unicode_content(self):
        """Test with unicode content"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {"message": "Привет мир", "emoji": "🚀"}
        
        result = json_type.process_bind_param(data, dialect)
        assert isinstance(result, str)
        
        back = json_type.process_result_value(result, dialect)
        assert back["message"] == "Привет мир"
        assert back["emoji"] == "🚀"

    def test_special_characters(self):
        """Test with special characters"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {"html": "<script>alert('xss')</script>", "quotes": "\"quoted\""}
        
        result = json_type.process_bind_param(data, dialect)
        back = json_type.process_result_value(result, dialect)
        
        assert back["html"] == "<script>alert('xss')</script>"
        assert back["quotes"] == '"quoted"'

    def test_null_values(self):
        """Test with null values in JSON"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {"key": None, "nested": {"value": None}}
        
        result = json_type.process_bind_param(data, dialect)
        back = json_type.process_result_value(result, dialect)
        
        assert back["key"] is None
        assert back["nested"]["value"] is None

    def test_boolean_values(self):
        """Test with boolean values"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {"true_val": True, "false_val": False}
        
        result = json_type.process_bind_param(data, dialect)
        back = json_type.process_result_value(result, dialect)
        
        assert back["true_val"] is True
        assert back["false_val"] is False

    def test_numeric_values(self):
        """Test with various numeric values"""
        json_type = JSONType()
        dialect = _create_mock_dialect()
        data = {
            "int": 42,
            "negative": -100,
            "float": 3.14159,
            "zero": 0,
            "large": 9999999999
        }
        
        result = json_type.process_bind_param(data, dialect)
        back = json_type.process_result_value(result, dialect)
        
        assert back["int"] == 42
        assert back["negative"] == -100
        assert abs(back["float"] - 3.14159) < 0.0001
        assert back["zero"] == 0
        assert back["large"] == 9999999999


class TestJSONTypePostgreSQL:
    """Test PostgreSQL-specific behavior"""

    def test_postgresql_jsonb_variant(self):
        """Test that JSONType can work with PostgreSQL JSONB"""
        # This test verifies the type can be used with PostgreSQL
        json_type = JSONType()
        dialect = _create_mock_dialect("postgresql")
        
        # Should handle PostgreSQL dialect
        data = {"postgresql": "jsonb"}
        result = json_type.process_bind_param(data, dialect)
        
        # PostgreSQL returns value as-is (not serialized)
        assert result == data
        back = json_type.process_result_value(result, dialect)
        assert back == data
