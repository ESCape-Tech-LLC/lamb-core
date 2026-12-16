"""
Parallel performance tests for validators and transformers.

Tests parallel execution performance using ThreadPoolExecutor and ProcessPoolExecutor.
Separated from main performance tests for better organization and selective running.

Usage:
    # Run all parallel tests
    pytest tests/performance/test_parallel_validation.py -v -s

    # Run with verbose logging
    pytest tests/performance/test_parallel_validation.py -v -s --log-cli-level=INFO
"""

import logging
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import pytest
from django.conf import settings

from lamb.utils.dpath import adapt_dict_impl, dpath_value
from lamb.utils.validators import (
    validate_email,
    validate_ip_address,
    validate_phone_number,
)

logger = logging.getLogger(__name__)

pytestmark = pytest.mark.performance


# =============================================================================
# PARALLEL VALIDATION TESTS
# =============================================================================


class TestParallelValidation:
    """Performance tests for parallel validation with ThreadPoolExecutor and ProcessPoolExecutor"""

    @classmethod
    def setup_class(cls):
        """Setup test data for parallel testing"""
        cls._original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)

        # Complex nested data structure for dpath tests
        cls.complex_data = {
            "user": {
                "email": "user@example.com",
                "profile": {
                    "age": "25",
                    "birth_date": "1999-01-15",
                    "active": "true",
                },
                "settings": {
                    "notifications": {
                        "email": "yes",
                        "sms": "no",
                    },
                    "limits": {
                        "max_items": "100",
                        "timeout": "30.5",
                    },
                },
            },
            "metadata": {
                "ip_address": "192.168.1.1",
                "request_url": "https://api.example.com/v1/users",
                "phone": "+12025550123",
            },
        }

        # Prepare validation tasks
        cls.validation_tasks = []
        for i in range(100):
            cls.validation_tasks.append(("user/email", "validate_email"))
            cls.validation_tasks.append(("metadata/ip_address", "validate_ip_address"))
            cls.validation_tasks.append(("metadata/phone", "validate_phone_number"))

    @classmethod
    def teardown_class(cls):
        """Restore original settings"""
        if cls._original_engine is not None:
            settings.LAMB_DPATH_DICT_ENGINE = cls._original_engine
        elif hasattr(settings, "LAMB_DPATH_DICT_ENGINE"):
            delattr(settings, "LAMB_DPATH_DICT_ENGINE")
        adapt_dict_impl()

    def _switch_engine(self, engine_name: str):
        """Switch dpath engine"""
        settings.LAMB_DPATH_DICT_ENGINE = engine_name
        adapt_dict_impl()

    def test_thread_pool_validation(self):
        """Performance test for parallel validation with ThreadPoolExecutor (4 workers)"""
        self._switch_engine("dpath")

        def validate_task(task):
            path, validator_name = task
            value = dpath_value(self.complex_data, path)
            if validator_name == "validate_email":
                return validate_email(value)
            elif validator_name == "validate_ip_address":
                return validate_ip_address(value)
            elif validator_name == "validate_phone_number":
                return validate_phone_number(value)
            else:
                raise ValueError(f"Unknown validator: {validator_name}")

        # Sequential execution
        start_time = time.perf_counter()
        for task in self.validation_tasks:
            validate_task(task)
        sequential_elapsed = time.perf_counter() - start_time

        # Parallel execution with ThreadPoolExecutor (4 workers)
        start_time = time.perf_counter()
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(validate_task, self.validation_tasks))
        parallel_elapsed = time.perf_counter() - start_time

        logger.info("ThreadPool validation (%d tasks):", len(self.validation_tasks))
        logger.info("  Sequential: %.6fs", sequential_elapsed)
        logger.info("  Parallel (4 workers): %.6fs", parallel_elapsed)

        if sequential_elapsed > 0 and parallel_elapsed > 0:
            speedup = sequential_elapsed / parallel_elapsed
            logger.info("  Speedup: %.2fx", speedup)

        assert sequential_elapsed > 0
        assert parallel_elapsed > 0

    def test_process_pool_validation(self):
        """Performance test for parallel validation with ProcessPoolExecutor (4 workers).

        Note: ProcessPoolExecutor has significant overhead for simple validation functions.
        This test documents that behavior. For CPU-intensive operations, multiprocessing
        would show better speedup.
        """
        # Simple validators are I/O-bound, not CPU-bound, so multiprocessing
        # adds overhead without benefit. This test documents that behavior.

        # Prepare simple validation tasks (no dpath to avoid serialization issues)
        emails = ["user@example.com"] * 300

        # Sequential execution
        start_time = time.perf_counter()
        for email in emails:
            validate_email(email)
        sequential_elapsed = time.perf_counter() - start_time

        # Parallel execution with ProcessPoolExecutor (4 workers)
        start_time = time.perf_counter()
        with ProcessPoolExecutor(max_workers=4) as executor:
            list(executor.map(validate_email, emails))
        parallel_elapsed = time.perf_counter() - start_time

        logger.info("ProcessPool validation (%d tasks):", len(emails))
        logger.info("  Sequential: %.6fs", sequential_elapsed)
        logger.info("  Parallel (4 workers): %.6fs", parallel_elapsed)

        if sequential_elapsed > 0 and parallel_elapsed > 0:
            speedup = sequential_elapsed / parallel_elapsed
            logger.info("  Speedup: %.2fx (note: <1.0 means overhead > benefit)", speedup)

        assert sequential_elapsed > 0
        assert parallel_elapsed > 0

    def test_parallel_validation_comparison_summary(self):
        """Print comprehensive parallel validation performance summary"""
        self._switch_engine("dpath")

        # Test different worker counts
        worker_counts = [1, 2, 4, 8]
        results = {}

        def validate_task(task):
            path, validator_name = task
            value = dpath_value(self.complex_data, path)
            if validator_name == "validate_email":
                return validate_email(value)
            elif validator_name == "validate_ip_address":
                return validate_ip_address(value)
            elif validator_name == "validate_phone_number":
                return validate_phone_number(value)
            else:
                raise ValueError(f"Unknown validator: {validator_name}")

        # Sequential execution (baseline)
        start_time = time.perf_counter()
        for task in self.validation_tasks:
            validate_task(task)
        sequential_elapsed = time.perf_counter() - start_time
        results["sequential"] = {
            "elapsed": sequential_elapsed,
            "ops_per_sec": len(self.validation_tasks) / sequential_elapsed,
        }

        # Parallel execution with different worker counts
        for workers in worker_counts:
            start_time = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as executor:
                list(executor.map(validate_task, self.validation_tasks))
            parallel_elapsed = time.perf_counter() - start_time
            results[f"thread_{workers}"] = {
                "elapsed": parallel_elapsed,
                "ops_per_sec": len(self.validation_tasks) / parallel_elapsed,
            }

        # Log comparison summary
        logger.info("=== PARALLEL VALIDATION PERFORMANCE SUMMARY ===")
        logger.info("Tasks: %d", len(self.validation_tasks))
        logger.info("")

        logger.info("Performance ranking (ops/s):")
        sorted_results = sorted(results.items(), key=lambda x: x[1]["ops_per_sec"], reverse=True)
        for rank, (name, data) in enumerate(sorted_results, 1):
            logger.info("  %d. %-15s: %8.0f ops/s (%.6fs)", rank, name, data["ops_per_sec"], data["elapsed"])

        # Find best configuration
        best_config = max(results.items(), key=lambda x: x[1]["ops_per_sec"])
        logger.info("")
        logger.info("Best configuration: %s (%.0f ops/s)", best_config[0], best_config[1]["ops_per_sec"])

        if results["sequential"]["ops_per_sec"] > 0:
            max_speedup = best_config[1]["ops_per_sec"] / results["sequential"]["ops_per_sec"]
            logger.info("Max speedup vs sequential: %.2fx", max_speedup)

        logger.info("=== END PERFORMANCE SUMMARY ===")


