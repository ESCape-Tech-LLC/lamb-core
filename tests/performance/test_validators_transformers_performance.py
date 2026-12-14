"""
Performance tests for validators and transformers with dpath_value.

Tests performance of validation and transformation operations with various data sizes
and parallelism levels.

Usage:
    # Run all tests
    pytest tests/performance/ -v
    
    # Run only performance tests (with marker)
    pytest tests/performance/ -v -m performance
    
    # Run with verbose logging
    pytest tests/performance/test_validators_transformers_performance.py -v -s --log-cli-level=INFO

Note: Default iterations are optimized for CI runs (~1-2 seconds per test class).
      For detailed benchmarking, use --override-ini="addopts=-k 'iterations[10000]'"
"""

import logging
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import pytest
from django.conf import settings

from lamb.utils.dpath import adapt_dict_impl, dpath_value
from lamb.utils.transformers import (
    transform_boolean,
    transform_date,
    transform_datetime,
    transform_uuid,
)
from lamb.utils.validators import (
    validate_email,
    validate_ip_address,
    validate_length,
    validate_phone_number,
    validate_url,
)

logger = logging.getLogger(__name__)

# =============================================================================
# MARKERS
# =============================================================================

pytestmark = pytest.mark.performance


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _mp_validate_task(data, path, validator_name):
    """Standalone function for multiprocessing validation.
    
    Must be at module level to be picklable.
    """
    value = dpath_value(data, path)
    if validator_name == "validate_email":
        return validate_email(value)
    elif validator_name == "validate_ip_address":
        return validate_ip_address(value)
    elif validator_name == "validate_url":
        return validate_url(value)
    elif validator_name == "validate_phone_number":
        return validate_phone_number(value)
    else:
        raise ValueError(f"Unknown validator: {validator_name}")


# Helper transformers for performance testing
def transform_integer(value, default=None):
    """Transform value to integer"""
    if isinstance(value, int):
        return value
    try:
        return int(value)
    except (ValueError, TypeError):
        if default is not None:
            return default
        raise


def transform_float(value, default=None):
    """Transform value to float"""
    if isinstance(value, float):
        return value
    try:
        return float(value)
    except (ValueError, TypeError):
        if default is not None:
            return default
        raise


def transform_string(value, strip=True, default=None):
    """Transform value to string"""
    if value is None:
        if default is not None:
            return default
        return None
    result = str(value)
    if strip:
        result = result.strip()
    return result


def transform_string_enum(value, enum_class, key=None):
    """Transform string to enum value"""
    from enum import Enum
    
    if isinstance(value, Enum):
        return value
    
    try:
        # Try direct enum construction
        return enum_class(value)
    except ValueError:
        # Try case-insensitive lookup for str enums
        if issubclass(enum_class, str):
            for member in enum_class:
                if member.value.lower() == value.lower():
                    return member
        raise ValueError(f"Invalid value '{value}' for enum {enum_class}")


# =============================================================================
# UNIFIED TEST DATA
# =============================================================================

