# Changelog

## [Unreleased]

**Breaking Changes:**

- break: `lamb.types.locale_type` - `LambLocale` replaced with a langcodes-based contract: `parse` classmethod + `sep`/`resolve_likely_subtags` kwargs removed (constructor-only); `.variant` → `.variants` (tuple); babel surface (`display_name`, `.modifier`, `negotiate`) removed — custom-type recipe: `docs/guides/custom-locale-types.md`; malformed tags raise `langcodes.tag_parser.LanguageTagError` (⊂ `ValueError`) instead of babel `UnknownLocaleError` (boundary wrappers unchanged). **Migration:** `docs/guides/migration-v3.8.md`
- break: `lamb.types.locale_type` - wire format flips `ru_RU` → `ru-RU` (`str()`/`.tag`/`response_encode`/JSON/storage); `.posix` renders the legacy form; mixed storage state during the re-roll (read paths accept both) — visible to Kafka/log/JSON consumers
- break: `lamb.settings` - `LAMB_DEVICE_DEFAULT_LOCALE` renamed to `LAMB_DEVICE_INFO_DEFAULT_LOCALE` (no alias — a host keeping the old name loses its custom default silently; Django tolerates unknown settings); `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS` removed (leftovers unused but harmless)
- break: `lamb.types.locale_type` - `LambLocaleType` storage column unbounded (`Unicode(10)` → `Unicode`): host `varchar(10)` columns may overflow on 11–14 char BCP tags (e.g. `en-GB-oxendict`); POSIX-form storage recipe: `docs/guides/custom-locale-types.md`
- break: `lamb.service.aws.s3engine` - unified closed exception surface across all methods of both engines (incl. `generate_presigned_url`): builtins and all botocore errors no longer leak — only lamb `exc` types (404/500/502) escape (`ApiError` passes through); `bulk_put_objects` no longer swallows upload failures (best-effort rollback, first failure re-raised). **Migration:** catch lamb `exc` types — mapping: `docs/services/s3.md`
- break: `lamb.service.aws.s3engine` - bulk items with `mime_type=None` are now sent with `ContentType=""` (previously the header was absent)
- break: `pyproject` - Python 3.14+ only (`requires-python` >=3.13 → >=3.14)

**Features:**

- feat: `lamb.service.aws.s3engine` - `put_object` (sync + async) validates and normalizes the upload body (path-like buffered, file-like streams pass through), raises typed lamb `exc` errors (400/404/500/502) — type matrix: `docs/services/s3.md` (Upload Body Types)
- feat: `lamb.utils.validators` - add `validate_json()` - JSON parsing with optional JSON Schema validation; invalid schema definition → `InvalidParamValueError`, invalid `schema` argument type → `InvalidParamTypeError`; composes with `dpath_value` via `transform` — details: `docs/utilities/validators_transformers.md`
- feat: `lamb.utils.validators` - `validate_length`/`validate_not_empty` `error_details` normalized to `{"key", "reason"}` dict (reasons: `empty_value`, `type_mismatch`, `too_short`, `too_long`); messages unchanged

**AI:**

- ai: `agents` - permissions restructured to folder-scoped lint allow-lists (ruff scope per role); lint rule texts aligned; `bump.sh` edit guard and session-allow plugin added
- ai: `agents` - two-level rule system (global `LMB-*` + domain `{ROLE}-*`) with 6 agent roles; working conventions (Google-style docstrings, exception-chain tracking) in `architecture/overview.md` Appendix A

**Refactoring:**

- refactor: `lamb.service.aws.s3engine` - async `bulk_put_objects` uploads concurrently instead of sequentially

**Dependencies:**

- build: `pyproject` - `langcodes>=3.5` added (pure Python, MIT, no hard dependencies); `babel` removed — hosts relying on transitive babel must declare it themselves
- build: `pyproject` - runtime dependencies: `aiofiles` and `jsonschema` added (direct imports), `psycopg[c]` promoted from dev
- build: `pyproject` - dependency cleanup: removed `ipykernel` (unused), `aiofile` (typo), `aiohttp` (still available transitively) and `aioredis` (unused) from runtime dependencies

