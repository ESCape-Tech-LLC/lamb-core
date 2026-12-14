# Tests TODO

**Last updated:** 2026-12-12  
**Status:** 1293 passed, 4 skipped, 0 failed

---

## 🔴 Known Failures

### 1. ExecutionTimeMeter — IndexError (Empty Markers)
- **Location:** `lamb/execution_time/meter.py:41`
- **Issue:** `get_total_time()` raises `IndexError` when `_markers` is empty
- **Code:** `return self._markers[len(self._markers) - 1].timestamp - self.start_time`
- **Fix:** Add check `if not self._markers: return 0.0`
- **Priority:** MEDIUM — can break if meter used without markers

### 2. ExecutionTimeMeter — ZeroDivisionError (Single Marker)
- **Location:** `lamb/execution_time/meter.py:54`
- **Issue:** Division by zero when only one marker exists or total_elapsed is 0
- **Code:** `percentage = elapsed_relative / total_elapsed * 100`
- **Fix:** Add check `if total_elapsed > 0 else 0.0`
- **Priority:** MEDIUM — breaks timing measurements with single marker

---

## 🟡 Test Limitations

### S3 bulk_put_objects — File Type Handling
- **Location:** `lamb/service/aws/s3engine.py:289` (sync), `:544` (async)
- **Issue:** `Body=obj.data` passed directly to boto3 without normalization
- **Works:**
  - ✅ `bytes` — works directly
  - ✅ `BinaryIO` / file-like objects with `.read()` — works
- **Fails:**
  - ❌ `pathlib.Path` — needs to open file first
  - ❌ `str` (file path) — needs to open file first
  - ❌ `UploadedFile` — may fail depending on type (InMemoryUploadedFile vs TemporaryUploadedFile)
- **Priority:** MEDIUM — affects DX, requires callers to manually normalize data
- **Fix:** Add `_normalize_body(body)` helper method to handle all file types
- **Action:** Implement type detection and normalization before passing to boto3

---

## 📊 Coverage Summary

| Category | Passed | Skipped | Failed |
|----------|--------|---------|--------|
| Unit | 956 | 0 | 0 |
| Integration | 144 | 4 | 0 |
| Performance | 117 | 2 | 1 |
| **Total** | **1219** | **3** | **1** |

---

## ℹ️ Documented Skips (By Design)

These skips are intentional and documented in code:

### Unit Tests (2 skips)
- `tests/unit/utils/test_utils_core.py:238` — `class_or_instance_method behavior may vary`
- `tests/unit/utils/test_utils_core.py:254` — `class_or_instance_method behavior may vary`

### Integration Tests (4 skips)
- Redis Sentinel/Cluster — requires specific infrastructure setup
- Kafka — requires Docker + faststream dependencies
- PostgreSQL drivers — requires specific driver installations
- S3 UploadedFile — documented limitation (see above)

---

## ✅ Recently Fixed

1. **Redis Cache Decorators** — Added `LAMB_REDIS_CONFIG["cache"]`, fixed JsonResponse assertions (4 tests)
2. **PostgreSQL Pool Test** — Removed redundant `test_psycopg_async_pool_creation`
3. **Oracle/MSSQL Skip** — Removed, all 12 dialect tests now passing (connection strings work)
4. **Pool Leak Test** — Fixed async client usage (removed sync calls without await)
5. **Valkey JSON Extension** — Confirmed JSON module available, 4 tests passing
6. **dpath_value under `override_settings`** — Fixed `isinstance` dispatch in `lamb/utils/dpath.py:123` to recognize `LazySettings` (`Settings | LazySettings`); previously `override_settings` swapped `settings._wrapped` to `UserSettingsHolder`, so reads of `LAMB_RESPONSE_*` settings fell through to `_impl_dict` and broke the first `JsonResponse` / silently ignored `LAMB_RESPONSE_EXCEPTION_SERIALIZER`. Custom-serializer + full-stack 404 tests now pass (target suite: 202 passed)
7. **Flaky async pool test (`RuntimeError: Event loop is closed`)** — added a class-scoped autouse fixture in `tests/performance/test_redis_cache_performance.py` clearing the module-level `_redis_pool_registry` before/after each test class. `redis.asyncio` connections are bound to the event loop they were created on, and pytest-asyncio runs each test class on its own loop (`asyncio_default_test_loop_scope = "class"`), so the pool class was reusing a pool built on a previous, already-closed loop. Test-infra issue (global pool singleton + per-class loops), not a production bug (single ASGI loop for the app lifetime). Verified: 3 consecutive full-file runs, 29 passed each.

---

## 📝 Guidelines

- Add to this file only production-affecting bugs
- Document test limitations with `pytest.skip()` and comment
- Use unified test data from `UnifiedTestData` class
- Markers: `asyncio`, `parametrize`, `skipif`, `performance`
