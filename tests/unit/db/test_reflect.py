"""
Tests for lamb/db/reflect.py
Covers: ModelInspector class for inspecting SQLAlchemy model classes
"""

import pytest
from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base

from lamb.db.reflect import ModelInspector
from lamb.exc import ServerError


class TestModelInspector:
    def test_pkey_single(self):
        """Test ModelInspector with single primary key using real SQLAlchemy model"""
        Base = declarative_base()
        
        class UserModel(Base):
            __tablename__ = 'users'
            id = Column(Integer, primary_key=True)
            name = Column(String(50))
        
        inspector = ModelInspector(UserModel)
        pkey = inspector.pkey
        
        # Should return the primary key column
        assert pkey.name == 'id'
        assert isinstance(pkey.type, Integer)

    def test_pkey_none(self):
        """Test ModelInspector with no primary key raises ServerError"""
        # Since we can't create a real SQLAlchemy model without a primary key,
        # we'll test this case by mocking the inspect result
        from unittest.mock import Mock, patch
        
        class MockModel:
            pass
            
        inspector = ModelInspector(MockModel)
        
        # Mock the inspect result to return empty primary key list
        with patch('lamb.db.reflect.inspect') as mock_inspect:
            mock_inspect_result = Mock()
            mock_inspect_result.primary_key = []
            mock_inspect.return_value = mock_inspect_result
            
            with pytest.raises(ServerError, match="doesn't have any primary key"):
                _ = inspector.pkey

    def test_pkey_multiple(self):
        """Test ModelInspector with multiple primary keys raises ServerError"""
        Base = declarative_base()
        
        class MultiKeyModel(Base):
            __tablename__ = 'multi_key_table'
            first_id = Column(Integer, primary_key=True)
            second_id = Column(Integer, primary_key=True)
            name = Column(String(50))
            
        inspector = ModelInspector(MultiKeyModel)
        
        with pytest.raises(ServerError, match="doesn't support multiple columns primary key"):
            _ = inspector.pkey