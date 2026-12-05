# AGENTS.md

## Context

- **Hybrid Workflow:** OpenCode CLI for AI agents + PyCharm for manual edits, code review, and Git commits
- **Stack:** Python 3.14+ (`uv`), Django-based async-first framework, Rust (`PyO3` + `maturin`), `ruff`, `pytest`
- **Tools:** OpenCode native tools (`read`, `edit`, `write`, `bash`, `glob`, `grep`), terminal, and
  `jetbrains-pycharm__*` MCP tools

---

## 01 — Git & VCS

- 🔴 **LMB-01M001**: No `git commit`, `push`, `add`, `reset`, `rebase`, `amend`, or any VCS mutation (terminal or PyCharm)
- 🔴 **LMB-01M002**: No release scripts (`bump.sh`, `bumpversion`) or version changes in `pyproject.toml`/`VERSION`/`lamb/__init__.py`
- 🔴 **LMB-01M003**: Git read-only: `status`, `diff`, `log` only
- 🔴 **LMB-01M004**: Leave files unstaged for manual review/commit in PyCharm; provide suggested commit message

**Note:** Version management (`bump.sh`, `VERSION`) is user-only operation. Agent MUST NOT execute or trigger version bumps.

---

## 02 — File Safety

- 🔴 **LMB-02M001**: Never overwrite existing files wholesale (`write` on existing files); use targeted `edit`
- 🔴 **LMB-02M002**: Always `read` a file fresh from disk immediately before modifying it (user also edits manually in PyCharm)
- 🔴 **LMB-02M003**: Use surgical `edit` patches, not full-file rewrites
- 🔴 **LMB-02M004**: Minimal changes; preserve formatting, structure, and comments
- 🔴 **LMB-02M005**: No spurious `__init__.py` in empty subdirectories
- 🔴 **LMB-02M006**: Pre-flight check: verify existence → `read` → plan → confirm → `edit`
- 🔴 **LMB-02M007**: MUST use OpenCode native tools (`read`, `edit`, `write`) instead of shell commands for file operations
- 🔴 **LMB-02M008**: Shell commands for file operations (`cat`, `sed`, `echo >`) are FORBIDDEN - use `read`/`edit`/`write` instead
- 🔴 **LMB-02M009**: MUST NOT modify file that was already edited in current session without explicit notification
- 🔴 **LMB-02M010**: MUST inform user before reverting/applying additional changes to already modified file

---

## 03 — CHANGELOG

**Preferred:** `@lamb-changelog-collect` skill for git-based updates.

- 🔴 **LMB-03M001**: Edit `## [Unreleased]` only; never touch released sections (below `---`)
- 🔴 **LMB-03M002**: Use categories: Breaking Changes, Features, Bug Fixes, Refactoring, Deprecations, Documentation, Dependencies, Chores, Tools
- 🔴 **LMB-03M003**: Format: `- type: `module` - description`
- 🔴 **LMB-03M004**: Insert at top of Unreleased; never recreate file

---

## 04 — Environment & Dependencies

- 🔴 **LMB-04M001**: Always use `uv` (`uv run ...`); never global installs
- 🔴 **LMB-04M002**: `pyproject.toml` — No auto-format (`uvx pyproject-fmt`)
- 🔴 **LMB-04M003**: `pyproject.toml` — No auto-upgrade (`uvx uv-upsync`) without approval
- 🔴 **LMB-04M004**: `pyproject.toml` — Edit with `edit`; preserve structure and comments
- 🔴 **LMB-04M005**: `pyproject.toml` — New dependencies MUST be categorized: `dependencies` — runtime, `dev` — dev/test tools, `optional-dependencies` — optional features
- 🔴 **LMB-04M006**: `pyproject.toml` — `.python-version` MUST match `requires-python`
- 🔴 **LMB-04M007**: `pyproject.toml` — Do not modify `.python-version` without explicit user confirmation
- 🔴 **LMB-04M008**: Minimal dependencies; optional heavy drivers under `optional-dependencies`
- 🔴 **LMB-04M009**: Refactoring, file deletion, dependency changes, schema migrations → ask first
- 🟢 **LMB-04S010**: Django bootstrap — before importing `lamb` in any standalone Python execution (`uv run python -c "..."`, scripts, benchmarks outside `pytest`), initialize Django first: `import os, django; os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.test_settings"); django.setup()`

---

## 05 — Verification

