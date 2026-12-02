"""
Tests for lamb/json/mixins.py
Covers: ResponseConformProtocol and ResponseEncodableMixin
"""

import pytest

from lamb.json.mixins import ResponseConformProtocol, ResponseEncodableMixin


class TestResponseConformProtocol:
    """Test ResponseConformProtocol"""

    def test_protocol_exists(self):
        """Test that protocol exists and is importable"""
        assert ResponseConformProtocol is not None

    def test_protocol_requires_response_encode(self):
        """Test that protocol requires response_encode method"""
        # Classes implementing the protocol should have response_encode
        class TestClass:
            def response_encode(self, request=None):
                return {"test": "data"}
        
        obj = TestClass()
        assert hasattr(obj, 'response_encode')
        assert callable(obj.response_encode)


class TestResponseEncodableMixin:
    """Test ResponseEncodableMixin"""

    def test_mixin_exists(self):
        """Test that mixin exists and is importable"""
        assert ResponseEncodableMixin is not None

    def test_mixin_provides_response_encode(self):
        """Test that mixin provides response_encode method"""
        mixin = ResponseEncodableMixin()
        assert hasattr(mixin, 'response_encode')
        assert callable(mixin.response_encode)



    def test_mixin_inheritance(self):
        """Test mixin can be inherited"""
        class TestClass(ResponseEncodableMixin):
            def __init__(self, value):
                self.value = value
            
            def response_encode(self, request=None):
                return {"value": self.value}
        
        obj = TestClass(value=42)
        result = obj.response_encode()
        assert result == {"value": 42}

    def test_mixin_with_custom_encode(self):
        """Test mixin with custom encode logic"""
        class CustomEncodeMixin(ResponseEncodableMixin):
            def __init__(self, data):
                self.data = data
            
            def response_encode(self, request=None):
                if request:
                    return {"data": self.data, "has_request": True}
                return {"data": self.data}
        
        obj = CustomEncodeMixin(data={"key": "value"})
        
        # Without request
        result1 = obj.response_encode()
        assert result1 == {"data": {"key": "value"}}
        
        # With request
        from unittest.mock import Mock
        mock_request = Mock()
        result2 = obj.response_encode(request=mock_request)
        assert result2 == {"data": {"key": "value"}, "has_request": True}


class TestProtocolCompliance:
    """Test protocol compliance"""

    def test_mixin_implements_protocol(self):
        """Test that ResponseEncodableMixin implements ResponseConformProtocol"""
        # The mixin should be compatible with the protocol
        mixin = ResponseEncodableMixin()
        
        # Should have the required method
        assert hasattr(mixin, 'response_encode')
        
        # Method should be callable
        assert callable(mixin.response_encode)

    def test_custom_class_with_mixin(self):
        """Test custom class with mixin is protocol compliant"""
        class DataClass(ResponseEncodableMixin):
            def __init__(self, id_, name):
                self.id = id_
                self.name = name

            def response_encode(self, request=None):
                return {"id": self.id, "name": self.name}

        obj = DataClass(id_=1, name="Test")
        
        # Should be encodable
        result = obj.response_encode()
        assert "id" in result
        assert "name" in result
        assert result["id"] == 1
        assert result["name"] == "Test"


class TestEdgeCases:
    """Test edge cases"""

    def test_response_encode_returns_none(self):
        """Test response_encode that returns None"""
        class NoneEncodeMixin(ResponseEncodableMixin):
            def response_encode(self, request=None):
                return None
        
        mixin = NoneEncodeMixin()
        result = mixin.response_encode()
        assert result is None

    def test_response_encode_with_complex_object(self):
        """Test response_encode with complex nested object"""
        class ComplexEncodeMixin(ResponseEncodableMixin):
            def __init__(self):
                self.data = {
                    "nested": {
                        "array": [1, 2, 3],
                        "object": {"key": "value"}
                    }
                }
            
            def response_encode(self, request=None):
                return self.data
        
        mixin = ComplexEncodeMixin()
        result = mixin.response_encode()
        assert "nested" in result
        assert "array" in result["nested"]
        assert "object" in result["nested"]
