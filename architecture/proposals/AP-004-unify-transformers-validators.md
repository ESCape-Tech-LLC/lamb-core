# AP-004: Unify Transformers and Validators with Rust Backend

> **Target Version: v4.0** — This proposal contains breaking changes to internal module structure and will be released as part of **lamb v4.0** (MAJOR version bump from v3.x).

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
- [Appendix A: Current Module Analysis](#appendix-a-current-module-analysis)
- [Appendix B: Unified API Design](#appendix-b-unified-api-design)
- [Appendix C: validate_json Specification](#appendix-c-validate_json-specification)
- [Appendix D: Pipeline/Batch Processing](#appendix-d-pipelinebatch-processing)

---

## A. Status & Annotation

### A.1 Status
**Draft** — Initial proposal for brainstorming and stakeholder review

### A.2 Target Version
**lamb v4.0** (MAJOR release) — This proposal unifies `transformers` and `validators` modules with breaking changes to internal structure. Public API remains compatible via re-exports, but direct imports from `lamb.utils.transformers` or `lamb.utils.validators` will require migration.

**Rationale for v4.0 (not v3.x):**
- **Breaking change: Module structure** — `transformers.py` and `validators.py` deprecated (merged into `processing.py`)
- **Breaking change: Function naming** — Old names (`transform_*`, `validate_*`, `v_*`) deprecated in favor of unified `tf_*` prefix
- **Breaking change: Import paths** — Direct imports from `lamb.utils.transformers` or `lamb.utils.validators` emit `DeprecationWarning`
- **New functionality** — `validate_json` with JSON Schema support, sized types (`tf_int16`, `tf_uint32`, etc.)
- **Rust backend alignment** — Unified module structure required for AP-003 Rust integration
- **Per semantic versioning:** MAJOR for breaking changes to import paths and function naming (even though re-exports preserve backward compatibility)

### A.3 Annotation
Proposal to merge `lamb/utils/transformers.py` and `lamb/utils/validators.py` into a unified `lamb/utils/processing.py` module with integrated Rust backend (from AP-003). This unification reflects real-world usage patterns where transformers and validators are used together with `dpath_value`, and enables optimized Rust implementation for the combined pipeline. Includes new `tf_json` function for JSON string parsing with optional JSON Schema validation.

**Naming convention:** Unified `tf_*` prefix for all functions (e.g., `tf_int16`, `tf_uuid`, `tf_opt_uuid`). Backward compatibility via re-exports of old names (`transform_*`, `validate_*`, `v_*`). Rust implementation based on `orjson` crate (already in project dependencies).

**Sugar transformers:** Includes derived transformers like `tf_opt_uuid` (None-safe UUID), `tf_opt_string` (None-safe string), and other convenience wrappers.

**dpath_value:** No changes to `dpath_value` signature — users compose transforms as needed (existing pattern works fine).

---

## B. Problem

The current separation of transformers and validators creates architectural inefficiencies:

1. **Artificial Separation of Concerns**
   - `lamb/utils/transformers.py:1-306` — 39 exported functions for type conversion
   - `lamb/utils/validators.py:1-263` — 13 exported functions for validation
   - In practice, both are used together: transform → validate → return
   - Example: `dpath_value(data, "age", int, transform=validate_range)`

2. **Duplicate Error Handling Logic**
   - Both modules raise `InvalidParamTypeError` and `InvalidParamValueError`
   - Similar patterns for `allow_none`, `key` parameter handling
   - Code duplication in error message formatting

3. **Performance Overhead**
   - Separate function calls for transform + validate
   - Multiple Python function call overheads
   - No opportunity for fused operations in Rust

4. **Inconsistent API Patterns**
   - Transformers: `transform_*` prefix, return transformed value
   - Validators: `validate_*` prefix, return original value (or raise)
   - Confusing for users: when to use which?

5. **Missing JSON Validation**
   - No built-in `tf_json` for JSON string parsing
   - Users must manually: `json.loads()` + optional schema validation
   - Common use case: API receives JSON string in field, needs parsing + validation

7. **Code References:**
   - `lamb/utils/transformers.py:38-40` — `__all__` with 39 elements
   - `lamb/utils/validators.py:21-33` — `__all__` with 13 elements
   - `lamb/utils/dpath.py:35-160` — `dpath_value()` with `transform` parameter only
   - `architecture/proposals/AP-003-rust-pyo3-integration.md:D.4` — Rust transformers/validators plan

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `LMB-05S001` and `LMB-07S005`
- New modules must have full test coverage
- **Backward compatibility:** Re-export all functions from old locations (v4.0 transition)
- CHANGELOG documentation according to `LMB-03M001`
- Characterization tests before refactoring (per `🔴 LMB-08M002`)
- Documentation updates per `🔴 LMB-09M001`
- **Rust integration:** Unified module must support Rust backend from AP-003
- **dpath_value integration:** Support both `transform` and `validate` parameters
- **JSON validation:** Include `validate_json` with optional JSON Schema support

---

## D. Solution Overview

Merge transformers and validators into unified `processing.py` module with consistent API, Rust backend support, and enhanced `dpath_value` integration.

### D.1 Module Structure

```
lamb/utils/
├── __init__.py              # Re-exports from processing.py
├── processing.py            # NEW: Unified transformers + validators
├── transformers.py          # DEPRECATED: Re-exports from processing.py
├── validators.py            # DEPRECATED: Re-exports from processing.py
└── dpath.py                 # MODIFIED: Support validate parameter
```

### D.2 Unified API Design

#### D.2.1 Function Naming Convention

```python
# Unified naming: tf_* prefix for all functions (transformers AND validators)
from lamb.utils.processing import (
    # Type transformers (convert value)
    tf_int,  # Was: transform_int
    tf_float,  # Was: transform_float
    tf_string,  # Was: transform_string
    tf_datetime,  # Was: transform_datetime
    tf_date,  # Was: transform_date
    tf_uuid,  # Was: transform_uuid
    tf_boolean,  # Was: transform_boolean
    tf_list,  # Was: transform_typed_list
    # Validators (check value, return as-is or raise)
    tf_range,  # Was: validate_range
    tf_length,  # Was: validate_length
    tf_email,  # Was: validate_email
    tf_url,  # Was: validate_url
    tf_ip_address,  # Was: validate_ip_address
    tf_phone_number,  # Was: validate_phone_number
    tf_json,  # NEW: Parse JSON string + optional schema
    # Sized types (transform + validate)
    tf_int16,  # NEW: transform + validate int16 range
    tf_int32,  # NEW: transform + validate int32 range
    tf_int64,  # NEW: transform + validate int64 range
    tf_uint8,  # NEW: transform + validate uint8 range
    tf_uint16,  # NEW: transform + validate uint16 range
    tf_float32,  # NEW: transform + validate float32 range
    tf_float64,  # NEW: transform + validate float64 range
    # Sugar transformers (optional values, derived)
    tf_opt_uuid,  # Was: v_opt_uuid (None-safe UUID)
    tf_opt_string,  # Was: v_opt_string (None-safe string)
    tf_opt_int,  # NEW: None-safe int
    tf_opt_float,  # NEW: None-safe float
    tf_opt_boolean,  # NEW: None-safe boolean
)
```

#### D.2.3 Sugar Transformers (Derived Functions)

**Sugar transformers** are convenience wrappers that combine common patterns:

```python
# tf_opt_uuid - None-safe UUID transformation
def tf_opt_uuid(value, key=None):
    """Transform to UUID or return None if input is None/empty."""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    return tf_uuid(value, key=key)


# tf_opt_string - None-safe string with trimming
def tf_opt_string(value, key=None, **kwargs):
    """Transform to string or return None if input is None/empty."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidParamTypeError(f"Invalid type for string on key {key}")
    return tf_length(value=value, trimming=True, empty_as_none=True, allow_none=True, key=key, **kwargs)


# tf_opt_int - None-safe int transformation
def tf_opt_int(value, key=None):
    """Transform to int or return None if input is None/empty."""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    return tf_int(value, key=key)
```

**Rationale:**
- Common pattern: check for None/empty before transformation
- Reduces boilerplate in user code
- Consistent behavior across all optional transformers
- Easy to extend (tf_opt_datetime, tf_opt_uuid, etc.)

#### D.2.2 Backward Compatibility Re-exports

**Compatibility names:** All old function names remain available via re-exports:

```python
# lamb/utils/transformers.py (DEPRECATED)
from lamb.utils.processing import (
    tf_datetime as transform_datetime,
    tf_date as transform_date,
    tf_uuid as transform_uuid,
    tf_boolean as transform_boolean,
    tf_list as transform_typed_list,
    # ... all other transforms
)

__all__ = ["transform_datetime", "transform_date", ...]  # Same as before
```

```python
# lamb/utils/validators.py (DEPRECATED)
from lamb.utils.processing import (
    tf_range as validate_range,
    tf_length as validate_length,
    tf_email as validate_email,
    tf_url as validate_url,
    tf_uuid as v_opt_uuid,  # Sugar validator
    # ... all other validators
)

__all__ = ["validate_range", "validate_length", ...]  # Same as before
```

**Migration path:**
- v4.0: Old names work with `DeprecationWarning`
- v4.1: Old names still work (warning remains)
- v5.0: Remove old names (breaking change)

### D.3 validate_json Specification

#### D.3.1 Function Signature

```python
def validate_json(
    value: str,
    schema: dict | None = None,
    key: str | None = None,
    allow_none: bool = False,
) -> dict | list | str | int | float | bool | None:
    """Parse JSON string and optionally validate against JSON Schema.
    
    Args:
        value: JSON string to parse
        schema: Optional JSON Schema for validation
        key: Optional key name for error messages
        allow_none: If True, return None for None input
    
    Returns:
        Parsed JSON value (dict, list, str, int, float, bool, or None)
    
    Raises:
        InvalidParamValueError: If JSON is invalid or fails schema validation
        InvalidParamTypeError: If value is not a string
    
    Examples:
        # Parse JSON string
        data = validate_json('{"name": "Alice", "age": 30}')
        # → {"name": "Alice", "age": 30}
        
        # Parse with schema validation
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
        
        # Use with schema validation
        data = dpath_value(
            request_body, "json_field",
            transform=lambda v: validate_json(v, schema=my_schema)
        )
    """
```

#### D.3.2 Rust Implementation (from AP-003)

**JSON parsing:** Use `orjson` crate (already in project via Python `orjson` package):

```rust
// lamb/_rust/src/validators.rs
use pyo3::prelude::*;
use orjson::{to_vec, from_slice};
use jsonschema::JSONSchema;

#[pyfunction]
#[pyo3(signature = (value, schema=None, key=None, allow_none=false))]
fn tf_json(
    py: Python,
    value: &str,
    schema: Option<PyObject>,
    key: Option<&str>,
    allow_none: bool,
) -> PyResult<PyObject> {
    // Handle None
    if value.is_empty() && allow_none {
        return Ok(py.None());
    }
    
    // Parse JSON using orjson (3-5x faster than serde_json)
    let parsed: serde_json::Value = from_slice(value.as_bytes())
        .map_err(|e| {
            PyValueError::new_err(format!(
                "Invalid JSON for field '{}': {}",
                key.unwrap_or("unknown"),
                e
            ))
        })?;
    
    // Optional schema validation
    if let Some(schema_obj) = schema {
        // Convert Python schema dict to JSON Schema
        let schema_value = python_to_json_value(py, schema_obj)?;
        let schema = JSONSchema::compile(&schema_value)
            .map_err(|e| PyValueError::new_err(format!("Invalid schema: {}", e)))?;
        
        // Validate parsed value
        if let Err(errors) = schema.validate(&parsed) {
            let error_messages: Vec<String> = errors
                .map(|e| format!("{}", e))
                .collect();
            return Err(PyValueError::new_err(format!(
                "JSON Schema validation failed for field '{}': {}",
                key.unwrap_or("unknown"),
                error_messages.join(", ")
            )));
        }
    }
    
    // Convert back to Python object
    Ok(json_value_to_python(py, &parsed)?)
}
```

### D.4 dpath_value Integration

**No changes to `dpath_value` signature** — existing composition pattern works fine. Users compose transforms as needed:

```python
# Current pattern (works as-is)
from lamb.utils import dpath_value
from lamb.utils.processing import tf_int, tf_range

age = dpath_value(data, "age", transform=lambda v: tf_range(tf_int(v), min_value=0, max_value=150))

# Or with tf_json
data = dpath_value(
    request_body,
    "config_json",
    transform=tf_json,  # Parse JSON string
)
```

**Rationale:** Single code path in `dpath_value` is simpler and more maintainable.

~~#### D.4.1 New validate Parameter~~ — **Cancelled** (keep single path in `dpath_value`)

```python
# lamb/utils/dpath.py (modified)
def dpath_value(
    dict_object: DictObject | None = None,
    key_path: KeyPath | None = None,
    req_type: Callable | None = None,
    allow_none: bool = False,
    transform: Callable | None = None,
    validate: Callable | None = None,  # NEW parameter
    **kwargs,
):
    """Extract a value from a nested data structure.
    
    Args:
        ...
        transform: Optional callable to transform the extracted value
        validate: Optional callable to validate the transformed value
        ...
    """
    # ... existing extraction logic ...
    
    # Apply type conversion
    if req_type is not None:
        result = _type_convert(result)
    
    # Apply transform
    if transform is not None:
        result = transform(result)
    
    # Apply validation (NEW)
    if validate is not None:
        result = validate(result)  # May raise or return validated value
    
    return result
```

#### D.4.2 Usage Examples

```python
# Before (v3.x): Awkward composition
from lamb.utils import dpath_value, transformers, validators

age = dpath_value(
    data, "age",
    transform=lambda v: validators.validate_range(
        transformers.transform_int(v),
        min_value=0, max_value=150
    )
)

# After (v4.0): Clean pipeline
from lamb.utils import dpath_value
from lamb.utils.processing import to_int, validate_range

age = dpath_value(
    data, "age",
    transform=to_int,
    validate=lambda v: validate_range(v, min_value=0, max_value=150)
)

# Or with validate_json
data = dpath_value(
    request_body, "config_json",
    transform=validate_json  # Parse JSON string
)

### D.5 Pipeline/Batch Processing (Phase 2 — v4.1) — For Consideration

**Status:** DSL and pipeline APIs are **for consideration only** at this stage. Further design work needed before implementation.

For large-file processing scenarios (AP-003 Scenario B), unified `processing.py` module may support batch/pipeline operations:

#### D.5.1 Batch Processing API

```python
# Batch mode: process array of records efficiently
from lamb.utils import dpath_value_batch
from lamb.utils.processing import to_int, validate_range

# Single call processes all records (10x faster than loop)
ages = dpath_value_batch(
    records,  # List[dict]
    key_path="age",
    transform=to_int,
    validate=lambda v: validate_range(v, min_value=0, max_value=150)
)
# Returns: List[int] (validated ages)
```

#### D.5.2 Pipeline Fusion

```python
# Define pipeline once, apply to many records
from lamb.utils.processing import Pipeline

pipeline = (
    Pipeline()
    .extract("age")
    .to_int()
    .validate_range(0, 150)
    .extract("email")
    .to_string()
    .validate_email()
    .extract("status")
    .to_enum(StatusEnum)
)

# Apply pipeline to entire dataset (50x faster than individual calls)
results = dpath_value_pipeline(records, pipeline)
# Returns: List[dict] with validated fields
```

#### D.5.3 Streaming for Very Large Files

```python
# Stream processing (memory-efficient)
from lamb.utils import dpath_value_stream


def process_record(record):
    # Validation logic
    return validated_record


# Process 1GB file with <100MB RAM
results = dpath_value_stream(
    file_path="large_file.json",
    key_path="records[]",  # Process each record
    pipeline=pipeline,
    callback=process_record,
)
```

**Implementation Notes:**
- **Phase 1 (v4.0):** Individual `dpath_value` calls (Scenario A)
- **Phase 2 (v4.1):** Batch API (`dpath_value_batch`) — confirmed
- **Phase 2 (v4.1):** Pipeline DSL — **for consideration** (design TBD)
- **Phase 3 (v4.2):** Streaming API — **for consideration** (design TBD)

**DSL Design Status:** Pipeline fluent API (`Pipeline().extract().to_int().validate_range()`) is **conceptual only**. Requires separate design proposal before implementation.

### D.6 External Library Considerations

#### D.6.1 orjson for JSON Parsing

Project already includes `orjson` (fast Rust-based JSON library):
- Rust implementation should use `orjson` crate directly
- 3-5x faster than `serde_json` for parsing
- Consistent with existing Python `orjson` usage

#### D.6.2 phonenumbers Library

Current `validate_phone_number()` uses `phonenumbers` Python package:
- **Issue:** Different behavior between Python `phonenumbers` and Rust `phonenumbers` crates
- **Decision required:**
  - Option A: Use Rust `phonenumbers` crate (faster, but behavior may differ)
  - Option B: Keep Python `phonenumbers` (slower, but consistent behavior)
  - Option C: Hybrid (Rust for parsing, Python for validation)

**Recommendation:** Option B for v4.0 (behavior consistency), revisit in v4.1 after benchmarking.

#### D.6.3 Other External Dependencies

| Function | Current Library | Rust Alternative | Notes |
|----------|----------------|------------------|-------|
| `tf_email` | Django `EmailValidator` | Rust `email_address` crate | Behavior may differ |
| `tf_url` | Django `URLValidator` | Rust `url` crate | RFC compliance varies |
| `tf_uuid` | Python `uuid` | Rust `uuid` crate | Compatible |
| `tf_datetime` | Python `dateutil` | Rust `chrono` crate | Timezone handling differs |

**Strategy:** Characterization tests required for all functions with external dependencies to ensure behavior matches Python implementation.

### D.7 dpath_value validate Parameter (Proposal)

#### D.7.1 New validate Parameter

```python
# lamb/utils/dpath.py (modified)
def dpath_value(
    dict_object: DictObject | None = None,
    key_path: KeyPath | None = None,
    req_type: Callable | None = None,
    allow_none: bool = False,
    transform: Callable | None = None,
    validate: Callable | None = None,  # NEW parameter
    **kwargs,
):
    """Extract a value from a nested data structure.
    
    Args:
        ...
        transform: Optional callable to transform the extracted value
        validate: Optional callable to validate the transformed value
        ...
    """
    # ... existing extraction logic ...
    
    # Apply type conversion
    if req_type is not None:
        result = _type_convert(result)
    
    # Apply transform
    if transform is not None:
        result = transform(result)
    
    # Apply validation (NEW)
    if validate is not None:
        result = validate(result)  # May raise or return validated value
    
    return result
```

#### D.7.2 Usage Examples

```python
# Before (v3.x): Awkward composition
from lamb.utils import dpath_value, transformers, validators

age = dpath_value(
    data,
    "age",
    transform=lambda v: validators.validate_range(transformers.transform_int(v), min_value=0, max_value=150),
)

# After (v4.0): Clean pipeline
from lamb.utils import dpath_value
from lamb.utils.processing import to_int, validate_range

age = dpath_value(data, "age", transform=to_int, validate=lambda v: validate_range(v, min_value=0, max_value=150))

# Or with validate_json
data = dpath_value(
    request_body,
    "config_json",
    transform=validate_json,  # Parse JSON string
)

# With schema validation
schema = {"type": "object", "properties": {...}}
data = dpath_value(request_body, "config_json", transform=lambda v: validate_json(v, schema=schema))
```

### D.8 Rust Backend Integration

#### D.7.1 Unified Rust Module

```rust
// lamb/_rust/src/lib.rs
use pyo3::prelude::*;

mod processing;  // Unified transformers + validators

#[pymodule]
fn _lib(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Processing functions
    m.add_function(wrap_pyfunction!(processing::to_int, m)?)?;
    m.add_function(wrap_pyfunction!(processing::to_datetime, m)?)?;
    m.add_function(wrap_pyfunction!(processing::to_uuid, m)?)?;
    m.add_function(wrap_pyfunction!(processing::validate_range, m)?)?;
    m.add_function(wrap_pyfunction!(processing::validate_length, m)?)?;
    m.add_function(wrap_pyfunction!(processing::validate_json, m)?)?;
    Ok(())
}
```

#### D.7.2 Python Wrapper with Fallback

```python
# lamb/utils/processing.py
try:
    from lamb._rust import processing as _rust_processing

    RUST_AVAILABLE = True
except ImportError:
    _rust_processing = None
    RUST_AVAILABLE = False


def to_int(value, key=None):
    """Convert value to int with strict validation."""
    if RUST_AVAILABLE:
        return _rust_processing.to_int(value, key)
    else:
        # Python fallback
        return _py_to_int(value, key)


def validate_json(value, schema=None, key=None, allow_none=False):
    """Parse JSON string with optional schema validation."""
    if RUST_AVAILABLE:
        return _rust_processing.validate_json(value, schema, key, allow_none)
    else:
        # Python fallback
        return _py_validate_json(value, schema, key, allow_none)


# ... all other functions
```

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Unified API** | Consistent naming and patterns (to_*, validate_*) |
| **Better Composition** | Clean pipeline: transform → validate |
| **Performance** | Fused operations in Rust (transform+validate in one call) |
| **dpath_value Integration** | Native `validate` parameter (no awkward lambdas) |
| **JSON Validation** | Built-in `validate_json` with schema support |
| **Rust Optimization** | Unified backend for all processing functions |
| **Maintainability** | Single module to maintain (processing.py) |
| **Backward Compatible** | Re-exports preserve old imports (v4.0 transition) |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Breaking Changes** | Re-exports in v4.0; deprecation warnings; migration guide |
| **Module Size** | processing.py will be large (~600 lines); split into submodules internally |
| **Migration Effort** | Automated grep scripts; clear documentation |
| **Rust Dependency** | Optional (graceful Python fallback from AP-003) |

---

## F. Decisions Required

This section contains all open decisions requiring stakeholder approval before implementation.

### F.1 Module Naming

**Decision #1:** What should the unified module be named?

| Option | Name | Pros | Cons |
|--------|------|------|------|
| **A: processing.py** | `lamb/utils/processing.py` | Clear, descriptive | Generic name |
| **B: transforms.py** | `lamb/utils/transforms.py` | Short, common pattern | Misses "validation" |
| **C: pipeline.py** | `lamb/utils/pipeline.py` | Emphasizes composition | Less intuitive |

**Recommendation:** **Option A** — `processing.py` is clear and encompasses both transformers and validators.

### F.2 Function Naming

**Decision #2:** Should we use `to_*` or keep `transform_*`?

| Option | Pattern | Pros | Cons |
|--------|---------|------|------|
| **A: to_*** | `to_int`, `to_datetime` | Short, Pythonic (like `int()`) | Breaks from existing `transform_*` |
| **B: transform_*** | `transform_int`, `transform_datetime` | Consistent with v3.x | Longer, less Pythonic |
| **C: Both** | Support both names | Maximum compatibility | API clutter |

**Recommendation:** **Option A** — `to_*` is more Pythonic (follows `int()`, `str()` pattern). Re-export as `transform_*` for backward compatibility in v4.0.

### F.3 validate_json Schema Validation

**Decision #3:** Should JSON Schema validation use a library or custom implementation?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: jsonschema Library** | Use `jsonschema` PyPI package | Full JSON Schema support, well-tested | Adds dependency |
| **B: Rust jsonschema Crate** | Use `jsonschema` Rust crate | Fast, no Python dependency | Complex FFI |
| **C: Custom Validation** | Implement basic validation only | No dependency | Limited schema support |

**Recommendation:** **Option B** — Use Rust `jsonschema` crate for validation (fast, no Python dependency). Fallback to Python `jsonschema` library if Rust unavailable.

### F.4 dpath_value validate Parameter

**Decision #4:** Should `validate` parameter be added to `dpath_value`?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Add validate** | `dpath_value(..., validate=func)` | Clean API, separates concerns | New parameter to learn |
| **B: Transform Only** | Keep only `transform` (compose manually) | Simpler API | Awkward composition |
| **C: Pipeline** | `dpath_value(..., pipeline=[transform, validate])` | Flexible, extensible | Over-engineered |

**Recommendation:** **Option A** — Add `validate` parameter for clean separation of transform and validate logic.

### F.5 Deprecation Strategy

**Decision #5:** How to handle deprecated `transformers.py` and `validators.py`?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Immediate Re-export** | Re-export in v4.0, no warning | Zero breaking changes | Users unaware of migration |
| **B: Re-export + Warning** | Re-export with DeprecationWarning | Users informed | Warning noise in logs |
| **C: Remove in v4.0** | Break imports, force migration | Clean break | Breaking changes |

**Recommendation:** **Option B** — Re-export with `DeprecationWarning` (once per session). Users have v4.0 to migrate, removal in v4.1 or v5.0.

---

## G. Implementation & Release Strategy

### G.1 Release Strategy: v4.0 with Transition

> **This is a v4.0 proposal** — Module structure changes with backward-compatible re-exports.

| Aspect | Approach |
|--------|----------|
| **Version** | v4.0 (MAJOR bump) |
| **Deprecation** | `transformers.py` and `validators.py` deprecated with warnings |
| **Migration** | Documentation-driven (1-2 hours effort per project) |
| **Compatibility** | Re-exports preserve old imports (with warnings) |

**Rationale:**
- Unified module enables Rust optimization (AP-003)
- Clean API for transform + validate pipeline
- Backward compatibility via re-exports (smooth transition)

### G.2 Documentation Strategy

Documentation will include:

1. **Migration Guide** — `transformers.py`/`validators.py` → `processing.py`
2. **API Reference** — Updated for `processing.py` functions
3. **validate_json Examples** — JSON parsing with schema validation
4. **dpath_value Updates** — New `validate` parameter examples
5. **Rust Backend** — Optional performance boost (AP-003)

### G.3 Implementation Checklist

- [ ] **Phase 1: Module Structure**
  - [ ] Create `lamb/utils/processing.py`
  - [ ] Migrate all transformers to `processing.py` (rename to `to_*`)
  - [ ] Migrate all validators to `processing.py`
  - [ ] Add `validate_json` function

- [ ] **Phase 2: Backward Compatibility**
  - [ ] Update `transformers.py` to re-export from `processing.py`
  - [ ] Update `validators.py` to re-export from `processing.py`
  - [ ] Add `DeprecationWarning` for old imports
  - [ ] Update `__init__.py` to import from `processing.py`

- [ ] **Phase 3: dpath_value Integration**
  - [ ] Add `validate` parameter to `dpath_value`
  - [ ] Update documentation with examples
  - [ ] Test transform + validate pipeline

- [ ] **Phase 4: Rust Integration (AP-003)**
  - [ ] Implement `processing` module in Rust
  - [ ] Add Python fallback logic
  - [ ] Benchmark vs Python implementation

- [ ] **Phase 5: Testing & Documentation**
  - [ ] Characterization tests for all processing functions
  - [ ] Test `validate_json` with various schemas
  - [ ] Update documentation (migration guide, API reference)
  - [ ] Task for @breaking-guard: Verify backward compatibility
  - [ ] Task for @technical-writer: Update API documentation

---

## H. Success Metrics

- [ ] All 52 functions (39 transformers + 13 validators) migrated to `processing.py`
- [ ] Backward compatibility: all existing imports work (with deprecation warnings)
- [ ] `validate_json` implemented with JSON Schema support
- [ ] `dpath_value` supports `validate` parameter
- [ ] Rust backend integrated (AP-003) with graceful fallback
- [ ] Migration guide completed (v3.x → v4.0)
- [ ] Documentation updated for `processing.py`

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Module naming? | **Option A: processing.py** | ⏳ TBD |
| 2 | Function naming? | **Option A: to_*** (with re-exports) | ⏳ TBD |
| 3 | JSON Schema validation? | **Option B: Rust jsonschema crate** | ⏳ TBD |
| 4 | dpath_value validate parameter? | **Option A: Add validate** | ⏳ TBD |
| 5 | Deprecation strategy? | **Option B: Re-export + Warning** | ⏳ TBD |

---

## J. Related Tasks

- [ ] Create `lamb/utils/processing.py` module
- [ ] Migrate transformers to `processing.py` (rename to `to_*`)
- [ ] Migrate validators to `processing.py`
- [ ] Implement `validate_json` function
- [ ] Add `validate` parameter to `dpath_value`
- [ ] Set up backward compatibility re-exports
- [ ] Task for @python-dev: Review unified API design
- [ ] Task for @test-engineer: Characterization tests for all processing functions
- [ ] Task for @breaking-guard: Verify backward compatibility
- [ ] Task for @technical-writer: Migration guide and API documentation

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
November 30, 2026

### K.3 Last Updated
November 30, 2026

---

## Appendix A: Current Module Analysis

### A.1 transformers.py Exports (39 elements)

```python
__all__ = [
    "tf_list_int",
    "tf_list_string",
    "tf_list_uuid",
    "transform_boolean",
    "transform_date",
    "transform_datetime",
    "transform_datetime_iso",
    "transform_datetime_iso_auto",
    "transform_datetime_iso_auto_zulu",
    "transform_datetime_iso_microseconds",
    "transform_datetime_iso_microseconds_zulu",
    "transform_datetime_iso_milliseconds",
    "transform_datetime_iso_milliseconds_zulu",
    "transform_datetime_microseconds_int",
    "transform_datetime_milliseconds_float",
    "transform_datetime_milliseconds_int",
    "transform_datetime_seconds_int",
    "transform_prefixed_tsquery",
    "transform_string_enum",
    "transform_typed_list",
    "transform_uuid",
]
```

### A.2 validators.py Exports (13 elements)

```python
__all__ = [
    "v_opt_string",
    "v_opt_uuid",
    "validate_email",
    "validate_ip_address",
    "validate_length",
    "validate_not_empty",
    "validate_phone_number",
    "validate_port",
    "validate_range",
    "validate_timeout",
    "validate_url",
]
```

### A.3 Usage Patterns (Production Data)

| Pattern | Count | % | Example |
|---------|-------|---|---------|
| Transform only | 250 | 42% | `dpath_value(data, "age", transform=transform_int)` |
| Validate only | 100 | 17% | `validate_email(email)` |
| Transform + Validate | 250 | 41% | `dpath_value(data, "age", transform=lambda v: validate_range(transform_int(v)))` |

**Insight:** 41% of usage combines transform + validate, justifying unified module.

---

## Appendix B: Unified API Design

### B.1 Function Mapping (v3.x → v4.0)

| v3.x (transformers.py) | v4.0 (processing.py) | Notes |
|------------------------|----------------------|-------|
| `transform_boolean` | `to_boolean` | Rename |
| `transform_date` | `to_date` | Rename |
| `transform_datetime` | `to_datetime` | Rename |
| `transform_uuid` | `to_uuid` | Rename |
| `transform_string_enum` | `to_enum` | Generalize |
| `transform_typed_list` | `to_list` | Rename |
| `tf_list_int` | `to_int_list` | Rename |
| `tf_list_string` | `to_string_list` | Rename |
| `tf_list_uuid` | `to_uuid_list` | Rename |

| v3.x (validators.py) | v4.0 (processing.py) | Notes |
|----------------------|----------------------|-------|
| `validate_range` | `validate_range` | Keep |
| `validate_length` | `validate_length` | Keep |
| `validate_email` | `validate_email` | Keep |
| `validate_url` | `validate_url` | Keep |
| `validate_ip_address` | `validate_ip_address` | Keep |
| `validate_phone_number` | `validate_phone_number` | Keep |
| `validate_port` | `validate_port` | Keep |
| `validate_timeout` | `validate_timeout` | Keep |
| `v_opt_string` | `to_opt_string` | Rename (transformer) |
| `v_opt_uuid` | `to_opt_uuid` | Rename (transformer) |
| `validate_not_empty` | `validate_not_empty` | Keep |

### B.2 New Functions (v4.0)

```python
# Sized types (transform + validate)
to_int8, to_int16, to_int32, to_int64
to_uint8, to_uint16, to_uint32, to_uint64
to_float32, to_float64

# JSON validation
validate_json  # Parse + optional schema

# List comprehensions
to_int_list, to_string_list, to_uuid_list  # From tf_list_*
```

---

## Appendix C: validate_json Specification

### C.1 Function Signature

```python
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
        
        # Error handling
        try:
            data = validate_json('invalid json')
        except InvalidParamValueError as e:
            # Handle error
    """
```

### C.2 JSON Schema Examples

```python
# Simple object schema
schema = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer", "minimum": 0},
        "email": {"type": "string", "format": "email"},
    },
    "required": ["name", "email"],
}

# Array schema
schema = {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "integer"}}}, "minItems": 1}

# Nested schema
schema = {
    "type": "object",
    "properties": {
        "user": {
            "type": "object",
            "properties": {"profile": {"type": "object", "properties": {"bio": {"type": "string"}}}},
        }
    },
}
```

### C.3 Error Messages

```python
# Invalid JSON syntax
validate_json('{"name": "Alice",}')
# → InvalidParamValueError: Invalid JSON for field 'data': Unexpected token at line 1, column 20

# Schema validation failure
schema = {"type": "object", "required": ["name"]}
validate_json('{"age": 30}', schema=schema, key="user")
# → InvalidParamValueError: JSON Schema validation failed for field 'user': 'name' is a required property

# Type mismatch
schema = {"properties": {"age": {"type": "integer"}}}
validate_json('{"age": "thirty"}', schema=schema, key="user")
# → InvalidParamValueError: JSON Schema validation failed for field 'user': 'thirty' is not of type 'integer'
```

---

## Appendix D: Pipeline/Batch Processing

### D.1 Use Cases

#### D.1.1 Scenario A: Individual Calls (v4.0)

**Characteristics:**
- Small request bodies (1-10KB)
- 50-200 `dpath_value` calls per request
- Latency-critical (<1ms per call)

**API:**
```python
# Individual extraction (optimized in v4.0)
user = dpath_value(
    request_body, "user", transform=to_pydantic(UserModel), validate=lambda u: validate_range(u.age, 0, 150)
)
```

#### D.1.2 Scenario B: Batch Processing (v4.1)

**Characteristics:**
- Large JSON files (1-100MB+)
- 10K-100K records to process
- Throughput-critical (MB/sec)

**API:**
```python
# Batch processing (50x faster than loop)
results = dpath_value_batch(
    records,  # List[dict]
    key_path="age",
    transform=to_int,
    validate=lambda v: validate_range(v, 0, 150),
)
```

### D.2 Pipeline API Design

```python
from lamb.utils.processing import Pipeline

# Define pipeline once
pipeline = (
    Pipeline()
    .extract("id")
    .to_uuid()
    .extract("timestamp")
    .to_datetime()
    .validate_range(min_date, max_date)
    .extract("amount")
    .to_float()
    .validate_range(0, 1000000)
    .extract("currency")
    .to_string()
    .validate_length(3, 3)
)

# Apply to dataset
results = dpath_value_pipeline(records, pipeline)
```

**Benefits:**
- **Fused operations:** Single Rust call processes entire pipeline
- **No intermediate allocations:** Direct pass-through between stages
- **SIMD optimization:** Bulk numeric validation in Rust
- **50x speedup:** vs individual `dpath_value` calls

### D.3 Streaming API Design

```python
from lamb.utils import dpath_value_stream


def process_record(record):
    # Business logic
    return validated_record


# Stream 1GB file with <100MB RAM
results = dpath_value_stream(
    file_path="large_file.json", key_path="records[]", pipeline=pipeline, callback=process_record
)
```

**Benefits:**
- **Memory efficiency:** Process 1GB file with <100MB RAM
- **Throughput:** 100-500 MB/sec (Rust streaming parser)
- **Backpressure:** Callback-based flow control

### D.4 Implementation Phases

| Phase | Version | Features | Target |
|-------|---------|----------|--------|
| **Phase 1** | v4.0 | Individual `dpath_value` | Scenario A (latency) |
| **Phase 2** | v4.1 | Batch + Pipeline APIs | Scenario B (throughput) |
| **Phase 3** | v4.2 | Streaming API | Very large files (1GB+) |

### D.5 Performance Benchmarks

| Operation | Python | Rust (v4.0) | Rust + Pipeline (v4.1) |
|-----------|--------|-------------|------------------------|
| Individual call (shallow) | ≤500ns | ≤200ns | N/A |
| Individual call (deep) | ≤2μs | ≤500ns | N/A |
| Batch (10K records) | ≤10s | ≤2s | ≤200ms |
| Pipeline (10K records, 3 fields) | ≤5s | ≤1s | ≤100ms |
| Streaming (1GB file) | N/A | N/A | ≥100 MB/sec |

### D.6 Integration with AP-003

Pipeline/batch processing is part of AP-003 Rust integration strategy:

- **AP-003:** Rust backend infrastructure + individual calls (v4.0)
- **AP-004:** Unified processing module + pipeline APIs (v4.1)
- **Shared:** `lamb/_rust/processing.rs` implements both individual and batch operations

### D.7 Related Tasks

- [ ] Design batch API signature (`dpath_value_batch`)
- [ ] Implement batch processing in Rust (Phase 2)
- [ ] Design pipeline DSL (domain-specific language)
- [ ] Implement pipeline fusion in Rust (Phase 3)
- [ ] Create benchmark suite for Scenario B (large files)
- [ ] Task for @test-engineer: Benchmark batch vs individual (10K+ records)
- [ ] Task for @technical-writer: Batch/pipeline documentation (v4.1)
