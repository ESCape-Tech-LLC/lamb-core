"""
Tests for lamb/execution_time/model.py

Covers: the SQLAlchemy schema contract via __table__/metadata/relationships
(no live DB), LambExecutionTimeMarker.__str__, the full_name hybrid,
__init__ defaults, and the hypertable DDL event listener.
"""

import inspect
from unittest.mock import Mock

import pytest
from django.test import override_settings
from sqlalchemy import FLOAT, JSON, SMALLINT, VARCHAR
from sqlalchemy import inspect as sa_inspect

from lamb.exc import ImproperlyConfiguredError
from lamb.execution_time.model import (
    LambExecutionTimeMarker,
    LambExecutionTimeMetric,
    execution_time_create_hypertable,
)


class TestLambExecutionTimeMetric:
    """Schema contract of LambExecutionTimeMetric via __table__/metadata (no live DB)."""

    def test_tablename(self):
        """Table name matches the persisted contract"""
        assert LambExecutionTimeMetric.__tablename__ == "lamb_execution_time_metric"

    def test_primary_key_composite(self):
        """PK is the composite (metric_id, start_time)"""
        primary_key = {column.name for column in LambExecutionTimeMetric.__table__.primary_key}
        assert primary_key == {"metric_id", "start_time"}

    @pytest.mark.parametrize(
        ("column_name", "column_type", "nullable"),
        [
            ("elapsed_time", FLOAT, False),
            ("status_code", SMALLINT, True),
            ("context", JSON, True),
            ("exc_info", JSON, True),
        ],
    )
    def test_key_column_types(self, column_name, column_type, nullable):
        """Key columns carry the expected SQL type and nullability"""
        column = LambExecutionTimeMetric.__table__.c[column_name]
        assert isinstance(column.type, column_type)
        assert column.nullable is nullable

    def test_server_defaults(self):
        """elapsed_time carries default 0.0 (+ server_default); device_info is
        non-nullable with a server_default ('{}'::JSONB)"""
        table = LambExecutionTimeMetric.__table__
        assert table.c.elapsed_time.default is not None
        assert table.c.elapsed_time.default.arg == 0.0
        assert table.c.elapsed_time.server_default is not None
        assert table.c.device_info.nullable is False
        assert table.c.device_info.server_default is not None

    def test_start_time_index_descending(self):
        """lamb_execution_time_metric_start_time_idx exists on start_time DESC"""
        indexes = {index.name: index for index in LambExecutionTimeMetric.__table__.indexes}
        assert "lamb_execution_time_metric_start_time_idx" in indexes
        index = indexes["lamb_execution_time_metric_start_time_idx"]
        assert [column.name for column in index.columns] == ["start_time"]
        assert "DESC" in str(index.expressions[0]).upper()

    def test_markers_relationship(self):
        """markers -> LambExecutionTimeMarker (list, back-populated), no live DB"""
        relation = sa_inspect(LambExecutionTimeMetric).relationships["markers"]
        assert relation.mapper.class_ is LambExecutionTimeMarker
        assert relation.uselist is True
        assert relation.back_populates == "metric"

    @pytest.mark.parametrize(
        ("app_name", "url_name", "expected"),
        [
            ("api", "ping", "api:ping"),
            (None, "ping", "ping"),
            ("api", None, "api"),
            (None, None, ""),
        ],
    )
    def test_full_name_hybrid(self, app_name, url_name, expected):
        """full_name joins the non-None app/url components with ':' (compact drops None)"""
        metric = LambExecutionTimeMetric()
        metric.app_name = app_name
        metric.url_name = url_name
        assert metric.full_name == expected

    def test_init_defaults(self):
        """__init__ seeds INVALID endpoint names and elapsed_time=-1.0 (model.py:91-104)"""
        metric = LambExecutionTimeMetric()
        assert metric.app_name == "INVALID"
        assert metric.url_name == "INVALID"
        assert metric.elapsed_time == -1.0
        assert metric.http_method is None
        assert metric.status_code is None


class TestLambExecutionTimeMarker:
    """Schema contract of LambExecutionTimeMarker via __table__/metadata (no live DB)."""

    def test_tablename(self):
        """Table name matches the persisted contract"""
        assert LambExecutionTimeMarker.__tablename__ == "lamb_execution_time_marker"

    def test_primary_key(self):
        """PK is the single marker_id column"""
        primary_key = {column.name for column in LambExecutionTimeMarker.__table__.primary_key}
        assert primary_key == {"marker_id"}

    def test_metric_id_non_nullable(self):
        """metric_id is a required (non-nullable) column"""
        assert LambExecutionTimeMarker.__table__.c.metric_id.nullable is False

    @pytest.mark.parametrize("column_name", ["absolute_interval", "relative_interval", "percentage"])
    def test_numeric_columns_float_non_nullable(self, column_name):
        """The three numeric columns are non-nullable FLOAT"""
        column = LambExecutionTimeMarker.__table__.c[column_name]
        assert isinstance(column.type, FLOAT)
        assert column.nullable is False

    def test_marker_column_varchar_nullable(self):
        """marker is a nullable VARCHAR (the __str__ 'marker' fallback covers None/'')"""
        column = LambExecutionTimeMarker.__table__.c.marker
        assert isinstance(column.type, VARCHAR)
        assert column.nullable is True

    def test_metric_id_index(self):
        """lamb_execution_time_marker_metric_id_idx exists on metric_id"""
        indexes = {index.name: index for index in LambExecutionTimeMarker.__table__.indexes}
        assert "lamb_execution_time_marker_metric_id_idx" in indexes
        assert [column.name for column in indexes["lamb_execution_time_marker_metric_id_idx"].columns] == ["metric_id"]

    def test_metric_relationship(self):
        """metric -> LambExecutionTimeMetric (single, back-populated), no live DB"""
        relation = sa_inspect(LambExecutionTimeMarker).relationships["metric"]
        assert relation.mapper.class_ is LambExecutionTimeMetric
        assert relation.uselist is False
        assert relation.back_populates == "markers"


