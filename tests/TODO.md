# Tests TODO

**Last updated:** 2026-12-16  
**Status:** 1469 passed, 1 skipped, 0 failed (`tests/unit` + `tests/e2e` + `tests/integration`, branch `dev`, 2026-12-16)

---

## 🔴 Known Failures

### 1. ImageSlice.response_encode — S3Engine() without config
- **Location:** `lamb/types/image_type.py:86`
- **Issue:** `S3Engine()` is constructed without the required `config` argument → `TypeError` when `LAMB_IMAGE_UPLOAD_ENGINE` contains `ImageUploadServiceAmazonS3` and `LAMB_AWS_BUCKET_URL` is set
- **Code:** `s3_uploader = S3Engine()` vs required `def __init__(self, config: S3BucketConfig)` (`lamb/service/aws/s3engine.py:69`)
- **Fix:** Pass a resolved bucket config (e.g. from `LAMB_S3_CONFIG`) to `S3Engine`
- **Priority:** LOW — latent, triggers only on that settings combination; pre-existing (not introduced by the s3engine refactor)
- **Found:** breaking-guard audit of `fix/s3_async_engine` (2026-12-14), not via a failing test
- **In-code TODO:** added 2026-12-14 (`lamb/types/image_type.py:86-89`, @developer) — behaviour unchanged, comment only
- **Status:** fix DEFERRED by stakeholder decision (2026-12-14) — separate future task

---

## 🟡 Test Limitations

### S3 upload memory bounds
- **Location:** `lamb/service/aws/s3engine.py:250` (sync `_prepare_body`), async counterpart (`_prepare_body_async`)
- **Issue:** path-like bodies (`str`/`pathlib.Path`/`TemporaryUploadedFile`) are buffered fully in memory as `bytes` before upload — large files consume RAM proportional to file size
- **Status:** accepted nuance (stakeholder decision): the body-normalization unification prioritizes correctness (all variants work in sync+async engines) over streaming; sync `TemporaryUploadedFile` no longer streams
- **Follow-up:** streaming upload path for large files (e.g. aiobotocore `upload_fileobj`-style adapter) — requires a separate design decision
- **Priority:** LOW — typical API upload sizes are small

---

## ℹ️ Documented Skips (By Design)

Skips are intentional and environment-dependent (service availability). Current reality (2026-12-16): **1 skip** in the suite —

- **Redis Cluster** — `tests/integration/service/redis/test_driver_selection.py:237` — requires cluster infrastructure; skips only when the service is unreachable

Other service-dependent tests (Kafka, PostgreSQL, S3/MinIO, Redis) skip ONLY on connection-class errors when the service is absent — a real failure must FAIL.

---

## 🧹 Lint Backlog

**Decision (stakeholder, 2026-12-14):** DEFERRED («пока забей») — do NOT clean up inside the current commit; if picked up later, separate commit only.

**Backlog:** 47 pre-existing ruff style errors in `tests/` files (project-config run `uv run ruff check tests/ --statistics`, §A.5; as of 2026-12-16):

| Rule | Count | Nature |
|------|-------|--------|
| S110 try-except-pass | 17 | manual (per-case decision: pass → log/raise) |
| RUF012 mutable-class-default | 16 | manual (ClassVar annotations) |
| B017 assert-raises-exception-or-base-exception | 6 | manual (narrow pytest.raises type) |
| UP042 manual-str-enum | 4 | semi-auto |
| F401 unused-import | 3 | **auto-fixable** |
| F841 unused-variable | 1 | manual |
| **Total** | **47** | 3 auto-fixable (`ruff check tests/ --fix`) |

**Suggested approach if picked up later:** separate commit — auto-fixable subset via `uv run ruff check tests/ --fix` (3) + manual pass over the rest + full-suite run; never mix with content changes.

---

## 🧹 Test Cleanup Backlog

**Decision (stakeholder, 2026-12-16):** DEFERRED — separate future task. Source: read-only audit of the whole suite (79 files, ~1445 tests); compressed findings below.

**Systematic patterns (5):**

| # | Pattern | Where (compressed) |
|---|---------|--------------------|
| 1 | `try/except → pass/skip` masking (real failures masquerade as skips) | `performance/` files (remaining); fix exemplar: `unit/utils/validators/test_phone_number.py:429` (exact `pytest.raises`) |
| 2 | Logging-only tests, no asserts | 9 × `comparison_summary` across all 5 performance files + 3 in `unit/utils/dpath/test_dpath_performance.py` |
| 3 | ~35 perf tests asserting only `elapsed > 0` (no threshold/budget — smoke-class) | performance suite |
| 4 | hasattr-only on side-effects | `unit/test_middleware.py`:197 (test_start), :503-504 (duplicates of :481), :147-148/:169-170 |
| 5 | Ever-true `or` constructions | `unit/ext/test_geoip.py`:24/:235, `unit/types/test_device_info_type.py`:150, `unit/service/redis/test_cache.py`:235 (decorator applied, function never called) |

**Files for cleanup (remaining):**

1. `performance/test_validators_transformers_performance.py` — 21 findings

**Other findings:**

- `unit/contrib/test_db_events_log.py` / `test_db_settings.py` — one-line-comment files, ZERO tests (delete-or-implement candidates; note the TESTING.md policy about contrib being out of scope)
- `unit/json/test_mixins.py` — 3 of ~5 empty (density)
- **OBSERVATION:** `tests/integration/service/conftest.py` s3 chain (`s3_config_dict`/`s3_client`/`s3_bucket` local consumers) is unconsumed but was NOT on the stakeholder's dead-fixture list — left as-is; carries the pre-existing S110 at :220 (Lint Backlog)
- **OBSERVATION:** `lamb/rest/decorators.py:76` — `a_rest_allowed_http_methods` returns `wrapped_object(request)` WITHOUT awaiting for plain (non-RestView) callables; an `async def` function view under this decorator yields an un-awaited coroutine under ASGI. All real usages decorate RestView subclasses (properly awaited at `:74`); pinned as characterization in `unit/test_rest.py`, NOT a failing test. Candidate for a `lamb/` fix decision in a future pass

---

## 📝 Guidelines

- Add to this file only production-affecting bugs
- Document test limitations with `pytest.skip()` and comment
- Use unified test data from `UnifiedTestData` class
- Markers: `asyncio`, `parametrize`, `skipif`, `performance`
