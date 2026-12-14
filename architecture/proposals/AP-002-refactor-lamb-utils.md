# AP-002: Refactor lamb/utils Module

> **Target Version: v3.x** — This proposal is backward-compatible and will be released as part of **lamb v3.x** (MINOR/PATCH release).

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
- [Appendix A: Module Structure](#appendix-a-module-structure)
- [Appendix B: Function Mapping](#appendix-b-function-mapping)
- [Appendix C: Usage Analysis](#appendix-c-usage-analysis)
- [Appendix D: Inspector Classes Design](#appendix-d-inspector-classes-design)

---

## A. Status & Annotation

### A.1 Status
**In Review** — All decision points confirmed, awaiting stakeholder review before implementation.

### A.2 Target Version
**lamb v3.x** (MINOR release) — This proposal maintains backward compatibility via `__init__.py` re-exports.

**Rationale for v3.x (not v4.0):**
- **No breaking changes to public API** — All 45 exported elements remain importable from `lamb.utils`
- **New module structure is internal** — Refactoring affects file layout, not public interface
- **Backward-compatible re-exports** — `lamb/utils/__init__.py` preserves existing imports
- **Deprecation warnings only** — Legacy functions in `deprecated.py` emit warnings, don't break
- **Per semantic versioning:** MINOR for new features (improved maintainability) without breaking changes

### A.3 Annotation
Proposal to refactor the large `lamb/utils/__init__.py` file (1201 lines, 45 exported elements) by splitting it into logically related modules while maintaining backward compatibility through re-exports.

---

## B. Problem

The file `lamb/utils/__init__.py` has become too large and heterogeneous:

1. **Size Issues** — 1201 lines of code, 45 exported elements
   - Difficult to navigate and understand
   - Hard to locate specific functions
   - IDE support degraded (slow autocomplete)

2. **Mixed Responsibilities** — Single file contains:
   - Request/response utilities (`parse_body_as_json`, `response_paginated`)
   - Async operations (`async_download_images`, `async_request_urls`)
   - DateTime helpers (`datetime_begin`, `datetime_end`, `tz_now`)
   - SQLAlchemy utilities (`get_columns`, `get_primary_keys`, `response_sorted`)
   - Image processing (`image_convert_to_rgb`, `image_decode_base64`)
   - Constants (`CONTENT_ENCODING_*`, `TZ_*`)
   - Django error views (`bad_request`, `page_not_found`, `server_error`)
   - And more...

3. **Testing Difficulty** — Large file with mixed concerns:
   - Hard to write focused tests
   - Import overhead for testing individual functions
   - Cycle imports risk (e.g., `lamb.utils.filters` imported inside functions)

4. **Code References:**
   - `lamb/utils/__init__.py:1-1201` — Main file (1201 lines)
   - `lamb/utils/__init__.py:78-124` — `__all__` with 45 elements
   - `lamb/utils/__init__.py:67-74` — Imports from `lamb.utils.core`

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- **Preservation of all public interfaces** per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (zero breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests for all 45 exported elements before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`
- Backward compatibility: `lamb/utils/__init__.py` must continue to work as entry point
- **Dependency constraints:** `core.py` must remain free of cross-dependencies (only system + pyproject libraries)
- **Structure flexibility:** Module structure may be adjusted during implementation if certain modules grow too large (>500 lines)

---

## D. Solution Overview

Split `lamb/utils/__init__.py` into logically related modules while maintaining backward compatibility through re-exports.

### D.1 Module Structure

Final module structure (6 core modules + supporting):

1. **`lamb/utils/constants.py`** — Constants (`CONTENT_ENCODING_*`, `TZ_*`)
2. **`lamb/utils/hints.py`** — Type hints (`LambRequest`, `PaginationResult`)
3. **`lamb/utils/http.py`** — HTTP utilities (request/response + Django error views)
4. **`lamb/utils/common.py`** — General utilities (datetime, helpers)
5. **`lamb/utils/orm_utils.py`** — ORM utilities (pagination, sorting, filtering)
6. **`lamb/utils/deprecated.py`** — Legacy functions (7 dead + ORM reflection)
7. **`lamb/utils/_internal.py`** — Library-internal functions
8. **`lamb/utils/core.py`** — Core utilities (no `lamb.*` dependencies)

Plus existing modules: `dpath.py`, `filters.py`, `transformers.py`, `validators.py`

### D.2 Additional Modules

**`lamb/contrib/image/__init__.py`** (flat structure):
- Image utilities (PIL optional in v4.0)
- 3 functions: `is_svg`, `convert_to_rgb`, `decode_base64_image`

**`lamb/db/reflect.py`** (expanded):
- Inspector classes: `SQLAlchemyInspector`, `CassandraInspector`
- Class methods: `get_columns()`, `get_primary_keys()`
- Factory function: `get_inspector()`

**`lamb/rest/_utils.py`** (new):
- REST-specific utilities
- 2 functions: `get_request_body_encoding`, `get_request_accept_encoding`

### D.3 Backward Compatibility Strategy

Maintain `lamb/utils/__init__.py` as entry point:

```python
# lamb/utils/__init__.py (after refactor)
from .constants import CONTENT_ENCODING_JSON, CONTENT_ENCODING_XML, ...
from .hints import LambRequest, PaginationResult
from .http import parse_body_as_json, bad_request, page_not_found, ...
from .common import datetime_begin, datetime_end, tz_now, ...
from .orm_utils import response_paginated, response_sorted, ...
from .deprecated import get_columns, get_primary_keys, ...
from ._internal import inject_app_defaults, inject_date_format

__all__ = [
    # Same 45 elements as before
]
```

**Key points:**
- All 45 elements remain importable from `lamb.utils`
- No changes required in existing projects
- Deprecation warnings for 7 dead functions + ORM reflection

### D.4 Characterization Tests

Before refactoring, create comprehensive tests:

```python
# tests/unit/utils/test_characterization.py
class TestLambUtilsCharacterization:
    """Characterization tests for all 45 exported elements."""

    def test_parse_body_as_json(self): ...
    def test_response_paginated(self): ...

    # ... all 45 elements
```

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Improved Readability** | Smaller, focused modules (100-300 lines each) |
| **Faster Navigation** | Clear module names indicate function purpose |
| **Simplified Testing** | Test individual modules independently |
| **Better IDE Support** | Faster autocomplete, better type inference |
| **Import Optimization** | Users can import only what they need |
| **Reduced Cycle Imports** | Clearer dependency graph |
| **Easier Maintenance** | Isolated changes within modules |
| **Dead Code Identification** | 7 unused functions marked for removal |
| **Logical Separation** | ORM utilities separate from HTTP utilities |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Temporary Code Duplication** | Re-exports in `__init__.py` during transition |
| **Import Updates Required** | Gradual migration with deprecation warnings |
| **Refactoring Risk** | Characterization tests catch regressions |
| **Module Discovery** | Clear naming convention and documentation |
| **Structure May Change** | Revisable during implementation if needed |

---

## F. Decisions Required

This section contains all decisions requiring stakeholder approval before implementation.

**For proposals with open decisions:** Use the format below with options and recommendations.

**For proposals with approved decisions:** List each decision with its final outcome.

All 10 decision points have been reviewed and approved:

### F.1 Module Structure Granularity

**Decision #1:** How granular should the module structure be?

**Decision:** **6 modules** (conservative, revisable during implementation)

### F.2 ORM Utilities + Cassandra

**Decision #2:** Where should ORM utilities and Cassandra support be located?

**Decision:** **Inspector classes in `db/reflect.py`**, old API → `deprecated.py`

### F.3 Internal-only Functions

**Decision #3:** Where should internal-only functions be placed?

**Decision:** **`_internal.py`** + **`lamb/rest/_utils.py`**

### F.4 Image Utilities + Pillow

**Decision #4:** Where should image utilities be located?

**Decision:** **`lamb/contrib/image/__init__.py`** (flat structure) + optional dependency (v4.0)

### F.5 Legacy Functions (Dead Code)

**Decision #5:** What to do with 7 functions that have zero usage?

**Decision:** **`deprecated.py`** (7 functions + ORM reflection wrappers)

### F.6 core.py Dependencies

**Decision #6:** What dependencies should `core.py` be allowed to have?

**Decision:** **No `lamb.*` imports** (existing design principle)

### F.7 Module Naming: classes.py

**Decision #7:** What should `classes.py` be renamed to?

**Decision:** **`hints.py`** (type hints only)

### F.8 Module Naming: utils.py

**Decision #8:** What should the merged `utils.py` be named?

**Decision:** **`common.py`** (avoid `utils/utils.py`)

### F.9 ORM Helpers Module

**Decision #9:** Should ORM helpers be in a separate module?

**Decision:** **`orm_utils.py`** (sorting/parsing/pagination)

### F.10 Merge default_views.py

**Decision #10:** Should `default_views.py` be merged?

**Decision:** **Into `http.py`** (Django error views)

---

## G. Implementation & Release Strategy

### G.1 Release Strategy: v3.x Backward-Compatible

> **This is a v3.x proposal** — All changes maintain backward compatibility. No breaking changes to public API.

| Aspect | Approach |
|--------|----------|
| **Version** | v3.x (MINOR/PATCH) |
| **Deprecation** | Deprecation warnings in `deprecated.py` |
| **Migration** | Documentation-driven (encourage new imports) |
| **Compatibility** | 100% backward compatible via `__init__.py` re-exports |

**Rationale:**
- Improves maintainability without breaking existing code
- Can be released independently of AP-001 (v4.0)
- Users can migrate at their own pace

### G.2 Documentation Strategy

Documentation will include:

1. **Module Structure Guide** — Overview of new modules
2. **Import Migration Examples** — Before/After for common patterns
3. **Deprecation Notes** — For 7 legacy functions + ORM reflection
4. **API Reference** — Updated for each module
5. **Dependency Graph** — Module interdependencies

### G.3 Implementation Checklist

- [ ] Create characterization tests for all 45 exported elements
- [ ] Audit function usage in existing projects (grep scripts)
- [ ] Create new module structure (6 core modules)
- [ ] Move functions to respective modules
- [ ] Set up re-exports in `__init__.py`
- [ ] Verify all tests pass (zero regressions)
- [ ] Update documentation (`docs/utils/`)
- [ ] Task for @breaking-guard: Verify zero breaking changes
- [ ] Task for @technical-writer: Update API documentation

---

## H. Success Metrics

- [ ] `lamb/utils/__init__.py` size reduced by ≥70% (1201 → ~250 lines)
- [ ] 6 core modules created (constants, hints, http, common, orm_utils, deprecated)
- [ ] All 45 exported elements remain importable from `lamb.utils`
- [ ] All existing tests pass (zero regressions)
- [ ] Characterization tests cover 100% of exported elements
- [ ] 7 dead functions moved to `deprecated.py` with warnings
- [ ] ORM reflection moved to `db/reflect.py` inspector classes
- [ ] Documentation updated with module structure guide

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Module structure granularity? | **6 modules** (conservative, revisable) | ✅ **Approved** |
| 2 | ORM utilities + Cassandra? | **Inspector classes in `db/reflect.py`** | ✅ **Confirmed** |
| 3 | Internal-only functions? | **`_internal.py`** + **`lamb/rest/_utils.py`** | ✅ **Approved** |
| 4 | Image utilities + Pillow? | **`lamb/contrib/image/__init__.py`** (flat) | ✅ **Confirmed** |
| 5 | Legacy functions (dead code)? | **`deprecated.py`** (7 + ORM) | ✅ **Confirmed** |
| 6 | core.py dependencies? | **No `lamb.*` imports** | ✅ **Confirmed** |
| 7 | `classes.py` → ? | **`hints.py`** | ✅ **Approved** |
| 8 | `utils.py` → ? | **`common.py`** | ✅ **Approved** |
| 9 | ORM helpers module? | **`orm_utils.py`** | ✅ **Approved** |
| 10 | Merge `default_views.py`? | **Into `http.py`** | ✅ **Approved** |

---

## J. Related Tasks

- [ ] Create characterization tests for all 45 functions
- [ ] Audit function usage in existing projects
- [ ] Update documentation (`docs/utils/`)
- [ ] Create module structure guide
- [ ] Task for @developer: Review module structure proposal
- [ ] Task for @test-engineer: Characterization test coverage
- [ ] Task for @breaking-guard: Verify zero breaking changes
- [ ] Task for @technical-writer: Update API documentation
- [ ] **Deferred to Implementation Phase:**
  - [ ] Confirm 7 dead functions can be removed (user feedback)
  - [ ] Implement inspector classes in `db/reflect.py`
  - [ ] Verify module sizes during implementation (adjust if >500 lines)

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
November 29, 2026

### K.3 Last Updated
November 30, 2026

---

## Appendix A: Module Structure (Detailed)

### A.1 Final Module Layout

```
lamb/utils/
├── __init__.py          # Entry point with re-exports (~250 lines)
├── constants.py         # 5 constants (~20 lines)
├── hints.py             # LambRequest, PaginationResult (~100 lines)
├── http.py              # HTTP utilities + default views (~250 lines)
├── common.py            # General utilities + datetime (~300 lines)
├── orm_utils.py         # ORM utilities (~250 lines)
├── deprecated.py        # 7 dead + ORM reflection (~200 lines)
├── _internal.py         # Library-internal functions (~50 lines)
├── core.py              # Core utilities (no lamb.* deps) (~200 lines)
├── dpath.py             # Existing (AP-001 refactor)
├── filters.py           # Existing (keep)
├── transformers.py      # Existing (keep)
└── validators.py        # Existing (keep)

lamb/contrib/image/
└── __init__.py          # Image utilities (PIL optional) (~100 lines)

lamb/db/
├── reflect.py           # Inspector classes (expanded) (~300 lines)
├── config.py            # Existing
├── session.py           # Existing
└── [existing]

lamb/rest/
├── __init__.py
├── rest_view.py
└── _utils.py            # REST-specific utilities (~50 lines)
```

### A.2 Module Responsibilities

| Module | Size (est.) | Responsibilities | Dependencies |
|--------|-------------|------------------|--------------|
| `constants.py` | ~20 lines | Content encoding, timezone constants | None |
| `hints.py` | ~100 lines | Type hints (LambRequest, PaginationResult) | `typing`, `django.http` |
| `http.py` | ~250 lines | Request/response utilities + Django error views | `django.http`, `dpath`, `transformers` |
| `common.py` | ~300 lines | General utilities + datetime helpers | `django.utils`, `dpath`, `core` |
| `orm_utils.py` | ~250 lines | ORM pagination, sorting, filtering | `sqlalchemy`, `dpath`, `transformers` |
| `deprecated.py` | ~200 lines | 7 dead functions + ORM reflection wrappers | Various |
| `_internal.py` | ~50 lines | Library-internal functions (`inject_*`) | `dpath` |
| `core.py` | ~200 lines | Core utilities | **System + pyproject only** |
| `__init__.py` | ~250 lines | Re-exports only | All modules above |
| `contrib/image/__init__.py` | ~100 lines | Image utilities | `PIL` (optional v4.0) |
| `db/reflect.py` | ~300 lines | Inspector classes | `sqlalchemy` |
| `rest/_utils.py` | ~50 lines | REST-specific utilities | `django.http` |

### A.3 Function Distribution

#### **constants.py** (5 elements)
- `CONTENT_ENCODING_JSON`
- `CONTENT_ENCODING_XML`
- `CONTENT_ENCODING_MULTIPART`
- `TZ_MSK`
- `TZ_UTC`

#### **hints.py** (2 elements)
- `LambRequest` (class)
- `PaginationResult` (TypedDict)

#### **http.py** (8 elements)
- `parse_body_as_json`
- `get_current_request`
- `get_request_body_encoding` → `lamb/rest/_utils.py`
- `get_request_accept_encoding` → `lamb/rest/_utils.py`
- `bad_request` (from `default_views.py`)
- `page_not_found` (from `default_views.py`)
- `server_error` (from `default_views.py`)

#### **common.py** (12 elements)
- `datetime_begin`, `datetime_end`, `tz_now`
- `compact`, `random_string`, `list_chunks`
- `get_settings_value`, `humanize_bytes`
- `get_file_mime_type`, `get_current_request`
- `import_by_name`, `masked_dict`, `masked_url`

#### **orm_utils.py** (6 elements)
- `response_paginated`, `a_response_paginated`
- `response_sorted`, `response_filtered`
- `_response_pagination_params` (private)
- `_sorting_parse_descriptor*` (private)

#### **deprecated.py** (9 elements)
- `async_download_images`, `async_download_resources`, `async_request_urls`
- `bank_card_type_parse`, `check_device_info_versions_above`
- `timed_lru_cache`, `timed_lru_cache_clear`
- `get_columns`, `get_primary_keys` (ORM reflection wrappers)

#### **_internal.py** (2 elements)
- `inject_app_defaults`
- `inject_date_format`

---

## Appendix B: Function Mapping

### B.1 Current `__all__` (45 elements)

| Element | Current Line | Proposed Module | Usage |
|---------|-------------|-----------------|-------|
| `CONTENT_ENCODING_JSON` | 682 | `constants.py` | Low |
| `CONTENT_ENCODING_XML` | 683 | `constants.py` | Low |
| `CONTENT_ENCODING_MULTIPART` | 684 | `constants.py` | Low |
| `TZ_MSK` | 1196 | `constants.py` | Medium |
| `TZ_UTC` | 1197 | `constants.py` | Medium |
| `DeprecationClassHelper` | 64 | `core.py` | Low |
| `DeprecationClassMixin` | 64 | `core.py` | Low |
| `LambRequest` | 130 | `hints.py` | High |
| `PaginationResult` | 200 | `hints.py` | Low |
| `a_response_paginated` | 295 | `orm_utils.py` | **Very High** |
| `async_download_images` | 1058 | `deprecated.py` | **Zero** ⚠️ |
| `async_download_resources` | 1047 | `deprecated.py` | **Zero** ⚠️ |
| `async_request_urls` | 1030 | `deprecated.py` | **Zero** ⚠️ |
| `bad_request` | 29 | `http.py` | Medium |
| `bank_card_type_parse` | 921 | `deprecated.py` | **Zero** ⚠️ |
| `check_device_info_versions_above` | 854 | `deprecated.py` | **Zero** ⚠️ |
| `compact` | 67 (core) | `common.py` | High |
| `datetime_begin` | 751 | `common.py` | High |
| `datetime_end` | 734 | `common.py` | High |
| `dpath_value` | 76 | `dpath.py` | **Very High** |
| `file_is_svg` | 1139 | `contrib/image` | Medium |
| `get_columns` | 1085 | `deprecated.py` (wrapper) | Low |
| `get_current_request` | 730 | `http.py` | Medium |
| `get_file_mime_type` | 1159 | `common.py` | Medium |
| `get_primary_keys` | 1117 | `deprecated.py` (wrapper) | Low |
| `get_request_accept_encoding` | 725 | `rest/_utils.py` | Low |
| `get_request_body_encoding` | 720 | `rest/_utils.py` | Low |
| `get_settings_value` | 770 | `common.py` | Medium |
| `humanize_bytes` | 902 | `common.py` | Low |
| `image_convert_to_rgb` | 1128 | `contrib/image` | Medium |
| `image_decode_base64` | 1148 | `contrib/image` | Medium |
| `import_by_name` | 67 (core) | `common.py` | Low |
| `inject_app_defaults` | 820 | `_internal.py` | Internal |
| `inject_date_format` | 841 | `_internal.py` | Internal |
| `list_chunks` | 67 (core) | `common.py` | Low |
| `masked_dict` | 67 (core) | `common.py` | Low |
| `masked_url` | 67 (core) | `common.py` | Medium |
| `page_not_found` | 15 | `http.py` | Medium |
| `parse_body_as_json` | 162 | `http.py` | Medium |
| `random_string` | 67 (core) | `common.py` | Medium |
| `response_filtered` | 649 | `orm_utils.py` | High |
| `response_paginated` | 347 | `orm_utils.py` | High |
| `response_sorted` | 577 | `orm_utils.py` | High |
| `server_error` | 22 | `http.py` | Medium |
| `timed_lru_cache` | 948 | `deprecated.py` | **Zero** ⚠️ |
| `timed_lru_cache_clear` | 975 | `deprecated.py` | **Zero** ⚠️ |
| `tz_now` | 1200 | `common.py` | **Very High** |

> **Note:** Functions marked with ⚠️ have zero usage and are candidates for `deprecated.py`.

---

## Appendix C: Usage Analysis (Production Data)

### C.1 Projects Analyzed

| Project | Files | Domain | dpath_value | tz_now | response_* |
|---------|-------|--------|-------------|--------|------------|
| **Project A (Messenger)** | 50+ | Chat/Messaging | 30+ | 20+ | 25+ |
| **Project B (Tables)** | 42+ | Database/Tables | 25+ | 10+ | 20+ |
| **Project C (Special)** | 50+ | Special/Other | 30+ | 15+ | 10+ |
| **Total** | 142+ | Mixed | **85+** | **45+** | **55+** |

### C.2 Function Usage Categories

#### **Very High Usage (40+ files):**
- `dpath_value` — 85+ files (core utility)
- `tz_now` — 45+ files (datetime)

#### **High Usage (20+ files):**
- `a_response_paginated` — 25+ files (async pagination)
- `compact` — 20+ files (core utility)
- `response_filtered` — 17+ files (query filtering)
- `response_sorted` — 17+ files (query sorting)

#### **Medium Usage (5-15 files):**
- `LambRequest` — 15+ files (type hints)
- `get_file_mime_type` — 9+ files (file uploads)
- `get_current_request` — 6+ files (request context)
- `TZ_MSK` / `TZ_UTC` — 9+ files (constants)
- `random_string` — 4+ files (security)
- `masked_url` — 4+ files (logging)

#### **Low Usage (1-5 files):**
- `humanize_bytes` — 3+ files (display)
- `PaginationResult` — 3+ files (type hints)
- `parse_body_as_json` — 1+ files (request parsing)
- `get_columns` — 5 files (Project B tests only)

#### **Zero Usage (0 files) — Candidates for `deprecated.py`:**
- `async_download_images` — 0 files
- `async_download_resources` — 0 files
- `async_request_urls` — 0 files
- `bank_card_type_parse` — 0 files
- `check_device_info_versions_above` — 0 files
- `timed_lru_cache` — 0 files
- `timed_lru_cache_clear` — 0 files

**Total:** 7 functions with zero usage in 3 production projects.

### C.3 Special Cases

| Function | Usage | Notes |
|----------|-------|-------|
| `inject_app_defaults` | Internal | Called by `lamb/__init__.py:setup()` |
| `inject_date_format` | Internal | Called by `lamb/__init__.py:setup()` |
| `get_request_body_encoding` | Internal | Used in `lamb/rest/rest_view.py` |
| `get_request_accept_encoding` | Internal | Used in `lamb/rest/rest_view.py` |
| `file_is_svg`, `image_convert_to_rgb`, `image_decode_base64` | `lamb.contrib.image` | Used in image uploaders |
| `get_primary_keys` | `lamb.contrib.db_patterns` | Used in DB patterns |

---

## Appendix D: Inspector Classes Design

### D.1 SQLAlchemyInspector

```python
# lamb/db/reflect.py


class SQLAlchemyInspector:
    """SQLAlchemy-specific model inspection."""

    def __init__(self, model_class):
        self.model_class = model_class

    @classmethod
    def get_columns(cls, model_class):
        """Return all columns for SQLAlchemy model."""
        inspector = inspect(model_class if isclass(model_class) else model_class.__class__)
        return inspector.columns

    @classmethod
    def get_primary_keys(cls, model_class):
        """Return primary keys for SQLAlchemy model."""
        inspector = inspect(model_class if isclass(model_class) else model_class.__class__)
        return OrderedDict(((col.name, col) for col in inspector.primary_key))
```

### D.2 CassandraInspector

```python
# lamb/db/reflect.py


class CassandraInspector:
    """Cassandra/Scylla-specific model inspection."""

    def __init__(self, model_class):
        self.model_class = model_class

    @classmethod
    def get_columns(cls, model_class):
        """Return all columns for Cassandra model."""
        # Cassandra-specific implementation

    @classmethod
    def get_primary_keys(cls, model_class):
        """Return primary keys for Cassandra model."""
        # Cassandra-specific implementation
```

### D.3 Factory Function

```python
# lamb/db/reflect.py


def get_inspector(model_class, backend="sqlalchemy"):
    """Factory function to get appropriate inspector."""
    if backend == "cassandra":
        return CassandraInspector(model_class)
    return SQLAlchemyInspector(model_class)
```

### D.4 Deprecated Wrappers

```python
# lamb/utils/deprecated.py


def get_columns(mixed):
    """Deprecated: Use SQLAlchemyInspector.get_columns() instead."""
    warnings.warn(
        "get_columns() is deprecated. Use lamb.db.reflect.SQLAlchemyInspector.get_columns() instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    return SQLAlchemyInspector.get_columns(mixed)


def get_primary_keys(mixed):
    """Deprecated: Use SQLAlchemyInspector.get_primary_keys() instead."""
    warnings.warn(
        "get_primary_keys() is deprecated. Use lamb.db.reflect.SQLAlchemyInspector.get_primary_keys() instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    return SQLAlchemyInspector.get_primary_keys(mixed)
```
