# Agent Workflow Ideas and Proposals

## Table of Contents

1. [Temporary Files and Scratch Space](#temporary-files-and-scratch-space)
2. [Notes](#notes)

---

## Temporary Files and Scratch Space

### Concept
Provide agents with a designated space for temporary document drafts and collaborative work-in-progress files.

### Proposed Rules (NOT YET ACTIVE)

- Use `tmp_docs/` directory exclusively for temporary document drafts and work-in-progress files
- Never write temporary files to root directory, `lamb/`, `tests/`, or other project source folders
- Clean up `tmp_docs/` after merging approved changes into final destination files
- All agents CAN use `tmp_docs/` for collaborative document review before final placement

### Rationale
- Prevents agents from creating temporary files in inappropriate locations
- Provides a clear workspace for document collaboration
- Keeps the main codebase clean during review processes

### Status
**UNDER DISCUSSION** - Not yet implemented. Requires user decision on whether this workflow adds value.

---

## Notes

This document serves as a sandbox for workflow improvements. Ideas here may:
- Be promoted to `AGENTS.md` after validation
- Be rejected and archived
- Be refined through iteration

All changes to this document do NOT require AGENTS.md rule compliance.
