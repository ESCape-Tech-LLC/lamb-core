# AP-005: Pydantic Model Support for dpath_value

> **Target Version: v4.0** — This proposal contains new functionality and will be released as part of **lamb v4.0** (MAJOR version bump from v3.x).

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
- [Appendix A: Pydantic Integration Patterns](#appendix-a-pydantic-integration-patterns)
- [Appendix B: req_type vs Transformer Comparison](#appendix-b-req_type-vs-transformer-comparison)
- [Appendix C: Migration Examples](#appendix-c-migration-examples)

---

## A. Status & Annotation

### A.1 Status
**Draft** — Initial proposal for brainstorming and stakeholder review

### A.2 Target Version
**lamb v4.0** (MAJOR release) — This proposal introduces optional Pydantic integration for `dpath_value`. While designed to be backward-compatible (opt-in), it adds a new optional dependency and requires careful integration with existing type conversion logic.

**Rationale for v4.0 (not v3.x):**
- **New optional dependency** — `pydantic>=2.0` added to `optional-dependencies.pydantic`
- **New functionality** — Pydantic model support in `dpath_value()` (via `req_type` or `transform` parameter)
- **New behavior** — Empty `key_path` (`None`, `""`, `[]`) now validates entire body (previously undefined)
- **New error handling** — Pydantic `ValidationError` wrapped in `InvalidParamValueError` with `error_details`
- **Per semantic versioning:** MAJOR for new optional dependency and new `dpath_value` behavior (even though existing calls unchanged)

### A.3 Annotation
Proposal to add Pydantic model support to `dpath_value()` for structured data validation and parsing. This enables users to extract and validate nested data structures using Pydantic models, either for the entire request body (empty `key_path`) or for nested fields (specific `key_path`). Two integration approaches are considered: (1) Pydantic as `req_type` parameter, or (2) Pydantic as transformer function.

**Pydantic v2 only:** This proposal targets Pydantic v2.x exclusively (v1 is EOL since April 2024). Uses v2 API (`model_validate()`, `model_dump()`).

**Pydantic as optional dependency:** Moved to `optional-dependencies.pydantic`. Import check at module level (not per-call). Raises `ProgrammingError` if Pydantic used but not installed (developer error, not runtime error).

**Independent implementation:** This proposal is **independent of AP-004**. Can be implemented on current codebase without waiting for unified processing module. Integration with AP-004 (if/when implemented) is optional future enhancement.

---

## B. Problem

The current `dpath_value()` function lacks native support for structured data validation with Pydantic models:

1. **Manual Pydantic Integration**
   - Current pattern: Extract dict → manually parse with Pydantic
   - Example:
     ```python
     # Current (v3.x)
     data_dict = dpath_value(self.parsed_body, "user")
     user_model = UserModel.model_validate(data_dict)
     ```
   - Awkward for nested structures or multiple fields

2. **No Validation at Extraction Time**
   - `dpath_value()` extracts raw data (dict, list, primitives)
   - Validation happens separately (if at all)
   - Errors reported after extraction, not during

3. **Inconsistent Patterns Across Codebase**
   - Some developers use Pydantic, others use manual validation
   - No standard pattern for Pydantic + `dpath_value` integration
   - Code duplication in validation logic

4. **req_type Limitations**
   - `req_type` parameter only supports simple type conversion (`int`, `str`, `uuid.UUID`)
   - No support for complex model validation
   - Error messages don't include Pydantic validation details

5. **Missing Features**
   - No support for Pydantic's field validation (min_length, regex, etc.)
   - No support for nested model validation
   - No support for model serialization (model_dump, model_dump_json)

6. **Code References:**
   - `lamb/utils/dpath.py:35-160` — `dpath_value()` with `req_type` parameter
   - `lamb/utils/dpath.py:98-108` — `_type_convert()` function (simple type conversion only)
   - `lamb/rest/__init__.py` — REST views that could benefit from Pydantic integration

7. **Production Demand**
   - Pydantic is de facto standard for data validation in Python
   - 3 analyzed projects use Pydantic in 20+ locations each
   - Common pattern: `dpath_value()` → dict → `PydanticModel.model_validate()`

---

## C. Implementation Requirements

All changes must meet the following requirements:

- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (zero breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`
- **Optional dependency:** Pydantic must be optional (not in runtime dependencies)
- **Backward compatibility:** Existing `dpath_value` calls must work unchanged
- **Error handling:** Pydantic validation errors must be wrapped in `InvalidParamValueError`
- **Performance:** Zero overhead when Pydantic not used

---

## D. Solution Overview

Add Pydantic model support to `dpath_value()` with two integration approaches: (1) Pydantic as `req_type`, or (2) Pydantic as transformer function.

### D.1 Approach 1: Pydantic as req_type

#### D.1.1 API Design

```python
from lamb.utils import dpath_value
from pydantic import BaseModel


class UserModel(BaseModel):
    name: str
    age: int
    email: str | None = None


# Pydantic as req_type
user = dpath_value(self.parsed_body, "user", req_type=UserModel)
# Equivalent to:
# data = dpath_value(self.parsed_body, "user")
# user = UserModel.model_validate(data)
```

#### D.1.2 Implementation

```python
# lamb/utils/dpath.py (modified)
def dpath_value(
    dict_object: DictObject | None = None,
    key_path: KeyPath | None = None,
    req_type: Callable | None = None,
    allow_none: bool = False,
    transform: Callable | None = None,
    validate: Callable | None = None,  # From AP-004
    **kwargs,
):
    # ... existing extraction logic ...
    
    # Apply type conversion
    if req_type is not None:
        # Check if req_type is a Pydantic model
        if _is_pydantic_model(req_type):
            result = _pydantic_convert(result, req_type, key_path)
        else:
            result = _type_convert(result, req_type, key_path)
    
    # ... rest of logic ...
```

#### D.1.3 Pydantic Detection (Module-Level Check)

**Optional dependency:** Pydantic moved to `optional-dependencies.pydantic`. Import check at module level (not per-call):

```python
# lamb/utils/dpath.py (module-level)
try:
    from pydantic import BaseModel, ValidationError

    _PYDANTIC_AVAILABLE = True
except ImportError:
    _PYDANTIC_AVAILABLE = False
    BaseModel = None  # type: ignore
    ValidationError = None  # type: ignore


def _is_pydantic_model(cls) -> bool:
    """Check if cls is a Pydantic BaseModel."""
    if not _PYDANTIC_AVAILABLE:
        return False
    return isinstance(cls, type) and issubclass(cls, BaseModel)


def _pydantic_convert(value, model_class, key_path):
    """Convert value using Pydantic model validation."""
    if not _PYDANTIC_AVAILABLE:
        from lamb.exc import ProgrammingError

        raise ProgrammingError(
            f"Pydantic model used but pydantic not installed. "
            f"Install with: pip install 'lamb[pydantic]' "
            f"(model={model_class.__name__}, field={key_path})"
        )

    try:
        return model_class.model_validate(value)
    except ValidationError as e:
        # Wrap Pydantic error in lamb exception
        from lamb.exc import InvalidParamValueError

        raise InvalidParamValueError(
            f"Validation failed for field '{key_path}'",
            error_details={"key_path": key_path, "model": model_class.__name__, "errors": e.errors()},
        ) from e
```

**Rationale:**
- Module-level check: zero overhead per call
- `ProgrammingError`: developer error (forgot to install optional dependency)
- Clear error message with install instructions

### D.2 Approach 2: Pydantic as Transformer

#### D.2.1 API Design

```python
from lamb.utils import dpath_value
from lamb.utils.processing import to_pydantic  # NEW transformer
from pydantic import BaseModel


class UserModel(BaseModel):
    name: str
    age: int


# Pydantic as transformer
user = dpath_value(self.parsed_body, "user", transform=to_pydantic(UserModel))
# Or with partial
from functools import partial

user = dpath_value(self.parsed_body, "user", transform=partial(to_pydantic, model=UserModel))
```

#### D.2.2 Implementation

```python
# lamb/utils/processing.py (NEW function)
def to_pydantic(value, model, key=None):
    """Convert value to Pydantic model.

    Args:
        value: Dict or model instance to convert
        model: Pydantic BaseModel class
        key: Optional key name for error messages

    Returns:
        Validated Pydantic model instance

    Raises:
        InvalidParamValueError: If validation fails
        InvalidParamTypeError: If value is not dict-like
    """
    # Use module-level _PYDANTIC_AVAILABLE (from D.1.3)
    if not _PYDANTIC_AVAILABLE:
        from lamb.exc import ProgrammingError

        raise ProgrammingError(
            f"Pydantic model used but pydantic not installed. "
            f"Install with: pip install 'lamb[pydantic]' "
            f"(model={model.__name__}, field={key or 'unknown'})"
        )

    # Already validated
    if isinstance(value, model):
        return value

    # Validate
    try:
        return model.model_validate(value)
    except ValidationError as e:
        from lamb.exc import InvalidParamValueError

        raise InvalidParamValueError(
            f"Validation failed for field '{key or 'unknown'}'",
            error_details={"key": key, "model": model.__name__, "errors": e.errors()},
        ) from e


# Factory function for convenience
def to_pydantic_model(model_class):
    """Factory for creating Pydantic transformers.

    Usage:
        user_transformer = to_pydantic_model(UserModel)
        user = dpath_value(data, "user", transform=user_transformer)
    """
    from functools import partial

    return partial(to_pydantic, model=model_class)
```

### D.3 Empty key_path Pattern (Full Body Validation)

#### D.3.1 Use Case

Validate entire request body as Pydantic model:

**Testing requirement:** Empty `key_path` behavior must be thoroughly tested:
- Verify `None`, `""`, `[]` all return entire `dict_object`
- Verify interaction with `req_type=PydanticModel`
- Verify error messages when validation fails
- Characterization tests required before implementation

```python
# Full body validation
class CreateOrderRequest(BaseModel):
    user_id: uuid.UUID
    items: list[OrderItem]
    total: float


# Approach 1: Empty key_path (None or "")
request_data = dpath_value(self.parsed_body, req_type=CreateOrderRequest)
# Or
request_data = dpath_value(self.parsed_body, "", req_type=CreateOrderRequest)

# Approach 2: Explicit body parameter
from lamb.utils import parse_body_as_pydantic

request_data = parse_body_as_pydantic(request, CreateOrderRequest)
```

#### D.3.2 Implementation

```python
# lamb/utils/dpath.py (modified)
def dpath_value(
    dict_object: DictObject | None = None,
    key_path: KeyPath | None = None,
    ...
):
    # Special case: empty key_path means "entire dict_object"
    if key_path is None or key_path == "" or key_path == []:
        result = dict_object
    else:
        # ... existing extraction logic ...
        result = _impl_dict(dict_object, key_path, **kwargs)
    
    # Apply type conversion (including Pydantic)
    if req_type is not None:
        if _is_pydantic_model(req_type):
            result = _pydantic_convert(result, req_type, key_path or "body")
        else:
            result = _type_convert(result, req_type, key_path)
    
    return result
```

### D.4 Nested Field Validation

#### D.4.1 Use Case

Validate nested fields with Pydantic models:

```python
class AddressModel(BaseModel):
    street: str
    city: str
    zip_code: str


class UserModel(BaseModel):
    name: str
    age: int
    address: AddressModel


# Nested validation
user = dpath_value(self.parsed_body, "user", req_type=UserModel)
# Extracts self.parsed_body["user"] and validates as UserModel
# Including nested AddressModel validation
```

#### D.4.2 Error Propagation

```python
# Pydantic error includes nested path
try:
    user = dpath_value(self.parsed_body, "user", req_type=UserModel)
except InvalidParamValueError as e:
    # e.error_details includes:
    # {
    #     "key_path": "user",
    #     "model": "UserModel",
    #     "errors": [
    #         {
    #             "loc": ["address", "zip_code"],
    #             "msg": "Field required",
    #             "type": "missing"
    #         }
    #     ]
    # }
```

### D.5 Optional Dependency Strategy

#### D.6.1 Lazy Import

```python
# lamb/utils/dpath.py
def _pydantic_convert(value, model_class, key_path):
    """Lazy import Pydantic only when needed."""
    try:
        from pydantic import BaseModel, ValidationError
    except ImportError:
        raise ImportError(
            f"Pydantic is required for req_type={model_class}. Install with: pip install pydantic"
        ) from None

    # ... rest of implementation ...
```

#### D.6.2 Dependency Specification

```toml
# pyproject.toml (modified)
[project]
dependencies = [
    # ... existing dependencies ...
    # Pydantic NOT in runtime dependencies (optional)
]

[project.optional-dependencies]
# ... existing optional dependencies ...
pydantic = [
    "pydantic>=2.0",
]

# Usage:
# pip install "lamb[pydantic]"
```

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Standard Integration** | Official pattern for Pydantic + `dpath_value` |
| **Validation at Extraction** | Errors caught during extraction, not after |
| **Nested Model Support** | Full Pydantic validation (including nested models) |
| **Better Error Messages** | Pydantic errors wrapped with context (key_path, model) |
| **Flexible API** | Two approaches (req_type or transformer) for different use cases |
| **Optional Dependency** | Zero overhead if Pydantic not used |
| **Backward Compatible** | Existing calls work unchanged |
| **Consistent Patterns** | Standard pattern across all projects |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Optional Dependency** | Users must install `pydantic` separately | Clear error messages with install instructions |
| **API Complexity** | Two approaches (req_type vs transformer) may confuse | Clear documentation with recommendations |
| **Performance Overhead** | Pydantic validation adds latency | Optional (only when used); Pydantic v2 is fast |
| **Error Wrapping** | Pydantic errors wrapped in lamb exceptions | Preserve original error in `__cause__` for debugging |

---

## F. Decisions Required

This section contains all open decisions requiring stakeholder approval before implementation.

### F.1 Integration Approach

**Decision #1:** Should Pydantic be integrated as `req_type` or transformer?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: req_type Only** | `dpath_value(data, "user", req_type=UserModel)` | Clean, type-like API | Overloads `req_type` semantics |
| **B: Transformer Only** | `dpath_value(data, "user", transform=to_pydantic(UserModel))` | Consistent with AP-004 | More verbose |
| **C: Both** | Support both patterns | Maximum flexibility | API complexity, code duplication |

**Recommendation:** **Option C** — Support both patterns. `req_type` for simple cases, transformer for advanced pipelines (transform + validate + Pydantic).

### F.2 Empty key_path Semantics

**Decision #2:** Should empty `key_path` validate entire body?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Support Empty** | `dpath_value(body, req_type=Model)` validates entire body | Convenient for full-body validation | Ambiguous (None vs "" vs []) |
| **B: Require Explicit** | `dpath_value(body, None, req_type=Model)` or separate function | Clear semantics | More verbose |
| **C: Separate Function** | `parse_body_as_pydantic(request, Model)` | Dedicated API | Another function to learn |

**Recommendation:** **Option A** — Support empty `key_path` (None, "", or []) for full-body validation. Document clearly with examples.

### F.3 Error Handling

**Decision #3:** How should Pydantic validation errors be reported?

| Option | Approach | Pros | Cons |
|--------|----------|------|------|
| **A: Wrap in InvalidParamValueError** | Include errors in `error_details` | Consistent with lamb exceptions | Loses Pydantic error type |
| **B: Re-raise Pydantic ValidationError** | Preserve original error | Full Pydantic error info | Inconsistent with lamb patterns |
| **C: Custom Exception** | `PydanticValidationError` | Clear origin | Another exception type |

**Recommendation:** **Option A** — Wrap in `InvalidParamValueError` with `error_details` including Pydantic errors. Preserve original in `__cause__`.

### F.4 Pydantic Version Support

**Decision #4:** Which Pydantic version(s) to support?

| Option | Version | Pros | Cons |
|--------|---------|------|------|
| **A: Pydantic v2 Only** | `pydantic>=2.0` | Modern API, better performance | Breaks v1 users |
| **B: v1 + v2 Support** | Detect and adapt | Backward compatible | Code complexity |
| **C: v1 Only** | `pydantic>=1.10` | Legacy support | Deprecated API |

**Recommendation:** **Option A** — Pydantic v2 only. v1 is EOL (April 2024). Clear error message for v1 users to upgrade.

---

## G. Implementation & Release Strategy

### G.1 Release Strategy: v4.0 Additive Feature

> **This is a v4.0 proposal** — Pydantic support is additive (no breaking changes).

| Aspect | Approach |
|--------|----------|
| **Version** | v4.0 (MAJOR bump, but Pydantic is optional) |
| **Deprecation** | None (additive feature) |
| **Migration** | Documentation for opt-in usage |
| **Compatibility** | 100% backward compatible (existing calls unchanged) |

**Rationale:**
- Pydantic support is opt-in (no breaking changes)
- Can be released in v4.0 alongside AP-003, AP-004
- Users without Pydantic can still use framework

### G.2 Documentation Strategy

Documentation will include:

1. **Pydantic Integration Guide** — Installation, usage patterns, examples
2. **API Reference** — Updated for `dpath_value` with Pydantic support
3. **Migration Examples** — Before/After for common patterns
4. **Error Handling** — How to handle Pydantic validation errors
5. **Nested Models** — Examples with nested Pydantic models

### G.3 Implementation Checklist

- [ ] **Phase 1: Pydantic Detection**
  - [ ] Implement `_is_pydantic_model()` helper
  - [ ] Implement `_pydantic_convert()` function
  - [ ] Add lazy import logic (optional dependency)

- [ ] **Phase 2: req_type Integration**
  - [ ] Modify `dpath_value` to detect Pydantic in `req_type`
  - [ ] Wrap Pydantic errors in `InvalidParamValueError`
  - [ ] Test with various Pydantic models

- [ ] **Phase 3: Transformer Integration (AP-004)**
  - [ ] Implement `to_pydantic()` in `processing.py`
  - [ ] Implement `to_pydantic_model()` factory
  - [ ] Test with transform + validate pipeline

- [ ] **Phase 4: Empty key_path Support**
  - [ ] Support None, "", [] for full-body validation
  - [ ] Document empty key_path semantics
  - [ ] Test with various empty key_path values

- [ ] **Phase 5: Testing & Documentation**
  - [ ] Characterization tests for Pydantic integration
  - [ ] Test with nested models
  - [ ] Test error handling and messages
  - [ ] Documentation (integration guide, examples)
  - [ ] Task for @breaking-guard: Verify zero breaking changes
  - [ ] Task for @technical-writer: Update API documentation

---

## H. Success Metrics

- [ ] Pydantic v2 integration works correctly (req_type and transformer)
- [ ] Empty key_path validates entire body
- [ ] Nested model validation works correctly
- [ ] Error messages include Pydantic validation details
- [ ] Zero breaking changes to existing `dpath_value` calls
- [ ] Optional dependency: zero overhead when Pydantic not used
- [ ] Documentation completed (integration guide, examples, error handling)

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Integration approach? | **Option C: Both** (req_type + transformer) | ⏳ TBD |
| 2 | Empty key_path semantics? | **Option A: Support empty** (None, "", []) | ⏳ TBD |
| 3 | Error handling? | **Option A: Wrap in InvalidParamValueError** | ⏳ TBD |
| 4 | Pydantic version? | **Option A: v2 Only** | ⏳ TBD |

---

## J. Related Tasks

- [ ] Implement Pydantic detection and conversion logic (module-level import check)
- [ ] Add `req_type` support for Pydantic models
- [ ] Implement `to_pydantic()` transformer (standalone, not tied to AP-004)
- [ ] Support empty key_path for full-body validation
- [ ] Create characterization tests for Pydantic integration
- [ ] Document Pydantic integration patterns
- [ ] Task for @developer: Review Pydantic integration design
- [ ] Task for @test-engineer: Characterization tests for Pydantic scenarios
- [ ] Task for @breaking-guard: Verify zero breaking changes
- [ ] Task for @technical-writer: Pydantic integration guide

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & Vladimir Konev

### K.2 Creation Date
November 30, 2026

### K.3 Last Updated
November 30, 2026

---

## Appendix A: Pydantic Integration Patterns

### A.1 Simple Model Validation

```python
# v3.x (manual)
from lamb.utils import dpath_value
from pydantic import BaseModel


class UserModel(BaseModel):
    name: str
    age: int


data = dpath_value(self.parsed_body, "user")
user = UserModel.model_validate(data)

# v4.0 (req_type)
user = dpath_value(self.parsed_body, "user", req_type=UserModel)

# v4.0 (transformer)
from lamb.utils.processing import to_pydantic_model

user = dpath_value(self.parsed_body, "user", transform=to_pydantic_model(UserModel))
```

### A.2 Nested Model Validation

```python
class AddressModel(BaseModel):
    street: str
    city: str
    zip_code: str


class UserModel(BaseModel):
    name: str
    age: int
    address: AddressModel


# Nested validation (automatic)
user = dpath_value(self.parsed_body, "user", req_type=UserModel)
# Pydantic validates UserModel including nested AddressModel
```

### A.3 Full Body Validation

```python
class CreateOrderRequest(BaseModel):
    user_id: uuid.UUID
    items: list[OrderItem]
    total: float


# Full body validation
request_data = dpath_value(self.parsed_body, req_type=CreateOrderRequest)
# Or
request_data = dpath_value(self.parsed_body, "", req_type=CreateOrderRequest)
```

### A.4 Transform + Validate + Pydantic

```python
from lamb.utils.processing import to_pydantic, validate_range

user = dpath_value(
    self.parsed_body,
    "user",
    transform=to_pydantic(UserModel),  # Parse as Pydantic
    validate=lambda u: validate_range(u.age, min_value=0, max_value=150),  # Additional check
)
```

### A.5 Error Handling

```python
from lamb.exc import InvalidParamValueError

try:
    user = dpath_value(self.parsed_body, "user", req_type=UserModel)
except InvalidParamValueError as e:
    # Access Pydantic errors
    pydantic_errors = e.error_details.get("errors", [])
    for error in pydantic_errors:
        print(f"Field: {error['loc']}, Message: {error['msg']}")
    
    # Access original Pydantic error
    if e.__cause__:
        print(f"Original: {e.__cause__}")
```

---

## Appendix B: req_type vs Transformer Comparison

### B.1 req_type Approach

**Pros:**
- Clean, type-like API (`req_type=UserModel`)
- Consistent with existing `req_type` usage (`int`, `str`, `uuid.UUID`)
- Single parameter for type conversion

**Cons:**
- Overloads `req_type` semantics (simple types → complex models)
- Cannot compose with other transforms
- No access to intermediate value

**Best For:**
- Simple extraction + validation
- Direct type conversion
- When no additional processing needed

### B.2 Transformer Approach

**Pros:**
- Consistent with AP-004 transformer pattern
- Composable with other transforms/validates
- Factory pattern for reusability (`to_pydantic_model(UserModel)`)

**Cons:**
- More verbose (`transform=to_pydantic_model(UserModel)`)
- Requires importing transformer function
- Another concept to learn

**Best For:**
- Complex pipelines (transform + validate + Pydantic)
- Reusable transformers
- When composition needed

### B.3 Recommendation

**Use `req_type` when:**
```python
# Simple case
user = dpath_value(self.parsed_body, "user", req_type=UserModel)
```

**Use transformer when:**
```python
# Complex pipeline
user = dpath_value(
    self.parsed_body,
    "user",
    transform=to_pydantic(UserModel),
    validate=lambda u: validate_range(u.age, min_value=0, max_value=150),
)
```

---

## Appendix C: Migration Examples

### C.1 Manual → req_type

**Before (v3.x):**
```python
data = dpath_value(self.parsed_body, "config")
config = ConfigModel.model_validate(data)
```

**After (v4.0):**
```python
config = dpath_value(self.parsed_body, "config", req_type=ConfigModel)
```

### C.2 Manual → Transformer

**Before (v3.x):**
```python
data = dpath_value(self.parsed_body, "user")
user = UserModel.model_validate(data)
if user.age < 0 or user.age > 150:
    raise InvalidParamValueError("Invalid age")
```

**After (v4.0):**
```python
from lamb.utils.processing import to_pydantic, validate_range

user = dpath_value(
    self.parsed_body,
    "user",
    transform=to_pydantic(UserModel),
    validate=lambda u: validate_range(u.age, min_value=0, max_value=150),
)
```

### C.3 Full Body Validation

**Before (v3.x):**
```python
body = parse_body_as_json(request)
request_data = CreateOrderRequest.model_validate(body)
```

**After (v4.0):**
```python
request_data = dpath_value(self.parsed_body, req_type=CreateOrderRequest)
```

### C.4 Nested Field Extraction

**Before (v3.x):**
```python
address_data = dpath_value(self.parsed_body, ["user", "address"])
address = AddressModel.model_validate(address_data)
```

**After (v4.0):**
```python
address = dpath_value(self.parsed_body, ["user", "address"], req_type=AddressModel)
# Or validate entire user including nested address
user = dpath_value(self.parsed_body, "user", req_type=UserModel)
```
