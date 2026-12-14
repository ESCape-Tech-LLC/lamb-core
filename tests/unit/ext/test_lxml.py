"""
Tests for lamb/ext/lxml.py
Covers: detect_lxml_type_hint, etree_find
"""

from lxml import etree

from lamb.ext.lxml import detect_lxml_type_hint, etree_find


class TestEtreeFind:
    """Test etree_find function"""

    def test_etree_find_simple(self):
        """Test finding simple element and getting text"""
        xml = "<root><child>text</child></root>"
        root = etree.fromstring(xml)
        
        result = etree_find(root, "child")
        
        assert result == "text"

    def test_etree_find_nested(self):
        """Test finding nested element and getting text"""
        xml = "<root><parent><child>nested_text</child></parent></root>"
        root = etree.fromstring(xml)
        
        result = etree_find(root, "parent/child")
        
        assert result == "nested_text"

    def test_etree_find_with_type_coercion(self):
        """Test finding element with typeHint - returns text as string"""
        xml = '<root><child typeHint="int">123</child></root>'
        root = etree.fromstring(xml)
        
        result = etree_find(root, "child")
        
        # Returns text as string (typeHint is in XML but conversion not automatic)
        assert result == "123"
        assert isinstance(result, str)


class TestDetectLxmlTypeHint:
    """Test detect_lxml_type_hint function"""

    def test_detect_type_hint_int(self):
        """Test detecting int type hint from value"""
        result = detect_lxml_type_hint(42)
        assert result == "integer"

    def test_detect_type_hint_float(self):
        """Test detecting float type hint from value"""
        result = detect_lxml_type_hint(3.14)
        assert result == "float"

    def test_detect_type_hint_bool(self):
        """Test detecting bool type hint from value - bool is subclass of int"""
        result = detect_lxml_type_hint(True)
        # bool is subclass of int, so it matches int first
        assert result == "integer"

    def test_detect_type_hint_string(self):
        """Test detecting string type hint from value"""
        result = detect_lxml_type_hint("text")
        assert result == "string"

    def test_detect_type_hint_none(self):
        """Test detecting type hint from None value - None maps to string"""
        result = detect_lxml_type_hint(None)
        # None type maps to "string" in the mapping
        assert result == "string"

    def test_detect_type_hint_datetime(self):
        """Test detecting type hint from datetime value"""
        from datetime import datetime
        result = detect_lxml_type_hint(datetime.now())
        assert result == "string"