class UnifiedTestData:
    """Unified test data for validators and transformers comparison"""
    
    # Boolean test data
    BOOLEANS = ["true", "false", "1", "0", "yes", "no", "True", "False"]
    
    # Email test data
    EMAILS = [
        "user@example.com",
        "test.user@domain.org",
        "admin@company.co.uk",
        "invalid@",
        "@invalid.com",
        "valid+tag@example.com",
    ]
    
    # URL test data
    URLS = [
        "https://example.com",
        "http://localhost:8000/path?query=value",
        "ftp://files.example.com/file.txt",
        "invalid-url",
        "https://",
        "www.example.com",
    ]
    
    # Phone test data (known to be slower due to complex validation)
    # Using valid international format numbers for sqlalchemy_utils.PhoneNumber
    PHONES = [
        "+12025550123",  # US (valid test number)
        "+442071234567",  # UK (London)
        "+74951234567",  # Russia (Moscow)
        "+33123456789",  # France
        "+493012345678",  # Germany (Berlin)
        "+14155552671",  # US (San Francisco)
    ]
    
    # IP test data
    IPS = [
        "192.168.1.1",
        "10.0.0.1",
        "255.255.255.255",
        "256.1.1.1",
        "invalid",
        "::1",
    ]
    
    # UUID test data
    UUIDS = [
        "123e4567-e89b-12d3-a456-426614174000",
        "550e8400-e29b-41d4-a716-446655440000",
        "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
        "invalid-uuid",
        "not-a-uuid",
        "12345678-1234-1234-1234-123456789012",
    ]
    
    # Integer test data
    INTEGERS = ["123", "456", "789", "-100", "0", "999999", "  42  "]
    
    # Float test data
    FLOATS = ["3.14", "2.718", "-1.5", "0.0", "100.001", "  3.14  "]
    
    # Datetime test data
    DATETIMES = [
        "2024-01-15 10:30:45",
        "2024-12-31 23:59:59",
        "2024-06-15T12:00:00",
        "2024-01-01 00:00:00",
    ]
    
    # Date test data
    DATES = [
        "2024-01-15",
        "2024-12-31",
        "2024-06-15",
        "2024-01-01",
    ]
    
    # String test data
    STRINGS = [
        "hello",
        "  world  ",
        "UPPERCASE",
        "lowercase",
        "MiXeD CaSe",
    ]
    
    # Enum test data (using a proper Enum)
    from enum import Enum
    
    class StatusEnum(str, Enum):
        ACTIVE = "active"
        INACTIVE = "inactive"
        PENDING = "pending"
    
    STATUSES = ["active", "inactive", "pending", "invalid", "unknown", "ACTIVE"]
    
    # Length test data
    STRINGS_FOR_LENGTH = ["short", "medium length string", "very long string with many characters"]
    
    # Complex nested data for dpath tests
    COMPLEX_DATA = {
        "user": {
            "email": "user@example.com",
            "profile": {
                "age": "25",
                "birth_date": "1999-01-15",
                "active": "true",
                "status": "active",
                "id": "123e4567-e89b-12d3-a456-426614174000",
            },
            "settings": {
                "notifications": {
                    "email": "yes",
                    "sms": "no",
                },
                "limits": {
                    "max_items": "100",
                    "timeout": "30.5",
                }
            }
        },
        "metadata": {
            "ip_address": "192.168.1.1",
            "request_url": "https://api.example.com/v1/users",
            "phone": "+12025550123",
        }
    }


# =============================================================================
# VALIDATORS PERFORMANCE TESTS
# =============================================================================

