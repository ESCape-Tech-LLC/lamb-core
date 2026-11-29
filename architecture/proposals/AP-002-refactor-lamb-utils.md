# AP-002: Refactor lamb/utils Module

## Status
New

## Annotation
Proposal to refactor the large `lamb/utils/__init__.py` file by splitting it into logically related modules while maintaining backward compatibility.

## Problem
The file `lamb/utils/__init__.py` contains 45 exported elements and has become too large and heterogeneous. This makes it difficult to:
- Maintain and understand the code
- Navigate functions
- Test individual components
- Get IDE support

## Solution
Split `lamb/utils/__init__.py` into logically related modules according to the functional purpose of functions and classes.

### Proposed module structure

1. `lamb/utils/request.py` - Working with HTTP requests
2. `lamb/utils/response.py` - Forming responses (pagination, sorting, filtering)
3. `lamb/utils/async_download.py` - Asynchronous resource downloads
4. `lamb/utils/datetime.py` - Working with dates and times
5. `lamb/utils/encoding.py` - Content encoding constants
6. `lamb/utils/classes.py` - Helper classes
7. `lamb/utils/common.py` - Basic utilities for general purposes
8. `lamb/utils/image.py` - Working with images
9. `lamb/utils/mask.py` - Data masking
10. `lamb/utils/parser.py` - Parsers for various formats

> **Note:** This structure is preliminary and may be adjusted during implementation based on actual function distribution. Some modules may be merged, split, or renamed to achieve optimal organization and maintainability.

### Classification criteria for functions

1. By functional purpose (working with requests, asynchronous operations, date/time, etc.)
2. By frequency of use (widely/medium/rarely used)
3. By connectivity (functions closely related to each other)

### Approach to ensure backward compatibility

1. Keep `lamb/utils/__init__.py` as an entry point
2. Import all functions from the new modules
3. Add deprecation warnings for new imports
4. Gradual migration of existing code

## Benefits
- Improved readability and structured code
- Faster navigation through functions
- Simplified testing of individual modules
- Better IDE support
- Import optimization

## Drawbacks
- Temporary code duplication during transition period
- Need to update imports in existing projects (gradually)

## Implementation Options

### Option 1: Hard Refactoring (Not recommended)
Immediate file splitting with removal of everything from `__init__.py`. This violates LMB-08M001 (Zero breaking changes).

### Option 2: Gradual Refactoring with Backward Compatibility (Recommended)
1. Creating new modules
2. Moving functions while keeping them in `__init__.py`
3. Adding deprecation warnings
4. Gradual codebase migration

## Implementation Plan

### Phase 1: Preparation
- Create characterization tests for all functions from `lamb/utils/__init__.py`
- Analyze function usage in the codebase

### Phase 2: Creating New Structure
- Create files for new modules
- Move functions to appropriate modules
- Set up imports in `__init__.py`

> **Flexibility Note:** Module structure may be adjusted during this phase to ensure optimal organization. Modules with very few functions may be merged, and overly broad modules may be split.

#### Phase 2.1: Full Function Audit
- Ensure all 45 exported elements are accounted for
- Identify and document any missing or deprecated functions
- Create a mapping table between old and new locations

#### Phase 2.2: Legacy Functions Handling (Optional)
- Identify unused/deprecated functions via static analysis and usage tracking
- Move such functions to `lamb/utils/deprecated.py`
- Add explicit deprecation warnings with guidance to alternatives
- Log usage attempts for future cleanup planning

### Phase 3: Ensuring Compatibility
- Add deprecation warnings
- Verify all tests pass
- Update documentation

### Phase 4: Migration
- Gradually update imports in existing projects
- Create tasks for team to migrate code

## Implementation Requirements
- All changes must pass testing according to LMB-05S001 and LMB-07S005
- New modules must have full test coverage
- Preservation of all public interfaces according to LMB-08M001
- Documenting changes in CHANGELOG according to LMB-03M001

## Success Metrics
- Reduction of `lamb/utils/__init__.py` size by at least 70%
- Creation of at least 10 new modules
- All existing tests continue to pass
- No breaking changes for integrated projects

### Additional Success Metric:
- All 45 originally exported elements are successfully migrated with zero loss

## Related Tasks
- Create characterization tests for all functions
- Update documentation
- Create tasks for team to migrate imports

## Owner
Principal Python Framework Architect

## Creation Date
November 29, 2026