- 🟢 **LMB-05S001**: Run tests: `uv run pytest -q --tb=short`
- 🟢 **LMB-05S002**: Lint: `uv run ruff check .`
- 🟢 **LMB-05S003**: Format: `uv run ruff format --check .`
- 🟢 **LMB-05S004**: Auto-fix: `uv run ruff check --fix . && uv run ruff format .`
- ~~🟢 **LMB-05S005**: Skip Docker-dependent integration tests if Docker test environment is unavailable; document in suggested commit message~~ (DEPRECATED - conflicts with `🟢 LMB-09S008`)
- 🟢 **LMB-05S006**: Quiet output — never paste full file contents or raw command logs in chat after `write`/`edit`/`bash`

---

## 06 — Code Quality & Standards

- 🟢 **LMB-06S001**: Layout: `lamb/` package, `tests/` for tests, `scripts/` for test infrastructure scripts
- 🟢 **LMB-06S002**: Ask before refactoring: "I notice X could be improved, want me to do it?"

**Note:** `pyproject.toml` is the source of truth for code style and dependency versions.

---

## 07 — Testing

- 🟢 **LMB-07S001**: `pytest-asyncio` with `asyncio_mode = "auto"`, class-scoped fixtures
- 🟢 **LMB-07S002**: Use real Docker services (PostgreSQL, Valkey, MinIO, Kafka) for integration tests; use isolated harnesses for pure core/characterization tests
- 🟢 **LMB-07S003**: Centralize fixtures in `tests/conftest.py`
- 🟢 **LMB-07S004**: Verify Docker services healthy before integration tests (see `TESTING.md` for scripts reference)
- 🟢 **LMB-07S005**: Async-first test selection — use plain `def test_*` for pure sync/CPU helpers (`PyO3` candidates); use `async def test_*` (without redundant `@pytest.mark.asyncio`) for coroutines, ASGI lifecycles, `contextvars`, and I/O tests

---

## 08 — Rust (`PyO3`) & Agent Pipeline

- 🔴 **LMB-08M001**: Zero breaking changes to public `lamb` APIs, decorators, middleware hooks, request/response objects, or exception types
- 🔴 **LMB-08M002**: Never port a module to Rust (`PyO3` + `maturin`) or refactor core internals without characterization tests in `pytest` first
- 🔴 **LMB-08M003**: Never use `.unwrap()` or `.expect()` on user-derived input in Rust extensions; preserve exact Python type coercions and exception classes
- 🟢 **LMB-08S004**: Build local Rust extensions via `uv run maturin develop` and verify with `cargo test && uv run pytest -q --tb=short`
- 🟢 **LMB-08S005**: OpenCode roles — `architect` (`Tab`, read-only analysis), `test-engineer` (`Tab` / `@test-engineer`, `pytest` & `tests/*`), `python-dev` (`Tab`, core & `PyO3`), `@breaking-guard` (mandatory `git diff` compatibility audit)

---

## 09 — Role Coordination and Collaboration

- 🔴 **LMB-09M001**: Changes affecting public Python interfaces of the framework MUST be accompanied by a task for `@technical-writer` to update documentation.
- 🟢 **LMB-09S002**: During architectural changes (`architect` role), consultation with `@python-dev` SHOULD occur to verify implementation feasibility.
- 🔴 **LMB-09M003**: After implementing new features (`@python-dev`), tasks MUST be created for `@test-engineer` to develop tests.
- 🔴 **LMB-09M004**: All significant changes MUST be verified through `@breaking-guard` for backward compatibility issues.
- 🟢 **LMB-09S005**: Parent agents SHOULD launch subagents in parallel when tasks are independent
- 🟢 **LMB-09S006**: Parent agents MUST track status of all launched subagents
- 🟢 **LMB-09S007**: Architect role MUST discuss proposals with stakeholders before creating formal documents
- 🟢 **LMB-09S008**: Test engineer role MUST prefer real services over mocks for integration testing

---

## 10 — Temporary Files & Scratch Space

- 🔴 **LMB-10M001**: All temporary drafts, scratch notes, and work-in-progress documents MUST be written exclusively to `tmp_docs/{agent-role}/{session-id}/`
- 🔴 **LMB-10M002**: Session folders MUST be named `{session-id}` (e.g., `ses-abc123`) to prevent cross-session collisions
- 🔴 **LMB-10M003**: Agents MUST provide explicit chat links when creating temporary files (e.g., "Draft saved to `tmp_docs/python-dev/ses-abc123/refactoring.md`")
- 🟢 **LMB-10S004**: Clean up `tmp_docs/{agent-role}/{session-id}/` after merging changes into final destination files
- 🟢 **LMB-10S005**: Use `tmp_docs/` for collaborative review before moving finalized documents to permanent locations
- 🟢 **LMB-10S006**: Multiple files within a session SHOULD be grouped under the same session folder for logical organization

---

## 11 — Local Context & Reference Projects