# =============================================================================
# SIMULATED POOL VALIDATION TESTS
# =============================================================================


class TestSimulatedPoolValidation:
    """Performance tests SIMULATING pooled validation with a thread pool.

    Renamed in wave 2: the old `TestPooledValidation` / `test_pooled_validation_performance`
    names implied real connection pooling, but no Redis/DB pool is involved — the
    "pooling" is just a ThreadPoolExecutor. See tests/TODO.md Recently Fixed #18.
    """

    def test_simulated_pool_validation_performance(self):
        """Test validation throughput under a 10-worker thread pool (SIMULATED pooling — no real connection pool)"""
        # This test demonstrates a worker-pool simulation for validation services.
        # In real applications, this would use Redis/DB connection pools.

        # Simulate pooled validation (without actual DB/Redis connection)
        emails = ["user@example.com"] * 500

        # Sequential validation
        start_time = time.perf_counter()
        for email in emails:
            validate_email(email)
        sequential_elapsed = time.perf_counter() - start_time

        # Pooled validation (simulated with ThreadPoolExecutor)
        start_time = time.perf_counter()
        with ThreadPoolExecutor(max_workers=10) as executor:
            list(executor.map(validate_email, emails))
        pooled_elapsed = time.perf_counter() - start_time

        logger.info("Pooled validation (%d tasks):", len(emails))
        logger.info("  Sequential: %.6fs", sequential_elapsed)
        logger.info("  Pooled (10 workers): %.6fs", pooled_elapsed)

        if sequential_elapsed > 0 and pooled_elapsed > 0:
            speedup = sequential_elapsed / pooled_elapsed
            logger.info("  Speedup: %.2fx", speedup)

        assert sequential_elapsed > 0
        assert pooled_elapsed > 0
