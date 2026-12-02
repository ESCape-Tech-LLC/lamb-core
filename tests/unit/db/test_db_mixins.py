"""
Tests for lamb/db/mixins.py
Covers: TableConfigMixin, TimeMarksMixin, TimeMarksMixinTZ classes
"""

from sqlalchemy import TIMESTAMP, Column
from sqlalchemy.orm import declarative_base

from lamb.db.mixins import TableConfigMixin, TimeMarksMixin, TimeMarksMixinTZ


class TestDbMixins:
    def test_table_config_mixin(self):
        """Test TableConfigMixin functionality"""
        class TestModel(TableConfigMixin):
            pass
        
        assert TestModel.__tablename__ == "test_model"
        assert TestModel.__table_args__ == {"mysql_engine": "InnoDB"}

    def test_table_config_mixin_complex_names(self):
        """Test TableConfigMixin with complex class names"""
        class UserProfile(TableConfigMixin):
            pass
        
        assert UserProfile.__tablename__ == "user_profile"
        
        class HTTPResponse(TableConfigMixin):
            pass
            
        assert HTTPResponse.__tablename__ == "h_t_t_p_response"

    def test_time_marks_mixin(self):
        """Test TimeMarksMixin functionality with real SQLAlchemy integration"""
        Base = declarative_base()
        
        class TestModel(Base, TimeMarksMixin):
            __tablename__ = 'test_model'
            id = Column(TIMESTAMP, primary_key=True)
        
        # Check that the columns are properly defined
        assert hasattr(TestModel, 'time_created')
        assert hasattr(TestModel, 'time_updated')
        
        # Check column types
        assert isinstance(TestModel.time_created.type, TIMESTAMP)
        assert isinstance(TestModel.time_updated.type, TIMESTAMP)
        
        # Check timezone settings
        assert TestModel.time_created.type.timezone is False
        assert TestModel.time_updated.type.timezone is False
        
        # Check that server defaults are set
        assert TestModel.time_created.server_default is not None
        assert TestModel.time_updated.server_default is not None
        
        # Check that onupdate is set for time_updated
        assert TestModel.time_updated.onupdate is not None

    def test_time_marks_mixin_tz(self):
        """Test TimeMarksMixinTZ functionality - should use server-side timezone defaults"""
        Base = declarative_base()
        
        class TestModelTZ(Base, TimeMarksMixinTZ):
            __tablename__ = 'test_model_tz'
            id = Column(TIMESTAMP, primary_key=True)
        
        # Check that the columns are properly defined
        assert hasattr(TestModelTZ, 'time_created')
        assert hasattr(TestModelTZ, 'time_updated')
        
        # Check column types
        assert isinstance(TestModelTZ.time_created.type, TIMESTAMP)
        assert isinstance(TestModelTZ.time_updated.type, TIMESTAMP)
        
        # Check timezone settings - should be True for TZ version
        assert TestModelTZ.time_created.type.timezone is True
        assert TestModelTZ.time_updated.type.timezone is True
        
        # Check that server defaults are set
        assert TestModelTZ.time_created.server_default is not None
        assert TestModelTZ.time_updated.server_default is not None
        
        # Check that onupdate is set for time_updated
        assert TestModelTZ.time_updated.onupdate is not None
        
        # Verify that we're using server-side defaults, not application-side
        # This is important for consistency across different application instances
        assert 'CURRENT_TIMESTAMP' in str(TestModelTZ.time_created.server_default.arg)
        assert 'CURRENT_TIMESTAMP' in str(TestModelTZ.time_updated.server_default.arg)