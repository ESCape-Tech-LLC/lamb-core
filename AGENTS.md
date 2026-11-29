# AGENTS.md

## Context

- **Hybrid Workflow:** OpenCode CLI for AI agents + PyCharm for manual edits, code review, and Git commits
- **Stack:** Python 3.14+ (`uv`), Django-based async-first framework, Rust (`PyO3` + `maturin`), `ruff`, `pytest`
- **Tools:** OpenCode native tools (`read`, `edit`, `write`, `bash`, `glob`, `grep`), terminal, and
  `jetbrains-pycharm__*` MCP tools

---

## 01 — Git & VCS

- `🟢 M` **LMB-01M001**: No `git commit`, `push`, `add`, `reset`, `rebase`, `amend`, or any VCS mutation (terminal or
  PyCharm)
- `🟢 M` **LMB-01M002**: No release scripts (`bump.sh`, `bumpversion`) or version changes in `pyproject.toml`/`VERSION`/
  `lamb/__init__.py`
- `🟢 M` **LMB-01M003**: Git read-only: `status`, `diff`, `log` only
- `🟢 M` **LMB-01M004**: Leave files unstaged for manual review/commit in PyCharm; provide suggested commit message

**Note:** Version management (`bump.sh`, `VERSION`) is user-only operation. Agent MUST NOT execute or trigger version
bumps.

---

## 02 — File Safety

- `🟢 M` **LMB-02M001**: Never overwrite existing files wholesale (`write` on existing files); use targeted `edit`
- `🟢 M` **LMB-02M002**: Always `read` a file fresh from disk immediately before modifying it (user also edits manually
  in PyCharm)
- `🟢 M` **LMB-02M003**: Use surgical `edit` patches, not full-file rewrites
- `🟢 M` **LMB-02M004**: Minimal changes; preserve formatting, structure, and comments
- `🟢 M` **LMB-02M005**: No spurious `__init__.py` in empty subdirectories
- `🟢 M` **LMB-02M006**: Pre-flight check: verify existence → `read` → plan → confirm → `edit`
- `🟢 M` **LMB-02M007**: MUST use OpenCode native tools (`read`, `edit`, `write`) instead of shell commands for file operations
- `🟢 M` **LMB-02M008**: Shell commands for file operations (`cat`, `sed`, `echo >`) are FORBIDDEN - use `read`/`edit`/`write` instead
- `🟢 M` **LMB-02M009**: MUST NOT modify file that was already edited in current session without explicit notification
- `🟢 M` **LMB-02M010**: MUST inform user before reverting/applying additional changes to already modified file

---

## 03 — CHANGELOG

- `🟢 M` **LMB-03M001**: Edit `## [Unreleased]` only; never touch released sections (below `---`)
- `🟢 M` **LMB-03M002**: Use categories: Breaking Changes, Features, Bug Fixes, Refactoring, Deprecations, Documentation,
  Dependencies, Chores, Tools
- `🟢 M` **LMB-03M003**: Format: `- type: `module` - description`
- `🟢 M` **LMB-03M004**: Insert at top of Unreleased; never recreate file

---

## 04 — Environment & Dependencies

- `🟢 M` **LMB-04M001**: Always use `uv` (`uv run ...`); never global installs
- `🟢 M` **LMB-04M002**: `pyproject.toml` — No auto-format (`uvx pyproject-fmt`)
- `🟢 M` **LMB-04M003**: `pyproject.toml` — No auto-upgrade (`uvx uv-upsync`) without approval
- `🟢 M` **LMB-04M004**: `pyproject.toml` — Edit with `edit`; preserve structure and comments
- `🟢 M` **LMB-04M005**: `pyproject.toml` — New dependencies MUST be categorized: `dependencies` — runtime, `dev` —
  dev/test tools, `optional-dependencies` — optional features
