# AP-001: DPath Value Enhancement — Unified Engine with Strict Type Conversion

> **Target Version: v4.0** — This proposal contains breaking changes and will be released as part of **lamb v4.0** (MAJOR version bump from v3.x).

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
- [Appendix A: Usage Statistics](#appendix-a-usage-statistics-production-data)
- [Appendix B: Example Migration Scenarios](#appendix-b-example-migration-scenarios)
- [Appendix C: Transformer Examples](#appendix-c-transformer-examples)

---

## A. Status & Annotation

### A.1 Status
**Proposed** — Under review and brainstorming

### A.2 Target Version
**lamb v4.0** (MAJOR release) — This proposal contains breaking changes and requires a major version bump per semantic versioning.

**Rationale for v4.0 (not v3.x):**
- **Breaking change: Default semantics** — `default` parameter now applies to missing key ONLY (not type conversion errors)
- **Breaking change: Lossy conversion rejected** — Silent truncations (e.g., `float(1.99)` → `int` → `1`) now raise `InvalidParamValueError`
- **Breaking change: dpath syntax** — Dot notation (`"a.b.c"`) no longer parsed as nested access (use slash notation `"a/b/c"` or list format)
- **Breaking change: Engine unification** — `LAMB_DPATH_DICT_ENGINE` setting removed (dual-engine architecture deprecated)
- **Breaking change: Dependency removal** — `dpath` library removed from runtime dependencies (moved to `optional-dependencies.legacy`)
- **Per semantic versioning:** MAJOR for breaking changes to public API behavior

### A.3 Annotation
Proposal to unify the dpath dictionary extraction engine, introduce strict type conversion with loss detection, add sized type validation via transformers, and simplify configuration by removing the dual-engine architecture.

---

## B. Problem

The current `dpath_value()` implementation in `lamb/utils/dpath.py` has multiple issues:

1. **Two Different Engines** — `dpath` library vs `functools.reduce` with inconsistent behavior
   - `lamb/utils/dpath.py:162-203` — `_impl_dict_dpath()` and `_impl_dict_reduce()`
   - Runtime switching via `LAMB_DPATH_DICT_ENGINE` setting (`lamb/utils/dpath.py:208-229`)
   - Different error handling and edge case behavior

2. **Performance Overhead** — External `dpath` library dependency for simple dict traversal
   - `pyproject.toml:48` — `"dpath>=2.2.0"` in runtime dependencies
   - Unnecessary for common cases (shallow paths, simple keys)

3. **No Strict Type Conversion** — Silent lossy conversions (e.g., `float(1.23)` → `int` → `1`)
   - `lamb/utils/dpath.py:98-108` — `_type_convert()` has no loss detection
   - Data quality issues masked

4. **No Sized Type Validation** — No support for int32/int64/uint ranges
   - Important for API contracts and database compatibility

5. **Configuration Complexity** — `LAMB_DPATH_DICT_ENGINE` setting adds cognitive load
   - Most projects don't change it (default is fine)

6. **Inconsistent Error Handling** — `default` parameter masks all errors (missing key, type conversion, transform)
   - Makes debugging difficult
   - Masks data quality issues

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (except documented breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`

---

## D. Solution Overview

Unify all dictionary-based path extraction into a single optimized engine with strict type conversion and transformer-based validation.

### D.1 Unified Engine Features

1. **Single Implementation** — Replace both `_impl_dict_dpath` and `_impl_dict_reduce` with `_impl_unified_dict`
2. **Slash Notation Support** — Support `"key/subkey/value"` paths (dict engine only)
3. **Escape Mechanism** — `\/` for literal `/`, `\\` for literal `\` in slash notation
4. **Multiple Input Formats** — Handle strings, lists, tuples uniformly
5. **Fast Paths** — Optimized for common cases (single key, shallow nesting)
6. **Consistent Error Handling** — Clear separation between missing key, type errors, and transform errors

### D.2 Strict Type Conversion

Implement loss detection for numeric type conversions with before/after comparison:

| Conversion | Example | Current (v3.x) | Proposed (v4.0) | Breaking? |
|------------|---------|----------------|-----------------|-----------|
| **float → int** (lossy) | `dpath_value({"age": 1.99}, "age", int)` | `1` (silent truncation) ❌ | `InvalidParamValueError` | ⚠️ **Yes** |
| **float → int** (exact) | `dpath_value({"age": 1.0}, "age", int)` | `1` ✅ | `1` ✅ | ✅ No |
| **float → int** (inf) | `dpath_value({"val": inf}, "val", int)` | `OverflowError` | `InvalidParamValueError` ⏳ **TBD** | ⚪ Test-only |
| **float → int** (nan) | `dpath_value({"val": nan}, "val", int)` | `ValueError` | `InvalidParamValueError` ⏳ **TBD** | ⚪ Test-only |
| **Decimal → int** (lossy) | `dpath_value({"val": D("1.5")}, "val", int)` | `1` (silent truncation) ❌ | `InvalidParamValueError` | ⚠️ **Yes** |
| **Decimal → int** (exact) | `dpath_value({"val": D("2.0")}, "val", int)` | `2` ✅ | `2` ✅ | ✅ No |
| **Fraction → int** (lossy) | `dpath_value({"val": F(3,2)}, "val", int)` | `1` (silent truncation) ❌ | `InvalidParamValueError` | ⚠️ **Yes** |
| **Fraction → int** (exact) | `dpath_value({"val": F(4,2)}, "val", int)` | `2` ✅ | `2` ✅ | ✅ No |
| **str → int** (fractional) | `dpath_value({"val": "1.5"}, "val", int)` | `InvalidParamTypeError` ✅ | `InvalidParamValueError` | ⚪ Error type |
| **str → int** (whole) | `dpath_value({"val": "5"}, "val", int)` | `5` ✅ | `5` ✅ | ✅ No |
| **int → float** | `dpath_value({"val": 5}, "val", float)` | `5.0` ✅ | `5.0` ✅ | ✅ No |
| **str → float** (overflow) | `dpath_value({"val": "1e400"}, "val", float)` | `inf` (silent) ❌ | `InvalidParamValueError` ⏳ **TBD** | ⚠️ **Yes** |
| **str → float** (underflow) | `dpath_value({"val": "1e-400"}, "val", float)` | `0.0` (silent) ❌ | `InvalidParamValueError` ⏳ **TBD** | ⚠️ **Yes** |
| **Decimal → float** | `dpath_value({"val": D("1.23")}, "val", float)` | `1.23` ✅ | `1.23` ✅ | ✅ No |
| **float → Decimal** | `dpath_value({"val": 1.5}, "val", Decimal)` | `Decimal('1.5')` ✅ | `Decimal('1.5')` ✅ | ✅ No |
| **bool → int** | `dpath_value({"val": True}, "val", int)` | `1` ✅ | `1` ✅ | ✅ No |

**Notation:** `D()` = `Decimal()`, `F()` = `Fraction()`, `inf` = `float('inf')`, `nan` = `float('nan')`

### D.3 Sized Types via Transformers

Instead of overloading `req_type` parameter, use transformer-based validation (opt-in, non-breaking):

```python
from lamb.utils import dpath_value
from lamb.utils.transformers import (
    transform_int8,
    transform_int16,
    transform_int32,
    transform_int64,
    transform_uint8,
    transform_uint16,
    transform_uint32,
    transform_uint64,
    transform_float32,
    transform_float64,
    transform_float_finite,  # Reject inf/nan
)

# Sized integers
user_id = dpath_value(data, "user_id", int, transform=transform_int32)
port = dpath_value(data, "port", int, transform=transform_uint16)  # 0-65535
age = dpath_value(data, "age", int, transform=transform_uint8)  # 0-255

# Float ranges
sensor = dpath_value(data, "reading", float, transform=transform_float32)
```

### D.4 Configuration Simplification

- Remove `LAMB_DPATH_DICT_ENGINE` setting (deprecation warning in v3.x, remove in v4.0)
- Remove `dpath` library from dependencies (move to `optional-dependencies.legacy`)
- Unified engine always active

### D.5 Error Handling Improvements

Enhanced error messages with structured details:

```python
# Current:
InvalidParamTypeError("Invalid data type for param 'age'")

# Proposed:
InvalidParamTypeError(
    "Cannot convert str to int for param 'age'",
    error_details={"key_path": "age", "actual_value": "abc", "actual_type": "str", "expected_type": "int"},
)
```

### D.6 Benchmark Plan

#### D.6.1 Existing Tests
- `tests/unit/utils/dpath/test_dpath_performance.py` — Current engine comparison

#### D.6.2 New Benchmarks Required
- Unified vs dpath vs reduce (simple access)
- Unified vs dpath vs reduce (deep access)
- Slash notation overhead (`"a/b/c"` vs `["a", "b", "c"]`)
- Strict conversion overhead (loss detection)
- Memory footprint (unified engine)

#### D.6.3 Thresholds
- ≤5% overhead for simple cases (unified vs reduce)
- ≤10% overhead for slash notation vs list format
- ≥2x speedup for PyO3 adoption (if research phase approves)

#### D.6.4 Stress Test
- 10K+ req/sec ASGI context
- Concurrent requests (GIL contention check)
- Memory leak detection (long-running process)

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Performance** | 5-50x speed improvement for common cases (eliminate dpath overhead) |
| **Maintainability** | Single code path to maintain (remove dual-engine logic) |
| **Consistency** | Uniform behavior across all data sources |
| **Reliability** | Predictable error handling (no silent data loss) |
| **Data Quality** | Strict type conversion catches bugs early |
| **Simplicity** | Reduced configuration complexity (remove `LAMB_DPATH_DICT_ENGINE`) |
| **Flexibility** | Transformer-based validation (opt-in sized types, inf/nan handling) |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Breaking Changes** — Default semantics, lossy conversion, dpath syntax | Migration guide with before/after examples (v4.0 docs) |
| **Learning Curve** — New escape syntax, transformer patterns | Documentation, examples, team training |
| **Migration Effort** — Update existing calls with type issues | Automated grep scripts for audit |
| **dpath Library Removal** — Some projects may depend on dpath syntax | Migration guide (dpath → unified engine) |

---

## F. Decisions Required

This section contains all open decisions requiring stakeholder approval before implementation.

### F.1 inf/nan Handling — Transformer Approach

**Decision #15, #22:** Default behavior TBD, transformer-based validation recommended.

| Scenario | Example | Current (v3.x) | Proposed Default | With Transformer |
|----------|---------|----------------|------------------|------------------|
| **float inf** | `dpath_value(data, "price", float)`<br/>`data = {"price": inf}` | `inf` (pass-through) | `inf` (pass-through) ⏳ **TBD** | `transform_float_finite`<br/>→ `InvalidParamValueError` ✅ |
| **float nan** | `dpath_value(data, "value", float)`<br/>`data = {"value": nan}` | `nan` (pass-through) | `nan` (pass-through) ⏳ **TBD** | `transform_float_finite`<br/>→ `InvalidParamValueError` ✅ |
| **str overflow** | `dpath_value(data, "val", float)`<br/>`data = {"val": "1e400"}` | `inf` (silent) | `InvalidParamValueError` ⏳ **TBD** | `transform_float_finite`<br/>→ `InvalidParamValueError` ✅ |

**DB Storage Impact:**
```python
# PostgreSQL example
inf_value = dpath_value(data, "price", float)  # inf
db.execute("INSERT INTO products (price) VALUES (%s)", (inf_value,))
# → 'Infinity'::float (PostgreSQL supports)
# BUT: JSON serialization fails (RFC 8259 violation)
json.dumps({"price": inf_value})  # → ValueError (allow_nan=False by default)
```

**Recommendation:** Default pass-through (backward compatible) + `transform_float_finite` for strict validation.

### F.2 Slash Notation — Engine-Specific Behavior

#### F.2.1 Dict Engine (unified)
- Slash notation: `"a/b/c"` → `["a", "b", "c"]` (nested access)
- Escape mechanism: `\/` for literal `/`, `\\` for literal `\`
- List/tuple format: `["a", "b", "c"]` (no change)
- **Dot notation: NOT supported** — `"a.b.c"` treated as literal key (not nested access)

#### F.2.2 Etree Engine (XPath, unchanged)
- Slash notation: `"a/b/c"` → XPath expression (existing behavior)
- Full XPath support: `.//name`, `[@attr='value']`, etc.
- List/tuple format: Not supported (XPath requires string)

#### F.2.3 Other Engines (environ, settings, QueryDict)
- Slash notation: Not applicable (flat structures)
- String key only: `"KEY_NAME"`

#### F.2.4 Dot Notation Decision (Decision #23)

**Rationale:** Dot notation (`"user.profile.name"`) is a legitimate JSON key format. Automatically parsing it as nested access (`data["user"]["profile"]["name"]`) creates ambiguity and breaking changes for existing data.

**Examples:**
```python
# Dot notation is a legitimate key (NOT nested access)
data = {"user.profile.name": "Alice"}  # Single key with dots
value = dpath_value(data, "user.profile.name")  # → "Alice" ✅

# For nested access, use slash notation or list format
data = {"user": {"profile": {"name": "Alice"}}}
value = dpath_value(data, "user/profile/name")  # → "Alice" ✅ (slash notation)
value = dpath_value(data, ["user", "profile", "name"])  # → "Alice" ✅ (list format)
```

**Migration:** Existing dpath library users must migrate from `"a.b.c"` to `"a/b/c"` or `["a", "b", "c"]`.

### F.3 Default Semantics — Production Data Analysis

**Decision #11:** Based on analysis of 600+ calls across 3 projects.

#### F.3.1 Usage Statistics (v3.x Production Data)

**Analyzed Projects:**
- **Project A (Messenger)** — 200+ calls (chat/messaging backend)
- **Project B (Tables)** — 200+ calls (database/tables backend)
- **Project C (Elections)** — 200+ calls (elections/voting backend)

| Pattern | Count | % | Example |
|---------|-------|---|---------|
| Required (no default) | 230 | 38% | `dpath_value(body, "user_id", uuid)` |
| Optional (with default) | 370 | 62% | `dpath_value(body, "name", default=None)` |
| With transform | 410 | 68% | `dpath_value(env, "DEBUG", transform=bool)` |
| With allow_none | 35 | 6% | `dpath_value(body, "name", allow_none=True)` |

**Note:** This analysis informed the v4.0 design. Behavior changes are documented in the migration guide.

#### F.3.2 Decision: Default on Missing Key ONLY

**Default applies to:**
- Missing key (`InvalidBodyStructureError` scenario) — **62% use case**

**Default does NOT apply to:**
- Type conversion errors (`InvalidParamTypeError`) — data quality issue
- Lossy conversion errors (`InvalidParamValueError`) — data quality issue
- Structural errors (wrong source type, etc.)

**Default MAY apply to:**
- Transform errors — business logic fallback (case-by-case) ⏳ **TBD** (Decision #21)

**Examples:**

```python
# Missing key → default applies (62% use case)
dpath_value(body, "optional_field", default=None)  # → None ✅

# Required field → error (38% use case)
dpath_value(body, "user_id", uuid)  # → InvalidBodyStructureError ✅

# Type conversion error → NO default (data quality)
dpath_value(body, "age", int, default=0)  # age="abc" → InvalidParamTypeError ❌

# Transform error → default applies (business logic) ⏳ **TBD**
dpath_value(body, "status", transform=validate_status, default="unknown")  # → "unknown" ✅
```

**Breaking Change Impact (v4.0):**
- ~5-10% of existing calls may change behavior (type errors now raise)
- Rationale: Data quality > silent fallback
- Migration: See migration guide with before/after examples

### F.4 PyO3 Research Plan

**Decision #13, #14:** Research whether PyO3 offload is beneficial.

#### F.4.1 Candidates for Rust Implementation

| Component | Python Time | PyO3 Overhead | Net Benefit | Priority |
|-----------|-------------|---------------|-------------|----------|
| Path traversal (dict lookup loop) | ~500ns-5μs | ~100ns | High for deep paths | P1 |
| Strict int conversion | ~200ns-1μs | ~100ns | Low | P3 |
| Path normalization (string parsing) | ~100ns-500ns | ~100ns | Medium | P2 |
| Full unified engine | ~1μs-10μs | ~100ns | High | P1 |

#### F.4.2 Research Questions

1. **Break-even point:** At what execution time does PyO3 become beneficial?
   - Hypothesis: >2μs Python time = PyO3 beneficial
   - Test: Benchmark with varying path depths (1-10 levels)

2. **Data transfer overhead:**
   - Python→Rust: dict serialization cost
   - Rust→Python: result deserialization cost
   - Test: Measure overhead for small vs large dicts

3. **ASGI context:**
   - GIL contention in async environment
   - Thread pool vs async-aware PyO3
   - Test: Concurrent requests (100-10000 req/sec)

#### F.4.3 Research Plan

**Phase 1: Python Profiling**
- [ ] cProfile on current implementation
- [ ] Identify hot paths (>80% execution time)
- [ ] Optimize Python (inline caches, fast paths)
- [ ] Benchmark optimized Python

**Phase 2: PyO3 Prototype**
- [ ] Implement path traversal in Rust
- [ ] Implement strict conversion in Rust
- [ ] Benchmark PyO3 vs optimized Python
- [ ] Measure break-even point

**Phase 3: Decision**
- [ ] If PyO3 beneficial (>2x speedup for hot paths):
  - Create implementation plan in AP-001
  - Document build requirements (maturin, Rust toolchain)
  - Include fallback to Python (optional dependency)
- [ ] If not beneficial (<20% speedup):
  - Document findings in AP-001
  - Close PyO3 research task
  - Focus on Python optimization

#### F.4.4 Success Criteria

- PyO3 adopted if:
  - ≥2x speedup for common cases (shallow paths)
  - ≥5x speedup for hot cases (deep paths, high load)
  - No GIL contention issues in ASGI context

- PyO3 rejected if:
  - <20% speedup (not worth build complexity)
  - Data transfer overhead negates benefits
  - GIL contention in async environment

### F.5 Function Renaming — `dpath_value` → `???`

**Decision #24:** New function name to replace `dpath_value` in v4.0.

#### F.5.1 Context & Rationale

**Problem:** The current function name `dpath_value` directly references the `dpath` library, which is being removed as part of AP-001 (Section D.4: "Remove `dpath` library from runtime dependencies").

**Why rename:**
1. **Library dependency removal** — The `dpath` library will be removed from runtime dependencies (moved to `optional-dependencies.legacy` if needed)
2. **Semantic clarity** — The name should reflect the function's actual behavior, not its historical implementation
3. **Brand independence** — Avoid implicit dependency on third-party library names
4. **Migration clarity** — A new name signals breaking changes clearly to users upgrading to v4.0

**Naming requirements:**
1. Must not reference third-party libraries (e.g., `dpath`, `fetch`)
2. Should reflect core behavior: extracting a value from nested structures via a key path
3. **Brevity is prioritized** (fast learning curve for new developers)
4. **Avoid associations with:**
   - Network/HTTP APIs (`fetch` → browser's Fetch API)
   - System calls (`access` → `os.access()`, `seek` → `file.seek()`)
   - File I/O operations (`read` → file reading)
5. Neologisms (portmanteau words) are acceptable
6. Reference to `lamb` framework is optional (not critical)
7. No metaphorical names (e.g., shepherd, wool, graze — excluded)

**Impact:**
- **Breaking change:** All existing calls to `dpath_value(...)` must be updated to the new name
- **Migration automation:** Simple grep/sed script can automate the rename
- **Documentation:** All examples in `docs/`, `README.md`, and tutorials must be updated
- **Estimated scope:** ~100+ calls across the codebase (requires exact audit)

#### F.5.2 Candidate Names

| # | Name | Category | Pros | Cons |
|---|------|----------|------|------|
| 1 | `llookup` | Neologism (Lamb + lookup) | 🏆 Unique, short, memorable | Neologism requires learning |
| 2 | `lookup` | Lookup | 🏆 Clear, key-search association | No lamb branding |
| 3 | `lookup_path` | Lookup + path | 🏆 Precisely describes behavior | Longer than `lookup` |
| 4 | `look` | Minimalism | 🏆 **Super-short** (from lookup) | May be too abstract |
| 5 | `pick` | Pick | 🏆 Simple, "select" semantics | No path association |
| 6 | `pick_path` | Pick + path | Precise | Longer than `pick` |
| 7 | `get` | Get | 🏆 Pythonic classic (`dict.get()`) | May conflict with built-in |
| 8 | `get_path` | Get + path | Precise, clear | Longer than `get` |
| 9 | `resolve` | Resolve | 🏆 Professional tone | No path association |
| 10 | `resolve_path` | Resolve + path | Precise | Longer than `resolve` |
| 11 | `dig` | Dig | 🏆 Metaphorical ("dig deep") | Informal tone |
| 12 | `dig_path` | Dig + path | Precise | Informal tone |
| 13 | `lamb_lookup` | Lamb + lookup | Branding | Longer than `llookup` |
| 14 | `lget` | Neologism (Lamb + get) | Short | May read as "el-get" |
| 15 | `lookpath` | Neologism (look + path) | Fused, shorter than `lookup_path` | Neologism |

#### F.5.3 Excluded Variants (By Requirement)

| Name | Reason for Exclusion |
|------|---------------------|
| `fetch`, `lfetch`, `lamb_fetch` | ❌ Association with HTTP Fetch API (network requests) |
| `access`, `laccess` | ❌ Association with `os.access()` (system call) |
| `seek`, `lamb_seek` | ❌ Association with `file.seek()` (file I/O) |
| `read`, `lamb_read` | ❌ Association with file I/O operations |
| `shepherd`, `wool`, `graze` | ❌ Sheep metaphors (excluded by requirement) |
| `extract_by_path`, `get_by_path` | ❌ Three-level combinations (excluded by requirement) |

#### F.5.4 Comparison Matrix

| Criterion | `llookup` | `lookup` | `lookup_path` | `look` | `pick` | `get` | `resolve` |
|-----------|-----------|----------|---------------|--------|--------|-------|-----------|
| **Brevity** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Clarity** | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Path semantics** | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐ |
| **No conflicts** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐ |
| **Memorability** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| **Lamb branding** | ⭐⭐⭐⭐ | ⭐ | ⭐ | ⭐ | ⭐ | ⭐ | ⭐ |
| **Total** | **23/30** | **20/30** | **22/30** | **17/30** | **18/30** | **19/30** | **21/30** |

**Scoring:** ⭐⭐⭐⭐⭐ (5 = best) to ⭐ (1 = worst)

#### F.5.5 Migration Examples (v3.x → v4.0)

**Before (v3.x):**
```python
from lamb.utils import dpath_value

# Simple extraction
user_id = dpath_value(body, "user_id", str)

# Nested path
city = dpath_value(data, ["user", "profile", "city"], default="Unknown")

# With type conversion
age = dpath_value(form, "age", int)

# With transformer
from lamb.utils import transformers

date_val = dpath_value(data, "birth_date", transform=partial(transformers.transform_date, __format="%Y-%m-%d"))
```

**After (v4.0) — Example with `llookup`:**
```python
from lamb.utils import llookup  # New name

# Simple extraction
user_id = llookup(body, "user_id", str)

# Nested path
city = llookup(data, ["user", "profile", "city"], default="Unknown")

# With type conversion
age = llookup(form, "age", int)

# With transformer
from lamb.utils import transformers

date_val = llookup(data, "birth_date", transform=partial(transformers.transform_date, __format="%Y-%m-%d"))
```

**Migration script (automated):**
```bash
# Rename function calls
grep -rl "dpath_value" --include="*.py" . | xargs sed -i 's/\bdpath_value\b/llookup/g'

# Update imports
grep -rl "from lamb.utils import.*dpath_value" --include="*.py" . | xargs sed -i 's/dpath_value/llookup/g'
```

#### F.5.6 Recommendation

**Architect's recommendation:** `llookup` or `lookup_path`

**Rationale:**
- `llookup`: Unique, short, includes lamb branding, no conflicts with existing APIs
- `lookup_path`: Maximally clear about behavior (lookup by path), no learning curve

**Stakeholder consultation required:**
- @developer — Implementation feasibility, naming conventions alignment
- Framework users — Learning curve, clarity preferences
- Technical writer — Documentation impact, migration guide complexity

**Status:** ⏳ Pending stakeholder discussion

---

## G. Implementation & Release Strategy

### G.1 Release Strategy: v4.0 Major Release

> **This is a v4.0 proposal** — All breaking changes described in this document will be released together in **lamb v4.0**. There will be no partial implementation or deprecation cycle in v3.x.

Given the scope of breaking changes, this proposal will be implemented as a **major version release (v4.0)** rather than gradual migration:

| Aspect | Approach |
|--------|----------|
| **Version** | v3.x → v4.0 (MAJOR bump) |
| **Deprecation** | No deprecation cycle in v3.x |
| **Migration** | Documentation-driven (before/after examples) |
| **Configuration** | Remove `LAMB_DPATH_DICT_ENGINE` (no longer needed) |

**Rationale:**
- Changes are substantial and affect core behavior
- Gradual deprecation adds complexity for marginal benefit
- Clear documentation with before/after examples is more effective
- Users upgrading to v4.0 will have explicit migration guide

### G.2 Documentation Strategy

Documentation will include:

1. **Migration Guide** — Before/After comparison for each breaking change
2. **Version-Specific Docs** — Separate docs for v3.x and v4.0
3. **Configuration Changes** — Document removed settings (`LAMB_DPATH_DICT_ENGINE`)
4. **Code Examples** — Updated examples showing v4.0 behavior

### G.3 Implementation Checklist

- [ ] Create characterization tests for all `dpath_value` usage patterns
- [ ] Audit existing projects for breaking change impact (grep scripts)
- [ ] Implement unified engine with strict type conversion
- [ ] Update documentation (`docs/utils/dpath_value.md`)
- [ ] Create migration guide with before/after examples
- [ ] Remove `LAMB_DPATH_DICT_ENGINE` setting
- [ ] Remove `dpath` library from runtime dependencies
- [ ] Task for @breaking-guard: Compatibility audit for breaking changes
- [ ] Task for @technical-writer: Update API documentation for v4.0

---

## H. Success Metrics (v4.0 Release)

- [ ] Reduction of `lamb/utils/dpath.py` complexity (lines of code, cyclomatic complexity)
- [ ] Performance improvement ≥5x for common cases (benchmark results)
- [ ] All existing tests pass (except documented breaking changes)
- [ ] Zero loss of exported elements (45 elements from `lamb.utils.__all__`)
- [ ] Migration guide completed and reviewed (v3.x → v4.0)
- [ ] PyO3 research decision documented (adopt/reject with rationale)
- [ ] Documentation updated for v4.0 (separate from v3.x docs)

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Bool → int? | **Allow** (bool is subclass of int) | ✅ Approved |
| 2 | Decimal/Fraction → int? | **Allow if `value % 1 == 0`** | ✅ Approved |
| 3 | Error type for lossy? | **`InvalidParamValueError`** with details | ✅ Approved |
| 4 | Slash notation escape? | **`\/` for `/`, `\\` for `\`** (dict engine only, etree unchanged) | ✅ Approved |
| 5 | List indices support? | **Support** (explicit type: `"0"` vs `0`) | ✅ Approved |
| 6 | Auto-convert numeric strings? | **No** (explicit: `"0"` vs `0`) | ✅ Approved |
| 7 | Remove dpath library? | **Immediately** (move to optional if needed) | ✅ Approved |
| 8 | Release strategy? | **v4.0 MAJOR** (no deprecation cycle, docs-driven migration) | ✅ Approved |
| 9 | Benchmark threshold? | **≤5% overhead** for simple cases | ✅ Approved |
| 10 | Stress test? | **Yes** (10K+ req/sec ASGI) | ✅ Approved |
| 11 | Default semantics? | **Missing key ONLY** (based on 600+ call analysis) | ✅ Approved |
| 12 | Error messages? | **Enhanced** (value, type, reason, key_path) | ✅ Approved |
| 13 | PyO3 research? | **Include in AP-001** (Phase 1-3 plan) | ✅ Approved |
| 14 | PyO3 alternatives? | **No** (Rust only if adopted) | ✅ Approved |
| 15 | inf/nan for float? | **Transformer approach** (`transform_float_finite`) | ⏳ Implementation Decision |
| 16 | Lossy for other types? | **Full table** (final decision at implementation) | ⏳ Implementation Decision |
| 17 | Sized types? | **Transformers** (int8-64, uint8-64, float32/64) | ✅ Approved |
| 18 | Unsigned variants? | **Add** (uint8, uint16, uint32, uint64) | ✅ Approved |
| 19 | Float overflow? | **Add** (`transform_float32`, `transform_float64`) | ✅ Approved |
| 20 | nan → None semantics? | **Do not add** (use transformers if needed) | ✅ Approved |
| 21 | Default for transform errors? | **TBD** (business logic fallback vs data quality) | ⏳ Implementation Decision |
| 22 | inf/nan default behavior? | **TBD** (pass-through vs reject) | ⏳ Implementation Decision |
| 23 | Dot notation support? | **Rejected** (legitimate JSON key, do not parse) | ✅ Approved |
| 24 | Function renaming (`dpath_value` → `???`)? | **TBD** (see Section F.5 for candidates) | ⏳ Pending Stakeholder Discussion |

---

## J. Related Tasks

- [ ] Create characterization tests for all `dpath_value` usage patterns
- [ ] Audit existing projects for breaking change impact (grep scripts)
- [ ] Update documentation (`docs/utils/dpath_value.md`)
- [ ] Create migration guide with examples
- [ ] **Task for stakeholders:** Function renaming discussion (Section F.5 — `dpath_value` → `???`)
- [ ] Task for @developer: Feasibility review of unified engine architecture
- [ ] Task for @test-engineer: Benchmark plan and stress test implementation
- [ ] Task for @breaking-guard: Compatibility audit for breaking changes
- [ ] Task for @technical-writer: Update API documentation after implementation

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
November 26, 2026

### K.3 Last Updated
December 07, 2026 — Added Decision #24: Function renaming (`dpath_value` → `???`)

---

## Appendix A: Usage Statistics (Production Data)

### A.1 Project A — Messenger (200+ calls)
- Settings/Environment: ~40%
- Request Body Required: ~25%
- Request Body Optional: ~20%
- Query Params: ~10%
- Nested Paths: ~5%

### A.2 Project B — Tables (200+ calls)
- Settings/Environment: ~35%
- Request Body Required: ~30%
- Request Body Optional: ~25%
- Query Params: ~8%
- Nested Paths: ~2%

### A.3 Project C — Special (200+ calls)
- Settings/Environment: ~45%
- Request Body Required: ~20%
- Request Body Optional: ~20%
- Query Params: ~12%
- Nested Paths: ~3%

### Aggregate (600+ calls)
| Pattern | Count | % |
|---------|-------|---|
| Required (no default) | 230 | 38% |
| Optional (with default) | 370 | 62% |
| With transform | 410 | 68% |
| With allow_none | 35 | 6% |

---

## Appendix B: Example Migration Scenarios (v3.x → v4.0)

> These examples show the behavioral changes between **lamb v3.x** (current) and **lamb v4.0** (proposed).

### B.1 Scenario 1: Type Conversion Error (Now Raises)

**Before:**
```python
# Silently masked
age = dpath_value(body, "age", int, default=0)  # age="abc" → 0
```

**After:**
```python
# Now raises (data quality)
age = dpath_value(body, "age", int, default=0)  # age="abc" → InvalidParamTypeError

# Fix: Explicit validation
try:
    age = dpath_value(body, "age", int, default=0)
except InvalidParamTypeError:
    age = 0  # Or handle error appropriately
```

### B.2 Scenario 2: Float to Int (Lossy Now Rejected)

**Before:**
```python
# Silent truncation
count = dpath_value(data, "count", int)  # count=1.99 → 1
```

**After:**
```python
# Now raises (data loss detected)
count = dpath_value(data, "count", int)  # count=1.99 → InvalidParamValueError

# Fix: Use float or explicit rounding
count = dpath_value(data, "count", float)  # → 1.99
# Or
count = int(dpath_value(data, "count", float))  # Explicit truncation
```

### B.3 Scenario 3: Key with "/" Character (Escape Required)

**Context:** Your data has a key that literally contains "/" character.

**Before:**
```python
# Key with "/" character (treated as single key)
data = {"feature/flag": "enabled"}
value = dpath_value(data, "feature/flag")  # → "enabled" ✅
```

**After:**
```python
# Slash notation parses "/" as separator
data = {"feature/flag": "enabled"}
value = dpath_value(data, "feature/flag")  # → ❌ InvalidBodyStructureError
# Looks for: data["feature"]["flag"] (nested access)

# Fix: Escape slash or use list format
value = dpath_value(data, "feature\\/flag")  # → "enabled" ✅ (escaped)
value = dpath_value(data, ["feature/flag"])  # → "enabled" ✅ (list format)
```

### B.4 Scenario 4: Dot Notation (NOT Supported)

**Context:** Using dpath library's dot notation for nested access.

**Decision #23:** Dot notation is **NOT supported** (not deprecated, not warned). Treated as literal key.

**Before (dpath library):**
```python
# dpath library dot notation for nested access
data = {"user": {"profile": {"name": "Alice"}}}
value = dpath_value(data, "user.profile.name")  # → "Alice" ✅ (nested access)
```

**After (unified engine):**
```python
# Dot notation treated as literal key (NOT nested access)
data = {"user": {"profile": {"name": "Alice"}}}
value = dpath_value(data, "user.profile.name")  # → ❌ InvalidBodyStructureError
# Looks for: data["user.profile.name"] (single key with dots)

# Fix: Use slash notation or list format (required)
value = dpath_value(data, "user/profile/name")  # → "Alice" ✅ (slash notation)
value = dpath_value(data, ["user", "profile", "name"])  # → "Alice" ✅ (list format)
```

**Rationale:** `"user.profile.name"` is a legitimate JSON key. Automatic parsing creates ambiguity.

**Migration Script:**
```bash
# Automated migration (future tool)
python -m lamb.utils.migrate_dpath --project=path/to/code --fix
# Replaces: "a.b.c" → "a/b/c" or ["a", "b", "c"]
```

---

## Appendix C: Transformer Examples

### C.1 Sized Integer Validation

```python
from lamb.utils.transformers import (
    transform_int8,
    transform_int16,
    transform_int32,
    transform_int64,
    transform_uint8,
    transform_uint16,
    transform_uint32,
    transform_uint64,
)

# Port number (0-65535)
port = dpath_value(config, "port", int, transform=transform_uint16)

# Age (0-255)
age = dpath_value(form, "age", int, transform=transform_uint8)

# Database ID (32-bit)
user_id = dpath_value(request, "user_id", int, transform=transform_int32)

# Snowflake ID (64-bit)
tweet_id = dpath_value(api_response, "id", int, transform=transform_int64)
```

### C.2 Float Range Validation

```python
from lamb.utils.transformers import transform_float32, transform_float_finite

# Sensor reading (32-bit float range)
reading = dpath_value(sensor_data, "value", float, transform=transform_float32)

# Price (reject inf/nan)
price = dpath_value(order, "price", float, transform=transform_float_finite)

# Combined validation
positive_price = dpath_value(
    order, "price", float, transform=lambda v, k=None: transform_float_finite(transform_float32(v, k), k)
)
```

### C.3 Custom Validation

```python
from lamb.utils import dpath_value, exc


def validate_percentage(value, key=None):
    """Validate value is 0-100"""
    if not isinstance(value, (int, float)):
        raise exc.InvalidParamTypeError(f"Expected number for {key}", error_details={"key": key, "value": value})
    if value < 0 or value > 100:
        raise exc.InvalidParamValueError(
            f"Percentage must be 0-100, got {value}", error_details={"key": key, "value": value, "range": (0, 100)}
        )
    return value


# Usage
discount = dpath_value(order, "discount", float, transform=validate_percentage)
```
