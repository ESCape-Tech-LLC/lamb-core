# Tests TODO

**Last updated:** 2026-12-16  
**Status:** 1480 passed, 1 skipped, 0 failed (full suite, branch `fix/s3_async_engine`, 145.32s)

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

### 3. ImageSlice.response_encode — S3Engine() without config
- **Location:** `lamb/types/image_type.py:86`
- **Issue:** `S3Engine()` is constructed without the required `config` argument → `TypeError` when `LAMB_IMAGE_UPLOAD_ENGINE` contains `ImageUploadServiceAmazonS3` and `LAMB_AWS_BUCKET_URL` is set
- **Code:** `s3_uploader = S3Engine()` vs required `def __init__(self, config: S3BucketConfig)` (`lamb/service/aws/s3engine.py:69`)
- **Fix:** Pass a resolved bucket config (e.g. from `LAMB_S3_CONFIG`) to `S3Engine`
- **Priority:** LOW — latent, triggers only on that settings combination; pre-existing (not introduced by the s3engine refactor)
- **Found:** breaking-guard audit of `fix/s3_async_engine` (2026-12-14), not via a failing test
- **In-code TODO:** added 2026-12-14 (`lamb/types/image_type.py:86-89`, @developer) — behaviour unchanged, comment only
- **Status update (2026-12-14):** fix DEFERRED by stakeholder decision — separate future task; the nit about the `response_encode` suppress (redundant `BotoCoreError` after the presigned wrap) closed as "leave as-is"

### 4. _(RESOLVED 2026-12-16, branch `fix/execution_time` — moved to Recently Fixed #16)_

---

## 🟡 Test Limitations

### S3 upload memory bounds
- **Location:** `lamb/service/aws/s3engine.py:250` (sync `_prepare_body`), async counterpart (`_prepare_body_async`)
- **Issue:** path-like bodies (`str`/`pathlib.Path`/`TemporaryUploadedFile`) are buffered fully in memory as `bytes` before upload — large files consume RAM proportional to file size
- **Status:** accepted nuance (stakeholder decision): the body-normalization unification prioritizes correctness (all variants work in sync+async engines) over streaming; sync `TemporaryUploadedFile` no longer streams
- **Follow-up:** streaming upload path for large files (e.g. aiobotocore `upload_fileobj`-style adapter) — requires a separate design decision
- **Priority:** LOW — typical API upload sizes are small

---

## 📊 Coverage Summary

Snapshot 2026-12-15 (branch `fix/s3_async_engine`, Design A closed error surface + closed-surface extension (items 1–2) + nits 1–2 (ETag standard extraction route, presigned normalize symmetry) + async buffer-type pins + e2e upload chain + mixed bulk + classic Django harness layout; skip counts are environment-dependent — service availability):

| Category | Passed | Skipped | Failed |
|----------|--------|---------|--------|
| Unit | 1198 | 0 | 0 |
| Integration | 162 | 1 | 0 |
| Performance | 120 | 0 | 0 |
| **Total** | **1480** | **1** | **0** |

_Verbatim summaries (2026-12-15): full suite `1480 passed, 1 skipped, 15 warnings in 145.32s (0:02:25)` (post +2 async bytearray/memoryview pins; previous: `1478 passed, 1 skipped, 15 warnings in 136.86s (0:02:16)` post nit 1+2, `1471 passed, 1 skipped, 15 warnings in 135.34s (0:02:15)` post-deletion); unit `1198 passed, 5 warnings in 0.92s`; integration `162 passed, 1 skipped, 3 warnings in 28.12s` (unchanged this round — no new integration tests); performance `120 passed, 7 warnings in 102.99s (0:01:42)` (unchanged this round); s3engine targets: unit `109 passed in 0.23s`, integration `37 passed, 1 warning in 1.32s` (real MinIO), e2e `2 passed in 0.29s` (real MinIO + API view); targeted middleware+api+image run after the harness restructure: `47 passed in 0.38s`._

---

## ℹ️ Documented Skips (By Design)

These skips are intentional and documented in code:

### Unit Tests (2 skips)
- `tests/unit/utils/test_utils_core.py:238` — `class_or_instance_method behavior may vary`
- `tests/unit/utils/test_utils_core.py:254` — `class_or_instance_method behavior may vary`

