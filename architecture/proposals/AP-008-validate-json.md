# AP-008: JSON String Validation with JSON Schema Support

> **Target Version: v3.x** — This proposal adds new backward-compatible functionality for JSON string parsing and validation.

## Table of Contents

- [A. Status & Annotation](#a-status--annotation)
- [B. Problem](#b-problem)
- [C. Implementation Requirements](#c-implementation-requirements)
- [D. Solution Overview](#d-solution-overview)
- [E. Benefits & Drawbacks](#e-benefits--drawbacks)
- [F. Decisions Required](#f-decisions-required)
- [G. Implementation & Release Strategy](#g-implementation--release-strategy)
- [H. Success Metrics](#h-success-metrics)
- [I. Decision Points Summary](#i-decision-points-summary)
- [J. Related Tasks](#j-related-tasks)
- [K. Owner & Dates](#k-owner--dates)
- [Appendix A: JSON Schema Examples](#appendix-a-json-schema-examples)
- [Appendix B: Usage Patterns](#appendix-b-usage-patterns)

---

## A. Status & Annotation

### A.1 Status
**Implemented** — All decisions approved by stakeholder (Vladimir Konev, 2026-12-11); implementation complete and verified (2026-12-13)

**Verification (sign-off):**
- `🔴 ARCH-203` @breaking-guard → **COMPATIBLE**: zero breaking changes, purely additive; no name collisions, no dependency conflicts; re-verified after the exception-reference refactor of `validate_email`/`validate_url` (behavior-identical — same class object).
- `🔴 ARCH-202` @developer → **FEASIBLE-WITH-CHANGES**: all findings resolved in D.2 (authoritative): module-qualified exception imports; `validate_not_empty` as discarded-return predicate (side-effect accepted — see F.3 note); explicit `isinstance(value, str)` check; duplicate `logger` removed; ruff F541 fixed.

**Implementation sign-off (2026-12-13):**
- Implementation complete: `validate_json()` in `lamb/utils/validators.py` (verbatim per D.2, docstring cross-reference cleaned for code context); module-qualified imports applied (`django_exc`, `jsonschema`); `validate_email`/`validate_url` except-clauses switched to `django_exc.ValidationError`; `__all__` gained exactly one entry.
- `@developer` verification: `uv add "jsonschema>=4.0"` → jsonschema 4.26.0 installed (132 packages resolved, no conflicts); `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 150 files already formatted; `uv run pytest tests/unit/utils -q --tb=short` → 511 passed (incl. new `tests/unit/utils/test_utils_validate_json.py`).
- `🔴 ARCH-203` @breaking-guard post-implementation audit → **COMPATIBLE**: zero breaking changes; class-identity proof (`django/core/validators.py` re-exports the same `ValidationError` object — except-clause refactor behavior-identical); zero consumers of the removed bare name (24 import sites inspected); all 12 pre-existing validators unchanged (signatures/defaults/messages/error_details); no dependency conflicts (jsonschema 4.26.0 + attrs/jsonschema-specifications/referencing/rpds-py). Note: `uv.lock` is gitignored in this repo — lockfile changes intentionally absent from git status.

**Amendments 1+2 sign-off (2026-12-13):**
- Amendment 1 (A.4): `jsonschema.SchemaError` wrapped in `ImproperlyConfiguredError` in `lamb/utils/validators.py`. Amendment 2 (A.5): type guard `isinstance(schema, (Mapping, bool))` for non-dict schema arguments (prevents raw `TypeError` leak from jsonschema `validator_for`, empirically confirmed). Identical public surface across all invalid-schema paths; `__cause__` = SchemaError only for dict-definition violations (A.5 Resolution note).
- `@developer` verification: `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 150 files already formatted; `uv run pytest tests/unit/utils/validators/test_validate_json.py -q --tb=short` → `71 passed in 0.06s`; `uv run pytest tests/unit/utils/validators -q --tb=short` → `235 passed in 0.15s`; `uv run pytest tests/unit -q --tb=short` (with `--ignore` flags for old flat files pending manual deletion) → `1098 passed, 5 warnings in 0.87s` (0 failed; warnings pre-existing in `test_utils_init.py`). *Final state after stakeholder-driven rename (`test_validate_json.py` → `test_json.py`) and edge-case duplicate exclusion: folder = 234, `tests/unit` = 1097 (see G.3 Phase 3).*
- `@test-engineer`: suite restructured to `tests/unit/utils/validators/` (11 per-validator files, dpath/ convention, losslessness proven 228 = 164 + 64 before amendments); 7 new invalid-schema tests (4 dict-definition + 3 guard-path) per A.4/A.5; old flat files pending manual deletion (sandbox policy blocks agent deletion; stakeholder notified).
- `🔴 ARCH-203` @breaking-guard re-verification → **COMPATIBLE**: all changes additive relative to the working tree; entire `validate_json` surface unreleased (zero external consumers); original D.2 body intact verbatim (predicate, isinstance check, JSONDecodeError clause, ValidationError clause); all 12 pre-existing validators unchanged; `Mapping`/`bool` allowlist sanity-checked (dict subclasses pass; int/float/str/list/set/tuple intercepted; None short-circuits); no circular-import risk (`lamb/exc.py`, stdlib-only imports).

### A.2 Target Version
**lamb v3.x** (MINOR release) — This proposal introduces a new `validate_json` function for parsing JSON strings with optional JSON Schema validation. No breaking changes to existing APIs.

**Rationale for v3.x (not v4.0):**
- Purely additive: new function only — no changes to existing signatures, import paths, or deprecations
- Independent of AP-004 (unified processing module); users can adopt incrementally
- MINOR per semantic versioning (new backward-compatible feature)

### A.3 Annotation
Proposal to add `validate_json()` function for parsing JSON strings with optional JSON Schema validation. This addresses the common use case where API endpoints receive JSON strings in request fields that need parsing and validation. The function supports both simple JSON parsing and schema-based validation, with integration into `dpath_value()` via the `transform` parameter.

**Independent implementation:** This proposal is **independent of AP-004**. Can be implemented immediately on current codebase without waiting for unified processing module. Integration with AP-004 (when implemented) is straightforward — `validate_json` will be migrated to `processing.py` with other validators.

### A.4 Amendment 1 (2026-12-13): Wrap `jsonschema.SchemaError`

**Problem:** D.2 catches only `jsonschema.ValidationError`. An invalid *schema definition* (e.g. `{"type": "not_a_type"}`, `{"required": "name"}`) raises `jsonschema.exceptions.SchemaError` — a sibling (not subclass) of `ValidationError` — so it leaked raw out of `validate_json()`, violating the library policy that only lamb exceptions surface to callers.

**Decision (stakeholder, 2026-12-13):** wrap in `ImproperlyConfiguredError` (`ServerError` family, 500 — `lamb/exc.py`, "syntax sugar for improperly configured server params"). Rationale: a schema is a developer-supplied configuration parameter, so an invalid schema is a server-side misconfiguration, not a client input error.

**Implementation (additive to D.2, after the `ValidationError` clause):**
```python
        except jsonschema.SchemaError as e:
            logger.debug(f"JSON Schema definition invalid: key={key!r}, error={e}, schema={schema!r}")
            raise ImproperlyConfiguredError(
                f"Invalid JSON schema for field '{key or 'unknown'}'",
                error_details={"key": key, "reason": "invalid_schema"},
            ) from e
```
Plus: `ImproperlyConfiguredError` added to the `lamb.exc` import block; docstring `Raises` updated.

**Empirical basis (jsonschema 4.26, installed):** `validate()` calls `cls.check_schema(schema)` before instance validation; `check_schema` raises `SchemaError.create_from(error)` for any meta-schema violation; documented in the `validate()` docstring.

**Open edge case (non-dict schemas):** behavior for `schema=42` / `"str"` / `[...]` is not settled from source reading (possible `TypeError` from `applicable_validators` independent of `check_schema`). @test-engineer must characterize it empirically; if a non-`SchemaError` exception leaks, @developer is consulted to widen the catch.

**Compatibility:** purely additive — converts a previously-leaking third-party exception into a lamb exception; no consumer could have depended on the raw leak. `🔴 ARCH-203` @breaking-guard re-verification required after implementation.

**Tests:** new `TestValidateJsonInvalidSchema` — invalid schema definitions + invalid schema argument types; pins the wrapped behavior (and the characterized non-dict edge case).

### A.5 Amendment 2 (2026-12-13): Non-dict schema argument guard

**Empirical finding (wave C, jsonschema 4.26):** `jsonschema.validate()` calls `validator_for(schema)` BEFORE `check_schema()`. For non-container schemas (e.g. `schema=42`), `validator_for` evaluates `"$schema" not in schema` → raw `TypeError: argument of type 'int' is not a container or iterable` leaks out of `validate_json()` — no `SchemaError` is ever raised, so the Amendment 1 catch never fires. String/list schemas pass the `in` check, reach `check_schema`, produce `SchemaError` → wrapped correctly by Amendment 1 (verified by tests: 4 invalid definitions + `schema="not a schema"` + `schema=[1, 2]`).

**Decision (stakeholder policy, 2026-12-13 — «оборачиваем, это базовая политика либы»):** explicit type guard before the `jsonschema.validate()` call. Mechanism rationale: pre-check chosen over widening the catch to `TypeError` — catching `TypeError` would risk masking genuine unrelated TypeErrors from deeper in validation as configuration errors.

**Implementation (additive to D.2, inside the existing `if schema is not None:` block, before the `try`):**
```python
    if schema is not None and not isinstance(schema, (Mapping, bool)):
        logger.debug(
            f"JSON schema argument type invalid: key={key!r}, expected=dict|bool|None, "
            f"actual={type(schema).__name__}, value={schema!r}"
        )
        raise ImproperlyConfiguredError(
            f"Invalid JSON schema for field '{key or 'unknown'}'",
            error_details={"key": key, "reason": "invalid_schema"},
        )
```
Plus `from collections.abc import Mapping` (stdlib import block). Boolean schemas pass through (valid JSON Schema documents per spec; jsonschema handles `True`/`False` natively). Same public message and `error_details` shape as the Amendment 1 path — one consistent public surface for "invalid schema". No `__cause__` (nothing is caught on this path).

**Error precedence preserved:** the guard sits inside the schema block AFTER `json.loads` — malformed JSON still reports `invalid_json` first.

**Tests:** restore the deleted `schema=42` case (expecting `ImproperlyConfiguredError`, `__cause__ is None`). The string/list argument cases (`schema="not a schema"`, `schema=[1, 2]`) ALSO take the guard path — the `isinstance` check intercepts them before jsonschema sees them — so their `__cause__`-SchemaError assertions are relaxed to `__cause__ is None`; public surface (exception type, message, `error_details`) is unchanged and identical across ALL invalid-schema-argument paths. Amendment 1's dict-based invalid-definition tests (with `__cause__` = SchemaError) remain unchanged.

**Resolution note (2026-12-13):** the initial draft of this amendment claimed the string/list cases would stay "unchanged (already pass via Amendment 1)" — internally inconsistent with the guard code, since the `isinstance` check intercepts `str`/`list` before `validator_for` runs. Resolved in favor of the guard: one principled rule — only `Mapping`/`bool` are valid JSON Schema documents; every other argument type takes the guard path with an identical public surface. Rejected alternative: widening the guard allowlist to `(Mapping, bool, str, list)` so str/list keep Amendment-1 chaining (`__cause__` = SchemaError) — ad hoc (depends on jsonschema internals for every possible non-container type) and inconsistent with the `dict | None` API contract.

### A.6 Amendment 3 (2026-12-13): Exception classes for invalid schema — split by fault kind

**Stakeholder feedback (2026-12-13):** `ImproperlyConfiguredError` (used by Amendments 1+2) is reserved in this project for system-level configuration errors; invalid JSON Schema must not surface it.

**Decision (split by fault kind — stakeholder options 1+2):**
- **Invalid schema ARGUMENT TYPE** (A.5 guard path — non-`Mapping`/non-`bool`): `InvalidParamTypeError`, `error_details={"key": key, "reason": "schema_type_mismatch"}`, no `__cause__` (nothing is caught), DEBUG log kept.
- **Invalid schema DEFINITION** (A.4 — dict schema violating the meta-schema): `InvalidParamValueError`, `error_details={"key": key, "reason": "invalid_schema"}`, `__cause__` = `jsonschema.SchemaError` (`from e`), DEBUG log kept.
- Public message UNCHANGED for both paths: `"Invalid JSON schema for field '{key or 'unknown'}'"`.
- `ImproperlyConfiguredError` import removed from `validators.py` (no remaining module usages — verified by grep).

**Rejected alternative:** `ProgrammingError` (500 family; stakeholder noted its auto-logging: "`__init__` logs the custom message at CRITICAL and overrides it with the generic `_message` — separately no need to log"). Rejected because `message_override=True` squashes the field-specific public message into the generic "Improperly implemented server side call" (losing field context), while the InvalidParam* split keeps `validate_json`'s caller-side consistency and preserves both `__cause__` semantics and the field name. Precedent for the alternative exists (`transformers.py`) — a one-line switch if 500 semantics are ever preferred.

**Tests/docs:** the 7 `TestValidateJsonInvalidSchema` tests updated (4 definition tests → `InvalidParamValueError` + reason `"invalid_schema"`; 3 guard tests → `InvalidParamTypeError` + reason `"schema_type_mismatch"`); docs error-handling table variant 3 splits into definition/argument-type rows. CHANGELOG unchanged (feature unreleased).

### A.7 Scope Expansion (2026-12-13): Amendments 4-6 + Candidate Evaluation

**Stakeholder directive (Vladimir Konev, 2026-12-13):** the following work items expand AP-008's scope (Amendments 4-6). All items are confined to `lamb/utils/validators.py` + tests + docs. References are by function name (exact line numbers intentionally omitted — they drift quickly in a large module).

**Amendment 4 — Widen `validate_json` accepted types to `str | bytes`** (Future work #1)
- Rationale: `json.loads` natively accepts `bytes` (UTF-8/16/32 with BOM sniffing); sibling validators already model string-likes with PEP 695 `[AnyStr: (bytes, str)]` (`validate_positive_int`, `validate_port`).
- Hard dependency: bytes-aware trimming pre-patch in `validate_length` (Amendment 5 below) — currently `isinstance(value, str)` silently skips bytes from `trimming`/`empty_as_none`, so `b""` + `allow_none=True` raises "Minimum = 1" while `""` returns `None` (asymmetric).
- Changes: `validate_json` signature widened to `value: str | bytes`; type check `isinstance(value, (str, bytes))`; `json.loads` unchanged. The dead `from typing import AnyStr` import (shadowed by the PEP 695 parameters) is removed if verification confirms it is unused.

**Amendment 5 — Normalize `validate_length`/`validate_not_empty` `error_details` (bare key → `{"key", "reason"}`)** (Future work #2)
- Four raise sites in `validate_length`, **messages byte-identical**, only `error_details` changes:

| Failure | `reason` | New `error_details` |
|---------|----------|---------------------|
| empty after trimming | `empty_value` | `{"key": key, "reason": "empty_value"}` |
| no `len()` support | `type_mismatch` | `{"key": key, "reason": "type_mismatch"}` |
| below `min_length` | `too_short` | `{"key": key, "reason": "too_short"}` |
| above `max_length` | `too_long` | `{"key": key, "reason": "too_long"}` |

- `validate_not_empty` is a pure delegator → inherits automatically, zero separate change.
- Consumer audit: no programmatic reader of these `error_details` in `lamb/**` (`middleware/rest.py` passes through opaquely; `exc.py` only stores/renders) → shape change is safe; MINOR-level behavioral change, audited by @breaking-guard.
- Bytes-aware trimming pre-patch (Amendment 4 prerequisite): extend the trimming type check to `isinstance(value, (str, bytes))` with `separator = b" " if isinstance(value, bytes) else " "` — `bytes.split()` / `b" ".join()` mirror `str` semantics exactly.
- Downstream: `validate_json`'s delegated empty/None paths get dict-shaped details → fully uniform public surface; its docstring "bare-key error_details" note becomes obsolete → updated in the same wave.

**Amendment 6 — Complete docstrings for all validators in `validators.py`** (stakeholder directive, 2026-12-13)
- Validators lacking a full docstring: `validate_phone_number` (one-liner → expand), `validate_email`, `validate_url`, `validate_positive_int`, `validate_port`, `validate_ip_address`, `validate_timeout`, `validate_not_empty`, `v_opt_uuid`, `v_opt_string`.
- Style: Google-style `Args:` / `Returns:` / `Raises:` per the `validate_json` precedent; document parameters, return types, and raised exception types with their `reason` codes. Documentation-only; zero behavioral impact. `validate_json` already has a full docstring (receives only the small Amendment-4/5 sync edits noted above).
- **Style unification (follow-up, 2026-12-13):** the two validators still carrying legacy reST docstrings — `validate_range` and `validate_length`, using `:param:`/`:raises:` — get their **entire docstring block rewritten** to the same standard Google style, preserving all content (parameters, return, and raises including the Amendment-5 dict-shaped `reason` codes for `validate_length`). Documentation-only; zero behavioral impact. `validate_range`'s bare-key `error_details` stays out of scope (no reason codes claimed in its docstring). **Done (2026-12-13):** both blocks rewritten to Google style with descriptions preserved verbatim; all 16 docstrings in `validators.py` are now unified; suite re-verified **241 passed / 0 failed**, ruff clean.

**Candidate-function evaluation** (stakeholder question, 2026-12-13): three helpers from a sibling project were evaluated as addition candidates — **all rejected as redundant, no new public API**:
- `v_opt_not_empty` → duplicates `v_opt_string`'s delegating body (already wraps `validate_length` with `allow_none`/`empty_as_none`/`trimming` + a type check).
- `v_opt_uuid` → already exists with richer behavior (accepts `uuid.UUID` instances, `key` param, delegates to `transform_uuid`).
- `v_json` → fully covered by `validate_json`, which adds JSON Schema validation and structured `error_details`.

**Implementation status (2026-12-13) — COMPLETE:**
- **Amendments 4-6** implemented by @developer in `lamb/utils/validators.py` (19 targeted edits): dead `from typing import AnyStr` import removed; two post-audit cosmetic-accuracy strings fixed (DEBUG log `expected=str|bytes`; docstring `Raises:`). Zero unintended code-path change.
- **@test-engineer**: updated 25 contract pins (7 Amendment-3 exception splits, 17 Amendment-5 dict-shaped `error_details`, 1 Amendment-4 bytes-acceptance inversion) + added 7 bytes-symmetry tests (`test_json.py` +2, `test_length.py` +3, `test_not_empty.py` +2). Suite: `tests/unit/utils/validators` → **241 passed, 0 failed**; `tests/unit` → **1104 passed, 5 warnings** (0 failed; warnings pre-existing in `test_utils_init.py`). ruff: `All checks passed!` (file + repo-wide), `151 files already formatted`.
- **@breaking-guard** ARCH-203 re-verification → **COMPATIBLE**: Amendment 4 additive (unreleased API, zero callers); Amendment 5 = MINOR behavioral change on released `validate_length`/`validate_not_empty` (zero internal `.error_details` readers; str-path messages byte-identical; sole external-visible surface = `middleware/rest.py` opaque pass-through into HTTP error bodies → CHANGELOG entry mandatory, no shim/deprecation needed); Amendment 6 documentation-only (all 10 function bodies verified verbatim-unchanged).
- **@technical-writer**: `docs/utilities/validators_transformers.md` — critical correctness fix (removed obsolete `ImproperlyConfiguredError`; error table now the Amendment-3 split, four variants; `str | bytes` signature; new §Error Details with the 4 reason codes; all bare-key wording purged) + `CHANGELOG.md` [Unreleased] folded into existing AP-008 entries (Amendment 5 flagged MINOR behavioral).
- **Boolean-schema allowlist pinned (2026-12-13, follow-up):** `TestValidateJsonBooleanSchema` (14 cases) pins `schema=True` (accept-all) / `schema=False` (reject-all) jsonschema 4.26 semantics + an explicit negative pin (bool does NOT trigger `InvalidParamTypeError`/`schema_type_mismatch`) — the `bool` allowlist member is now regression-covered (was comment-only). Folder `tests/unit/utils/validators` 241 → **255**, `test_json.py` 73 → **87**, full unit suite **1118 passed**.
- **Known residuals (out of scope, future candidates):** `validate_range` keeps bare-key `error_details`; pre-existing double-space quirk in `f"Field {key or ''}"` when `key=None`.

---

## B. Problem

The current framework lacks built-in support for JSON string parsing and validation:

1. **Manual JSON Parsing Pattern**
   - Current pattern: `json.loads()` + manual validation
   - Example:
     ```python
     import json

     data = json.loads(request_body["config_json"])
     if "name" not in data:
         raise InvalidParamValueError("Missing 'name' field")
     ```
   - Repetitive boilerplate across codebase
   - Error handling inconsistent

2. **No JSON Schema Support**
   - Users must manually integrate `jsonschema` library
   - No standard pattern for schema validation
   - Schema validation errors not wrapped in lamb exceptions

3. **Awkward dpath_value Integration**
   - Current pattern requires lambda wrapper:
     ```python
     data = dpath_value(
         request_body,
         "config_json",
         transform=lambda v: json.loads(v),  # No validation
     )
     ```
   - No built-in validator for JSON strings

4. **Inconsistent Error Handling**
   - `json.JSONDecodeError` not wrapped in lamb exceptions
   - Error messages lack context (field name, key path)
   - No standard pattern for JSON validation errors

5. **Code References:**
   - `lamb/utils/validators.py` — No JSON validator
   - `lamb/utils/transformers.py` — No JSON transformer
   - `lamb/utils/dpath.py` — `dpath_value()` with `transform` parameter (users must provide JSON parsing)

6. **Production Demand**
   - 3 analyzed projects have 15+ JSON parsing locations each
   - Common pattern: API receives JSON string in field, needs parsing + validation
   - Example: `config_json`, `metadata`, `extra_data` fields

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (zero breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`
- **Backward compatibility:** Existing code must work unchanged
- **Error handling:** JSON errors wrapped in `InvalidParamValueError` with context
- **Dependency:** `jsonschema` added as main dependency (lightweight, ~100 KB pure Python + rpds-py with pre-built wheels)
- **Performance:** Zero overhead when `validate_json` not used

---

## D. Solution Overview

Add `validate_json()` function to `lamb/utils/validators.py` with support for:
1. Simple JSON string parsing
2. Optional JSON Schema validation
3. Integration with `dpath_value()` via `transform` parameter
4. Consistent error handling with lamb exceptions

### D.1 Function Signature

> **Baseline note (Amendments 4-5, 2026-12-13):** the signature and docstring below are the original approved baseline. `value` was later widened to `str | bytes` (Amendment 4), and the empty/None `error_details` normalized to dict-shaped `{"key", "reason"}` (Amendment 5) — see A.7 for the final contract.

```python
# lamb/utils/validators.py (modified)
def validate_json(
    value: str,
    schema: dict | None = None,
    key: str | None = None,
    allow_none: bool = False,
) -> dict | list | str | int | float | bool | None:
    """Parse JSON string and optionally validate against JSON Schema.
    
    Args:
        value: JSON string to parse
        schema: Optional JSON Schema dict for validation
        key: Optional key name for error messages
        allow_none: If True, return None for None or empty input
    
    Returns:
        Parsed JSON value (dict, list, or primitive)
    
    Raises:
        InvalidParamValueError: If JSON is invalid or fails schema validation
        InvalidParamTypeError: If value is not a string
        Empty/None paths (allow_none=False) raise from validate_length with
        its own messages and bare-key error_details — see F.3 note
    
    Examples:
        # Basic parsing
        data = validate_json('{"name": "Alice", "age": 30}')
        # → {"name": "Alice", "age": 30}
        
        # With schema validation
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer", "minimum": 0}
            },
            "required": ["name"]
        }
        data = validate_json(json_string, schema=schema)
        
        # Use with dpath_value
        data = dpath_value(request_body, "json_field", transform=validate_json)
        
        # Use with schema validation (prefer functools.partial over lambda)
        from functools import partial
        data = dpath_value(
            request_body, "json_field",
            transform=partial(validate_json, schema=my_schema)
        )
    """
```

### D.2 Implementation (Python)

> **Baseline note (Amendment 4, 2026-12-13):** the `isinstance(value, str)` check below is now `isinstance(value, (str, bytes))` — `validate_json` accepts `str | bytes` (see A.7).

> **Accompanying change (accepted):** `validate_email` / `validate_url` are the only consumers of the bare `ValidationError` import — their except-clauses switch to `django_exc.ValidationError` (behavior identical — same class object; see A.1 Verification).

```python
# lamb/utils/validators.py (modified)
import json

import django.core.exceptions as django_exc
import jsonschema

from django.core.validators import EmailValidator, URLValidator


def validate_email(value: str | None, allow_none: bool = False) -> str | None:
    # early return
    if value is None and allow_none:
        return value

    # parse value
    try:
        EmailValidator()(value)
        return value
    except django_exc.ValidationError as e:
        raise InvalidParamValueError("Invalid email format") from e


def validate_url(value: str | None, allow_none: bool = False, schemes: list[str] | None = None) -> str | None:
    # early return
    if value is None and allow_none:
        return value

    # parse value
    schemes = schemes or ["https", "http"]
    try:
        URLValidator(schemes=schemes)(value)
        return value
    except django_exc.ValidationError as e:
        raise InvalidParamValueError("Invalid URL format") from e


def validate_json(
    value: str,
    schema: dict | None = None,
    key: str | None = None,
    allow_none: bool = False,
) -> dict | list | str | int | float | bool | None:
    """Parse JSON string with optional JSON Schema validation.

    Security: public error messages are abstract (no sensitive data);
    full details logged at DEBUG level.
    """
    # The predicate result is discarded on purpose: trimming collapses internal
    # whitespace — the original value must reach json.loads unchanged.
    if validate_not_empty(value, key=key, trimming=True, allow_none=allow_none) is None:
        return None

    if not isinstance(value, str):
        logger.debug(
            f"JSON type check failed: key={key!r}, expected=str, actual={type(value).__name__}, value={value!r}"
        )
        raise InvalidParamTypeError(
            f"Invalid type for field '{key or 'unknown'}'", error_details={"key": key, "reason": "type_mismatch"}
        )

    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as e:
        value_snippet = value[:100] + "..." if len(value) > 100 else value
        logger.debug(f"JSON parsing failed: key={key!r}, error={e}, value_snippet={value_snippet!r}")
        raise InvalidParamValueError("Invalid JSON format", error_details={"key": key, "reason": "invalid_json"}) from e

    if schema is not None:
        try:
            jsonschema.validate(instance=parsed, schema=schema)
        except jsonschema.ValidationError as e:
            logger.debug(
                f"JSON Schema validation failed: key={key!r}, path={list(e.path)}, message={e.message}, "
                f"schema={schema!r}, instance={parsed!r}"
            )
            raise InvalidParamValueError(
                f"Validation failed for field '{key or 'unknown'}'",
                error_details={"key": key, "reason": "schema_validation_failed"},
            ) from e

    return parsed
```

### D.3 Export Strategy

```python
# lamb/utils/validators.py (modified)
__all__ = [
    # ... existing exports ...
    "validate_json",  # NEW
]
```

### D.4 dpath_value Integration

**No changes to `dpath_value` required** — users can use `validate_json` directly:

```python
from functools import partial

# Simple JSON parsing
data = dpath_value(request_body, "config_json", transform=validate_json)

# With schema validation (use partial, not lambda)
schema = {"type": "object", "properties": {"name": {"type": "string"}}}
data = dpath_value(request_body, "config_json", transform=partial(validate_json, schema=schema))
```

**Rationale:** 
- Single code path in `dpath_value` is simpler
- `functools.partial` preferred over lambdas for transforms (clearer intent, better performance)
- Users compose transforms as needed (existing pattern)

**dpath_value semantics:** None-check ordering, `default=`/transform error interaction, and `req_type`-before-`transform` ordering are described in **AP-001 (DPath Value Enhancement, In Review)** — including its planned breaking change to `default` semantics. AP-008 relies on the current documented behavior and introduces no changes to `dpath_value`; Phase 3 includes integration tests for this interaction.

### D.5 Dependency Strategy

**jsonschema library:** Main dependency (Decision #2 — Approved):

```toml
# pyproject.toml (modified)
[project]
dependencies = [
    # ... existing dependencies ...
    "jsonschema>=4.0",
]
```

**Rationale:**
- Lightweight (~100 KB pure Python core + rpds-py with pre-built wheels)
- Lighter than existing dependencies (boto3, celery, django, lxml, pillow)
- Project already uses Rust toolchain (PyO3), so rpds-py is not a concern
- Python 3.14+ eliminates importlib_metadata dependency
- Avoids proliferating optional dependency extras for a single function
- No module-level import check needed — direct import at top of module

> **Version bound advisory (@breaking-guard):** `jsonschema>=4.0` is an unbounded floor — jsonschema 5.x satisfies it. No conflict with the current dependency set, but consider pinning `jsonschema>=4.0,<6` if the team wants to guard against a future incompatible major release. (Forward-compat hygiene note, not a backward-compat risk for lamb consumers.)

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Built-in JSON Parsing** | No more manual `json.loads()` + error handling |
| **JSON Schema Support** | Standard validation for JSON structures |
| **Consistent Error Handling** | JSON errors wrapped in lamb exceptions with context |
| **dpath_value Integration** | Clean pipeline: `transform=validate_json` |
| **Lightweight Dependency** | jsonschema ~100 KB, lighter than existing deps (boto3, celery, django) |
| **Backward Compatible** | Existing code works unchanged |
| **Production Ready** | Addresses common use case (15+ locations per project) |
| **Whitespace-Safe Parsing** | Predicate composition (`validate_not_empty`, return discarded) preserves JSON internal whitespace (no trimming corruption) |
| **Security** | Abstract error messages (no sensitive data exposure) |

### E.2 Drawbacks

| Drawback | Description | Mitigation |
|----------|-------------|------------|
| **API Complexity** | Another function to learn | Simple, intuitive API (similar to existing validators) |
| **Schema Validation Overhead** | JSON Schema validation adds latency | Optional (only when `schema` parameter provided) |

---

## F. Decisions Required

This section contains all open decisions requiring stakeholder approval before implementation.

### F.1 Function Location

**Decision #1:** Where should `validate_json` be located?

| Option | Location | Pros | Cons |
|--------|----------|------|------|
| **A: validators.py** | `lamb/utils/validators.py` | Consistent with other validators | Name suggests validation only (not parsing) |
| **B: transformers.py** | `lamb/utils/transformers.py` | Emphasizes parsing (transform) | Misses validation aspect |
| **C: Both (re-export)** | Implement in one, re-export in other | Maximum discoverability | Code duplication |
| **D: Separate module** | `lamb/utils/json_utils.py` | Dedicated module | Another module to learn |

**Decision:** **Option A** — `validators.py`. Function name `validate_json` emphasizes validation (parsing is implicit). Consistent with existing validator patterns. (Approved by stakeholder, 2026-12-11)

### F.2 JSON Schema Library

**Decision #2:** Should JSON Schema validation use a library or custom implementation?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: jsonschema Library (main dep)** | Use `jsonschema` PyPI package as main dependency | Full JSON Schema support, well-tested, lightweight | Adds to core dependencies |
| **B: jsonschema Library (optional)** | Use `jsonschema` PyPI package as optional | Zero overhead for non-users | Proliferates optional extras |
| **C: Custom Validation** | Implement basic validation only | No dependency | Limited schema support, reinventing wheel |

**Decision:** **Option A** — Use `jsonschema` as a main dependency. Lightweight relative to existing stack (~100 KB + rpds-py with wheels); avoids optional dependency sprawl for a single function. (Approved by stakeholder, 2026-12-11)

### F.3 Error Message Format & Security

**Decision #3:** How should JSON validation errors be formatted (with security in mind)?

| Option | Format | Pros | Cons |
|--------|--------|------|------|
| **A: Abstract Messages** | `"Invalid JSON format"` + `error_details={"key": key, "reason": "invalid_json"}` | No sensitive data exposure, safe for API responses | Less human-readable |
| **B: Detailed Messages** | `"Invalid JSON: {e.msg}"` + full `error_details` | Easier debugging | May expose sensitive data (JSON content, schema details) |
| **C: Hybrid** | Abstract message + safe `error_details` + DEBUG logs with full details | Security + debuggability | Slightly more complex implementation |

**Decision:** **Option C** — Abstract public messages (no sensitive data), safe `error_details` (`key`, `reason`), full details in DEBUG logs only. Consistent with security best practices. (Approved by stakeholder, 2026-12-11)

> **Note (rev. 2026-12-12):** empty/None failure paths delegate to `validate_not_empty`/`validate_length` and carry their `error_details` format (bare `key`); `invalid_json` / `schema_validation_failed` / non-str-type paths keep the `{"key", "reason"}` shape. Security properties (no sensitive data in public messages/details) hold for all paths. Stakeholder accepted the mixed format; normalizing `validate_length` output was subsequently implemented as Amendment 5 (all paths now carry dict-shaped `{"key", "reason"}` `error_details`; see A.7).

### F.4 allow_none Semantics

**Decision #4:** Should `allow_none` apply to None input, empty string, or both?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: None Only** | `allow_none=True` allows None input, empty string raises | Clear distinction | Inconsistent with other validators |
| **B: Empty String Only** | `allow_none=True` allows empty string, None raises | Practical (empty string = missing) | Confusing (parameter name) |
| **C: Both** | `allow_none=True` allows both None and empty string | Consistent with other validators | Less granular control |

**Decision:** **Option C** — Both None and empty string. Consistent with `validate_length`, `validate_email`, etc. (Approved by stakeholder, 2026-12-11)

> **Note (rev. 2026-12-12):** empty/None handling delegates to `validate_not_empty` (same code path as other validators), used as a predicate with the return value discarded.

---

## G. Implementation & Release Strategy

### G.1 Release Strategy: v3.x Additive Feature

| Aspect | Approach |
|--------|----------|
| **Version** | v3.x (MINOR release) |
| **Deprecation** | None (additive feature) |
| **Migration** | Documentation for opt-in usage |
| **Compatibility** | 100% backward compatible (existing calls unchanged) |

**Rationale:**
- Can be released immediately in v3.x
- Users can adopt incrementally
- Independent of AP-004 (unified processing module)

### G.2 Documentation Strategy

Documentation will include:

1. **API Reference** — `validate_json()` function signature and examples
2. **Usage Guide** — JSON parsing patterns, schema validation examples
3. **dpath_value Integration** — Examples with `transform=validate_json`
4. **Error Handling** — How to handle JSON validation errors
5. **JSON Schema Examples** — Common schema patterns (Appendix A)

### G.3 Implementation Checklist

- [x] **Phase 0: Characterization Tests (Before Implementation)**
  - [x] Create characterization tests for current manual JSON parsing patterns — *adapted: framework has no pre-existing `validate_json`, so characterization targets the delegation contract `validate_json` inherits (`validate_not_empty` → `validate_length`) — `TestCharacterizationDelegationContract` (in `tests/unit/utils/validators/test_json.py`)*
  - [x] Document existing error handling patterns (`json.JSONDecodeError`, etc.) — *F.3 error-format analysis; exact messages/error_details pinned by characterization tests*
  - [x] Capture production use cases (15+ locations per project) — *N/A for the framework repo (usage sites live in consumer projects); patterns captured in §B Problem*
  - [x] **Per `🔴 DEV-004`:** Characterization tests before any refactoring — *delivered in new test file §1 (append-only; existing suite untouched)*

- [x] **Phase 1: Python Implementation**
  - [x] Add dependency via `uv add "jsonschema>=4.0"` to main `dependencies` (requires user approval — 🔴 LMB-03M003; @developer only — 🔴 LMB-03M004) — *done 2026-12-13: jsonschema 4.26.0, added to `pyproject.toml` dependencies*
  - [x] Add module-qualified imports: `import django.core.exceptions as django_exc`, `import jsonschema` — *`lamb/utils/validators.py`*
  - [x] Switch `validate_email`/`validate_url` except-clauses to `django_exc.ValidationError` (stakeholder-approved; behavior identical — same class object) — *class identity proven by @breaking-guard*
  - [x] Implement `validate_json()` in `lamb/utils/validators.py` — *verbatim per D.2*
  - [x] Use `validate_not_empty` as a predicate (pass `key=`, discard return value; original unmutated value goes to `json.loads`) — *with explanatory comment*
  - [x] Keep explicit `isinstance(value, str)` check (bytes/list/dict pass the predicate via `len()`)
  - [x] Use `jsonschema.validate(...)` / `except jsonschema.ValidationError` (module-qualified)
  - [x] Add to `__all__` exports

- [x] **Phase 2: Error Handling & Security**
  - [x] Wrap `json.JSONDecodeError` in `InvalidParamValueError` (abstract message, no JSON content) — *message "Invalid JSON format"*
  - [x] Wrap `jsonschema.ValidationError` in `InvalidParamValueError` (abstract message, no schema/instance details) — *message "Validation failed for field '{key}'"*
  - [x] `error_details` contains only safe metadata, no raw values (`invalid_json` / `schema_validation_failed` / non-str paths: `{"key", "reason"}`; empty/None paths: delegated to `validate_length` — dict-shaped `{"key", "reason"}` per Amendment 5) — *security tests with sentinel value in `validators/test_json.py`*
  - [x] Preserve original exception in `__cause__` for internal debugging — *`from e` chaining*
  - [x] **DEBUG logging:** Full details (value snippets, schema, instance) for troubleshooting
  - [x] **Public messages:** Abstract, no sensitive data exposure — *verified by security tests*

- [x] **Phase 3: Testing** — *all in `tests/unit/utils/validators/test_json.py` (9 classes: 8 base + `TestValidateJsonInvalidSchema` from Amendments 1+2); restructured from the original flat file per stakeholder request (dpath/ folder convention): per-validator files, edge-case tests dissolved into specialized validator files (1 exact duplicate excluded — already covered in `test_ip_address.py`)*
  - [x] Characterization tests for existing patterns (baseline) — *`TestCharacterizationDelegationContract`*
  - [x] Test basic JSON parsing (valid/invalid JSON) — *`TestValidateJsonBasicParsing`*
  - [x] Test schema validation (valid/invalid schemas) — *`TestValidateJsonSchemaValidation`*
  - [x] Test `allow_none` behavior (None, empty string, whitespace) — *`TestValidateJsonAllowNone`*
  - [x] Test `key` parameter in error messages — *covered in parsing and schema tests (`key=None` → 'unknown' fallback)*
  - [x] Test `dpath_value` integration with `partial(validate_json, schema=...)` — *`TestValidateJsonDpathIntegration`*
  - [x] Test whitespace preservation (internal whitespace in JSON string literals is NOT collapsed — predicate return discarded) — *`TestValidateJsonWhitespacePreservation`*
  - [x] Test predicate integration: None/empty/whitespace with `allow_none=True/False` — exception types match F.4; empty/None errors carry `validate_length` format — *characterization class: exact messages; `error_details` dict-shaped per Amendment 5*
  - [x] Test non-`str`/`bytes` inputs (int/list/dict) raise `InvalidParamTypeError` (Amendment 4 widened the contract to `str | bytes`) — *`TestValidateJsonNonStringInputs`; tests encode ACTUAL behavior: non-empty containers/int → `InvalidParamTypeError`; EMPTY containers → `InvalidParamValueError` (predicate `min_length` fires before `isinstance`)*
  - [x] Test `dpath_value` interaction (per AP-001 semantics): `None` field + `allow_none=True`; `default=` swallowing transform errors; `req_type`-before-`transform` ordering — *`TestValidateJsonDpathIntegration`*
  - [x] **Per `🔴 TEST-001`–`TEST-006`:** Full test coverage — *71 tests in `validators/test_json.py` (64 base + 7 invalid-schema from Amendments 1+2); folder `tests/unit/utils/validators/` = 234 passed (235 − 1 exact duplicate excluded in edge-case dissolution); full regression: `1097 passed, 5 warnings` (0 failed; warnings pre-existing in `test_utils_init.py`); security sentinel assertions in `TestValidateJsonSecurity`*

- [x] **Phase 4: Documentation**
  - [x] API reference for `validate_json()` — *`docs/utilities/validators_transformers.md` §JSON Validation (signature + parameter table)*
  - [x] Usage examples (basic parsing, schema validation) — *same section; examples verified against implementation by @technical-writer*
  - [x] JSON Schema examples (Appendix A) — *all five Appendix A schemas included (object/array/nested/enum/pattern)*
  - [x] `functools.partial` usage examples (not lambdas) — *§With dpath_value; rationale documented*
  - [x] Task for @technical-writer: Review documentation — *done 2026-12-13: 2 targeted corrections (non-str input contract incl. empty-container behavior; invalid-JSON error variant added); CHANGELOG entries verified DOC-201–204 compliant; README link-only — no changes needed*

---

## H. Success Metrics

- [x] Characterization tests created (baseline for existing patterns) — *`TestCharacterizationDelegationContract`*
- [x] `validate_json()` implemented in `lamb/utils/validators.py` — *verbatim per D.2*
- [x] Predicate composition (`validate_not_empty`, return discarded) preserves JSON internal whitespace (no trimming corruption) — *`TestValidateJsonWhitespacePreservation`; explanatory comment*
- [x] Basic JSON parsing works (valid/invalid JSON) — *`TestValidateJsonBasicParsing`*
- [x] JSON Schema validation works (with `jsonschema` library) — *`TestValidateJsonSchemaValidation`*
- [x] Error handling consistent with lamb exceptions — *`InvalidParamValueError`/`InvalidParamTypeError` with `from e` chaining*
- [x] `dpath_value` integration works (`transform=partial(validate_json, schema=...)`) — *`TestValidateJsonDpathIntegration`*
- [x] jsonschema added to main dependencies in pyproject.toml — *jsonschema 4.26.0*
- [x] Module-qualified exception style applied (`django_exc` / `jsonschema`); `validate_email`/`validate_url` behavior unchanged — *breaking-guard: COMPATIBLE, class-identity proof*
- [x] Full test coverage (parsing, validation, error handling, whitespace preservation) — *8 test classes; 511 passed in tests/unit/utils*
- [x] Documentation completed (API reference, examples, `partial` usage) — *`docs/utilities/validators_transformers.md` §JSON Validation*

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Function location? | **Option A: validators.py** | ✅ Approved |
| 2 | JSON Schema library? | **Option A: jsonschema as main dependency** | ✅ Approved |
| 3 | Error message format? | **Option C: Hybrid (abstract message + error_details + DEBUG logs)** | ✅ Approved |
| 4 | allow_none semantics? | **Option C: Both None and empty string** | ✅ Approved |

---

## J. Related Tasks

- [x] **Characterization Tests (First!)**
  - [x] Document existing JSON parsing patterns in production code — *N/A for framework repo; patterns captured in §B*
  - [x] Create characterization tests for current error handling — *`TestCharacterizationDelegationContract` (delegation contract `validate_json` inherits)*
  - [x] **Per `🔴 DEV-004`:** Characterization tests before implementation — *delivered (append-only, existing suite untouched)*

- [x] **Implementation**
  - [x] Implement `validate_json()` in `lamb/utils/validators.py`
  - [x] Use `validate_not_empty` as a predicate (pass `key=`, discard return value; original value goes to `json.loads`)
  - [x] Module-qualified imports: `django_exc` (switch `validate_email`/`validate_url` except-clauses) + `jsonschema`
  - [x] Add `validate_json` to `__all__` exports

- [x] **Testing** — *`tests/unit/utils/validators/test_json.py`, 9 classes (8 base + `TestValidateJsonInvalidSchema`); per-validator folder structure per stakeholder request*
  - [x] Test JSON Schema validation with various schemas — *`TestValidateJsonSchemaValidation`*
  - [x] Test `dpath_value` integration with `functools.partial` — *`TestValidateJsonDpathIntegration`*
  - [x] Test whitespace preservation (internal whitespace in JSON string literals is NOT collapsed) — *`TestValidateJsonWhitespacePreservation`*
  - [x] Test `allow_none` behavior (None, empty string, whitespace) + predicate-integration error formats — *`TestValidateJsonAllowNone` + `TestCharacterizationDelegationContract`*
  - [x] Test non-`str`/`bytes` inputs (int/list/dict) → `InvalidParamTypeError` (Amendment 4: contract is `str | bytes`) — *`TestValidateJsonNonStringInputs` (actual behavior incl. empty-container `InvalidParamValueError` path)*
  - [x] Test `dpath_value` interaction per AP-001 semantics (None+allow_none, default swallowing, req_type ordering) — *`TestValidateJsonDpathIntegration`*
  - [x] Task for @test-engineer: Full test coverage (characterization + new tests) — *done 2026-12-13: 709-line test file, unit suite green (511 passed in tests/unit/utils)*

- [x] **Documentation**
  - [x] Document `validate_json()` usage patterns — *`docs/utilities/validators_transformers.md` §JSON Validation*
  - [x] Include `functools.partial` examples (not lambdas) — *§With dpath_value*
  - [x] Task for @technical-writer: API documentation and examples — *done 2026-12-13 (review + 2 corrections; CHANGELOG verified)*

- [x] **Review**
  - [x] Task for @developer: Review Python implementation — *implemented + self-verified 2026-12-13: ruff check/format clean, pytest green (511 passed in tests/unit/utils incl. new test file); spec-conformance confirmed (D.2 verbatim)*
  - [x] Task for @breaking-guard: Verify zero breaking changes (incl. exception-reference refactor in `validate_email`/`validate_url`) — *post-implementation audit 2026-12-13: **COMPATIBLE** (see A.1 Implementation sign-off)*

- [x] **Future work — both candidates absorbed into AP-008 scope and implemented (2026-12-13)**
  - [x] ~~Candidate: widen `validate_json` accepted types to `bytes`~~ → **implemented as Amendment 4** (`str | bytes`; see A.7)
  - [x] ~~Candidate: normalize `validate_length`/`validate_not_empty` error output (`error_details` → `{"key", "reason"}` dict)~~ → **implemented as Amendment 5** (dict-shaped everywhere; see A.7)

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
07 December 2026

### K.3 Last Updated
13 December 2026

---

## Appendix A: JSON Schema Examples

### A.1 Simple Object Schema

```python
schema = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer", "minimum": 0, "maximum": 150},
        "email": {"type": "string", "format": "email"},
    },
    "required": ["name", "email"],
    "additionalProperties": False,
}

data = validate_json(json_string, schema=schema)
```

### A.2 Array Schema

```python
schema = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"id": {"type": "integer"}, "name": {"type": "string"}},
        "required": ["id", "name"],
    },
    "minItems": 1,
    "maxItems": 100,
}

data = validate_json(json_string, schema=schema)
```

### A.3 Nested Schema

```python
schema = {
    "type": "object",
    "properties": {
        "user": {
            "type": "object",
            "properties": {
                "profile": {
                    "type": "object",
                    "properties": {"bio": {"type": "string"}, "avatar_url": {"type": "string", "format": "uri"}},
                }
            },
        }
    },
}

data = validate_json(json_string, schema=schema)
```

### A.4 Enum Schema

```python
schema = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["pending", "active", "completed", "cancelled"]},
        "priority": {"type": "integer", "enum": [1, 2, 3, 4, 5]},
    },
}

data = validate_json(json_string, schema=schema)
```

### A.5 Pattern Validation

```python
schema = {
    "type": "object",
    "properties": {
        "username": {"type": "string", "pattern": "^[a-zA-Z][a-zA-Z0-9_]{2,19}$"},
        "phone": {"type": "string", "pattern": "^\\+?[1-9]\\d{1,14}$"},
    },
}

data = validate_json(json_string, schema=schema)
```

---

## Appendix B: Usage Patterns

### B.1 Basic JSON Parsing

```python
# v3.x (manual) - NOT RECOMMENDED (exposes error details)
import json
import logging
from lamb.exc import InvalidParamValueError

logger = logging.getLogger(__name__)

try:
    data = json.loads(request_body["config_json"])
except json.JSONDecodeError as e:
    # Log full details for debugging
    logger.debug(f"JSON parsing failed: {e}")
    # Abstract public message (no sensitive data)
    raise InvalidParamValueError("Invalid JSON format")

# v3.x (with validate_json) - RECOMMENDED
from lamb.utils.validators import validate_json

data = validate_json(request_body["config_json"])
# Security: Abstract error messages, full details in DEBUG logs
```

### B.2 Schema Validation

```python
schema = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "age": {"type": "integer", "minimum": 0}},
    "required": ["name"],
}

data = validate_json(request_body["config_json"], schema=schema)
```

### B.3 dpath_value Integration

```python
from functools import partial
from lamb.utils import dpath_value
from lamb.utils.validators import validate_json

# Simple parsing
data = dpath_value(request_body, "config_json", transform=validate_json)

# With schema validation (use partial, not lambda)
schema = {"type": "object", "properties": {...}}
data = dpath_value(request_body, "config_json", transform=partial(validate_json, schema=schema))

# Reusable transformer for multiple fields
json_transformer = partial(validate_json, schema=my_schema)
data1 = dpath_value(request_body, "field1", transform=json_transformer)
data2 = dpath_value(request_body, "field2", transform=json_transformer)
```

**Note:** Use `functools.partial` instead of lambdas for transforms:
- Clearer intent (partial application vs inline function)
- Better performance (no function call overhead)
- Easier to test and reuse

### B.4 Error Handling & Security

```python
from lamb.exc import InvalidParamValueError

try:
    data = validate_json(request_body["config_json"], schema=schema)
except InvalidParamValueError as e:
    # Public message (abstract, no sensitive data)
    print(f"Message: {e}")
    # → "Validation failed for field 'config_json'"
    
    # Error details (safe metadata only)
    print(f"Details: {e.error_details}")
    # → {"key": "config_json", "reason": "schema_validation_failed"}
    
    # Original exception (for internal debugging, includes full details)
    if e.__cause__:
        print(f"Original: {e.__cause__}")
        # → jsonschema.exceptions.ValidationError: 'name' is a required property
```

**Security Notes:**
- **Public messages:** Abstract, no JSON content, schema details, or instance data
- **error_details:** Safe metadata only (`key`, `reason`), no raw values
- **DEBUG logs:** Full details (value snippets, schema, instance) for troubleshooting
- **Original exception:** Accessible via `__cause__` for internal debugging (not exposed to clients)

### B.5 allow_none Usage

```python
# Allow None input
data = validate_json(request_body.get("optional_json"), allow_none=True)

# Allow empty string
data = validate_json(request_body.get("optional_json", ""), allow_none=True)

# Strict mode (default)
data = validate_json(request_body["required_json"])  # Raises on None/empty
```
