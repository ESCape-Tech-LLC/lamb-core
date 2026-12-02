"""
Performance tests for JSON encoder.

Tests JsonEncoder performance with various data sizes and types.

Usage:
    pytest tests/performance/test_json_encoder_performance.py -v -s
    pytest tests/performance/test_json_encoder_performance.py -v --log-cli-level=INFO
"""

import dataclasses
import datetime
import json
import logging
import time
from decimal import Decimal
from typing import Any

import pytest

from lamb.json.encoder import JsonEncoder

logger = logging.getLogger(__name__)


class TestJsonEncoderPerformance:
    """Performance tests for JsonEncoder"""

    @classmethod
    def setup_class(cls):
        """Setup test data for performance testing"""
        cls.small_dict = {"key": "value", "number": 42}
        cls.medium_dict = cls._generate_dict(100)
        cls.large_dict = cls._generate_dict(1000)
        
        cls.small_list = list(range(10))
        cls.medium_list = list(range(1000))
        cls.large_list = list(range(10000))

    @staticmethod
    def _generate_dict(size: int) -> dict[str, Any]:
        """Generate a dictionary with specified size"""
        return {f"key_{i}": f"value_{i}" for i in range(size)}

    @pytest.mark.parametrize("iterations", [1000, 10000, 100000])
    def test_performance_encode_simple_dict(self, iterations):
        """Performance test for encoding simple dictionaries"""
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(self.small_dict, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Simple dict (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000])
    def test_performance_encode_medium_dict(self, iterations):
        """Performance test for encoding medium dictionaries"""
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(self.medium_dict, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Medium dict (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [100, 1000])
    def test_performance_encode_large_dict(self, iterations):
        """Performance test for encoding large dictionaries"""
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(self.large_dict, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Large dict (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000, 100000])
    def test_performance_encode_list(self, iterations):
        """Performance test for encoding lists"""
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(self.medium_list, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Medium list (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000])
    def test_performance_encode_datetime(self, iterations):
        """Performance test for encoding datetime objects"""
        dt = datetime.datetime(2024, 1, 15, 10, 30, 45, 123456)
        test_obj = {"timestamp": dt, "data": "value"}
        
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(test_obj, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Datetime encoding (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000])
    def test_performance_encode_decimal(self, iterations):
        """Performance test for encoding Decimal objects"""
        decimal_val = Decimal("123.456789")
        test_obj = {"price": decimal_val, "quantity": 10}
        
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(test_obj, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Decimal encoding (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000])
    def test_performance_encode_uuid(self, iterations):
        """Performance test for encoding UUID objects"""
        import uuid
        uid = uuid.uuid4()
        test_obj = {"id": uid, "name": "test"}
        
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(test_obj, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("UUID encoding (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000])
    def test_performance_encode_dataclass(self, iterations):
        """Performance test for encoding dataclass objects"""
        @dataclasses.dataclass
        class TestData:
            name: str
            value: int
            timestamp: datetime.datetime
        
        obj = TestData(name="test", value=42, timestamp=datetime.datetime.now())
        test_obj = {"data": obj, "count": 1}
        
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(test_obj, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Dataclass encoding (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [1000, 10000])
    def test_performance_encode_nested_structure(self, iterations):
        """Performance test for encoding deeply nested structures"""
        nested = {
            "level1": {
                "level2": {
                    "level3": {
                        "data": list(range(100)),
                        "timestamp": datetime.datetime.now(),
                        "price": Decimal("99.99")
                    }
                }
            }
        }
        
        start_time = time.perf_counter()
        for _ in range(iterations):
            json.dumps(nested, cls=JsonEncoder)
        elapsed = time.perf_counter() - start_time

        logger.info("Nested structure (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations/elapsed)
        assert elapsed > 0

    def test_performance_comparison_summary(self):
        """Log comprehensive performance comparison summary"""
        iterations = 5000
        test_cases = [
            ("simple_dict", self.small_dict),
            ("medium_dict", self.medium_dict),
            ("large_dict", self.large_dict),
            ("datetime", {"timestamp": datetime.datetime.now()}),
            ("decimal", {"price": Decimal("123.45")}),
        ]

        logger.info("=== JSON ENCODER PERFORMANCE SUMMARY ===")
        for name, obj in test_cases:
            start = time.perf_counter()
            for _ in range(iterations):
                json.dumps(obj, cls=JsonEncoder)
            elapsed = time.perf_counter() - start
            logger.info("%s (%d iter): %.6fs (%.0f ops/s)", name, iterations, elapsed, iterations/elapsed)
