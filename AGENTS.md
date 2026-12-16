# AGENTS.md

## Context

- **Hybrid Workflow:** OpenCode CLI for AI agents + PyCharm for manual edits, code review, and Git commits
- **Stack:** Python 3.14+ (`uv`), Django-based async-first framework, Rust (`PyO3` + `maturin`), `ruff`, `pytest`
- **Tools:** OpenCode native tools (`read`, `edit`, `write`, `bash`, `glob`, `grep`), terminal, and `jetbrains-pycharm__*` MCP tools

---

## Rule System Overview

This project uses a two-level rule system:

| Level | Location | Scope | Purpose | Example |
|-------|----------|-------|---------|---------|
| **Global Rules** | `AGENTS.md` | All agents | Universal policies (Git, file safety, dependencies, coordination) | `🔴 LMB-01M001` (Git), `🔴 LMB-02M001` (File Safety) |
| **Domain Rules** | `.opencode/agents/{role}.md` | Specific role | Role-specific practices (proposal templates, testing patterns, documentation standards) | `🔴 ARCH-001` (architect), `🟢 DEV-001` (developer) |

---

## 01 — Git & VCS

- `🔴 LMB-01M001`: MUST NOT execute `git commit`, `push`, `add`, `reset`, `rebase`, `amend`, or any VCS mutation (terminal or PyCharm)
- `🔴 LMB-01M002`: MUST NOT execute release scripts (`bump.sh`, `bumpversion`) or modify version in `pyproject.toml`/`VERSION`/`lamb/__init__.py`
- `🔴 LMB-01M003`: Git operations MUST be read-only: `status`, `diff`, `log`, `show`, `describe` only
- `🔴 LMB-01M004`: MUST leave files unstaged for manual review/commit in PyCharm; provide suggested commit message

---

## 02 — File Safety

- `🔴 LMB-02M001`: MUST use targeted `edit` patches, not full-file rewrites (`write` on existing files)
- `🔴 LMB-02M002`: MUST make minimal changes; preserve formatting, structure, and comments
- `🔴 LMB-02M003`: MUST perform pre-flight check: verify existence → `read` fresh → plan → confirm → `edit`
- `🔴 LMB-02M004`: MUST use OpenCode native tools (`read`, `edit`, `write`); shell commands for file operations (`cat`, `sed`, `echo >`) are FORBIDDEN
- `🔴 LMB-02M005`: Agents MUST NOT prefix shell commands with `cd <project_root>` (the shell tool already executes in the project root)
- `🟢 LMB-02S006`: When accessing sibling repositories (e.g., `../project-docker`, `../project-frontend`), agents SHOULD pass relative paths directly to commands instead of chaining `cd && ...`

---

## 03 — Dependencies

- `🔴 LMB-03M001`: `pyproject.toml` — New dependencies MUST be categorized: `dependencies` — runtime, `dev` — dev/test tools, `optional-dependencies` — optional features
- `🟢 LMB-03S002`: SHOULD keep dependencies minimal; optional heavy drivers under `optional-dependencies`
- `🔴 LMB-03M003`: Dependencies MUST be added/removed exclusively via `uv add` / `uv remove` (categorization via `--dev` / `--optional` flags per `🔴 LMB-03M001`); MUST NOT hand-edit dependency entries in `pyproject.toml` or bypass with `uv pip install` / `pip install`; these commands require explicit user approval (permission `ask`)
- `🔴 LMB-03M004`: Dependency management is reserved for @developer (runtime/dev dependencies) and @test-engineer (test dependencies); other agents MUST NOT run `uv add` / `uv remove` and MUST delegate dependency changes to @developer or @test-engineer

---

## 04 — Role Coordination and Collaboration

- `🔴 LMB-04M001`: Changes affecting public Python interfaces MUST be accompanied by a task for documentation updates
- `🟢 LMB-04S002`: Parent agents SHOULD launch subagents in parallel when tasks are independent
- `🔴 LMB-04M003`: Parent agents MUST track status of all launched subagents

---

## 05 — Temporary Files & Scratch Space

- `🔴 LMB-05M001`: All temporary drafts, scratch notes, and work-in-progress documents MUST be written exclusively to `tmp_docs/{agent-role}/{session-id}/`
- `🔴 LMB-05M002`: Session folders MUST be named `{session-id}` (e.g., `ses-abc123`) to prevent cross-session collisions. The session ID MUST be obtained exclusively via the exact command `echo $OPENCODE_SESSION_ID` (globally pre-approved; exact match — variants such as `echo ${OPENCODE_SESSION_ID}` do NOT match the permission); MUST NOT probe OpenCode storage or session/config directories to discover one's own session identifier
- `🔴 LMB-05M003`: Agents MUST provide explicit chat links when creating temporary files (e.g., "Draft saved to `tmp_docs/developer/ses-abc123/refactoring.md`")
- `🟢 LMB-05S004`: SHOULD clean up `tmp_docs/{agent-role}/{session-id}/` after merging changes into final destination files
- `🟢 LMB-05S005`: SHOULD use `tmp_docs/` for collaborative review before moving finalized documents to permanent locations

---

## 06 — MCP & Integrations

- `🔴 LMB-06M001`: MUST use MCP tools (PyCharm, etc.) for database queries, schema introspection, and IDE operations. Direct database access via shell scripts (`psql`, `mysql`, etc.) is FORBIDDEN
- `🟢 LMB-06S002`: New MCP integrations SHOULD be documented in this section with tool names and allowed operations

