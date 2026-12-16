"""
Performance tests for dpath utilities.

Tests dpath performance with various iteration counts.

Usage:
    pytest tests/performance/test_dpath_performance.py -v -s
    pytest tests/performance/test_dpath_performance.py -v --log-cli-level=INFO
"""

import logging
import time
from typing import Any

import pytest
from django.conf import settings

from lamb.utils.dpath import adapt_dict_impl, dpath_value

logger = logging.getLogger(__name__)


class TestDpathPerformanceBenchmark:
    """Performance benchmarking tests for dpath engines with various iteration counts

    Note: These tests are for architectural analysis and performance comparison.
    Run with: pytest tests/performance/test_dpath_performance.py -v
    """

    @classmethod
    def setup_class(cls):
        """Setup test data for performance testing"""
        cls._original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)

        # Generate test data structures
        cls.small_dict = cls._generate_nested_dict(5, 2)  # ~25 elements
        cls.medium_dict = cls._generate_nested_dict(8, 3)  # ~512 elements
        cls.large_dict = cls._generate_nested_dict(10, 4)  # ~10000 elements

    @classmethod
    def teardown_class(cls):
        """Restore original settings"""
        if cls._original_engine is not None:
            settings.LAMB_DPATH_DICT_ENGINE = cls._original_engine
        elif hasattr(settings, "LAMB_DPATH_DICT_ENGINE"):
            delattr(settings, "LAMB_DPATH_DICT_ENGINE")
        adapt_dict_impl()

    @staticmethod
    def _generate_nested_dict(width: int, depth: int) -> dict[str, Any]:
        """Generate a nested dictionary structure for testing"""
        if depth <= 0:
            return {f"key_{i}": f"value_{i}" for i in range(width)}

        result = {}
        for i in range(width):
            result[f"level_{depth}_key_{i}"] = TestDpathPerformanceBenchmark._generate_nested_dict(width, depth - 1)
        return result

    def _switch_engine(self, engine_name: str):
        """Switch dpath engine"""
        settings.LAMB_DPATH_DICT_ENGINE = engine_name
        adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [100, 1000, 5000])
    def test_performance_simple_access_dpath(self, iterations):
        """Performance test for simple access with dpath engine

        Note: Reduced iterations for faster CI runs.
        For detailed benchmarks, use @pytest.mark.benchmark or run manually.
        """
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")

            # Use string path for dpath engine
            path = "level_3_key_0/level_2_key_0/level_1_key_0/key_0"

            start_time = time.perf_counter()
            for _ in range(iterations):
                dpath_value(self.medium_dict, path)
            elapsed = time.perf_counter() - start_time

            logger.info("Dpath engine (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations / elapsed)

            # Performance should be reasonable (adjust threshold as needed)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [100, 1000, 5000])
    def test_performance_simple_access_reduce(self, iterations):
        """Performance test for simple access with reduce engine"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("reduce")

            # Use list path for reduce engine
            path = ["level_3_key_0", "level_2_key_0", "level_1_key_0", "key_0"]

            start_time = time.perf_counter()
            for _ in range(iterations):
                dpath_value(self.medium_dict, path)
            elapsed = time.perf_counter() - start_time

            logger.info("Reduce engine (%d iterations): %.6fs (%.0f ops/s)", iterations, elapsed, iterations / elapsed)

            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [100, 1000])
    def test_performance_deep_access_comparison(self, iterations):
        """Performance comparison for deep nested access

        Note: Reduced iterations for faster CI runs.
        """
        # Use string path for dpath, list for reduce
        path_dpath = "level_4_key_0/level_3_key_0/level_2_key_0/level_1_key_0/key_0"
        path_reduce = ["level_4_key_0", "level_3_key_0", "level_2_key_0", "level_1_key_0", "key_0"]

        results = {}

        for engine in ["dpath", "reduce"]:
            self._switch_engine(engine)
            path = path_dpath if engine == "dpath" else path_reduce

            start_time = time.perf_counter()
            for _ in range(iterations):
                dpath_value(self.large_dict, path)
            elapsed = time.perf_counter() - start_time

            results[engine] = elapsed
            logger.info("%s engine deep access (%d iterations): %.6fs", engine, iterations, elapsed)

        # Both engines should complete successfully
        assert results["dpath"] > 0
        assert results["reduce"] > 0

    @pytest.mark.parametrize("iterations", [100, 1000])
    def test_performance_with_type_conversion(self, iterations):
        """Performance test with type conversion"""
        test_data = {"number": "12345", "nested": {"value": "67890"}}
        path = "number"

        results = {}

        for engine in ["dpath", "reduce"]:
            self._switch_engine(engine)

            start_time = time.perf_counter()
            for _ in range(iterations):
                dpath_value(test_data, path, int)
            elapsed = time.perf_counter() - start_time

            results[engine] = elapsed
            logger.info("%s engine type conversion (%d iterations): %.6fs", engine, iterations, elapsed)

        assert results["dpath"] > 0
        assert results["reduce"] > 0

    def test_performance_comparison_summary(self):
        """Print comprehensive performance comparison summary

        Note: Reduced iterations for faster CI runs.
        For detailed benchmarks, run manually with higher iterations.
        """
        iterations = 1000
        # NOTE (wave 2): the "deep_access" scenario used to reuse the exact same
        # path/dict as "simple_access" (identical scenario under two names) —
        # it now benchmarks a genuinely deeper path on large_dict. The test
        # remains logging-only per stakeholder deferral. See tests/TODO.md #18.
        scenarios = [
            (
                "simple_access",
                self.medium_dict,
                ["level_3_key_0", "level_2_key_0", "level_1_key_0", "key_0"],
            ),
            (
                "deep_access",
                self.large_dict,
                ["level_4_key_0", "level_3_key_0", "level_2_key_0", "level_1_key_0", "key_0"],
            ),
        ]

        results = {}

        for engine in ["dpath", "reduce"]:
            self._switch_engine(engine)
            engine_results = {}

            for scenario_name, data, path in scenarios:
                start = time.perf_counter()
                for _ in range(iterations):
                    dpath_value(data, path)
                elapsed = time.perf_counter() - start
                engine_results[scenario_name] = elapsed
                logger.info("%s - %s (%d iter): %.6fs", engine, scenario_name, iterations, elapsed)

            results[engine] = engine_results

        # Log comparison
        logger.info("=== PERFORMANCE COMPARISON SUMMARY ===")
        for scenario in results.get("dpath", {}):
            dpath_time = results["dpath"][scenario]
            reduce_time = results["reduce"][scenario]
            if dpath_time > 0:
                ratio = reduce_time / dpath_time
                winner = "dpath" if ratio > 1 else "reduce"
                logger.info("%s:", scenario)
                logger.info("  dpath:   %.6fs", dpath_time)
                logger.info("  reduce:  %.6fs", reduce_time)
                logger.info("  ratio:   %.2fx (%s is faster)", ratio, winner)
