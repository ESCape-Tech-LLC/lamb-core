# Changelog

## [Unreleased]

**Breaking Changes:**

- break: `lamb.service.aws.s3engine` - unified closed exception surface across all methods of both engines, incl. `generate_presigned_url`: builtins (`FileNotFoundError`, `OSError`, `LookupError`) and all botocore errors no longer leak — only lamb `exc` types (404 / 500 / 502) escape (`ApiError` passes through unchanged). **Migration:** catch lamb `exc` types instead of builtin/botocore — full mapping in `docs/services/s3.md`
- break: `lamb.service.aws.s3engine` - `bulk_put_objects` (sync/async) no longer swallows upload failures: on error it rolls back already-uploaded objects (best-effort, errors logged only) and re-raises the first failure — lamb `ApiError` unchanged, anything else as `ExternalServiceError` (502, fixed message, no `error_details`). Details: `docs/services/s3.md` (Error Handling)
- break: `lamb.service.aws.s3engine` - bulk items with `mime_type=None` are now sent with `ContentType=""` (previously the header was absent)
- break: `pyproject` - Python 3.14+ only (`requires-python` >=3.13 → >=3.14)

**Features:**

- feat: `lamb.service.aws.s3engine` - `put_object` (sync + async) validates the upload body and raises typed lamb `exc` errors (400 unsupported type / 404 missing file / 500 read failure / 502 S3 failure) instead of deep boto3/OSError errors; body-preparation `ApiError`s pass through unchanged — details: `docs/services/s3.md` (Error Handling)
- feat: `lamb.utils.validators` - add `validate_json()` - JSON string/bytes parsing with optional JSON Schema validation; invalid schema definition → `InvalidParamValueError`, invalid `schema` argument type → `InvalidParamTypeError`; composes with `dpath_value` via `transform` — details: `docs/utilities/validators_transformers.md`
- feat: `lamb.utils.validators` - `validate_length`/`validate_not_empty` `error_details` normalized from bare key to `{"key", "reason"}` dict (reasons: `empty_value`, `type_mismatch`, `too_short`, `too_long`); messages unchanged; `bytes` trimmed symmetric with `str`

**AI:**

- ai: `agents` - introduced 6 agent roles (`architect`, `developer`, `test-engineer`, `breaking-guard`, `technical-writer`, `agents-maintainer`) with permissions and modes; migrated to a two-level rule system (global `LMB-*` + domain `{ROLE}-*`) with status model and collaboration workflow
- ai: `architecture` - agent working conventions (Google-style docstrings, exception raise-chain tracking) consolidated into `architecture/overview.md` Appendix A (A.1–A.5)

**Refactoring:**

- refactor: `lamb.service.aws.s3engine` - unified upload-body normalization in `put_object` (sync + async): path-like bodies buffered into bytes (full-memory limitation — see docs), borrowed file-like streams pass through and are never closed; type matrix + limitation: `docs/services/s3.md` (Upload Body Types)
- refactor: `lamb.service.aws.s3engine` - async `bulk_put_objects` uploads concurrently instead of sequentially

**Dependencies:**

- build: `pyproject` - `aiofiles` added as an explicit runtime dependency (direct import in `lamb.service.aws`; previously only transitive)
- build: `pyproject` - `jsonschema` added to runtime dependencies (JSON Schema validation for `validate_json`)
- build: `pyproject` - `psycopg[c]` promoted from dev group to runtime dependencies
- build: `pyproject` - dependency cleanup: removed `ipykernel` (unused), `aiofile` (typo), `aiohttp` (still available transitively) and `aioredis` (unused) from runtime dependencies

**Bug Fixes:**

- fix: `lamb.service.aws.s3engine` - Django `UploadedFile` uploads could be empty or truncated (upload cursor left at EOF)

**Documentation:**

- docs: `services/s3` - document the refactored engine: corrected examples, upload body type matrix, error surface for the unified lamb `exc` surface (404/500/502), memory-bound limitation
- docs: `README.md` - completely rewritten with updated sections (Database, Celery, Kafka, ASGI runners)
- docs: `validators` - document `validate_json` (API reference, usage patterns, JSON Schema examples, error handling, security model); add `validate_length`/`validate_not_empty` error-details reference (reason codes)

---

## [3.7.4] - 2026-11-24

**Tools:**

- tools: `bump.sh` improved and fixed in changelog

---

## [3.7.2] - 2026-11-24

**Dependencies:**

- dep: bump all major dependencies
- tools: bump pre-commit and other tool versions

**Documentation:**