- `🟢 M` **LMB-04M006**: `pyproject.toml` — `.python-version` MUST match `requires-python`
- `🟢 M` **LMB-04M007**: `pyproject.toml` — Do not modify `.python-version` without explicit user confirmation
- `🟢 M` **LMB-04M008**: Minimal dependencies; optional heavy drivers under `optional-dependencies`
- `🟢 M` **LMB-04M009**: Refactoring, file deletion, dependency changes, schema migrations → ask first
- `🟢 S` **LMB-04S001**: Django bootstrap — before importing `lamb` in any standalone Python execution
  (`uv run python -c "..."`, scripts, benchmarks outside `pytest`), initialize Django first:
  `import os, django; os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.test_settings"); django.setup()`

---

## 05 — Verification

- `🟢 S` **LMB-05S001**: Run tests: `uv run pytest -q --tb=short`
- `🟢 S` **LMB-05S002**: Lint: `uv run ruff check .`
- `🟢 S` **LMB-05S003**: Format: `uv run ruff format --check .`
- `🟢 S` **LMB-05S004**: Auto-fix: `uv run ruff check --fix . && uv run ruff format .`
- `🟢 S` **LMB-05S005**: Skip Docker-dependent integration tests if Docker test environment is unavailable; document in
  suggested commit message
- `🟢 S` **LMB-05S006**: Quiet output — never paste full file contents or raw command logs in chat after `write`/`edit`/
  `bash`

---

## 06 — Code Quality & Standards

- `🟢 S` **LMB-06S001**: Layout: `lamb/` package, `tests/` for tests, `scripts/` for test infrastructure scripts
- `🟢 S` **LMB-06S002**: Ask before refactoring: "I notice X could be improved, want me to do it?"

**Note:** `pyproject.toml` is the source of truth for code style and dependency versions.

---

## 07 — Testing

- `🟢 S` **LMB-07S001**: `pytest-asyncio` with `asyncio_mode = "auto"`, class-scoped fixtures
- `🟢 S` **LMB-07S002**: Use real Docker services (PostgreSQL, Valkey, MinIO, Kafka) for integration tests; use isolated
  harnesses for pure core/characterization tests
- `🟢 S` **LMB-07S003**: Centralize fixtures in `tests/conftest.py`
- `🟢 S` **LMB-07S004**: Verify Docker services healthy before integration tests (see `TESTING.md` for scripts reference)
- `🟢 S` **LMB-07S005**: Async-first test selection — use plain `def test_*` for pure sync/CPU helpers (`PyO3`
  candidates); use `async def test_*` (without redundant `@pytest.mark.asyncio`) for coroutines, ASGI lifecycles,
  `contextvars`, and I/O tests

---

## 08 — Rust (`PyO3`) & Agent Pipeline

- `🟢 M` **LMB-08M001**: Zero breaking changes to public `lamb` APIs, decorators, middleware hooks, request/response
  objects, or exception types
- `🟢 M` **LMB-08M002**: Never port a module to Rust (`PyO3` + `maturin`) or refactor core internals without
  characterization tests in `pytest` first
- `🟢 M` **LMB-08M003**: Never use `.unwrap()` or `.expect()` on user-derived input in Rust extensions; preserve exact
  Python type coercions and exception classes
- `🟢 S` **LMB-08S001**: Build local Rust extensions via `uv run maturin develop` and verify with
  `cargo test && uv run pytest -q --tb=short`
- `🟢 S` **LMB-08S002**: OpenCode roles — `architect` (`Tab`, read-only analysis), `test-engineer` (`Tab` /
  `@test-engineer`, `pytest` & `tests/*`), `python-dev` (`Tab`, core & `PyO3`), `@breaking-guard` (mandatory `git diff`
  compatibility audit)

---

## 09 — Architectural Proposals

- `🟢 S` **LMB-09S001**: Major architectural changes SHOULD have a proposal document in `architecture/proposals/` before
  implementation begins
- `🟢 S` **LMB-09S002**: Proposal documents SHOULD include problem statement, solution approach, benefits, and impact
  assessment
- `🟢 S` **LMB-09S003**: Reference existing proposals when making related changes to maintain consistency and context
- `🟢 M` **LMB-09M004**: Proposal documents MUST be numbered sequentially (e.g., `AP-001`, `AP-002`) and listed in a
  registry

---

## 10 — Cross-Role Coordination

