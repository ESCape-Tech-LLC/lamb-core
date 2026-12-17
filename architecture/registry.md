# Architecture Proposals Registry

| Number                                                | Title                      | Target Version | Status   | Date       | Updated    | Closed | Author                                                |
|-------------------------------------------------------|----------------------------|----------------|----------|------------|------------|--------|-------------------------------------------------------|
| [AP-001](proposals/AP-001-dpath-value-enhancement.md) | DPath Value Enhancement    | v4.0           | In Review | 2026-11-26 | 2026-12-13 |        | Vladimir Konev & Principal Python Framework Architect |
| [AP-002](proposals/AP-002-refactor-lamb-utils.md)     | Refactor lamb/utils Module | v3.x           | In Review | 2026-11-29 | 2026-12-13 |        | Vladimir Konev & Principal Python Framework Architect |
| [AP-003](proposals/AP-003-rust-pyo3-integration.md)   | Rust (PyO3) Integration    | v4.0           | Draft    | 2026-11-30 | 2026-12-13 |        | Vladimir Konev & Principal Python Framework Architect |
| [AP-004](proposals/AP-004-unify-transformers-validators.md) | Unify Transformers & Validators | v4.0    | Draft    | 2026-11-30 | 2026-12-13 |        | Vladimir Konev & Principal Python Framework Architect |
| [AP-005](proposals/AP-005-pydantic-dpath-integration.md) | Pydantic Model Support for dpath_value | v4.0           | Draft    | 2026-11-30 | 2026-12-13 |        | Vladimir Konev & Principal Python Framework Architect |
| [AP-006](proposals/AP-006-mesh-inter-process-communication.md) | Mesh Inter-Process Communication | v3.x | In Review | 2026-12-03 | 2026-12-13 | | Vladimir Konev & Principal Python Framework Architect |
| [AP-007](proposals/AP-007-websocket-middleware.md) | WebSocket Middleware for Django Channels | v3.8 / v4.0 | In Review | 2026-12-04 | 2026-12-13 | | Vladimir Konev & Principal Python Framework Architect |
| [AP-008](proposals/AP-008-validate-json.md) | JSON String Validation with JSON Schema Support | v3.x | Implemented | 2026-12-07 | 2026-12-13 | | Vladimir Konev & Principal Python Framework Architect |
| [AP-009](proposals/AP-009-langcodes-locale.md) | Langcodes Locale: Simple Single-Engine BCP 47 Locale Handling | v3.8 | Implemented | 2026-12-15 | 2026-12-17 | | Vladimir Konev & Principal Python Framework Architect |
| [AP-010](proposals/AP-010-data-types-cleanup.md) | Data Types Cleanup | v3.8 | Draft | 2026-12-15 | 2026-12-15 | | Vladimir Konev & Principal Python Framework Architect |

## Architecture Documents

| Document    | Title                           | Purpose                            |
|-------------|---------------------------------|------------------------------------|
| overview.md | Framework Architecture Overview | System prompt for framework agents (architecture map + agent working conventions Appendix A) |

## Status Definitions

- **Draft** - Initial idea documented, work in progress
- **Proposed** - Complete proposal submitted for review
- **In Review** - Under architectural review and discussion
- **Approved** - Approved for implementation
- **In Progress** - Currently being implemented
- **Implemented** - Successfully implemented and deployed
- **Rejected** - Reviewed and declined
- **Deferred** - Postponed for future consideration
- **Archived** - Moved to archive after implementation

## Working with Architecture Proposals

When creating or working on architecture proposals, follow these rules:

1. **Check the Registry First** - Before creating a new proposal, check `architecture/registry.md` to ensure the proposal number is unique and continuous
2. **Follow Sequential Numbering** - Assign the next sequential number (AP-XXX) to new proposals
3. **Update the Registry** - Add new proposals to the registry table with all required information
4. **Use the Template** - Base new proposals on `architecture/proposals/TEMPLATE.md`
5. **Maintain Consistent Formatting** - Follow the established format and structure of existing proposals
6. **Write in English** - All proposals must be written in English for consistency
7. **Use RFC & Best Practice Terminology** - Reference established standards (RFC, PEP, SemVer) and use industry-standard terminology for clarity and agent comprehension
8. **Link to Files** - Ensure registry entries correctly link to proposal files
9. **Assign Appropriate Status** - Start with "New" status and update as the proposal progresses
10. **Credit Collaborative Work** - If a proposal is created by a human with agent assistance, list both contributors in the Author field (e.g., "John Doe & Principal Python Framework Architect")
