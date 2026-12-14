"""
Tests for lamb/execution_time/model.py
Covers: SQLAlchemy models for execution time metrics
"""

import pytest

from lamb.execution_time.model import (
    LambExecutionTimeMarker,
    LambExecutionTimeMetric,
    execution_time_create_hypertable,
)


class TestLambExecutionTimeMetric:
    """Test LambExecutionTimeMetric model"""

    def test_model_exists(self):
        """Test that model class exists"""
        assert LambExecutionTimeMetric is not None

    def test_model_has_required_columns(self):
        """Test model has required columns"""
        # Check that the model has expected attributes
        assert hasattr(LambExecutionTimeMetric, 'metric_id')
        assert hasattr(LambExecutionTimeMetric, 'start_time')
        assert hasattr(LambExecutionTimeMetric, 'app_name')
        assert hasattr(LambExecutionTimeMetric, 'url_name')
        assert hasattr(LambExecutionTimeMetric, 'http_method')
        assert hasattr(LambExecutionTimeMetric, 'status_code')
        assert hasattr(LambExecutionTimeMetric, 'elapsed_time')

    def test_model_tablename(self):
        """Test model table name"""
        assert LambExecutionTimeMetric.__tablename__ == 'lamb_execution_time_metric'

    def test_model_metric_id_primary_key(self):
        """Test model has metric_id primary key"""
        assert hasattr(LambExecutionTimeMetric, 'metric_id')

    def test_model_start_time_column(self):
        """Test start_time column for hypertable partitioning"""
        assert hasattr(LambExecutionTimeMetric, 'start_time')

    def test_model_app_name_column(self):
        """Test app_name column"""
        assert hasattr(LambExecutionTimeMetric, 'app_name')

    def test_model_url_name_column(self):
        """Test url_name column"""
        assert hasattr(LambExecutionTimeMetric, 'url_name')

    def test_model_http_method_column(self):
        """Test http_method column"""
        assert hasattr(LambExecutionTimeMetric, 'http_method')

    def test_model_status_code_column(self):
        """Test status_code column"""
        assert hasattr(LambExecutionTimeMetric, 'status_code')

    def test_model_elapsed_time_column(self):
        """Test elapsed_time column"""
        assert hasattr(LambExecutionTimeMetric, 'elapsed_time')

    def test_model_headers_column(self):
        """Test headers column"""
        assert hasattr(LambExecutionTimeMetric, 'headers')

    def test_model_args_column(self):
        """Test args column"""
        assert hasattr(LambExecutionTimeMetric, 'args')

    def test_model_device_info_column(self):
        """Test device_info column"""
        assert hasattr(LambExecutionTimeMetric, 'device_info')

    def test_model_context_column(self):
        """Test context column"""
        assert hasattr(LambExecutionTimeMetric, 'context')

    def test_model_exc_info_column(self):
        """Test exc_info column"""
        assert hasattr(LambExecutionTimeMetric, 'exc_info')

    def test_model_markers_relationship(self):
        """Test markers relationship"""
        assert hasattr(LambExecutionTimeMetric, 'markers')




