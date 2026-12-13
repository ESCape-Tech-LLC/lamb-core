# Changelog

## [Unreleased]

**Breaking Changes:**

- break: `pyproject` - Python 3.14+ only (`requires-python` >=3.13 → >=3.14); 3.13 classifier dropped

**Features:**

- feat: `lamb.utils.validators` - add `validate_json()` for JSON string/bytes parsing with optional JSON Schema validation (AP-008); accepts `str | bytes` (`json.loads` handles bytes natively — UTF-8/16/32 BOM sniffing); invalid schemas split by fault kind — `InvalidParamValueError` (definition, `invalid_schema`) / `InvalidParamTypeError` (argument type, `schema_type_mismatch`); integrates with `dpath_value` via `transform` and `functools.partial`
- feat: `lamb.utils.validators` - `validate_length`/`validate_not_empty` `error_details` normalized from bare key to `{"key", "reason"}` dict (reasons: `empty_value`, `type_mismatch`, `too_short`, `too_long`); messages unchanged; `bytes` trimmed symmetric with `str` (MINOR behavioral change on released validators, AP-008 Amendments 4-5)

**AI:**

- ai: `architecture` - finalize AP-008: status Implemented (Amendments 1-6, boolean-schema allowlist pinned); agent working conventions (docstring style, raise-chain tracking) merged into `architecture/overview.md` §11; AP-009 withdrawn; exact line references pruned from AP-008
- ai: `agents` - 6 roles introduced (`architect`, `developer`, `test-engineer`, `breaking-guard`, `technical-writer`, `agents-maintainer`) with permissions and modes of operation
- ai: `agents rules` - migrated to two-level rule system (global `LMB-*` + domain `{ROLE}-*`, OpenCode v2 format); general rules revised, status model and collaboration workflow defined
- ai: `agents rules` - local references introduced for reference projects (`LMB-11`; `.local-references.md` gitignored)
- ai: `agents` - permission rules reordered for correct last-match-wins semantics
- ai: `agents` - docker compose test and `./scripts/*` shell permissions granted to developer/test-engineer *(uncommitted)*
- ai: `commands` - `lamb-agents-audit` revised; `lamb-tmp-cleanup` command added
- ai: `changelog skill` - add with intelligent three-source merge (git commits + diffs + existing content)
- ai: `docker-orchestrate skill` - promoted from draft to ACTIVE after end-to-end debugging; Kafka bootstrap check fixed *(uncommitted)*
- ai: `opencode` - remove opencode.json (not respected in Air)

**Refactoring:**

- ref: `architecture` - proposals structure and rules updated and revised; AP-001 (dpath value enhancement), AP-002 (lamb.utils split), AP-006/007; JSON validator split into separate proposal; registry updated
- ref: `contributing` - guideline updated
- ref: `changelog` - update changelog

**Dependencies:**

- dep: `pyproject` - bump dependency versions (`uv-upsync`): django-ipware 8→9.0.1, pytest-asyncio 0.21→1.5.0, jsonschema floor 4.0→4.26.0, lxml 6.1.3→6.2.1, psycopg 3.3.9→3.3.10; verified: 1118 unit + 147 integration tests green
- dep: `pyproject` - `aioredis` removed from runtime dependencies (unused; code uses `redis.asyncio`)
- dep: `pyproject` - `jsonschema` added to runtime dependencies (JSON Schema validation for `validate_json`)
- dep: `pyproject` - dependency cleanup: `ipykernel` removed (zero imports, pulled 12 transitive jupyter-stack packages from a playground notebook); `aiofile` removed (typo — code imports `aiofiles`); `aiohttp` removed from runtime dependencies (no framework imports; still available transitively via `aioboto3` → `aiobotocore`)
- dep: `pyproject` - `aiofiles` added as explicit runtime dependency (direct import in `lamb.service.aws`; previously only transitive via `aiobotocore`)
- dep: `pyproject` - `psycopg[c]>=3.3.9` promoted from dev group to runtime dependencies (sync/async `psycopg` v3 driver support in `lamb.db.config` is a runtime capability)
- dep: `pyproject` - duplicate `asyncpg` removed from dev group (retained in runtime dependencies with `>=0.32.0`)

**Bug Fixes:**

- fix: `scripts/wait-for-healthy` - fix `set -e` pitfalls (bare `shift`, `state` shadowing); add undeterminable-health error branch *(uncommitted)*
- fix: `scripts/start-test-env` - Kafka topic creation via `kafka-1:9092`; fail loudly instead of silent skip *(uncommitted)*

**Tests:**

- tests: `validators` - split into per-validator modules under `tests/unit/utils/validators/` (dpath/ convention); `validate_json` contract suite incl. invalid-schema and boolean-schema allowlist pins (+14 tests)
- tests: `infrastructure` - add Docker Compose harness with health checks for integration testing
- tests: `coverage` - add initial tests for transformers, core utils, dpath; improve unit/integration/performance coverage
- tests: `settings` - fix settings and infra configurations; exclude legacy temporal tests
- tests: `dependencies` - dev group extended: `coverage`, `pytest-asyncio`, `pytest-cov`, `faststream` for test reporting
- tests: `config` - pytest strict markers/config addopts, markers registry, coverage run/report config in pyproject
- tests: `conftest` - remove dead `mock_aiohttp_session` fixture (unused; referenced `aiohttp` removed from runtime dependencies)

**Documentation:**

- docs: `README.md` - completely rewritten with updated sections (Database, Celery, Kafka, ASGI runners)
- docs: `technical` - deeply revised and actualized; add writer guideline
- docs: `dpath` - `lamb/utils/dpath.py` docstrings expanded (Args/Returns/Raises/Examples for all engines)
- docs: `logo` - add project logo (`logo.svg`)
- docs: `WRITER-GUIDE` - link two-level rule system (`DOC-001`–`DOC-204`); quality score updated *(uncommitted)*
- docs: `LICENSE` - add MIT license file
- docs: `CHANGELOG` - restore historical entries in `CHANGELOG_OLD.md`
- docs: `validators` - document `validate_json` (API reference, usage patterns, JSON Schema examples, error handling, security model); add `validate_length`/`validate_not_empty` error-details reference (dict-shaped `{"key", "reason"}` with reason codes); note complete docstrings for all validators (AP-008 Amendments 4-6)

**Chores:**

- chore: `pyproject` - reformat with `pyproject-fmt`; drop `PyPy` classifier (CPython-only: C-extension deps, no PyPy 3.14)
- chore: update `ruff` to v0.17.6 and add PyPI classifiers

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