class TestLambExecutionTimeMarkerStr:
    """Direct tests for LambExecutionTimeMarker.__str__ (added in fix/execution_time)"""

    @staticmethod
    def _marker(**kwargs) -> LambExecutionTimeMarker:
        """Build a marker with the numeric fields __str__ needs"""
        marker = LambExecutionTimeMarker()
        marker.absolute_interval = 0.1
        marker.relative_interval = 0.1
        marker.percentage = 50.0
        for key, value in kwargs.items():
            setattr(marker, key, value)
        return marker

    def test_str_format_with_label(self):
        """Format: '{marker}: {relative:.6f} sec. [{percentage:.2f}%] ({absolute:.6f} sec.)'"""
        marker = self._marker(marker="step1", absolute_interval=0.2, relative_interval=0.1, percentage=25.5)
        assert str(marker) == "step1: 0.100000 sec. [25.50%] (0.200000 sec.)"

    def test_str_falls_back_to_marker_label_when_none(self):
        """marker=None -> the label falls back to 'marker'"""
        marker = self._marker(marker=None)
        assert str(marker) == "marker: 0.100000 sec. [50.00%] (0.100000 sec.)"

    def test_str_falls_back_to_marker_label_when_empty_string(self):
        """marker='' (falsy) -> the label falls back to 'marker'"""
        marker = self._marker(marker="")
        assert str(marker) == "marker: 0.100000 sec. [50.00%] (0.100000 sec.)"


class TestExecutionTimeCreateHypertable:
    """DDL contract of the execution_time_create_hypertable listener (mock connection, no live DB)."""

    def test_signature(self):
        """Event listener exposes the (target, connection, **kwargs) contract"""
        parameters = list(inspect.signature(execution_time_create_hypertable).parameters)
        assert parameters == ["target", "connection", "kwargs"]

    def test_noop_when_timescale_disabled(self):
        """LAMB_EXECUTION_TIME_TIMESCALE=False -> no DDL is executed (model.py:126-127)"""
        with override_settings(LAMB_EXECUTION_TIME_TIMESCALE=False):
            connection = Mock()
            execution_time_create_hypertable(LambExecutionTimeMetric.__table__, connection)
        connection.execute.assert_not_called()

    def test_executes_full_statement_when_enabled(self):
        """Timescale enabled -> one execute() carrying hypertable + retention + compress DDL"""
        with override_settings(
            LAMB_EXECUTION_TIME_TIMESCALE=True,
            LAMB_EXECUTION_TIME_TIMESCALE_CHUNK_INTERVAL="1 week",
            LAMB_EXECUTION_TIME_TIMESCALE_RETENTION_INTERVAL="30 days",
            LAMB_EXECUTION_TIME_TIMESCALE_COMPRESS_AFTER="7 days",
        ):
            connection = Mock()
            execution_time_create_hypertable(LambExecutionTimeMetric.__table__, connection)

        connection.execute.assert_called_once()
        statement = str(connection.execute.call_args.args[0])
        assert "create_hypertable('lamb_execution_time_metric','start_time'" in statement
        assert "INTERVAL '1 week'" in statement
        assert "add_retention_policy" in statement
        assert "INTERVAL '30 days'" in statement
        assert "add_compression_policy" in statement
        assert "INTERVAL '7 days'" in statement

    def test_execute_failure_wrapped_with_cause(self):
        """DDL failure -> ImproperlyConfiguredError with the DB error preserved in __cause__
        (model.py:143-149)"""
        boom = RuntimeError("extension not installed")
        with override_settings(
            LAMB_EXECUTION_TIME_TIMESCALE=True,
            LAMB_EXECUTION_TIME_TIMESCALE_CHUNK_INTERVAL="1 week",
        ):
            connection = Mock()
            connection.execute.side_effect = boom
            with pytest.raises(ImproperlyConfiguredError) as exc_info:
                execution_time_create_hypertable(LambExecutionTimeMetric.__table__, connection)
        assert exc_info.value.__cause__ is boom


class TestModelMetadata:
    """Test model metadata"""

    def test_metric_metadata(self):
        """Test metric metadata"""
        metadata = LambExecutionTimeMetric.metadata
        assert metadata is not None
        assert "lamb_execution_time_metric" in metadata.tables

    def test_marker_metadata(self):
        """Test marker metadata"""
        metadata = LambExecutionTimeMarker.metadata
        assert metadata is not None
        assert "lamb_execution_time_marker" in metadata.tables