**Bug Fixes:**

- fix: `lamb.execution_time.meter` - `get_total_time()` returns `0.0` on an empty meter (was `IndexError`); `get_measurements()` no longer raises `ZeroDivisionError` when total elapsed time is 0
- fix: `lamb.utils.dpath` - `dpath_value` recognizes `LazySettings` in dispatch under `override_settings` — reads keep working when settings are swapped
- fix: `lamb.middleware.execution_time` - async DB writer no longer loses queue accounting on a batch write failure: `task_done()` is now called for every dequeued item in the error branch, so `queue.join()` no longer hangs when the DB degrades; the failed batch's metrics are still dropped (accepted behavior, no re-queue)
- fix: `lamb.execution_time.model` - `LambExecutionTimeMarker` gets `__str__`: marker log lines (`LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL`) now print a readable `marker: N.NNNNNN sec. [P.PP%] (N.NNNNNN sec.)` summary instead of `<...object at 0x...>` (log-output only)
- fix: `lamb.middleware.execution_time` - async path now respects `LAMB_EXECUTION_TIME_STORE` and `LAMB_EXECUTION_TIME_SKIP_METHODS` (previously ignored both and always enqueued metrics to the DB writer): with `STORE=False` or a skipped method no writer task is created and no rows land in `lamb_execution_time_metric` — aligns async with the sync path and documented settings semantics. **Consumer note:** async deployments with `STORE=False` or the default `SKIP_METHODS="OPTIONS"` will stop receiving these rows after upgrade (expected data discontinuity for dashboards/retention analytics on `lamb_execution_time_metric`).
- fix: `lamb.types.device_info_type` - reading `DeviceInfo` from the DB now re-parses the stored `device_locale`: malformed values fall back to the configured default locale (graceful, symmetric with the request path) instead of staying a raw `str` — details: `docs/reference/types.md`
- fix: `lamb.service.aws.s3engine` - Django `UploadedFile` uploads could be empty or truncated (upload cursor left at EOF)

**Tests:**

- test: `tests` - new `tests/e2e/` group (on par with unit/integration) with registered `e2e` marker: full HTTP-chain tests selected via `pytest -m e2e`; criteria in `tests/TESTING.md`

**Documentation:**

- docs: `lamb.utils` - all public docstrings normalized to Google-style with full `Raises:` chain tracking (Args/Returns/Raises); `LambRequest` type path fixed
- docs: `types`, `settings` - `LambLocale`/`LambLocaleType` reference in `docs/reference/types.md` (construction, components, wire form, equality, errors; stale `LocaleType` section documenting a nonexistent class fixed); `docs/reference/settings.md`: `LAMB_DEVICE_INFO_DEFAULT_LOCALE` rename + `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS` removal
- docs: `guides` - new v3.8 migration guide (`docs/guides/migration-v3.8.md`; numbered blocks, Block 1 — locale handling) and custom-locale-types recipe (`docs/guides/custom-locale-types.md`): engine switch, wire flip, settings rename, edge-case disclosures, nearest-match snippet, babel worked example
- docs: `execution_time` - docs aligned with actual storage-gate behavior: storage gate (`LAMB_EXECUTION_TIME_STORE` + `LAMB_EXECUTION_TIME_SKIP_METHODS`) symmetric for sync/async paths, async writer caveats (queue/batches, loss on restart), `LAMB_EXECUTION_TIME_STORE_RATES` not yet applied to storage decisions, `LAMB_EXECUTION_TIME_SKIP_URLS` is logging-only, memoization/restart note — `docs/advanced/execution-time.md`, `docs/core/middleware.md`, `docs/reference/settings.md`
- docs: `lamb.types`, `lamb.middleware.device_info` - Google-style docstrings on the public API (Args/Returns/Raises with exception-chain tracking)
- docs: `services/s3` - document the refactored engine: upload body type matrix, error surface (404/500/502), memory-bound limitation
- docs: `README.md` - completely rewritten (Database, Celery, Kafka, ASGI runners)
- docs: `validators` - `validate_json` reference + `validate_length`/`validate_not_empty` reason codes — `docs/utilities/validators_transformers.md`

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
