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
**Approved** — All decisions approved by stakeholder (Vladimir Konev, 2026-12-11), ready for implementation

**Verification (sign-off):**
- `🔴 ARCH-203` @breaking-guard → **COMPATIBLE**: zero breaking changes, purely additive; no name collisions, no dependency conflicts; re-verified after the exception-reference refactor of `validate_email`/`validate_url` (behavior-identical — same class object).
- `🔴 ARCH-202` @developer → **FEASIBLE-WITH-CHANGES**: all findings resolved in D.2 (authoritative): module-qualified exception imports; `validate_not_empty` as discarded-return predicate (side-effect accepted — see F.3 note); explicit `isinstance(value, str)` check; duplicate `logger` removed; ruff F541 fixed.

### A.2 Target Version
**lamb v3.x** (MINOR release) — This proposal introduces a new `validate_json` function for parsing JSON strings with optional JSON Schema validation. No breaking changes to existing APIs.

**Rationale for v3.x (not v4.0):**
- Purely additive: new function only — no changes to existing signatures, import paths, or deprecations
- Independent of AP-004 (unified processing module); users can adopt incrementally
- MINOR per semantic versioning (new backward-compatible feature)

### A.3 Annotation
Proposal to add `validate_json()` function for parsing JSON strings with optional JSON Schema validation. This addresses the common use case where API endpoints receive JSON strings in request fields that need parsing and validation. The function supports both simple JSON parsing and schema-based validation, with integration into `dpath_value()` via the `transform` parameter.

**Independent implementation:** This proposal is **independent of AP-004**. Can be implemented immediately on current codebase without waiting for unified processing module. Integration with AP-004 (when implemented) is straightforward — `validate_json` will be migrated to `processing.py` with other validators.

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
   - `lamb/utils/validators.py:1-263` — No JSON validator
   - `lamb/utils/transformers.py:1-306` — No JSON transformer
   - `lamb/utils/dpath.py:35-160` — `dpath_value()` with `transform` parameter (users must provide JSON parsing)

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

> **Note (rev. 2026-12-12):** empty/None failure paths delegate to `validate_not_empty`/`validate_length` and carry their `error_details` format (bare `key`); `invalid_json` / `schema_validation_failed` / non-str-type paths keep the `{"key", "reason"}` shape. Security properties (no sensitive data in public messages/details) hold for all paths. Stakeholder accepted the mixed format; normalizing `validate_length` output is an optional additive follow-up (see J).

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

- [ ] **Phase 0: Characterization Tests (Before Implementation)**
  - [ ] Create characterization tests for current manual JSON parsing patterns
  - [ ] Document existing error handling patterns (`json.JSONDecodeError`, etc.)
  - [ ] Capture production use cases (15+ locations per project)
  - [ ] **Per `🔴 DEV-004`:** Characterization tests before any refactoring

- [ ] **Phase 1: Python Implementation**
  - [ ] Add dependency via `uv add "jsonschema>=4.0"` to main `dependencies` (requires user approval — 🔴 LMB-03M003; @developer only — 🔴 LMB-03M004)
  - [ ] Add module-qualified imports: `import django.core.exceptions as django_exc`, `import jsonschema`
  - [ ] Switch `validate_email`/`validate_url` except-clauses to `django_exc.ValidationError` (stakeholder-approved; behavior identical — same class object)
  - [ ] Implement `validate_json()` in `lamb/utils/validators.py`
  - [ ] Use `validate_not_empty` as a predicate (pass `key=`, discard return value; original unmutated value goes to `json.loads`)
  - [ ] Keep explicit `isinstance(value, str)` check (bytes/list/dict pass the predicate via `len()`)
  - [ ] Use `jsonschema.validate(...)` / `except jsonschema.ValidationError` (module-qualified)
  - [ ] Add to `__all__` exports

- [ ] **Phase 2: Error Handling & Security**
  - [ ] Wrap `json.JSONDecodeError` in `InvalidParamValueError` (abstract message, no JSON content)
  - [ ] Wrap `jsonschema.ValidationError` in `InvalidParamValueError` (abstract message, no schema/instance details)
  - [ ] `error_details` contains only safe metadata, no raw values (`invalid_json` / `schema_validation_failed` / non-str paths: `{"key", "reason"}`; empty/None paths: delegated to `validate_length` — bare `key`)
  - [ ] Preserve original exception in `__cause__` for internal debugging
  - [ ] **DEBUG logging:** Full details (value snippets, schema, instance) for troubleshooting
  - [ ] **Public messages:** Abstract, no sensitive data exposure