---

## 11 — Local Context & Reference Projects

- `🔴 LMB-11M001`: Every agent MUST read `.local-references.md` when acting on reference projects and refer to them by codenames only
- `🔴 LMB-11M002`: Real project names MUST NEVER appear in library code, documentation, or architectural proposals
- `🔴 LMB-11M003`: `.local-references.md` MUST be in `.gitignore` and never committed

---

## 99 — Policy Enforcement

- `🔴 LMB-99M001`: MUST reference rule numbers in actions (e.g., "Applying `🔴 LMB-02M002`")
- `🔴 LMB-99M002`: MUST stop and ask if action would violate a rule
- `🔴 LMB-99M003`: Rule numbers MUST never be reused (even if deprecated)

### Confirmation Checkpoint

- `🔴 LMB-99M004`: MUST list specific files/operations to be affected before any file/VCS/infrastructure action
- `🔴 LMB-99M005`: MUST ask explicit confirmation: "Proceed with [action]? [yes/no]" before any file/VCS/infrastructure action
- `🔴 LMB-99M006`: MUST wait for user confirmation before executing any file/VCS/infrastructure action
- `🔴 LMB-99M007`: MUST apply confirmation checkpoint even after execution commands ("действуй", "выполняй", "go", "do it")

### Rule Status Model

- `🔴 LMB-99M008`: Rule status MUST be explicitly marked: 🔴 ACTIVE, ⚫ DEPRECATED
- `🔴 LMB-99M009`: Status changes MUST be documented in commit message

---

## Rule Format

### Structure

`LMB-{GROUP}{SEVERITY}{NNN}` where:

- `GROUP` = category code (`01`-`06`, `11`, `99`; groups `07`-`10` are retired — numbers MUST NOT be reused per `🔴 LMB-99M003`)
- `SEVERITY` = `M` (MUST per RFC 2119) or `S` (SHOULD per RFC 2119) — **must match the rule's actual severity**
- `NNN` = sequential rule number within group (`001`-`999`), **including deprecated rules in the count**

**Examples:**

- `LMB-01M001` = Git & VCS, MUST, rule #1
- `LMB-04S002` = Role Coordination, SHOULD, rule #2
- `LMB-99M004` = Policy Enforcement, MUST, rule #4

### Severity

| Level      | Code | Color | Meaning                                                                                     |
|------------|------|-------|---------------------------------------------------------------------------------------------|
| **MUST**   | `M`  | 🔴   | Strict requirements. If the rule applies, stop and ask for confirmation before proceeding.  |
| **SHOULD** | `S`  | 🟢   | Best practices. Follow by default; if deviating, document the reason in the commit message. |
| **MAY**    | `—`  | ⚪   | Optional. Domain rules only; global rule IDs use `M`/`S` severity codes per Structure above. |

### Status

| Status     | Color | Meaning                                               |
|------------|-------|-------------------------------------------------------|
| ACTIVE     | 🔴/🟢/⚪ | Rule is active and enforced (color by severity)     |
| DEPRECATED | ⚫    | Rule is retired (number reserved, not reused)         |

### Deprecated Rules

Deprecated rules are moved to `AGENTS_RULES_DEPRECATED.md` to keep active rules clean while maintaining historical continuity and sequential numbering. Deprecated domain rules stay in their role files, marked inline with ⚫ and a `DEPRECATED —` prefix.

### Category Codes

| Code | Group                           |
|------|---------------------------------|
| `01` | Git & VCS                       |
| `02` | File Safety                     |
| `03` | Dependencies                    |
| `04` | Role Coordination and Collaboration |
| `05` | Temporary Files & Scratch Space |
| `06` | MCP & Integrations              |
| `11` | Local Context & Reference Projects |
| `99` | Policy Enforcement              |

### Domain Rule Format

Domain rules live in `.opencode/agents/{role}.md` and use `{ROLE}-{NNN}` (e.g., `🔴 ARCH-203`, `🔴 DEV-006`):

- `ROLE` = role prefix: `ARCH`, `DEV`, `TEST`, `DOC`, `GUARD`, `META`
- `NNN` = 100-number offset per section (A.1: `001`-`100`, A.2: `101`-`200`, A.3: `201`-`300`, ...)
- Severity uses the same RFC 2119 emoji/code as global rules (🔴 MUST, 🟢 SHOULD, ⚪ MAY)
- Deprecated domain rules are marked inline with ⚫ and a `DEPRECATED —` prefix (`META-105`); they stay in the role file, NOT moved to `AGENTS_RULES_DEPRECATED.md`

See `.opencode/AGENT_TEMPLATE.md` for the full role-file structure.

---

## Agent Roles

| Role | Responsibility | Mode |
|------|---------------|------|
| **architect** | Architecture, RFCs, ADRs, design patterns | `all` |
| **developer** | Core Python development, Rust (PyO3) offloading | `all` |
| **test-engineer** | Testing, QA, pytest, coverage | `all` |
| **breaking-guard** | Backward compatibility audit (read-only) | `subagent` |
| **technical-writer** | Documentation, docs as code | `all` |
| **agents-maintainer** | Agent configuration, OpenCode v2, rule system | `primary` |

> 💡 **Edit Scope:** See `.opencode/agents/{role}.md` permissions section for exact edit scope.