class TestValidatorsPerformance:
    """Performance tests for validators with unified test data"""
    
    # Optimized iterations for CI (reprezentative but fast)
    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_validate_email(self, iterations):
        """Performance test for email validation"""
        start_time = time.perf_counter()
        
        valid_count = 0
        for i in range(iterations):
            email = UnifiedTestData.EMAILS[i % len(UnifiedTestData.EMAILS)]
            try:
                validate_email(email)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Email validation (%d iterations, %d valid): %.6fs (%.0f ops/s)", 
                   iterations, valid_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_validate_url(self, iterations):
        """Performance test for URL validation"""
        start_time = time.perf_counter()
        
        valid_count = 0
        for i in range(iterations):
            url = UnifiedTestData.URLS[i % len(UnifiedTestData.URLS)]
            try:
                validate_url(url)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("URL validation (%d iterations, %d valid): %.6fs (%.0f ops/s)", 
                   iterations, valid_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_validate_phone(self, iterations):
        """Performance test for phone validation (known to be slower)"""
        start_time = time.perf_counter()
        
        valid_count = 0
        for i in range(iterations):
            phone = UnifiedTestData.PHONES[i % len(UnifiedTestData.PHONES)]
            try:
                validate_phone_number(phone)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Phone validation (%d iterations, %d valid): %.6fs (%.0f ops/s)", 
                   iterations, valid_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_validate_ip(self, iterations):
        """Performance test for IP validation"""
        start_time = time.perf_counter()
        
        valid_count = 0
        for i in range(iterations):
            ip = UnifiedTestData.IPS[i % len(UnifiedTestData.IPS)]
            try:
                validate_ip_address(ip)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("IP validation (%d iterations, %d valid): %.6fs (%.0f ops/s)", 
                   iterations, valid_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_validate_length(self, iterations):
        """Performance test for length validation"""
        start_time = time.perf_counter()
        
        valid_count = 0
        for i in range(iterations):
            s = UnifiedTestData.STRINGS_FOR_LENGTH[i % len(UnifiedTestData.STRINGS_FOR_LENGTH)]
            try:
                validate_length(s, min_length=3, max_length=100)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Length validation (%d iterations, %d valid): %.6fs (%.0f ops/s)", 
                   iterations, valid_count, elapsed, ops_per_sec)
        assert elapsed > 0

    def test_validators_performance_comparison_summary(self):
        """Print comprehensive validator performance comparison summary"""
        iterations = 1000
        
        validators = {
            "email": lambda: self._benchmark_validator(validate_email, UnifiedTestData.EMAILS, iterations),
            "url": lambda: self._benchmark_validator(validate_url, UnifiedTestData.URLS, iterations),
            "phone": lambda: self._benchmark_validator(validate_phone_number, UnifiedTestData.PHONES, iterations),
            "ip": lambda: self._benchmark_validator(validate_ip_address, UnifiedTestData.IPS, iterations),
            "length": lambda: self._benchmark_length_validator(iterations),
        }

        results = {}
        
        for name, benchmark_func in validators.items():
            elapsed, ops_per_sec, valid_count = benchmark_func()
            results[name] = {"elapsed": elapsed, "ops_per_sec": ops_per_sec, "valid": valid_count}
            logger.info("%s validation (%d iter, %d valid): %.6fs (%.0f ops/s)", 
                       name, iterations, valid_count, elapsed, ops_per_sec)

        # Log comparison summary
        logger.info("=== VALIDATORS PERFORMANCE COMPARISON SUMMARY ===")
        logger.info("Iterations: %d", iterations)
        logger.info("")
        
        sorted_validators = sorted(results.items(), key=lambda x: x[1]["ops_per_sec"], reverse=True)
        
        logger.info("Performance ranking (ops/s):")
        for rank, (name, data) in enumerate(sorted_validators, 1):
            logger.info("  %d. %-10s: %8.0f ops/s (%.6fs, %d valid)", 
                       rank, name, data["ops_per_sec"], data["elapsed"], data["valid"])
        
        if len(sorted_validators) >= 2:
            fastest = sorted_validators[0]
            slowest = sorted_validators[-1]
            if slowest[1]["ops_per_sec"] > 0:
                speedup = fastest[1]["ops_per_sec"] / slowest[1]["ops_per_sec"]
                logger.info("")
                logger.info("Speedup: %s is %.2fx faster than %s", 
                           fastest[0], speedup, slowest[0])
        
        logger.info("=== END PERFORMANCE SUMMARY ===")
    
    def _benchmark_validator(self, validator, test_data, iterations):
        """Benchmark a validator function"""
        start_time = time.perf_counter()
        valid_count = 0
        
        for i in range(iterations):
            value = test_data[i % len(test_data)]
            try:
                validator(value)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec, valid_count
    
    def _benchmark_length_validator(self, iterations):
        """Benchmark length validator"""
        start_time = time.perf_counter()
        valid_count = 0
        
        for i in range(iterations):
            s = UnifiedTestData.STRINGS_FOR_LENGTH[i % len(UnifiedTestData.STRINGS_FOR_LENGTH)]
            try:
                validate_length(s, min_length=3, max_length=100)
                valid_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec, valid_count


# =============================================================================
# TRANSFORMERS PERFORMANCE TESTS
# =============================================================================

class TestTransformersPerformance:
    """Performance tests for transformers with unified test data"""
    
    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_boolean(self, iterations):
        """Performance test for boolean transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.BOOLEANS[i % len(UnifiedTestData.BOOLEANS)]
            try:
                transform_boolean(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Boolean transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_integer(self, iterations):
        """Performance test for integer transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.INTEGERS[i % len(UnifiedTestData.INTEGERS)]
            try:
                transform_integer(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Integer transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_float(self, iterations):
        """Performance test for float transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.FLOATS[i % len(UnifiedTestData.FLOATS)]
            try:
                transform_float(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Float transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_datetime(self, iterations):
        """Performance test for datetime transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.DATETIMES[i % len(UnifiedTestData.DATETIMES)]
            try:
                transform_datetime(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Datetime transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_date(self, iterations):
        """Performance test for date transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.DATES[i % len(UnifiedTestData.DATES)]
            try:
                transform_date(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("Date transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_uuid(self, iterations):
        """Performance test for UUID transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.UUIDS[i % len(UnifiedTestData.UUIDS)]
            try:
                transform_uuid(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("UUID transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    @pytest.mark.parametrize("iterations", [50, 500, 2000])
    def test_performance_transform_string_enum(self, iterations):
        """Performance test for string enum transformation"""
        start_time = time.perf_counter()
        
        success_count = 0
        for i in range(iterations):
            value = UnifiedTestData.STATUSES[i % len(UnifiedTestData.STATUSES)]
            try:
                transform_string_enum(value, UnifiedTestData.StatusEnum)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        
        logger.info("String enum transform (%d iterations, %d success): %.6fs (%.0f ops/s)", 
                   iterations, success_count, elapsed, ops_per_sec)
        assert elapsed > 0

    def test_transformers_performance_comparison_summary(self):
        """Print comprehensive transformer performance comparison summary"""
        iterations = 1000
        
        transformers = {
            "boolean": lambda: self._benchmark_transformer(transform_boolean, UnifiedTestData.BOOLEANS, iterations),
            "integer": lambda: self._benchmark_transformer(transform_integer, UnifiedTestData.INTEGERS, iterations),
            "float": lambda: self._benchmark_transformer(transform_float, UnifiedTestData.FLOATS, iterations),
            "datetime": lambda: self._benchmark_transformer(transform_datetime, UnifiedTestData.DATETIMES, iterations),
            "date": lambda: self._benchmark_transformer(transform_date, UnifiedTestData.DATES, iterations),
            "uuid": lambda: self._benchmark_transformer(transform_uuid, UnifiedTestData.UUIDS, iterations),
            "string_enum": lambda: self._benchmark_string_enum_transformer(iterations),
        }

        results = {}
        
        for name, benchmark_func in transformers.items():
            elapsed, ops_per_sec, success_count = benchmark_func()
            results[name] = {"elapsed": elapsed, "ops_per_sec": ops_per_sec, "success": success_count}
            logger.info("%s transform (%d iter, %d success): %.6fs (%.0f ops/s)", 
                       name, iterations, success_count, elapsed, ops_per_sec)

        # Log comparison summary
        logger.info("=== TRANSFORMERS PERFORMANCE COMPARISON SUMMARY ===")
        logger.info("Iterations: %d", iterations)
        logger.info("")
        
        sorted_transformers = sorted(results.items(), key=lambda x: x[1]["ops_per_sec"], reverse=True)
        
        logger.info("Performance ranking (ops/s):")
        for rank, (name, data) in enumerate(sorted_transformers, 1):
            logger.info("  %d. %-12s: %8.0f ops/s (%.6fs, %d success)", 
                       rank, name, data["ops_per_sec"], data["elapsed"], data["success"])
        
        if len(sorted_transformers) >= 2:
            fastest = sorted_transformers[0]
            slowest = sorted_transformers[-1]
            if slowest[1]["ops_per_sec"] > 0:
                speedup = fastest[1]["ops_per_sec"] / slowest[1]["ops_per_sec"]
                logger.info("")
                logger.info("Speedup: %s is %.2fx faster than %s", 
                           fastest[0], speedup, slowest[0])
        
        logger.info("=== END PERFORMANCE SUMMARY ===")
    
    def _benchmark_transformer(self, transformer, test_data, iterations):
        """Benchmark a transformer function"""
        start_time = time.perf_counter()
        success_count = 0
        
        for i in range(iterations):
            value = test_data[i % len(test_data)]
            try:
                transformer(value)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec, success_count
    
    def _benchmark_string_enum_transformer(self, iterations):
        """Benchmark string enum transformer"""
        start_time = time.perf_counter()
        success_count = 0
        
        for i in range(iterations):
            value = UnifiedTestData.STATUSES[i % len(UnifiedTestData.STATUSES)]
            try:
                transform_string_enum(value, UnifiedTestData.StatusEnum)
                success_count += 1
            except Exception:
                pass
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec, success_count


# =============================================================================
# DPATH + VALIDATORS/TRANSFORMERS INTEGRATION TESTS
# =============================================================================

class TestValidatorsTransformersWithDpath:
    """Performance tests for validators/transformers integrated with dpath_value"""
    
    @classmethod
    def setup_class(cls):
        """Setup test data for performance testing"""
        cls._original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)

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

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_email_validation(self, iterations):
        """Performance test for dpath access + email validation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            path = "user/email"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                email = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                validate_email(email)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + email validation (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_ip_validation(self, iterations):
        """Performance test for dpath access + IP validation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            path = "metadata/ip_address"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                ip = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                validate_ip_address(ip)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + IP validation (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_phone_validation(self, iterations):
        """Performance test for dpath access + phone validation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            # Add phone to complex data for this test
            test_data = dict(UnifiedTestData.COMPLEX_DATA)
            test_data["metadata"] = dict(test_data["metadata"])
            test_data["metadata"]["phone"] = "+12025550123"
            
            path = "metadata/phone"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                phone = dpath_value(test_data, path)
                validate_phone_number(phone)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + phone validation (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_uuid_transform(self, iterations):
        """Performance test for dpath access + UUID transformation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            path = "user/profile/id"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                uuid_str = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                transform_uuid(uuid_str)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + UUID transform (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_integer_transform(self, iterations):
        """Performance test for dpath access + integer transformation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            path = "user/profile/age"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                age_str = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                age = transform_integer(age_str)
                assert isinstance(age, int)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + integer transform (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_boolean_transform(self, iterations):
        """Performance test for dpath access + boolean transformation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            path = "user/profile/active"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                active_str = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                active = transform_boolean(active_str)
                assert isinstance(active, bool)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + boolean transform (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_string_enum_transform(self, iterations):
        """Performance test for dpath access + string enum transformation"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            path = "user/profile/status"
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                status_str = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                transform_string_enum(status_str, UnifiedTestData.StatusEnum)
            
            elapsed = time.perf_counter() - start_time
            ops_per_sec = iterations / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + string enum transform (%d iterations): %.6fs (%.0f ops/s)", 
                       iterations, elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    @pytest.mark.parametrize("iterations", [50, 500])
    def test_performance_dpath_multiple_validations(self, iterations):
        """Performance test for multiple validations on dpath access"""
        original_engine = getattr(settings, "LAMB_DPATH_DICT_ENGINE", None)
        try:
            self._switch_engine("dpath")
            
            paths_validators = [
                ("user/email", validate_email),
                ("metadata/ip_address", validate_ip_address),
                ("metadata/request_url", validate_url),
            ]
            
            start_time = time.perf_counter()
            
            for _ in range(iterations):
                for path, validator in paths_validators:
                    value = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
                    validator(value)
            
            elapsed = time.perf_counter() - start_time
            total_ops = iterations * len(paths_validators)
            ops_per_sec = total_ops / elapsed if elapsed > 0 else 0
            
            logger.info("Dpath + multiple validations (%d iterations, %d validators): %.6fs (%.0f ops/s)", 
                       iterations, len(paths_validators), elapsed, ops_per_sec)
            assert elapsed > 0
        finally:
            if original_engine is not None:
                settings.LAMB_DPATH_DICT_ENGINE = original_engine
                adapt_dict_impl()

    def test_dpath_validators_transformers_comparison_summary(self):
        """Print comprehensive dpath + validators/transformers performance summary"""
        iterations = 500
        
        scenarios = {
            "dpath_ip": lambda: self._benchmark_dpath_validator("metadata/ip_address", validate_ip_address, iterations),
            "dpath_email": lambda: self._benchmark_dpath_validator("user/email", validate_email, iterations),
            "dpath_phone": lambda: self._benchmark_dpath_validator("metadata/phone", validate_phone_number, iterations),
            "dpath_uuid": lambda: self._benchmark_dpath_transformer("user/profile/id", transform_uuid, None, iterations),
            "dpath_integer": lambda: self._benchmark_dpath_transformer("user/profile/age", transform_integer, None, iterations),
            "dpath_boolean": lambda: self._benchmark_dpath_transformer("user/profile/active", transform_boolean, None, iterations),
            "dpath_string_enum": lambda: self._benchmark_dpath_transformer("user/profile/status", transform_string_enum, UnifiedTestData.StatusEnum, iterations),
        }

        results = {}
        
        for name, benchmark_func in scenarios.items():
            elapsed, ops_per_sec = benchmark_func()
            results[name] = {"elapsed": elapsed, "ops_per_sec": ops_per_sec}
            logger.info("%s (%d iter): %.6fs (%.0f ops/s)", name, iterations, elapsed, ops_per_sec)

        # Log comparison summary
        logger.info("=== DPATH + VALIDATORS/TRANSFORMERS PERFORMANCE SUMMARY ===")
        logger.info("Iterations: %d", iterations)
        logger.info("")
        
        sorted_scenarios = sorted(results.items(), key=lambda x: x[1]["ops_per_sec"], reverse=True)
        
        logger.info("Performance ranking (ops/s):")
        for rank, (name, data) in enumerate(sorted_scenarios, 1):
            logger.info("  %d. %-20s: %8.0f ops/s (%.6fs)", 
                       rank, name, data["ops_per_sec"], data["elapsed"])
        
        if len(sorted_scenarios) >= 2:
            fastest = sorted_scenarios[0]
            slowest = sorted_scenarios[-1]
            if slowest[1]["ops_per_sec"] > 0:
                speedup = fastest[1]["ops_per_sec"] / slowest[1]["ops_per_sec"]
                logger.info("")
                logger.info("Speedup: %s is %.2fx faster than %s", 
                           fastest[0], speedup, slowest[0])
        
        logger.info("=== END PERFORMANCE SUMMARY ===")
    
    def _benchmark_dpath_validator(self, path, validator, iterations):
        """Benchmark dpath access + validator"""
        start_time = time.perf_counter()
        
        for _ in range(iterations):
            value = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
            validator(value)
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec
    
    def _benchmark_dpath_transformer(self, path, transformer, transformer_arg, iterations):
        """Benchmark dpath access + transformer with argument"""
        start_time = time.perf_counter()
        
        for _ in range(iterations):
            value = dpath_value(UnifiedTestData.COMPLEX_DATA, path)
            # transform_string_enum signature: transform_string_enum(value, enum_class)
            if transformer.__name__ == "transform_string_enum":
                transformer(value, transformer_arg)
            else:
                transformer(value)
        
        elapsed = time.perf_counter() - start_time
        ops_per_sec = iterations / elapsed if elapsed > 0 else 0
        return elapsed, ops_per_sec