### Integration Tests (3 skips)
- Redis Sentinel/Cluster — requires specific infrastructure setup
- Kafka — requires Docker + faststream dependencies
- PostgreSQL drivers — requires specific driver installations

---

## ✅ Recently Fixed

1. **Redis Cache Decorators** — Added `LAMB_REDIS_CONFIG["cache"]`, fixed JsonResponse assertions (4 tests)
2. **PostgreSQL Pool Test** — Removed redundant `test_psycopg_async_pool_creation`
3. **Oracle/MSSQL Skip** — Removed, all 12 dialect tests now passing (connection strings work)
4. **Pool Leak Test** — Fixed async client usage (removed sync calls without await)
5. **Valkey JSON Extension** — Confirmed JSON module available, 4 tests passing
6. **dpath_value under `override_settings`** — Fixed `isinstance` dispatch in `lamb/utils/dpath.py:123` to recognize `LazySettings` (`Settings | LazySettings`); previously `override_settings` swapped `settings._wrapped` to `UserSettingsHolder`, so reads of `LAMB_RESPONSE_*` settings fell through to `_impl_dict` and broke the first `JsonResponse` / silently ignored `LAMB_RESPONSE_EXCEPTION_SERIALIZER`. Custom-serializer + full-stack 404 tests now pass (target suite: 202 passed)
7. **Flaky async pool test (`RuntimeError: Event loop is closed`)** — added a class-scoped autouse fixture in `tests/performance/test_redis_cache_performance.py` clearing the module-level `_redis_pool_registry` before/after each test class. `redis.asyncio` connections are bound to the event loop they were created on, and pytest-asyncio runs each test class on its own loop (`asyncio_default_test_loop_scope = "class"`), so the pool class was reusing a pool built on a previous, already-closed loop. Test-infra issue (global pool singleton + per-class loops), not a production bug (single ASGI loop for the app lifetime). Verified: 3 consecutive full-file runs, 29 passed each.
8. **S3 upload body normalization** — unified `put_object`/`bulk_put_objects` body handling in `lamb/service/aws/s3engine.py`: `_prepare_body`/`_prepare_body_async` ladders (path-like `str`/`Path`/`TemporaryUploadedFile` → `bytes` via builtin/`aiofiles`, `UploadedFile` with guarded `seek(0)` — EOF-cursor fix, bytes-like → `bytes`, borrowed `.read` streams passthrough never closed, else `InvalidParamTypeError` 400); missing local file → `NotExistError` (404, `__cause__`=`FileNotFoundError`). `bulk_put_objects` now rolls back uploaded keys (best-effort, errors logs-only) and raises `ExternalServiceError` (502, literal message, no `error_details`) instead of swallowing failures. Previous «S3 bulk_put_objects — File Type Handling» limitation closed; the 2 integration `UploadedFile` skips removed. Tests: `tests/unit/service/aws/test_s3engine.py` — 64 passed; `tests/integration/service/aws/test_s3engine_integration.py` — 33 passed (real MinIO).
9. **Unified S3 error surface** (stage 2, stakeholder-approved 2026-12-14) — all client-call methods of both engines wrap consistently: S3-side 404/NoSuchKey → `exc.NotExistError` (404, `__cause__`=botocore `ClientError`) instead of builtin `FileNotFoundError`; other `ClientError` → `exc.ExternalServiceError` (502, `from e`) — guard re-raises `ClientError` as-is when the error response carries no `Error.Code`; builtin `OSError` → `exc.ServerError` (500, `from e`); builtin `FileNotFoundError` from client calls/body reads → `exc.NotExistError`. `bulk_put_objects`: lamb `ApiError` re-raised as-is after rollback (no double wrapping), non-ApiError wrapped with the batch literal. `object_exists` catches `NotExistError`. Async `head_object` `from e` asymmetry fixed (§A.2). Tests: unit `81 passed`, integration `35 passed` (real MinIO, +2 new missing-key tests).
10. **F821 undefined-name in test conftests** — added missing imports: `os` in `tests/integration/service/conftest.py` (bucket-name fixture), `redis` in `tests/integration/service/redis/conftest.py:128` (except-clause). `ruff check tests/ --select F821` → clean. Remaining 75 pre-existing style errors in untouched `tests/` files (identical to `dev`) — DEFERRED by stakeholder (2026-12-14, «пока забей»), tracked in the Lint Backlog section below.
11. **Closed S3 error surface (Design A) + e2e upload chain + mixed bulk types** (stakeholder-approved 2026-12-14) — `lamb/service/aws/s3engine.py`: all 8 client methods use one pattern (`exc.ApiError` pass-through → `FileNotFoundError`→404 → `OSError`→500 → catch-all `Exception`→502 with 404/`NoSuchKey` mapping via `_client_error_code` helper); the malformed-`ClientError` re-raise guard is REMOVED (supersedes the guard clause in entry 9) — the whole botocore family (`BotoCoreError`: timeouts/credentials/validation/checksums) + transport errors are wrapped, nothing raw escapes; `normalize_path` moved inside the try; messages use the original path; `get_object` body-read has its own try (streaming failures → 502). Tests: unit `93 passed` (new `TestS3EngineClosedSurface` — BotoCoreError/credentials/streaming/normalize-inside-try × sync+async; mixed body types in one bulk batch — all 6 supported types, sync ordered + async per-key); integration `37 passed` (real MinIO, mixed-all-types sync+async); NEW e2e chain `tests/integration/api/test_upload_e2e.py` — multipart POST → `tests/api/views.py::Upload` → S3 → presigned download, both Django upload variants (InMemory vs Temporary via `FILE_UPLOAD_MAX_MEMORY_SIZE=512` in `tests/settings.py`; note: Django's `MemoryFileUploadHandler` compares the WHOLE request body, not the file), ETag (MD5) + SHA-256 verified. Breaking-guard audit: SAFE TO SHIP.
12. **`_client_error_code` TypeError edge closed** (follow-up to entry 11, stakeholder-approved 2026-12-14) — breaking-guard nit: `e.response = None` (duck-typed ClientError; botocore's constructor rejects None) made `e.response["Error"]` raise an unsuppressed `TypeError` that escaped the catch-all raw. Fixed: `contextlib.suppress(AttributeError, KeyError, TypeError)` (@developer) + docstring Returns note. Tests: `test_client_error_response_none_wrapped` + async twin (construct valid `ClientError`, then overwrite `boom.response = None` — the helper duck-types) → unit `95 passed in 0.21s`.
13. **S3 closed surface extension — LookupError retired, presigned wrapped, put OSError wrapped** (stakeholder-approved 2026-12-14, items 2a–2g) — `lamb/service/aws/s3engine.py`: `head_object_hash` ×2 now raises `exc.ExternalServiceError` (502, `__cause__`=KeyError) instead of builtin `LookupError` when the HEAD response carries no ETag; `generate_presigned_url` base (inherited by `AsyncS3Engine`) and sync override both wrap ANY presigning failure into `ExternalServiceError` (502) — previously the base had no wrapping at all and the sync override caught only `ClientError`; `put_object` ×2 prepare the body INSIDE the try, so preparation `OSError` (PermissionError/IsADirectoryError) becomes `ServerError` (500) instead of raw escape; `object_exists` ×2 gained Raises sections (logic unchanged); docstrings aligned (head_object code set NoSuchKey/404, delete_object defensive branch). Co-change: `lamb/types/image_type.py:91` suppress extended to `(BotoCoreError, exc.ExternalServiceError)` — required by the presigned wrap, otherwise the latent `response_encode` path breaks. Tests: unit `100 passed in 0.22s` (missing-etag → 502 + `__cause__`, directory-body → 500 sync/async, presigned BotoCoreError → 502 sync/base); targeted middleware+api+image run `47 passed`. Breaking-guard audit: SAFE TO SHIP (no blockers; all 4 behavioral shifts pytest-covered; nits non-blocking: base `normalize_path` before try, dead `ApiError` branch in base, pre-existing ETag present-but-None raw `AttributeError` edge, redundant `BotoCoreError` in image_type suppress).
14. **Test harness restructured to classic Django project layout** (stakeholder-approved 2026-12-14) — `tests/test_settings.py` → `tests/settings.py` (`ROOT_URLCONF = "tests.urls"`, `LAMB_RESPONSE_APPLY_TO_APPS = ["api"]`, `tests.api` registered in `INSTALLED_APPS`); NEW root urlconf `tests/urls.py` (include + handler404/400/500 moved here by Django convention); `tests/api/` is now a proper app: NEW `apps.py` (`ApiConfig`, label `api`), NEW `models.py` (empty by design), `urls.py` rewritten as the app url table with `app_name = "api"` (merged from `routes.py`); NEW entrypoints `tests/manage.py` (`uv run python tests/manage.py check|test`) and `tests/asgi.py`; references updated: `tests/conftest.py` ×3, `tests/integration/types/test_image_and_device_types.py:10`, comments in kafka/e2e tests, `tests/unit/test_middleware.py::_make_error_request` default `app_name` `"tests"` → `"api"` (matches the new setting). `tests/test_settings.py` and `tests/api/routes.py` DELETED by stakeholder (2026-12-14, verified: `ls` → No such file, git `D`, zero code references); `manage.py check` → "System check identified no issues (0 silenced)". `runtests.py` (root): DEAD legacy — zero references repo-wide, broken by the settings rename, superseded by `uv run pytest` + `tests/manage.py test`; DELETED by stakeholder (2026-12-14, verified: `ls` → No such file, git `D`; only this historical mention remains).
15. **Nit 1+2: presigned normalize_path symmetry + ETag standard extraction route** (stakeholder-approved 2026-12-14) — `lamb/service/aws/s3engine.py`: base `generate_presigned_url` moves `_path = self.normalize_path(path)` inside the try (symmetry with the sync override; zero perf cost — CPython 3.11+ zero-cost exception handling, the try block already existed); `head_object_hash` ×2 replaces the hand-rolled `try/except KeyError` with the standard extraction route `dpath_value(response, "ETag", req_type=v_opt_string, allow_none=True, default=None)` + explicit `if etag is None: raise exc.ExternalServiceError(...)` — missing key / explicit None / empty / non-string values ALL converge to None via dpath's default route (verified in `lamb/utils/dpath.py`: the outer except returns `default` for any extraction/conversion failure; `v_opt_string` raises `InvalidParamTypeError` for non-str, which the default swallows), no more raw `AttributeError` on ETag present-but-None; Raises docstrings ×2 updated (§A.2: explicit raise, no `__cause__`). Tests: +7 (etag None/non-string/empty variants, presigned normalize_path failure ×sync/base) + 2 async buffer pins (bytearray/memoryview through `_prepare_body_async` — stakeholder-approved 2026-12-15: explicit async-side symmetry so a future ladder divergence fails loudly instead of drifting through the sync delegation) → unit `109 passed in 0.23s`; ruff project-config clean (§A.5). Full suite: `1480 passed, 1 skipped, 15 warnings in 145.32s (0:02:25)`. Nit 3 (redundant `BotoCoreError` in the image_type suppress): DEFERRED by stakeholder decision (2026-12-14) — leave as-is; the `response_encode` path fix (config injection) is tracked as Known Failure #3, future task.
16. **Async DB writer worker — `task_done()` in the error branch** (RESOLVES old Known Failure #4; stakeholder-approved 2026-12-16, branch `fix/execution_time`, variant A; @developer) — `lamb/middleware/execution_time.py::async_db_writer_worker`: `batch` is initialized before the try on each iteration; the `except Exception:` branch now calls `async_db_writer_queue.task_done()` for every dequeued item (when the failure happens on `get()` itself the batch is empty → no-op), so queue accounting stays consistent and `queue.join()` never hangs; the failed batch's metrics are DROPPED — metric loss accepted by design (no requeue). Success path and the `CancelledError` branch untouched; the in-code TODO comment removed; docstring documents the drop-but-account contract. Companion fix: `lamb/execution_time/model.py::LambExecutionTimeMarker.__str__` renders a readable one-line summary `"{marker}: {relative_interval:.6f} sec. [{percentage:.2f}%] ({absolute_interval:.6f} sec.)"` with a `"marker"` label fallback for None/empty names — the `_metrics_log` marker lines no longer print object reprs. Tests: `tests/unit/middleware/test_execution_time.py::TestWorkerErrorBranchTaskDone` — the `xfail(strict=True)` desired-behavior spec converted to passing pins (`test_error_branch_calls_task_done_and_join_completes`, `test_error_branch_drops_failed_batch_metrics`); marker-log expectations updated to the readable format; new direct `__str__` tests in `tests/unit/execution_time/test_model.py::TestLambExecutionTimeMarkerStr` (format, None fallback, empty-string fallback).

---

## 🧹 Lint Backlog (deferred — point 4)

**Decision (stakeholder, 2026-12-14):** DEFERRED («пока забей») — do NOT clean up inside the current commit; if picked up later, separate commit only.

**Backlog:** 75 pre-existing ruff style errors in untouched `tests/` files (identical to `dev`; project-config run `uv run ruff check tests/ --statistics`, §A.5):

| Rule | Count | Nature |
|------|-------|--------|
| S110 try-except-pass | 21 | manual (per-case decision: pass → log/raise) |
| RUF012 mutable-class-default | 16 | manual (ClassVar annotations) |
| F401 unused-import | 15 | **auto-fixable** |
| B017 assert-raises-exception-or-base-exception | 6 | manual (narrow pytest.raises type) |
| SIM105 suppressible-exception | 5 | semi-auto (→ contextlib.suppress) |
| UP042 manual-str-enum | 4 | semi-auto |
| I001 unsorted-imports | 4 | **auto-fixable** |
| PLW1510 subprocess-run-without-check | 2 | manual |
| SIM117 / F841 | 1 + 1 | manual |
| **Total** | **75** | 19 auto-fixable (`ruff check tests/ --fix`) |

**Suggested approach if picked up later:** separate commit — `uv run ruff check tests/ --fix` (19 auto) + manual pass over the rest + full-suite run; never mix with content changes.

---

## 🧹 Test Cleanup Backlog (deferred — audit 2026-12-16)

**Decision (stakeholder, 2026-12-16):** cleanup of empty/tautological tests DEFERRED — separate future task; findings recorded here so they are not lost. Source: read-only audit of the whole suite (79 files, ~1445 tests) by the audit agent; the FULL audit report is available in the 2026-12-16 session history — this is a compressed pointer only.

**Systematic patterns (5):**

| # | Pattern | Where (compressed) |
|---|---------|--------------------|
| 1 | `try/except → pass/skip` masking (real failures masquerade as skips) | `performance/` file; `unit/utils/test_utils_core.py` (:225/:240 skip); WHOLE `integration/service/redis/test_integration.py` (real service failures masquerade under skips); 7 validator files' `test_*_none` (email/ip/port/timeout/range/url/length — accept both outcomes). Fix exemplar: `unit/utils/validators/test_phone_number.py:429` (exact `pytest.raises`) |
| 2 | Logging-only tests, no asserts | 9 × `comparison_summary` across all 5 performance files + 3 in `unit/utils/dpath/test_dpath_performance.py` |
| 3 | ~35 perf tests asserting only `elapsed > 0` (no threshold/budget — smoke-class) | performance suite |
| 4 | hasattr-only on side-effects | `unit/test_middleware.py`:197 (test_start), :503-504 (duplicates of :481), :147-148/:169-170; `unit/utils/test_utils_core.py`:188/:197/:208/:330 (`@lazy_default` never covered behaviorally — public API) |
| 5 | Ever-true `or` constructions | `unit/ext/test_geoip.py`:24/:235, `unit/types/test_device_info_type.py`:150, `unit/service/redis/test_cache.py`:235 (decorator applied, function never called) |

**Top-5 files for cleanup:**

1. `performance/test_validators_transformers_performance.py` — 21 findings
2. `integration/service/postgres/test_driver_selection.py` — 6 of 8 empty (self-check DSN: dict compared against itself)
3. `unit/utils/test_utils_core.py` — 5 empty
4. `integration/service/kafka/{test_engine_selection,test_client_preparation}.py` — 8 of 12 empty («future Kafka producer» — code never invoked)
5. `unit/test_exc.py` — 9 tautological raise-in-raises (:256-299) + hasattr-only (:47) + repr (:324)

**Other findings:**

- `unit/contrib/test_db_events_log.py` / `test_db_settings.py` — one-line-comment files, ZERO tests (delete-or-implement candidates; note the TESTING.md policy about contrib being out of scope)
- `unit/types/test_intenum_type.py:237-254` — test stdlib Enum, not `IntEnumType`
- `unit/json/test_mixins.py` — 3 of ~5 empty (density)

**Fully clean (baseline reference):** all of `tests/e2e/**`, all execution_time tests of branch `fix/execution_time` (incl. the `test_model.py` schema-contract rework of 2026-12-16), `test_meter.py`, `unit/db/**`, `integration/types/**`.

---

## 📝 Guidelines

- Add to this file only production-affecting bugs
- Document test limitations with `pytest.skip()` and comment
- Use unified test data from `UnifiedTestData` class
- Markers: `asyncio`, `parametrize`, `skipif`, `performance`
