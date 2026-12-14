# AP-003: Rust (PyO3) Integration Strategy for lamb Framework

> **Target Version: v4.0** — This proposal contains new optional functionality and will be released as part of **lamb v4.0** (MAJOR version bump from v3.x).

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
- [Appendix A: PyO3 Candidate Analysis](#appendix-a-pyo3-candidate-analysis)
- [Appendix B: Build & Distribution Strategy](#appendix-b-build--distribution-strategy)
- [Appendix C: Benchmark Plan — Two Scenarios](#appendix-c-benchmark-plan--two-scenarios)

---

## A. Status & Annotation

### A.1 Status
**Draft** — Initial proposal for brainstorming and stakeholder review

### A.2 Target Version
**lamb v4.0** (MAJOR release) — This proposal introduces optional Rust extensions via PyO3. While designed to be backward-compatible (opt-in), it requires new build infrastructure and distribution strategy.

**Rationale for v4.0 (not v3.x):**
- **Build system change** — New `maturin` build backend (replaces pure Python build)
- **Rust toolchain dependency** — Requires Rust compiler at install time (or pre-built wheels)
- **Mixed Python/Rust distribution** — Platform-specific wheels (macOS ARM64/x86_64, Linux x86_64/aarch64)
- **No Python fallback** — Rust is required dependency (compile-time error if toolchain missing)
- **Architectural change** — Framework becomes hybrid Python/Rust library (new `lamb._rust` module)
- **Per semantic versioning:** MAJOR for new build infrastructure and distribution model (even though public API unchanged)

### A.3 Annotation
Proposal to introduce Rust (PyO3 + maturin) extensions for performance-critical components of the lamb framework, starting with `dpath_value` path traversal and type conversion logic. This proposal establishes the foundation for gradual performance optimization. **Rust will be compiled on install** (no Python fallback). The framework will become a **mixed Python/Rust library** requiring updated project structure (maturin build system, setup_tools integration).

---

## B. Problem

The current Python implementation of core utilities has performance limitations in high-throughput scenarios:

1. **Performance Bottlenecks in Hot Paths**
   - `lamb/utils/dpath.py:35-160` — `dpath_value()` function called 85+ times per request in production
   - `lamb/utils/transformers.py:67-138` — `transform_datetime()` with complex regex and parsing logic
   - `lamb/utils/validators.py:69-125` — `validate_length()` with multiple validation branches
   - Production data: 600+ calls per request across 3 projects (see AP-001 Appendix A)

2. **GIL Contention in ASGI Context**
   - All framework code runs under Python GIL
   - High concurrency (10K+ req/sec) creates GIL contention
   - No escape hatch for CPU-bound operations

3. **Limited Optimization Opportunities in Python**
   - AP-001 already optimizes Python implementation (unified engine, fast paths)
   - Further gains require algorithmic changes or native code
   - Cython considered but PyO3 offers better long-term strategy

4. **No Precedent for Rust Integration**
   - Current `pyproject.toml:38-66` has no Rust/PyO3 dependencies
   - No build infrastructure for Rust extensions
   - No distribution strategy for platform-specific wheels

5. **CLI Tools & Import Scenarios** — Large document processing outside ASGI context:
   - **CLI Data Imports:** Management commands process large CSV/JSON files (100MB-1GB+)
     - Example: `python manage.py import_data --file=large_dataset.csv`
     - Validation-heavy: 10-50 fields per row × 100K-1M rows
     - Current: Python validators too slow (hours vs minutes)
   - **Document Upload:** Users upload large CSV/Excel files via API
     - Example: Bulk user import (10K-100K rows)
     - Requires: Row-by-row validation with detailed error reporting
     - Current: Timeout errors on files >50MB

6. **Two Distinct Usage Scenarios** — Different performance characteristics require different optimization strategies:
   - **Scenario A: Small Request Bodies** (typical API requests, 1-10KB JSON/CSV)
     - Latency-critical: <1ms per extraction
     - High call frequency: 50-200 calls per request
     - Python overhead dominates (function calls, GIL)
   - **Scenario B: Large Files** (batch processing, data imports, 1-100MB+ JSON/CSV)
     - Throughput-critical: process MB/sec efficiently
     - Memory-efficient streaming needed
     - Batch/pipeline operations common (validate multiple fields)
     - Rust can process entire dataset in one call (amortize FFI overhead)
     - **Applies to:** JSON files, CSV files, Excel spreadsheets

6. **Code References:**
   - `lamb/utils/dpath.py:162-203` — Dictionary traversal engines (candidate for Rust)
   - `lamb/utils/dpath.py:98-108` — Type conversion logic (candidate for Rust)
   - `architecture/proposals/AP-001-dpath-value-enhancement.md:331-394` — PyO3 research plan (F.4)

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (zero breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`
- **Mixed library structure:** Framework becomes Python + Rust (maturin build system)
- **Build on install:** Rust compiles during `pip install` (no pre-built wheels required, but recommended)
- **No Python fallback:** Rust is required dependency (compile-time error if Rust toolchain missing)
- **Platform support:** Must support macOS (ARM64/x86_64), Linux (x86_64/aarch64)
- **Zero breaking changes:** Public API unchanged; Rust is transparent optimization

---

## D. Solution Overview

Introduce Rust extensions via PyO3 for performance-critical components. **Rust compiles on install** (no Python fallback). Framework becomes a **mixed Python/Rust library**.

### D.1 Architecture Overview (PyO3 Best Practices)

Following PyO3/maturin best practices for mixed Python/Rust projects:

```
lamb/
├── __init__.py                    # Framework initialization
├── _rust/                         # NEW: Rust extension package
│   ├── __init__.py                # Python wrapper (re-exports from Rust)
│   ├── Cargo.toml                 # Rust dependencies (managed by maturin)
│   └── src/
│       ├── lib.rs                 # PyO3 module entry point
│       ├── dpath/
│       │   ├── mod.rs             # dpath_value implementation
│       │   └── traversal.rs       # Path traversal logic
│       ├── transformers/
│       │   ├── mod.rs             # Transformer implementations
│       │   ├── datetime.rs        # tf_datetime
│       │   ├── uuid.rs            # tf_uuid
│       │   └── numeric.rs         # tf_int, tf_float, sized types
│       └── validators/
│           ├── mod.rs             # Validator implementations
│           ├── range.rs           # tf_range
│           └── length.rs          # tf_length
├── utils/
│   ├── dpath.py                   # Python wrapper (calls Rust)
│   ├── transformers.py            # Python wrapper (calls Rust)
│   └── validators.py              # Python wrapper (calls Rust)
├── tests/
│   ├── test_rust_integration.py   # Python-Rust integration tests
│   └── rust/                      # Rust unit tests (run via cargo test)
│       ├── dpath_tests.rs
│       └── transformer_tests.rs
└── pyproject.toml                 # Updated: maturin build system
```

**Key Design Decisions:**
- Rust code in `lamb/_rust/src/` (maturin standard layout)
- Module structure mirrors Python (`dpath/`, `transformers/`, `validators/`)
- Rust tests in `lamb/_rust/src/*/tests.rs` or `tests/rust/`
- Python tests verify Rust-Python integration

### D.2 Build System Integration (Source+Build via uv)

**Build Strategy:** Source+Build — Rust compiles during installation via `uv`.

```toml
# pyproject.toml (updated)
[build-system]
requires = ["maturin>=1.0,<2.0"]
build-backend = "maturin.build"

[project]
name = "lamb"
version = "4.0.0"
requires-python = ">=3.14"

[tool.maturin]
features = ["pyo3/extension-module"]
module-name = "lamb._rust._lib"
manifest-path = "lamb/_rust/Cargo.toml"

# uv will automatically install Rust toolchain if missing
[tool.uv]
rust = true  # Auto-install Rust compiler
```

**Installation:**
```bash
# Standard install (uv auto-installs Rust if needed)
uv add lamb

# Development install
uv run maturin develop

# Build wheels for distribution
uv run maturin build --release
```

**Requirements:**
- `uv` package manager (handles Rust toolchain installation)
- Rust toolchain installed automatically by uv (no manual setup)
- Pre-built wheels available on PyPI for faster installation (optional)
- CI builds wheels for: macOS (ARM64/x86_64), Linux (x86_64/aarch64)

**Rationale for Source+Build:**
- uv simplifies Rust toolchain management (auto-install)
- Users don't need to manually install Rust
- Pre-built wheels available for CI/CD environments
- Consistent with Python package distribution norms

### D.3 No Fallback Strategy

**Rust is required** — no Python fallback:
- Compilation error if Rust toolchain missing during install
- Pre-built wheels eliminate need for local Rust installation
- Simplifies codebase (no dual Python/Rust paths)
- Consistent behavior across all installations

**Rationale:**
- Fallback adds complexity (dual code paths, testing overhead)
- Performance guarantees require Rust (no silent degradation)
- Modern package distribution (wheels) makes fallback unnecessary

```python
# lamb/_rust/__init__.py
try:
    from ._lib import dpath_value as _rust_dpath_value

    RUST_AVAILABLE = True
except ImportError:
    _rust_dpath_value = None
    RUST_AVAILABLE = False


def dpath_value(*args, **kwargs):
    """Rust-accelerated dpath_value with Python fallback."""
    if RUST_AVAILABLE:
        return _rust_dpath_value(*args, **kwargs)
    else:
        # Fallback to Python implementation
        from lamb.utils.dpath import dpath_value as _py_dpath_value

        return _py_dpath_value(*args, **kwargs)
```

### D.4 Phase 1: dpath_value Rust Implementation

#### D.4.1 Candidates for Rust Offload

Based on AP-001 analysis (F.4.1):

| Component | Python Time | PyO3 Overhead | Net Benefit | Priority |
|-----------|-------------|---------------|-------------|----------|
| Path traversal (dict lookup loop) | ~500ns-5μs | ~100ns | High for deep paths | **P1** |
| Strict int conversion | ~200ns-1μs | ~100ns | Low | P3 |
| Path normalization (string parsing) | ~100ns-500ns | ~100ns | Medium | P2 |
| Full unified engine | ~1μs-10μs | ~100ns | High | **P1** |

#### D.4.2 Rust Module Structure

```rust
// lamb/_rust/src/lib.rs
use pyo3::prelude::*;

mod dpath_engine;
mod transformers;

#[pymodule]
fn _lib(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(dpath_engine::dpath_value, m)?)?;
    m.add_function(wrap_pyfunction!(transformers::transform_int32, m)?)?;
    m.add_function(wrap_pyfunction!(transformers::transform_int64, m)?)?;
    Ok(())
}

// lamb/_rust/src/dpath_engine.rs
#[pyfunction]
#[pyo3(signature = (dict_object=None, key_path=None, req_type=None, allow_none=false, transform=None, **kwargs))]
fn dpath_value(
    py: Python,
    dict_object: Option<PyObject>,
    key_path: Option<PyObject>,
    req_type: Option<PyObject>,
    allow_none: bool,
    transform: Option<PyObject>,
    kwargs: Option<&Bound<'_, PyDict>>,
) -> PyResult<PyObject> {
    // Rust implementation of path traversal
    // with strict type conversion
}
```

### D.5 Phase 2: Transformers & Validators Rust Implementation

#### D.5.1 Transformer Candidates

| Transformer | Usage | Complexity | Rust Benefit |
|-------------|-------|------------|--------------|
| `transform_datetime` | Very High | High (regex, parsing) | **High** |
| `transform_uuid` | High | Medium | Medium |
| `transform_string_enum` | High | Low | Low |
| `transform_typed_list` | Medium | Medium | Medium |
| `transform_int32/64` | New (AP-001) | Low | **High** (bulk) |

#### D.5.2 Validator Candidates

| Validator | Usage | Complexity | Rust Benefit |
|-----------|-------|------------|--------------|
| `validate_length` | Very High | Medium | **High** |
| `validate_range` | High | Low | Medium |
| `validate_email` | Medium | Low (regex) | Medium |
| `validate_ip_address` | Medium | Low | Low |
| `validate_json` (NEW) | New | High | **High** |

### D.6 validate_json Integration

#### D.6.1 Problem

Current framework lacks built-in JSON string parsing with optional JSON Schema validation:

```python
# Current: Manual parsing required
import json
from jsonschema import validate

body_json = dpath_value(request_body, "data")  # Already parsed dict
json_string = dpath_value(request_body, "json_field")  # String
data = json.loads(json_string)  # Manual parse
validate(data, schema)  # Optional schema check
```

#### D.6.2 Proposed Solution

```python
# Proposed: Integrated validator
from lamb.utils.validators import validate_json

# Parse JSON string
data = dpath_value(request_body, "json_field", transform=validate_json)

# Parse with schema validation
from lamb.utils import dpath_value

data = dpath_value(request_body, "json_field", transform=lambda v: validate_json(v, schema=my_schema))

# Or as req_type (future)
data = dpath_value(request_body, "json_field", req_type="json")
```

#### D.6.3 Rust Implementation

```rust
// lamb/_rust/src/validators.rs
#[pyfunction]
#[pyo3(signature = (value, schema=None, key=None))]
fn validate_json(
    py: Python,
    value: &str,
    schema: Option<PyObject>,
    key: Option<&str>,
) -> PyResult<PyObject> {
    // Parse JSON string using serde_json (fast)
    let parsed = serde_json::from_str::<serde_json::Value>(value)
        .map_err(|e| PyValueError::new_err(format!("Invalid JSON: {}", e)))?;
    
    // Optional schema validation
    if let Some(schema_obj) = schema {
        // Use jsonschema crate for validation
        // Convert Python schema to JSON Schema
        // Validate parsed value
    }
    
    // Convert back to Python dict
    Ok(parsed.into_py(py))
}
```

### D.7 Two Scenarios: Small Requests vs Large JSON Files

Rust performance characteristics differ significantly between two primary usage scenarios:

#### D.7.1 Scenario A: Small Request Bodies (Latency-Critical)

**Characteristics:**
- **Size:** 1-10KB JSON (typical REST API request)
- **Pattern:** 50-200 `dpath_value` calls per request
- **Constraint:** <1ms per extraction (latency-sensitive)
- **Example:**
  ```python
  # Typical API request handler
  async def create_user(request):
      body = parse_body_as_json(request)
      name = dpath_value(body, "name", str)
      email = dpath_value(body, "email", str, transform=validate_email)
      age = dpath_value(body, "age", int, transform=validate_range)
      # ... 50+ more extractions
  ```

**Rust Optimization Strategy:**
- **Minimize FFI overhead:** Inline simple operations, batch when possible
- **Fast path for shallow paths:** Optimize common case (1-2 level nesting)
- **GIL avoidance:** Release GIL during pure Rust computation
- **Expected speedup:** 2-5x for individual calls, 5-10x under high concurrency

**Break-even Analysis:**
- PyO3 FFI overhead: ~100-200ns per call
- Python function call: ~50-100ns
- Net benefit starts at ~500ns Python execution time
- Shallow paths (1-2 levels): marginal benefit (20-30%)
- Deep paths (5+ levels): significant benefit (2-5x)

#### D.7.2 Scenario B: Large JSON Files (Throughput-Critical)

**Characteristics:**
- **Size:** 1-100MB+ JSON (data imports, batch processing)
- **Pattern:** Process entire file with multiple validations
- **Constraint:** Maximize MB/sec throughput
- **Example:**
  ```python
  # Batch data import
  async def import_data(request):
      # Large JSON file (10MB+, 10K+ records)
      data = parse_body_as_json(request)
      
      # Validate each record with multiple fields
      for record in data["records"]:
          dpath_value(record, "id", uuid)
          dpath_value(record, "timestamp", transform=transform_datetime)
          dpath_value(record, "amount", transform=validate_range)
          dpath_value(record, "currency", transform=validate_length)
          # ... 10+ validations per record
  ```

**Rust Optimization Strategy:**
- **Batch processing:** Single Rust call processes entire dataset
- **Pipeline fusion:** Combine multiple transformations in one pass
- **Streaming:** Process large files without loading entirely into memory
- **SIMD operations:** Leverage Rust's SIMD for bulk numeric validation
- **Expected speedup:** 10-50x for batch operations

**Break-even Analysis:**
- FFI overhead amortized over entire dataset
- Single call: process 10K+ records in Rust
- Memory efficiency: stream processing (no Python dict overhead)
- Throughput: 100-500 MB/sec achievable (vs 10-50 MB/sec Python)

#### D.7.3 Comparative Analysis

| Aspect | Scenario A (Small Requests) | Scenario B (Large Files) |
|--------|-----------------------------|--------------------------|
| **Size** | 1-10KB | 1-100MB+ |
| **Calls per operation** | 50-200 | 10K-100K+ |
| **Constraint** | Latency (<1ms per call) | Throughput (MB/sec) |
| **FFI overhead** | Critical (per-call) | Negligible (amortized) |
| **Rust strategy** | Fast paths, GIL avoidance | Batch processing, pipelines |
| **Expected speedup** | 2-5x individual, 5-10x concurrent | 10-50x batch |
| **Priority** | P1 (common case) | P2 (specialized use case) |

### D.8 Pipeline/Batched Transformations for Large Files

For Scenario B (large JSON files), Rust can provide **exponential benefits** through pipeline fusion:

#### D.8.1 Problem: Multiple Validations Per Field

```python
# Python (inefficient: multiple passes)
for record in records:
    # Each dpath_value is a separate Python call
    age = dpath_value(record, "age", int)
    age = validate_range(age, min_value=0, max_value=150)
    age = validate_not_none(age)
    
    email = dpath_value(record, "email", str)
    email = validate_email(email)
    email = validate_length(email, max_length=255)
```

**Overhead:**
- 3 Python calls per field (extract, transform, validate)
- 30+ calls per record × 10K records = 300K+ Python calls
- GIL contention, memory allocation, function call overhead

#### D.8.2 Solution: Fused Pipeline in Rust

```rust
// Rust: Single call processes entire pipeline
#[pyfunction]
fn dpath_value_pipeline(
    py: Python,
    dict_object: &PyDict,
    operations: Vec<PipelineOp>,
) -> PyResult<PyObject> {
    // Single pass through data
    // Each operation: extract + transform + validate
    // All done in Rust (no Python calls until return)
}
```

**Python API:**
```python
from lamb.utils import dpath_value_pipeline
from lamb.utils.processing import Pipeline

# Define pipeline once, apply to many records
pipeline = Pipeline()
pipeline.extract("age").to_int().validate_range(0, 150)
pipeline.extract("email").to_string().validate_email().validate_length(max=255)

# Apply to entire dataset in one call
results = dpath_value_pipeline(records, pipeline)
# → 10-50x faster than individual dpath_value calls
```

#### D.8.3 Batch Processing API

```python
# Batch mode: process array of records
from lamb.utils import dpath_value_batch

# Single call processes all records
results = dpath_value_batch(
    records,  # List[dict]
    key_path="age",
    req_type=int,
    validate=lambda v: validate_range(v, 0, 150),
)
# Returns: List[int] (validated ages)

# Or with pipeline
results = dpath_value_batch(
    records,
    pipeline=pipeline,  # From D.8.2
)
```

**Performance:**
- **Individual calls:** 10K records × 1ms = 10 seconds
- **Batch pipeline:** 10K records × 50ms = 0.05 seconds
- **Speedup:** 200x for batch processing

#### D.8.4 Streaming for Very Large Files

```python
# Streaming mode: process file chunk by chunk
from lamb.utils import dpath_value_stream


def process_record(record):
    # Validation logic
    return validated_record


# Stream 1GB file without loading entirely into memory
results = dpath_value_stream(
    file_path="large_file.json",
    key_path="records[]",  # Process each record
    pipeline=pipeline,
    callback=process_record,
)
```

**Benefits:**
- **Memory efficiency:** Process 1GB file with <100MB RAM
- **Throughput:** 100-500 MB/sec (Rust streaming parser)
- **Backpressure:** Callback-based flow control

### D.9 Build System Integration

#### D.9.1 pyproject.toml Changes

```toml
[build-system]
requires = ["maturin>=1.0,<2.0"]
build-backend = "maturin.build"

[project]
# ... existing fields ...
optional-dependencies.rust = [
    "maturin>=1.0,<2.0",
]

[tool.maturin]
features = ["pyo3/extension-module"]
module-name = "lamb._rust._lib"
manifest-path = "lamb/_rust/Cargo.toml"
```

#### D.9.2 Cargo.toml

```toml
[package]
name = "lamb-rust"
version = "0.1.0"
edition = "2021"

[lib]
name = "_lib"
crate-type = ["cdylib"]

[dependencies]
pyo3 = { version = "0.20", features = ["extension-module"] }
serde_json = "1.0"
jsonschema = "0.17"
```

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Performance** | 2-10x speedup for hot paths (dpath_value, transformers) |
| **Scalability** | Reduced GIL contention in ASGI context |
| **Future-Proof** | Foundation for gradual Rust migration |
| **Optional** | Zero breaking changes; graceful Python fallback |
| **Type Safety** | Rust's type system catches bugs at compile time |
| **Memory Safety** | No GIL, no reference counting overhead in Rust code |
| **Ecosystem** | Access to Rust crates (serde_json, jsonschema, etc.) |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Build Complexity** | Clear documentation, pre-built wheels on PyPI |
| **Platform Support** | maturin builds for all major platforms (macOS, Linux, Windows) |
| **Debugging** | Python fallback for debugging; Rust code is transparent |
| **Dependency Size** | Optional dependency; not required for basic usage |
| **Learning Curve** | Team training on Rust/PyO3; start with simple modules |
| **CI/CD Changes** | Update CI to build Rust extensions (maturin action) |

---

## F. Decisions Required

This section contains all open decisions requiring stakeholder approval before implementation.

### F.1 Rust Extension Scope — Phase 1

**Decision #1:** Which components should be implemented in Rust first?

| Option | Components | Pros | Cons |
|--------|------------|------|------|
| **A: Conservative** | dpath_value only | Focused, low risk | Limited benefit |
| **B: Balanced** | dpath_value + transformers | Good performance gain | More complexity |
| **C: Aggressive** | dpath_value + transformers + validators | Maximum benefit | High complexity, longer timeline |

**Recommendation:** **Option B** — Start with dpath_value (proven candidate from AP-001) and add transformers (datetime, uuid) for immediate performance impact.

### F.2 Distribution Strategy

**Decision #2:** How should Rust extensions be distributed?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Separate Package** | `lamb-rust` on PyPI | Clear separation, optional | Two packages to manage |
| **B: Integrated Wheels** | Platform-specific `lamb` wheels | Single package, transparent | Complex build pipeline |
| **C: Source + Build** | Include Rust source, build on install | Simple distribution | Slow install, requires Rust toolchain |

**Recommendation:** **Option B** — Use maturin to build platform-specific wheels for PyPI. Users get transparent installation (`pip install lamb[rust]`).

### F.3 Benchmark Strategy — Three Scenarios

**Decision #6:** How should benchmarks be structured for the three scenarios?

| Scenario | Characteristics | Benchmark Method | Metrics |
|----------|-----------------|------------------|---------|
| **A: Unit Tests** | Isolated function calls | Direct Python calls | μs per call, Rust vs Python |
| **B: Large Files** | 1-100MB+, 10K+ records | Direct Python calls | MB/sec, records/sec, memory |
| **C: ASGI Integration** | Full HTTP request/response | HTTP client to test server | req/sec, latency (p50/p95/p99) |

**Benchmark Plan:**

**Scenario A (Unit Tests):**
```python
# Isolated function benchmark (no ASGI overhead)
def test_dpath_value_latency():
    data = {"user": {"name": "Alice", "age": 30}}
    
    # Measure: μs per dpath_value call
    result = dpath_value(data, "user/age", int)
```

**Scenario B (Large Files):**
```python
# Throughput benchmark (no ASGI overhead)
def test_large_file_throughput():
    records = [{"id": i, "value": i * 1.5} for i in range(10000)]
    
    # Measure: records/sec, MB/sec
    for record in records:
        dpath_value(record, "value", float)
```

**Scenario C (ASGI Integration):**
```python
# Full ASGI stack benchmark (with network overhead)
import httpx


async def test_asgi_throughput():
    # Deploy test ASGI server with Rust-enabled lamb
    async with httpx.AsyncClient() as client:
        # Send 1000 requests, measure throughput
        responses = await asyncio.gather(
            *[client.post("http://test-server/api/endpoint", json=test_data) for _ in range(1000)]
        )

    # Measure: req/sec, latency percentiles
    # Network overhead is present but small for large payloads
```

**Recommendation:** Benchmark **all three scenarios**:
- **Scenario A:** Isolate Rust performance (no ASGI/network noise)
- **Scenario B:** Validate large-file processing benefits
- **Scenario C:** Real-world ASGI performance (with overhead)

**Thresholds:**
- **Scenario A:** ≥2x speedup for shallow paths, ≥5x for deep paths
- **Scenario B:** ≥10x speedup for batch processing
- **Scenario C:** ≥1.5x overall req/sec improvement (network overhead reduces benefit)

### F.7 Pipeline/Batch API Design

**Decision #7:** Should pipeline/batch APIs be included in Phase 1?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Phase 1** | Include batch/pipeline APIs immediately | Maximum benefit for large files | Higher complexity, longer timeline |
| **B: Phase 2** | Start with individual calls, add batch later | Focused Phase 1, validate demand | Delays large-file benefits |
| **C: Separate Proposal** | Pipeline APIs as AP-006 | Focused scope per proposal | Coordination overhead |

**Recommendation:** **Option B** — Phase 1: individual `dpath_value` optimization (Scenario A). Phase 2: batch/pipeline APIs (Scenario B). Rationale: Scenario A is 10x more common; validate Rust infrastructure first.

**Implementation Phases:**
- **Phase 0 (v4.0):** Maturin conversion + Rust test infrastructure
- **Phase 1 (v4.0):** Core `dpath_value` in Rust (path traversal + type conversion)
- **Phase 2 (v4.1):** Transformers in Rust (`tf_datetime`, `tf_uuid`, numeric)
- **Phase 3 (v4.1):** Batch processing API (`dpath_value_batch`)
- **Phase 4 (v4.2):** Pipeline fusion + streaming (design TBD)

---

## G. Implementation & Release Strategy

### G.1 Release Strategy: v4.0 Optional Feature

> **This is a v4.0 proposal** — Rust extensions are optional and backward-compatible.

| Aspect | Approach |
|--------|----------|
| **Version** | v4.0 (MAJOR bump, but Rust is optional) |
| **Deprecation** | None (additive feature) |
| **Migration** | Documentation for opt-in usage |
| **Compatibility** | 100% backward compatible (Python fallback) |

**Rationale:**
- Rust extensions are opt-in (no breaking changes)
- Can be released in v4.0 alongside AP-001 (dpath_value v4)
- Users without Rust toolchain can still use framework

### G.2 Documentation Strategy

Documentation will include:

1. **Rust Extension Guide** — Installation, configuration, troubleshooting
2. **Performance Benchmarks** — Python vs Rust comparison
3. **API Reference** — Updated for new transformers and validators
4. **Build from Source** — For developers contributing to Rust code
5. **Fallback Behavior** — How to detect and debug Python fallback

**Note:** `validate_json` documentation is in AP-008 (separate proposal). If implemented in Rust (Phase 2b), update API reference accordingly.

### G.3 Implementation Checklist

- [ ] **Phase 0: Maturin Conversion + Test Infrastructure**
  - [ ] Set up maturin build system (`pyproject.toml` updated)
  - [ ] Create `lamb/_rust/` module structure (PyO3 best practices)
  - [ ] Configure CI for Rust builds (maturin-action)
  - [ ] Create Cargo.toml with PyO3 dependencies
  - [ ] Set up Rust test infrastructure (`cargo test` integration)
  - [ ] Configure Rust code coverage (`cargo-llvm-cov`)
  - [ ] Characterization tests for Python functions (before Rust port)

- [ ] **Phase 1: Core `dpath_value` in Rust**
  - [ ] Implement path traversal in Rust (`lamb/_rust/src/dpath/traversal.rs`)
  - [ ] Implement strict type conversion in Rust
  - [ ] Python-Rust integration tests
  - [ ] Benchmark vs Python (Scenario A: unit tests)
  - [ ] Benchmark vs Python (Scenario C: ASGI integration)

- [ ] **Phase 2: Transformers in Rust**
  - [ ] Implement `tf_datetime` in Rust (`lamb/_rust/src/transformers/datetime.rs`)
  - [ ] Implement `tf_uuid` in Rust
  - [ ] Implement numeric transformers (`tf_int`, `tf_float`, sized types)
  - [ ] Characterization tests (Rust vs Python behavior match)
  - [ ] Benchmark vs Python (bulk operations)

- [ ] **Phase 2b: Validators in Rust (if AP-008 is ready)**
  - [ ] **Check AP-008 status:** If `validate_json` is already implemented in Python (AP-008, v3.x)
  - [ ] Implement `validate_json` in Rust (`lamb/_rust/src/validators/json.rs`)
  - [ ] Use `orjson` crate for parsing (3-5x faster than Python `json`)
  - [ ] Use `jsonschema` crate for schema validation
  - [ ] Characterization tests (Rust vs Python behavior match)
  - [ ] Benchmark vs Python (JSON parsing + schema validation)
  - [ ] **If AP-008 not ready:** Skip this phase, implement later

- [ ] **Phase 3: Batch Processing API**
  - [ ] Design `dpath_value_batch` API
  - [ ] Implement batch processing in Rust
  - [ ] Benchmark Scenario B (large files, 10K+ records)
  - [ ] Memory efficiency tests

- [ ] **Phase 4: Pipeline Fusion (Design TBD)**
  - [ ] Pipeline DSL design (separate proposal)
  - [ ] Implement fused operations in Rust
  - [ ] Streaming API for very large files

- [ ] **Testing & Documentation (All Phases)**
  - [ ] Characterization tests for all Rust functions
  - [ ] Three-scenario benchmark suite (unit, large files, ASGI)
  - [ ] Documentation (installation, usage, troubleshooting)
  - [ ] Task for @breaking-guard: Verify zero breaking changes
  - [ ] Task for @technical-writer: Update API documentation

---

## H. Success Metrics

### H.1 Phase 1 (Individual Calls — Scenario A)

- [ ] Rust extensions build successfully on macOS (ARM64/x86_64) and Linux (x86_64/aarch64)
- [ ] Performance improvement ≥2x for dpath_value (shallow paths, 1-2 levels)
- [ ] Performance improvement ≥5x for dpath_value (deep paths, 5+ levels)
- [ ] Performance improvement ≥5x for transform_datetime (bulk operations)
- [ ] Latency overhead ≤20% for simple cases (FFI cost)
- [ ] Zero breaking changes to public API (verified by @breaking-guard)
- [ ] Graceful Python fallback when Rust unavailable

### H.2 Phase 2 (Batch Processing — Scenario B)

- [ ] Batch API (`dpath_value_batch`) implemented and benchmarked
- [ ] Throughput improvement ≥10x for 10K+ records (batch vs individual)
- [ ] Memory efficiency: process 1GB file with <100MB RAM
- [ ] Streaming API (`dpath_value_stream`) for very large files

### H.3 Phase 3 (Pipeline Fusion)

- [ ] Pipeline API (`dpath_value_pipeline`) with fused operations
- [ ] Throughput improvement ≥50x for complex pipelines (10+ validations/record)
- [ ] Documentation completed (installation, usage, benchmarks for both scenarios)
- [ ] Pre-built wheels published to PyPI for all major platforms

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Rust extension scope (Phase 1)? | **Option B: dpath_value + transformers** | ⏳ TBD |
| 2 | Distribution strategy? | **Source+Build via uv** (auto-installs Rust) | ⏳ TBD |
| 3 | Benchmark strategy? | **Three scenarios** (unit, large files, ASGI) | ⏳ TBD |
| 4 | Pipeline/batch API timing? | **Option B: Phase 2** (after core validated) | ⏳ TBD |

---

## J. Related Tasks

### Phase 0 (v4.0 — Maturin Conversion)
- [ ] Set up maturin build infrastructure
- [ ] Create `lamb/_rust/` module structure (PyO3 best practices)
- [ ] Configure CI for Rust builds (maturin-action)
- [ ] Set up Rust test infrastructure (`cargo test`)
- [ ] Configure Rust code coverage (`cargo-llvm-cov`)
- [ ] Task for @test-engineer: Characterization tests for Python functions

### Phase 1 (v4.0 — Core dpath_value)
- [ ] Implement path traversal in Rust
- [ ] Implement strict type conversion in Rust
- [ ] Python-Rust integration tests
- [ ] Benchmark vs Python (Scenario A: unit tests)
- [ ] Benchmark vs Python (Scenario C: ASGI integration)
- [ ] Task for @developer: Review Rust implementation
- [ ] Task for @breaking-guard: Verify zero breaking changes

### Phase 2 (v4.1 — Batch Processing)
- [ ] Design batch API (`dpath_value_batch`)
- [ ] Implement batch processing in Rust
- [ ] Create benchmark suite for Scenario B (large files, throughput)
- [ ] Task for @test-engineer: Benchmark large file processing (10K-100K records)
- [ ] Task for @technical-writer: Batch processing documentation

### Phase 3 (v4.2 — Pipeline Fusion)
- [ ] Design pipeline API (`dpath_value_pipeline`)
- [ ] Implement pipeline fusion in Rust (fused transform+validate operations)
- [ ] Implement streaming API (`dpath_value_stream`) for very large files
- [ ] Task for @test-engineer: Benchmark streaming (1GB+ files)
- [ ] Task for @technical-writer: Pipeline and streaming documentation

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
November 30, 2026

### K.3 Last Updated
November 30, 2026

---

## Appendix A: PyO3 Candidate Analysis

### A.1 dpath_value Hot Path Analysis

Based on AP-001 profiling data:

```python
# Python implementation (AP-001 optimized)
def dpath_value(dict_object, key_path, req_type=None, ...):
    # Line 98-108: Type conversion (Python overhead)
    def _type_convert(_result):
        if type(_result) is req_type:
            return _result
        try:
            _result = req_type(_result)  # Python function call
            return _result
        except (ValueError, TypeError) as _e:
            raise exc.InvalidParamTypeError(...) from _e
    
    # Line 119-151: Path traversal (loop in Python)
    # This is the hottest path - 500ns-5μs per call
    result = _impl_dict(dict_object, key_path, **kwargs)
    
    # Line 154-157: Type conversion
    if req_type is not None:
        result = _type_convert(result)
    
    return result
```

**Rust Optimization:**
```rust
// Rust implementation
#[pyfunction]
fn dpath_value(py: Python, dict_object: &PyDict, key_path: &PyList, ...) -> PyResult<PyObject> {
    // Path traversal in Rust (no GIL, native speed)
    let mut current = dict_object.to_owned();
    for key in key_path {
        current = current.get_item(key)?.ok_or_else(|| {
            PyKeyError::new_err("Path not found")
        })?;
    }
    
    // Type conversion in Rust (strict, fast)
    if let Some(req_type) = req_type {
        current = strict_convert(py, current, req_type)?;
    }
    
    Ok(current.into())
}
```

**Expected Performance:**
- Shallow paths (1-2 levels): 2-3x speedup
- Deep paths (5+ levels): 5-10x speedup
- Bulk operations (1000+ calls): 10-20x speedup

### A.2 Transformer Analysis

| Transformer | Current Time | Rust Time | Speedup |
|-------------|--------------|-----------|---------|
| `transform_datetime` | ~2-5μs | ~500ns | **4-10x** |
| `transform_uuid` | ~1-2μs | ~300ns | **3-6x** |
| `transform_int32` | ~200ns | ~50ns | **4x** |
| `transform_string_enum` | ~500ns | ~200ns | **2.5x** |

---

## Appendix B: Build & Distribution Strategy

### B.1 CI/CD Pipeline

```yaml
# .github/workflows/build-rust.yml
name: Build Rust Wheels

on: [push, pull_request]

jobs:
  build:
    strategy:
      matrix:
        include:
          - os: ubuntu-latest
            target: x86_64
          - os: ubuntu-latest
            target: aarch64
          - os: macos-latest
            target: x86_64
          - os: macos-latest
            target: aarch64
    
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.14'
      
      - name: Build wheels
        uses: PyO3/maturin-action@v1
        with:
          target: ${{ matrix.target }}
          manylinux: auto
          command: build
          args: --release --out dist
      
      - name: Upload wheels
        uses: actions/upload-artifact@v4
        with:
          name: wheels-${{ matrix.os }}-${{ matrix.target }}
          path: dist
```

### B.2 PyPI Publication

```bash
# Build all wheels
maturin build --release --out dist

# Upload to PyPI
twine upload dist/*

# Install with Rust extensions
pip install "lamb[rust]"

# Or install specific wheel
pip install lamb-4.0.0-cp314-cp314-macosx_11_0_arm64.whl
```

### B.3 Development Workflow

```bash
# Local development
cd lamb/_rust
maturin develop  # Build and install in development mode

# Test Rust functions
pytest tests/unit/rust/

# Benchmark
pytest tests/benchmarks/rust_vs_python.py
```

---

## Appendix C: Benchmark Plan — Two Scenarios

### C.1 Scenario A: Small Request Bodies (Latency-Critical)

#### C.1.1 Test Configuration

```python
# Benchmark: Scenario A (Small Requests)
import pytest
from lamb.utils import dpath_value
from lamb.utils.processing import to_int, validate_email


@pytest.fixture
def small_request():
    """Typical API request body (1-10KB)"""
    return {
        "user": {
            "name": "Alice Smith",
            "age": 30,
            "email": "alice@example.com",
            "profile": {
                "bio": "Software developer",
                "location": "San Francisco",
                "social": {"twitter": "@alice", "github": "alice-dev"},
            },
        },
        "metadata": {"timestamp": "2026-11-30T12:00:00Z", "version": "1.0"},
    }
```

#### C.1.2 Benchmark Tests

```python
class TestScenarioA_SmallRequests:
    """Benchmark for latency-critical small requests"""

    def test_shallow_path_latency(self, small_request, benchmark):
        """Test: Shallow path (1 level) - baseline"""

        def extract():
            return dpath_value(small_request, "user/name")

        result = benchmark(extract)
        assert result == "Alice Smith"
        # Target: ≤500ns Python, ≤200ns Rust

    def test_deep_path_latency(self, small_request, benchmark):
        """Test: Deep path (5 levels) - Rust benefit"""

        def extract():
            return dpath_value(small_request, "user/profile/social/twitter")

        result = benchmark(extract)
        assert result == "@alice"
        # Target: ≤2μs Python, ≤500ns Rust (4x speedup)

    def test_type_conversion_latency(self, small_request, benchmark):
        """Test: Type conversion (int)"""

        def extract():
            return dpath_value(small_request, "user/age", int)

        result = benchmark(extract)
        assert result == 30
        # Target: ≤1μs Python, ≤300ns Rust (3x speedup)

    def test_transform_pipeline(self, small_request, benchmark):
        """Test: Transform + validate pipeline"""

        def extract():
            return dpath_value(small_request, "user/email", transform=validate_email)

        result = benchmark(extract)
        assert result == "alice@example.com"
        # Target: ≤2μs Python, ≤500ns Rust (4x speedup)

    def test_concurrent_throughput(self, small_request, benchmark):
        """Test: Concurrent requests (1000 parallel)"""
        import asyncio

        async def extract_all():
            tasks = [asyncio.create_task(self._extract(small_request)) for _ in range(1000)]
            return await asyncio.gather(*tasks)

        async def _extract(self, data):
            return dpath_value(data, "user/name")

        result = benchmark(asyncio.run, extract_all())
        assert len(result) == 1000
        # Target: ≥5000 req/sec Python, ≥20000 req/sec Rust (4x)
```

#### C.1.3 Success Thresholds

| Metric | Python Baseline | Rust Target | Speedup |
|--------|-----------------|-------------|---------|
| Shallow path (1 level) | ≤500ns | ≤200ns | 2.5x |
| Deep path (5 levels) | ≤2μs | ≤500ns | 4x |
| Type conversion (int) | ≤1μs | ≤300ns | 3x |
| Transform pipeline | ≤2μs | ≤500ns | 4x |
| Concurrent throughput | ≥5K req/sec | ≥20K req/sec | 4x |

### C.2 Scenario B: Large JSON Files (Throughput-Critical)

#### C.2.1 Test Configuration

```python
# Benchmark: Scenario B (Large Files)
import pytest
import json
from lamb.utils import dpath_value, dpath_value_batch
from lamb.utils.processing import to_int, validate_range


@pytest.fixture
def large_json_file(tmp_path):
    """Generate 10MB JSON file (10K records)"""
    records = [
        {
            "id": i,
            "user_id": str(uuid.uuid4()),
            "timestamp": f"2026-11-{i % 30 + 1:02d}T12:00:00Z",
            "amount": i * 1.5,
            "currency": "USD",
            "status": "completed" if i % 2 == 0 else "pending",
            "metadata": {"source": "api", "version": "1.0"},
        }
        for i in range(10000)
    ]

    file_path = tmp_path / "large_data.json"
    with open(file_path, "w") as f:
        json.dump({"records": records}, f)

    return file_path
```

#### C.2.2 Benchmark Tests

```python
class TestScenarioB_LargeFiles:
    """Benchmark for throughput-critical large files"""

    def test_individual_calls(self, large_json_file, benchmark):
        """Test: Individual dpath_value calls (baseline)"""
        import json

        with open(large_json_file) as f:
            data = json.load(f)

        def extract_all():
            results = []
            for record in data["records"]:
                id_val = dpath_value(record, "id", int)
                amount = dpath_value(record, "amount", float)
                results.append((id_val, amount))
            return results

        result = benchmark(extract_all)
        assert len(result) == 10000
        # Target: ≤10s Python, ≤2s Rust (5x speedup)

    def test_batch_processing(self, large_json_file, benchmark):
        """Test: Batch processing (dpath_value_batch)"""
        import json

        with open(large_json_file) as f:
            data = json.load(f)

        def extract_batch():
            return dpath_value_batch(data["records"], key_path="amount", req_type=float)

        result = benchmark(extract_batch)
        assert len(result) == 10000
        # Target: ≤2s Python, ≤200ms Rust (10x speedup)

    def test_pipeline_fusion(self, large_json_file, benchmark):
        """Test: Pipeline fusion (multiple fields per record)"""
        from lamb.utils.processing import Pipeline

        pipeline = Pipeline()
        pipeline.extract("id").to_int()
        pipeline.extract("amount").to_float().validate_range(0, 1000000)
        pipeline.extract("currency").validate_length(3, 3)

        import json

        with open(large_json_file) as f:
            data = json.load(f)

        def process_pipeline():
            return dpath_value_pipeline(data["records"], pipeline)

        result = benchmark(process_pipeline)
        assert len(result) == 10000
        # Target: ≤5s Python, ≤100ms Rust (50x speedup)

    def test_streaming_large_file(self, large_json_file, benchmark):
        """Test: Streaming (1GB+ file, memory efficiency)"""

        def stream_process():
            results = []
            for record in dpath_value_stream(large_json_file, key_path="records[]", pipeline=pipeline):
                results.append(record)
            return results

        result = benchmark(stream_process)
        assert len(result) == 10000
        # Target: ≤100MB RAM, ≥100 MB/sec throughput
```

#### C.2.3 Success Thresholds

| Metric | Python Baseline | Rust Target | Speedup |
|--------|-----------------|-------------|---------|
| Individual calls (10K records) | ≤10s | ≤2s | 5x |
| Batch processing (10K records) | ≤2s | ≤200ms | 10x |
| Pipeline fusion (10K records, 3 fields) | ≤5s | ≤100ms | 50x |
| Streaming throughput | ≥10 MB/sec | ≥100 MB/sec | 10x |
| Memory efficiency (1GB file) | ≥500MB RAM | ≤100MB RAM | 5x |

### C.3 Break-Even Analysis

#### C.3.1 FFI Overhead vs Computation Time

```
PyO3 FFI Overhead:
  - Python → Rust call: ~100ns
  - Rust → Python return: ~100ns
  - Total FFI overhead: ~200ns per call

Break-Even Point:
  - If Python execution time > 500ns → Rust beneficial
  - If Python execution time < 200ns → FFI overhead dominates

Scenario A (Small Requests):
  - Shallow path (1-2 levels): ~300-500ns Python → marginal benefit (20-30%)
  - Deep path (5+ levels): ~2-5μs Python → significant benefit (4-10x)
  - Multiple calls (50-200 per request): amortized benefit

Scenario B (Large Files):
  - Batch processing: FFI overhead amortized over 10K+ records
  - Single call: process entire dataset → negligible overhead
  - Pipeline fusion: 10+ operations per record → exponential benefit
```

#### C.3.2 Recommendations

**When to Use Rust:**
- ✅ Deep path traversal (5+ levels)
- ✅ Batch processing (100+ records)
- ✅ Complex pipelines (3+ transformations per field)
- ✅ High concurrency (10K+ req/sec)
- ✅ Large file processing (10MB+)

**When Python is Sufficient:**
- ⚪ Shallow path traversal (1-2 levels)
- ⚪ Single record extraction
- ⚪ Low throughput (<100 req/sec)
- ⚪ Small datasets (<1MB)

### C.4 Benchmark Infrastructure

#### C.4.1 pytest-benchmark Configuration

```python
# pytest.ini
[pytest]
addopts = --benchmark - autosave - -benchmark - histogram
benchmark_min_rounds = 5
benchmark_min_time = 0.1
```

#### C.4.2 CI Integration

```yaml
# .github/workflows/benchmark.yml
name: Benchmarks

on: [push, pull_request]

jobs:
  benchmark:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Run benchmarks
        run: pytest tests/benchmarks/ --benchmark-json=output.json
      
      - name: Upload results
        uses: actions/upload-artifact@v4
        with:
          name: benchmark-results
          path: output.json
```

#### C.4.3 Performance Regression Detection

```python
# conftest.py
def pytest_benchmark_compare_machine(config, benchmark_data, existing_data):
    """Fail if performance regressed by >10%"""
    if existing_data:
        for test_name, stats in benchmark_data.items():
            existing_stats = existing_data.get(test_name)
            if existing_stats:
                regression = (stats["mean"] - existing_stats["mean"]) / existing_stats["mean"]
                if regression > 0.10:  # 10% threshold
                    raise AssertionError(
                        f"Performance regression detected: {test_name} ({regression * 100:.1f}% slower)"
                    )
```

# Benchmark
pytest tests/benchmarks/rust_vs_python.py
```