- `🟢 S` **LMB-10M001**: Changes affecting public Python interfaces of the framework MUST be accompanied by a task for `@technical-writer` to update documentation.
- `🟢 S` **LMB-10S002**: During architectural changes (`architect` role), consultation with `@python-dev` SHOULD occur to verify implementation feasibility.
- `🟢 S` **LMB-10M003**: After implementing new features (`@python-dev`), tasks MUST be created for `@test-engineer` to develop tests.
- `🟢 S` **LMB-10M004**: All significant changes MUST be verified through `@breaking-guard` for backward compatibility issues.

---

## 99 — Policy Enforcement

- `🟢 M` **LMB-99M001**: Reference rule numbers in actions (e.g., "Applying LMB-02M002")
- `🟢 M` **LMB-99M002**: Stop and ask if action would violate a rule
- `🟢 M` **LMB-99M003**: Rule numbers never reused (even if deprecated)

### Confirmation Checkpoint

- `🟢 M` **LMB-99M004**: List specific files/operations to be affected before any file/VCS/infrastructure action
- `🟢 M` **LMB-99M005**: Reference all applicable rules from `AGENTS.md` before any file/VCS/infrastructure action
- `🟢 M` **LMB-99M006**: Ask explicit confirmation: "Proceed with [action]? [yes/no]" before any file/VCS/infrastructure
  action
- `🟢 M` **LMB-99M007**: Wait for user confirmation before executing any file/VCS/infrastructure action
- `🟢 M` **LMB-99M008**: Apply confirmation checkpoint even after execution commands ("действуй", "выполняй", "go", "do
  it")

### Execution Trigger Validation

- `🟢 M` **LMB-99M009**: Do NOT interpret execution commands ("действуй", "выполняй", "go", "do it") as bypassing
  `AGENTS.md` rules
- `🟢 M` **LMB-99M010**: Interpret execution commands as "proceed with the plan, respecting all rules"
- `🟢 M` **LMB-99M011**: Validate against MUST rules (`LMB-01M`, `LMB-02M`, `LMB-03M`, `LMB-04M`, `LMB-08M`, `LMB-99M`)
  before executing on trigger
- `🟢 M` **LMB-99M012**: If any MUST rule applies, stop and ask for confirmation

### Rule Status Model

- `🟢 M` **LMB-99M013**: Rule status must be explicitly marked: `🟢 ACTIVE`, `🟠 SUSPENDED`, `⚫ DEPRECATED`
- `🟢 M` **LMB-99M014**: SUSPENDED rules MUST include reason and date (e.g., "Status: SUSPENDED since 2026-11-24")
- `🟢 M` **LMB-99M015**: DEPRECATED rules MUST be marked with ~~strikethrough~~ and "(DEPRECATED)" suffix
- `🟢 M` **LMB-99M016**: Status changes MUST be documented in commit message

---

## Rule Format

### Structure

`LMB-{GROUP}{SEVERITY}{NNN}` where:

- `GROUP` = category code (`01`-`10`, `99`)
- `SEVERITY` = `M` (MUST) or `S` (SHOULD)
- `NNN` = rule number within group (`001`-`999`)

**Examples:**

- `LMB-01M001` = Git & VCS, MUST, rule #1
- `LMB-07S003` = Testing, SHOULD, rule #3
- `LMB-99M004` = Policy Enforcement, MUST, rule #4

### Severity

| Level      | Code | Meaning                                                                                     |
|------------|------|---------------------------------------------------------------------------------------------|
| **MUST**   | `M`  | Strict requirements. If the rule applies, stop and ask for confirmation before proceeding.  |
| **SHOULD** | `S`  | Best practices. Follow by default; if deviating, document the reason in the commit message. |

### Status

| Status     | Emoji | Meaning                                               |
|------------|-------|-------------------------------------------------------|
| ACTIVE     | `🟢`  | Rule is active and enforced                           |
| SUSPENDED  | `🟠`  | Rule is temporarily paused (includes reason and date) |
| DEPRECATED | `⚫`  | Rule is retired (number reserved, not reused)         |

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
| `09` | Architectural Proposals         |
| `10` | Cross-Role Coordination         |
| `99` | Policy Enforcement (meta-rules) |