- doc: README.md updated
  - Section 3.1 "Database Configuration": migrated to `LAMB_DB_CONFIG` with SQLAlchemy sync/async drivers
  - Section 3.4: renamed to "Celery Integration"
  - Section 3.5: new "Kafka & Faststream Integration"
  - Section 3.7: new "Recommended ASGI Runners" with Granian recommendation
  - Custom Transformers: updated to use `functools.partial` pattern
  - Cleanup: removed duplicate configuration blocks

---

## [3.7.1] - 2026-09-15

**Features:**

- feat: `lamb.management.commands.lamb_alchemy_create.AsyncLambCommand` - await db_session close on exit

---

## [3.7.0] - 2026-09-15

**Features:**

- feat: `lamb.management.base.AsyncLambCommand` - base async command class
- feat: `lamb.service.aws.utils` - new functions from contrib: `s3_filepath_parse`, `s3_download_file_sync`, `s3_download_file_async`
- feat: `lamb.service.aws.s3engine` - support `str`/`pathlib.Path` objects as key
- feat: `lamb.management.csv_command.CsvCommandMixin` - support RAM effective CSV streaming
- feat: `lamb.management.csv_command.CsvCommandMixin` - support batch streaming
- feat: `lamb.management.csv_command.CsvCommandMixin` - add encoding argument parser

**Breaking Changes:**

- break: `lamb.management.csv_command.CsvCommandMixin` - logic changed to pure mixin, `super().handle()` should be replaced with `self.parse_scv_options()`

**Refactoring:**

- ref: `lamb.service.aws.s3engine` - typing and logging refactoring

**Tools:**

- tools: pre-commit version bump

**Dependencies:**

- dep: bump dependencies
- ref: pyproject linter

---

## [3.6.4] - 2026-09-01

**Features:**

- feat: `lamb.db.middleware` - `LambExecutionTimeMetric` new `exc_info` field (requires table migration)
- feat: `lamb.db.config` - support psycopg3 default connect options
- feat: `lamb.middleware.device_info` - locale parsing with LRU cache
- feat: `lamb.middleware.device_info` - default locale attach moved to DeviceInfo init level
- feat: `lamb.rest.response` - `JsonResponse` add hidden `_lamb_error` attribute
- feat: `lamb.exc` - `ApiError` add `_wrapped_exception` attribute
- feat: `lamb.rest.middleware` - completely rewritten for sync/async compatibility
- feat: `lamb.rest.middleware` - append `Content-Length` header
- feat: `lamb.execution_time.middleware` - completely rewritten for sync/async compatibility
- feat: `lamb.execution_time.middleware` - flush records in background batched task

**Refactoring:**

- ref: `lamb.db.config` - class rename
- ref: `lamb.db.config` - logging improved and fixed
- ref: `lamb.db.context` - logging fixed
- ref: `lamb.middleware.device_info` - adapted for sync/async compatibility
- ref: `lamb.middleware.grequest` - adapted for sync/async compatibility
- ref: `lamb.middleware.xray` - adapted for sync/async compatibility
- ref: `lamb.middleware.abstract` - sync/async middlewares revised
- ref: `lamb.rest.middleware` - logging error info and envelope lines swapped
- ref: `lamb.exc` - `ApiError` repr modified for exception logging

**Deprecations:**

- deprecate: `settings.LAMB_ERROR_OVERRIDE_PROCESSOR` removed
- deprecate: `ExecutionTimeMeter.invalidate()` - use new instance instead

**Chores:**

- chore: `lamb.db.config` - PostgreSQL pool defaults updated for all drivers:
  - `pool_pre_ping=True`
  - `pool_timeout=15`
  - `pool_recycle=1800`
  - `pool_size=10/max_overflow=10` (SYNC)
  - `pool_size=100/max_overflow=100` (ASYNC)

---

## [3.6.3] - 2026-08-21

**Dependencies:**

- dep: add `dotenv`

**Features:**

- feat: rename command `alchemy_create` to `lamb_alchemy_create`
- feat: add new `lamb_env_bust` command

**Refactoring:**

- ref: update pre-commit tools and docs

---

## [3.6.2] - 2026-08-12

**Features:**

- feat: `lamb.db.config` - support psycopg3 default connect options
- feat: `lamb.db.config` - JSON serializer not as lambda for psycopg3 memory leak fix

**Refactoring:**

- ref: `lamb.db.config` - class rename
- ref: logging improved and fixed

**Chores:**

- chore: PostgreSQL pool defaults changed for all drivers and cases:
  - `pool_pre_ping=True`
  - `pool_timeout=15`
  - `pool_recycle=1800`

---

## [3.6.1] - 2026-08-12

**Features:**

- feat: Kafka config normalize protocol/mechanism and provide masked repr

**Refactoring:**

- ref: styling

---

## [3.6.0] - 2026-08-11

**Features:**

- feat: support orjson
- feat: `lamb.log` - log records include logger name in extra

**Dependencies:**

- dep: django version bump

---
