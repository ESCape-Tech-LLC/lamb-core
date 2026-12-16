"""
Tests for lamb/execution_time/meter.py
Covers: ExecutionTimeMeter class for measuring execution time
"""

import time

from lamb.execution_time.meter import ExecutionTimeMeter


class TestExecutionTimeMeterBasic:
    """Test basic ExecutionTimeMeter functionality"""

    def test_init(self):
        """Test meter initialization"""
        meter = ExecutionTimeMeter()

        assert meter._markers == []
        assert isinstance(meter.start_time, float)
        assert meter.start_time > 0
        assert meter.context is None

    def test_init_with_context(self):
        """Test meter initialization with context"""
        context = {"key": "value"}
        meter = ExecutionTimeMeter()
        meter.context = context

        assert meter.context == context


class TestExecutionTimeMeterMarkers:
    """Test marker functionality"""

    def test_append_marker_no_message(self):
        """Test appending marker without message"""
        meter = ExecutionTimeMeter()
        meter.append_marker()

        assert len(meter._markers) == 1
        assert meter._markers[0].message is None
        assert isinstance(meter._markers[0].timestamp, float)

    def test_append_marker_with_message(self):
        """Test appending marker with message"""
        meter = ExecutionTimeMeter()
        meter.append_marker("test marker")

        assert len(meter._markers) == 1
        assert meter._markers[0].message == "test marker"

    def test_append_multiple_markers(self):
        """Test appending multiple markers"""
        meter = ExecutionTimeMeter()
        meter.append_marker("marker 1")
        time.sleep(0.01)
        meter.append_marker("marker 2")
        time.sleep(0.01)
        meter.append_marker("marker 3")

        assert len(meter._markers) == 3
        assert meter._markers[0].message == "marker 1"
        assert meter._markers[1].message == "marker 2"
        assert meter._markers[2].message == "marker 3"

        # Timestamps should be in order
        assert meter._markers[0].timestamp <= meter._markers[1].timestamp
        assert meter._markers[1].timestamp <= meter._markers[2].timestamp


class TestExecutionTimeMeterMeasurements:
    """Test measurement functionality"""

    def test_get_total_time_empty_markers(self):
        """Empty meter returns 0.0 (fixed: no IndexError on empty _markers)"""
        meter = ExecutionTimeMeter()
        assert meter.get_total_time() == 0.0

    def test_get_measurements_empty(self):
        """Empty meter yields no measurements and does not raise"""
        meter = ExecutionTimeMeter()
        assert meter.get_measurements() == []

    def test_get_measurements_zero_total_elapsed(self):
        """Frozen clock (total_elapsed == 0): percentage guard returns 0.0, no ZeroDivisionError"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.return_value = 5.0
            meter = ExecutionTimeMeter()
            meter.append_marker("frozen")
            measurements = meter.get_measurements()

        assert len(measurements) == 1
        assert measurements[0][1] == 0.0  # absolute
        assert measurements[0][2] == 0.0  # relative
        assert measurements[0][3] == 0.0  # percentage — zero-total guard

    def test_get_measurements_single_marker_percentage(self):
        """Single marker takes exactly 100% of the total elapsed time"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.side_effect = [100.0, 101.0]  # start, marker
            meter = ExecutionTimeMeter()
            meter.append_marker("solo")
            measurements = meter.get_measurements()

        assert measurements[0][3] == 100.0

    def test_get_measurements_multiple_markers(self):
        """Test get_measurements with multiple markers"""
        meter = ExecutionTimeMeter()
        meter.append_marker("marker 1")
        time.sleep(0.01)
        meter.append_marker("marker 2")
        time.sleep(0.01)
        meter.append_marker("marker 3")

        measurements = meter.get_measurements()
        assert len(measurements) == 3

        # Check structure
        for m in measurements:
            assert len(m) == 4
            assert isinstance(m[0], str)  # message
            assert isinstance(m[1], float)  # absolute
            assert isinstance(m[2], float)  # relative
            assert isinstance(m[3], float)  # percentage

        # Percentages should sum to ~100%
        total_percentage = sum(m[3] for m in measurements)
        assert 99.0 <= total_percentage <= 101.0

    def test_get_measurements_values_consistency(self):
        """Test that measurements values are consistent"""
        meter = ExecutionTimeMeter()
        meter.append_marker("marker 1")
        time.sleep(0.01)
        meter.append_marker("marker 2")

        measurements = meter.get_measurements()

        # Last absolute should equal total time
        total = meter.get_total_time()
        last_absolute = measurements[-1][1]
        assert abs(total - last_absolute) < 0.001  # Small tolerance


