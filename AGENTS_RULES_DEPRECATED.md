# Deprecated Agent Rules

This document contains deprecated rules from `AGENTS.md`. Rules are moved here when they are retired but must be preserved for historical continuity and sequential numbering.

---

## Deprecated Rules Registry

| Rule Number | Rule Text | Deprecated Date | Reason |
|-------------|-----------|-----------------|--------|
| ~~`🟢 LMB-05S005`~~ | Skip Docker-dependent integration tests if Docker test environment is unavailable; document in suggested commit message | 2026-11-30 | Conflicts with `🟢 LMB-09S008` (prefer real services); integration tests should use Docker services per `🟢 LMB-07S002` |