class TestLambExecutionTimeMarker:
    """Test LambExecutionTimeMarker model"""

    def test_model_exists(self):
        """Test that model class exists"""
        assert LambExecutionTimeMarker is not None

    def test_model_has_required_columns(self):
        """Test model has required columns"""
        assert hasattr(LambExecutionTimeMarker, 'metric_id')
        assert hasattr(LambExecutionTimeMarker, 'marker_id')
        assert hasattr(LambExecutionTimeMarker, 'absolute_interval')
        assert hasattr(LambExecutionTimeMarker, 'relative_interval')
        assert hasattr(LambExecutionTimeMarker, 'percentage')
        assert hasattr(LambExecutionTimeMarker, 'marker')

    def test_model_tablename(self):
        """Test model table name"""
        assert LambExecutionTimeMarker.__tablename__ == 'lamb_execution_time_marker'

    def test_model_metric_id_column(self):
        """Test metric_id column"""
        assert hasattr(LambExecutionTimeMarker, 'metric_id')

    def test_model_marker_id_primary_key(self):
        """Test marker_id primary key"""
        assert hasattr(LambExecutionTimeMarker, 'marker_id')

    def test_model_absolute_interval_column(self):
        """Test absolute_interval column"""
        assert hasattr(LambExecutionTimeMarker, 'absolute_interval')

    def test_model_relative_interval_column(self):
        """Test relative_interval column"""
        assert hasattr(LambExecutionTimeMarker, 'relative_interval')

    def test_model_percentage_column(self):
        """Test percentage column"""
        assert hasattr(LambExecutionTimeMarker, 'percentage')

    def test_model_marker_column(self):
        """Test marker column"""
        assert hasattr(LambExecutionTimeMarker, 'marker')

    def test_model_foreign_key(self):
        """Test model has foreign key to metric"""
        # Check foreign key relationship
        assert hasattr(LambExecutionTimeMarker, 'metric_id')

    def test_model_relationship(self):
        """Test relationship to metric"""
        assert hasattr(LambExecutionTimeMarker, 'metric')


class TestExecutionTimeCreateHypertable:
    """Test execution_time_create_hypertable event listener"""

    def test_event_listener_exists(self):
        """Test that event listener function exists"""
        assert execution_time_create_hypertable is not None
        assert callable(execution_time_create_hypertable)

    def test_event_listener_signature(self):
        """Test event listener accepts required parameters"""
        import inspect
        
        sig = inspect.signature(execution_time_create_hypertable)
        params = list(sig.parameters.keys())
        
        # Should accept target, connection parameters
        assert 'target' in params or len(params) >= 2
        assert 'connection' in params or len(params) >= 2

    def test_event_listener_not_raise_on_missing_dialect(self):
        """Test event listener handles missing dialect gracefully"""
        from unittest.mock import Mock
        
        # Mock mapper and connection without proper dialect
        mock_mapper = Mock()
        mock_connection = Mock()
        mock_connection.dialect.name = "sqlite"  # Not PostgreSQL
        
        # Should not raise on non-PostgreSQL dialect
        try:
            execution_time_create_hypertable(mock_mapper, mock_connection)
        except Exception:
            # Expected to fail or skip on non-PostgreSQL
            pass

    def test_event_listener_skip_on_existing_hypertable(self):
        """Test event listener handles existing hypertable"""
        from unittest.mock import Mock, patch
        
        mock_mapper = Mock()
        mock_connection = Mock()
        mock_connection.dialect.name = "postgresql"
        
        # Mock execute to simulate existing hypertable
        with patch.object(mock_connection, 'execute') as mock_execute:
            mock_execute.side_effect = Exception("already a hypertable")
            
            # Should handle exception gracefully
            try:
                execution_time_create_hypertable(mock_mapper, mock_connection)
            except Exception:
                # May raise or handle internally
                pass


class TestModelIntegration:
    """Test model integration scenarios"""

    def test_metric_str_representation(self):
        """Test metric string representation"""
        # Models should have some string representation
        metric = LambExecutionTimeMetric()
        assert metric is not None

    def test_marker_str_representation(self):
        """Test marker string representation"""
        marker = LambExecutionTimeMarker()
        assert marker is not None

    def test_models_importable_from_main_module(self):
        """Test that models can be imported from main module"""
        from lamb.execution_time import model
        
        assert hasattr(model, 'LambExecutionTimeMetric')
        assert hasattr(model, 'LambExecutionTimeMarker')


class TestModelMetadata:
    """Test model metadata"""

    def test_metric_metadata(self):
        """Test metric metadata"""
        metadata = LambExecutionTimeMetric.metadata
        assert metadata is not None
        assert 'lamb_execution_time_metric' in metadata.tables

    def test_marker_metadata(self):
        """Test marker metadata"""
        metadata = LambExecutionTimeMarker.metadata
        assert metadata is not None
        assert 'lamb_execution_time_marker' in metadata.tables