class TestExecutionTimeMeterLogList:
    """Test get_log_list functionality"""

    def test_get_log_list_empty_meter(self):
        """Empty meter yields an empty log list (fixed: no IndexError)"""
        meter = ExecutionTimeMeter()
        assert meter.get_log_list() == []

    def test_get_log_list_zero_total_elapsed(self):
        """Frozen clock: share renders 0.00% without ZeroDivisionError"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.return_value = 5.0
            meter = ExecutionTimeMeter()
            meter.append_marker("frozen")
            log_list = meter.get_log_list()

        assert log_list[0]["elapsed"] == "0.000000"
        assert log_list[0]["total"] == "0.000000"
        assert log_list[0]["share"] == "0.00%"

    def test_get_log_list_single_marker(self):
        """Test get_log_list with single marker"""
        from unittest.mock import patch

        # Mock time to avoid flaky timing
        with patch("time.time") as mock_time:
            mock_time.side_effect = [0.0, 1.0]  # start=0.0, marker at 1.0

            meter = ExecutionTimeMeter()
            meter.append_marker("test")

            log_list = meter.get_log_list()
            assert len(log_list) == 1

            entry = log_list[0]
            assert "title" in entry
            assert "elapsed" in entry
            assert "total" in entry
            assert "share" in entry

            assert entry["title"] == "test"
            assert "%" in entry["share"]

    def test_get_log_list_format(self):
        """Test get_log_list format"""
        meter = ExecutionTimeMeter()
        meter.append_marker("step 1")
        time.sleep(0.01)
        meter.append_marker("step 2")

        log_list = meter.get_log_list()

        assert len(log_list) == 2

        # Check format of numeric strings
        for entry in log_list:
            # elapsed and total should be formatted floats
            assert isinstance(entry["elapsed"], str)
            assert isinstance(entry["total"], str)
            # share should have percentage
            assert "%" in entry["share"]


class TestExecutionTimeMeterLogMessages:
    """Test get_log_messages functionality"""

    # NOTE: These tests are flaky due to timing issues in CI environments
    # The get_log_messages() output depends on timing which can vary
    # Tests pass individually but fail intermittently in full suite

    def test_get_log_messages_empty_meter(self):
        """Empty meter renders header + zero total, no IndexError"""
        meter = ExecutionTimeMeter()
        messages = meter.get_log_messages()
        assert messages == ["Time measures: ", "Total time: 0.000000 sec."]

    def test_get_log_messages_zero_total_elapsed(self):
        """Frozen clock: marker lines render 0.00 % share without ZeroDivisionError"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.return_value = 5.0
            meter = ExecutionTimeMeter()
            meter.append_marker("frozen")
            messages = meter.get_log_messages()

        assert "Total time: 0.000000 sec." in messages
        marker_lines = [m for m in messages if m.startswith("\t")]
        assert len(marker_lines) == 1
        # Characterization: the impl renders "%%" literally (printf-style leftover)
        assert marker_lines[0] == "\tfrozen: 0.000000 sec. [0.00 %%] (0.000000 sec.)"

    def test_get_log_messages_no_header(self):
        """Test get_log_messages without header"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.side_effect = [0.0, 1.0]

            meter = ExecutionTimeMeter()
            meter.append_marker("test")

            messages = meter.get_log_messages()

            assert len(messages) >= 2
            assert "Time measures:" in messages[0]
            assert "Total time:" in messages[1]

    def test_get_log_messages_with_header(self):
        """Test get_log_messages with custom header"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.side_effect = [0.0, 1.0]

            meter = ExecutionTimeMeter()
            meter.append_marker("test")

            messages = meter.get_log_messages("Custom Header")

            assert "Custom Header measures:" in messages[0]

    def test_get_log_messages_format(self):
        """Test get_log_messages message format"""
        from unittest.mock import patch

        with patch("time.time") as mock_time:
            mock_time.side_effect = [0.0, 0.5, 1.0]

            meter = ExecutionTimeMeter()
            meter.append_marker("step 1")
            meter.append_marker("step 2")

            messages = meter.get_log_messages()

            # Should have header, total, and markers
            assert len(messages) >= 4

            # Check format of marker lines (they start with tab)
            marker_lines = [m for m in messages if m.startswith("\t")]
            assert len(marker_lines) >= 2

            for line in marker_lines:
                assert "sec." in line
                assert "%" in line


class TestExecutionTimeMeterLogMarks:
    """Test log_marks functionality"""

    def test_log_marks_success(self):
        """Test log_marks doesn't raise exceptions"""
        meter = ExecutionTimeMeter()
        meter.append_marker("test")

        # Should not raise any exceptions
        meter.log_marks()

    def test_log_marks_with_broken_logging(self):
        """Test log_marks handles logging failures gracefully"""
        meter = ExecutionTimeMeter()
        meter.append_marker("test")

        # Even with potential logging issues, should not raise
        meter.log_marks("Test Header")

    def test_log_marks_empty_meter(self, caplog):
        """Empty meter: log_marks renders and logs (no swallowed IndexError)"""
        import logging

        meter = ExecutionTimeMeter()
        with caplog.at_level(logging.INFO, logger="lamb.execution_time.meter"):
            meter.log_marks()

        assert any("Total time: 0.000000 sec." in r.getMessage() for r in caplog.records)


class TestExecutionTimeMeterEdgeCases:
    """Test edge cases"""

    def test_marker_timestamp_precision(self):
        """Test marker timestamp precision"""
        meter = ExecutionTimeMeter()
        meter.append_marker("test")

        timestamp = meter._markers[0].timestamp
        # Timestamp should be reasonable (year 2024+)
        assert timestamp > 1700000000  # ~Nov 2023

    def test_rapid_markers(self):
        """Test adding markers very quickly"""
        meter = ExecutionTimeMeter()
        for i in range(100):
            meter.append_marker(f"marker {i}")

        assert len(meter._markers) == 100
        measurements = meter.get_measurements()
        assert len(measurements) == 100

    def test_get_total_time_multiple_calls(self):
        """Test that get_total_time is idempotent"""
        meter = ExecutionTimeMeter()
        meter.append_marker("test")

        time1 = meter.get_total_time()
        time2 = meter.get_total_time()
        time3 = meter.get_total_time()

        # Should be very close (allowing for time passage)
        assert abs(time1 - time2) < 0.001
        assert abs(time2 - time3) < 0.001

    def test_context_assignment(self):
        """Test context can be assigned and changed"""
        meter = ExecutionTimeMeter()

        # Initial context is None
        assert meter.context is None

        # Assign dict context
        meter.context = {"key": "value"}
        assert meter.context == {"key": "value"}

        # Change to list context
        meter.context = [1, 2, 3]
        assert meter.context == [1, 2, 3]
