---
description: Safe cleanup of agent session folders in tmp_docs with active-session detection
subagent: false
---

# Temporary Session Cleanup

**Portable command for OpenCode v2 projects.**

Follow project's `AGENTS.md` (or equivalent global rules file).

## Scope

### Cleanup candidates (ONLY these)

- Agent role folders discovered **dynamically**: subdirectories of `tmp_docs/`
  matching roles from `.opencode/agents/*.md` — do NOT hardcode the role list.
- Inside each role folder, ONLY session subfolders whose name matches the
  project's session-folder convention (`ses-*` prefix; see the global
  temp-files rule or its project equivalent).

### Never touched (owner cleans manually)

- Role folders themselves (`tmp_docs/<role>/` is never deleted)
- Any subfolder NOT matching `ses-*` — e.g. `notes/`, or role-specific
  persistent tooling directories (some roles keep long-lived `tools/`
  folders referenced by their practices)
- Any path outside `tmp_docs/`

## Phase 1 — Inventory (read-only)

For every candidate folder collect: file count, total size, last-modified
time (mtime). Build a report table; make no changes yet.

## Phase 2 — Active-session detection

Two channels; channel A always runs, channel B is best-effort:

**Channel A — mtime heuristic (always available):**

| Status | Criteria | Handling |
|--------|----------|----------|
| 🟢 stale | no activity for ≥ 6 hours | batch cleanup after ONE confirmation |
| 🟡 possibly active | activity < 6 hours ago | per-folder explicit yes/no |
| ⚪ current session | folder name = session ID of the session running this command | ask the user — never auto-delete |

**Channel B — OpenCode session storage (optional, permission-gated):**

Cross-check folder names against the OpenCode session storage
(`~/.local/share/opencode/opencode.db`, or `$XDG_DATA_HOME/opencode/...` if
set). Session records whose ID matches a folder name and whose last activity
is < 6 hours ago mark that folder 🟡 **even if its mtime looks older**
(a folder can be untouched while its session is still alive).

Rules for channel B:

- **Read-only, best-effort, never fatal.** Requires machine-local permissions
  (in the gitignored local config layer): `external_directory` allow for
  `opencode.db`, `opencode.db-wal`, `opencode.db-shm`, and shell allow for
  `sqlite3 -readonly *`. Probe availability first (e.g. list tables via
  `PRAGMA table_list`); if the DB is missing, locked, unreadable, or the
  schema differs from expectations — silently fall back to channel A and
  note this in the report.
- Discover the schema at runtime (table/column names may evolve between
  OpenCode versions); do NOT hardcode schema assumptions beyond
  "session records keyed by `ses-*` ID with timestamps".
- Always open with `sqlite3 -readonly` and a `file:...?mode=ro` URI —
  double protection against any write.

## Phase 3 — Confirmation checkpoint

Present the inventory table per `## Output Format` (one row per candidate, no Action column).

Then, per the global confirmation-checkpoint rules:

- 🟢 stale folders: ONE batch question —
  "Proceed with cleanup of N stale folders? [yes/no]"
- 🟡 possibly active folders: SEPARATE question per folder —
  "Folder <path> was modified <age> ago — another session may be working
  on it. Delete? [yes/no]"
- ⚪ current session folder: ask explicitly, never skip silently.

NO deletion before explicit confirmation.

## Phase 4 — Delete and verify

- Delete only confirmed folders: `rm -rf tmp_docs/<role>/<ses-folder>`
  (covered by baseline `tmp_docs` cleanup permissions — no permission
  changes required).
- Hard prohibitions:
  - MUST NOT touch any path outside `tmp_docs/`
  - MUST NOT delete role folders or non-`ses-*` subfolders
  - MUST NOT follow symlinks pointing outside `tmp_docs/`
- Post-check: report per `## Output Format` final summary (counters +
  kept/failed lines only; deleted folders are not re-listed).

## Output Format

Present the cleanup report directly in chat — no file output.

Two outputs, no duplication: the inventory table is shown ONCE at the
confirmation checkpoint (Phase 3); the final summary carries counters and
exceptions only.

### Inventory table (Phase 3, before confirmation)

| Folder | Files | Size | Modified | Status |
|--------|-------|------|----------|--------|
| tmp_docs/developer/ses-abc123 | 12 | 1.2 MB | 2026-12-10 09:00 | 🟢 stale |

One row per candidate folder; `Status` uses the Phase 2 legend (🟢 stale /
🟡 possibly active / ⚪ current session). No `Action` column — actions are
not known yet.

### Final summary skeleton (Phase 4, after confirmation)

```markdown
# Tmp Cleanup — {project}
{YYYY-MM-DD} · {N} candidates · {D} deleted ({size} reclaimed) · {K} kept · {F} failed

- ✋ kept: {folder} — {status, reason}
- ❌ failed: {folder} — {error}
```

Rules:
- **Header:** exactly 2 lines (title + counters).
- **Deleted folders:** NOT re-listed — the Phase 3 inventory table is the record; header counters and reclaimed size are enough.
- **Kept / failed:** one line each with reason; omit a category when empty.
- **Zero candidates:** write `No cleanup candidates found ✅` and stop.
- **Nothing deleted:** kept lines carry all the information; no extra prose.

**Start cleanup now.**