- [ ] **Phase 3: Testing**
  - [ ] Characterization tests for existing patterns (baseline)
  - [ ] Test basic JSON parsing (valid/invalid JSON)
  - [ ] Test schema validation (valid/invalid schemas)
  - [ ] Test `allow_none` behavior (None, empty string, whitespace)
  - [ ] Test `key` parameter in error messages
  - [ ] Test `dpath_value` integration with `partial(validate_json, schema=...)`
  - [ ] Test whitespace preservation (internal whitespace in JSON string literals is NOT collapsed — predicate return discarded)
  - [ ] Test predicate integration: None/empty/whitespace with `allow_none=True/False` — exception types match F.4; empty/None errors carry `validate_length` format
  - [ ] Test non-str inputs (int/bytes/list/dict) raise `InvalidParamTypeError` (current str-only contract)
  - [ ] Test `dpath_value` interaction (per AP-001 semantics): `None` field + `allow_none=True`; `default=` swallowing transform errors; `req_type`-before-`transform` ordering
  - [ ] **Per `🔴 TEST-001`–`TEST-006`:** Full test coverage

- [ ] **Phase 4: Documentation**
  - [ ] API reference for `validate_json()`
  - [ ] Usage examples (basic parsing, schema validation)
  - [ ] JSON Schema examples (Appendix A)
  - [ ] `functools.partial` usage examples (not lambdas)
  - [ ] Task for @technical-writer: Review documentation

---

## H. Success Metrics

- [ ] Characterization tests created (baseline for existing patterns)
- [ ] `validate_json()` implemented in `lamb/utils/validators.py`
- [ ] Predicate composition (`validate_not_empty`, return discarded) preserves JSON internal whitespace (no trimming corruption)
- [ ] Basic JSON parsing works (valid/invalid JSON)
- [ ] JSON Schema validation works (with `jsonschema` library)
- [ ] Error handling consistent with lamb exceptions
- [ ] `dpath_value` integration works (`transform=partial(validate_json, schema=...)`)
- [ ] jsonschema added to main dependencies in pyproject.toml
- [ ] Module-qualified exception style applied (`django_exc` / `jsonschema`); `validate_email`/`validate_url` behavior unchanged
- [ ] Full test coverage (parsing, validation, error handling, whitespace preservation)
- [ ] Documentation completed (API reference, examples, `partial` usage)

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

- [ ] **Characterization Tests (First!)**
  - [ ] Document existing JSON parsing patterns in production code
  - [ ] Create characterization tests for current error handling
  - [ ] **Per `🔴 DEV-004`:** Characterization tests before implementation

- [ ] **Implementation**
  - [ ] Implement `validate_json()` in `lamb/utils/validators.py`
  - [ ] Use `validate_not_empty` as a predicate (pass `key=`, discard return value; original value goes to `json.loads`)
  - [ ] Module-qualified imports: `django_exc` (switch `validate_email`/`validate_url` except-clauses) + `jsonschema`
  - [ ] Add `validate_json` to `__all__` exports

- [ ] **Testing**
  - [ ] Test JSON Schema validation with various schemas
  - [ ] Test `dpath_value` integration with `functools.partial`
  - [ ] Test whitespace preservation (internal whitespace in JSON string literals is NOT collapsed)
  - [ ] Test `allow_none` behavior (None, empty string, whitespace) + predicate-integration error formats
  - [ ] Test non-str inputs (int/bytes/list/dict) → `InvalidParamTypeError` (str-only contract)
  - [ ] Test `dpath_value` interaction per AP-001 semantics (None+allow_none, default swallowing, req_type ordering)
  - [ ] Task for @test-engineer: Full test coverage (characterization + new tests)

- [ ] **Documentation**
  - [ ] Document `validate_json()` usage patterns
  - [ ] Include `functools.partial` examples (not lambdas)
  - [ ] Task for @technical-writer: API documentation and examples

- [ ] **Review**
  - [ ] Task for @developer: Review Python implementation
  - [ ] Task for @breaking-guard: Verify zero breaking changes (incl. exception-reference refactor in `validate_email`/`validate_url`)

- [ ] **Future work (out of scope for AP-008)**
  - [ ] Candidate: widen `validate_json` accepted types to `bytes` (`json.loads` supports bytes natively)
  - [ ] Candidate: normalize `validate_length`/`validate_not_empty` error output (`error_details` → `{"key", "reason"}` dict) — additive, separate task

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