- 🔴 **LMB-11M001**: Reference projects must be referred by codenames only (see `.local-references.md`)
- 🔴 **LMB-11M002**: Real project names must NEVER appear in library code, documentation, or architectural proposals
- 🔴 **LMB-11M003**: `.local-references.md` must be in `.gitignore` and never committed
- 🔴 **LMB-11M004**: Architect MUST read `.local-references.md` when creating architectural proposals
- 🔴 **LMB-11M005**: Technical writer MUST read `.local-references.md` when writing documentation
- 🟢 **LMB-11S006**: Other agents use codenames from `.local-references.md` on request

---

## 99 — Policy Enforcement

- 🔴 **LMB-99M001**: Reference rule numbers in actions (e.g., "Applying `🔴 LMB-02M002`")
- 🔴 **LMB-99M002**: Stop and ask if action would violate a rule
- 🔴 **LMB-99M003**: Rule numbers never reused (even if deprecated)

### Confirmation Checkpoint

- 🔴 **LMB-99M004**: List specific files/operations to be affected before any file/VCS/infrastructure action
- 🔴 **LMB-99M005**: Reference all applicable rules from `AGENTS.md` before any file/VCS/infrastructure action
- 🔴 **LMB-99M006**: Ask explicit confirmation: "Proceed with [action]? [yes/no]" before any file/VCS/infrastructure action
- 🔴 **LMB-99M007**: Wait for user confirmation before executing any file/VCS/infrastructure action
- 🔴 **LMB-99M008**: Apply confirmation checkpoint even after execution commands ("действуй", "выполняй", "go", "do it")

### Execution Trigger Validation

- 🔴 **LMB-99M009**: Do NOT interpret execution commands ("действуй", "выполняй", "go", "do it") as bypassing `AGENTS.md` rules
- 🔴 **LMB-99M010**: Interpret execution commands as "proceed with the plan, respecting all rules"
- 🔴 **LMB-99M011**: Validate against MUST rules (`🔴 LMB-01M`, `🔴 LMB-02M`, `🔴 LMB-03M`, `🔴 LMB-04M`, `🔴 LMB-08M`, `🔴 LMB-99M`) before executing on trigger
- 🔴 **LMB-99M012**: If any MUST rule applies, stop and ask for confirmation

### Rule Status Model

- 🔴 **LMB-99M013**: Rule status must be explicitly marked: 🔴 ACTIVE, ⚫ DEPRECATED
- 🔴 **LMB-99M014**: DEPRECATED rules MUST be moved to `AGENTS_RULES_DEPRECATED.md` with ~~strikethrough~~ and "(DEPRECATED)" suffix
- 🔴 **LMB-99M015**: Status changes MUST be documented in commit message
- 🔴 **LMB-99M016**: When adding new rules, calculate the next sequential number accounting for all deprecated rules in that section

---

## Rule Format

### Structure

`LMB-{GROUP}{SEVERITY}{NNN}` where:

- `GROUP` = category code (`01`-`11`, `99`)
- `SEVERITY` = `M` (MUST) or `S` (SHOULD) — **must match the rule's actual severity**
- `NNN` = sequential rule number within group (`001`-`999`), **including deprecated rules in the count**

**Examples:**

- `LMB-01M001` = Git & VCS, MUST, rule #1
- `LMB-07S003` = Testing, SHOULD, rule #3
- `LMB-99M004` = Policy Enforcement, MUST, rule #4

### Severity

| Level      | Code | Color | Meaning                                                                                     |
|------------|------|-------|---------------------------------------------------------------------------------------------|
| **MUST**   | `M`  | 🔴   | Strict requirements. If the rule applies, stop and ask for confirmation before proceeding.  |
| **SHOULD** | `S`  | 🟢   | Best practices. Follow by default; if deviating, document the reason in the commit message. |

### Status

| Status     | Color | Meaning                                               |
|------------|-------|-------------------------------------------------------|
| ACTIVE     | 🔴/🟢 | Rule is active and enforced (color by severity)       |
| DEPRECATED | ⚫    | Rule is retired (number reserved, not reused)         |

### Deprecated Rules

Deprecated rules are moved to `AGENTS_RULES_DEPRECATED.md` to keep active rules clean while maintaining historical continuity and sequential numbering.

### Category Codes

| Code | Group                           |
|------|---------------------------------|
| `01` | Git & VCS                       |
| `02` | File Safety                     |
| `03` | CHANGELOG                       |
| `04` | Environment & Dependencies      |
| `05` | Verification                    |
| `06` | Code Quality & Standards        |
| `07` | Testing                         |
| `08` | Rust (`PyO3`) & Agent Pipeline  |
| `09` | Role Coordination and Collaboration |
| `10` | Temporary Files & Scratch Space |
| `11` | Local Context & Reference Projects |
| `99` | Policy Enforcement (meta-rules) |
