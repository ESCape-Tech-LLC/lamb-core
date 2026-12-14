---
description: Full audit of agent configurations for contradictions, duplications, and compliance
subagent: false
---

# Agent Configuration Audit

**Portable command for OpenCode v2 projects.**

Follow project's `AGENTS.md` (or equivalent global rules file).

---

## Scope

### Core Files (Always Audit)

| File | Purpose |
|------|---------|
| `AGENTS.md` | Global rules — source of truth |
| `AGENTS_RULES_DEPRECATED.md` | Deprecated global rules registry (if exists) |
| `opencode.jsonc` | Global permissions, MCP |
| `.opencode/opencode.jsonc` | Machine-local config: model, MCP, references (if exists) |
| `.opencode/AGENT_TEMPLATE.md` | Template reference (if exists) |

### Agent Files (Discover Dynamically)

**Do NOT hardcode agent list.** Discover all `.md` files in `.opencode/agents/`:

```
.opencode/agents/*.md
```

Cross-reference discovered agents with `AGENTS.md` table (section "Agent Roles" or equivalent) to detect:
- Orphaned agents (file exists but not in table)
- Missing agents (in table but file missing)

---

## Audit Checklist

### 1. Rule Contradictions

- [ ] Conflicting rules between global (`AGENTS.md`) and domain rules (`.opencode/agents/*.md`)
- [ ] Contradictions between different agents' rules
- [ ] Rule numbers reused or not unique
- [ ] Deprecated rules marked correctly:
  - GLOBAL: moved to `AGENTS_RULES_DEPRECATED.md` with ~~strikethrough~~
  - DOMAIN: inline with ⚫ and "(DEPRECATED)"

### 2. Rule Duplications

**Scope:** Entire file content, not just rules section.

- [ ] Rules duplicated between global and domain configs
- [ ] Same logic duplicated across multiple agent files (e.g., database tools, Docker orchestration)
- [ ] Duplicated text in Profiles, Practices, Coordination sections
- [ ] Redundant permissions or workflows
- [ ] Cross-role coordination duplicated instead of referencing shared rule

**Method:** Search for repeated phrases (3+ words) across files using `grep`.

### 3. Template Compliance

**Read `.opencode/AGENT_TEMPLATE.md` fresh at audit start** — structure may evolve.

Verify each agent file contains required sections:

- [ ] Frontmatter (`description`, `mode`, `permissions`)
- [ ] Title + "Follow `AGENTS.md` strictly"
- [ ] A. Role Rules
- [ ] B. Profiles of Operation
- [ ] C. Cross-Role Coordination
- [ ] D. Role-Specific Practices
- [ ] E. Temporary Files

Compare against current template structure.

### 4. Rule Formatting

**First: detect project's rule prefix from `AGENTS.md`** (e.g., `ESI-`, `PROJ-`, etc.).

**Skip tautological checks** (agent already enforces via its own rules). Focus on:

- [ ] RFC 2119 keywords present in rule text: "MUST" (🔴), "SHOULD" (🟢), "MAY" (⚪)
- [ ] Severity emoji matches keyword: 🔴=MUST, 🟢=SHOULD, ⚪=MAY, ⚫=DEPRECATED
- [ ] Rule references use single backticks: `` `{PREFIX}-xxx` `` (detected prefix)
- [ ] Rule numbering consistent (e.g., offset-by-100: Group 1 (001–100), Group 2 (101–200))

### 5. Circular References

**Search entire file content**, not just `@see` blocks:

- [ ] Circular `@see` references (A→B→A)
- [ ] Rule cross-references forming cycles
- [ ] Self-referencing rules
- [ ] Broken references (rule doesn't exist in global or domain file)

**Method:** Build reference graph, detect cycles.

### 6. Permission Consistency

- [ ] Permissions align with agent responsibilities from global table
- [ ] Overly broad permissions (e.g., `subagent: "*": allow` for narrow-scope agents)
- [ ] Shell commands explicitly listed (no wildcards unless justified)
- [ ] `edit` permissions match scope from global "Edit Scope" column
- [ ] `opencode.jsonc` global permissions don't conflict with agent frontmatter

### 7. Agent Registry Consistency

- [ ] All `.opencode/agents/*.md` files listed in `AGENTS.md` table
- [ ] All agents in `AGENTS.md` table have corresponding `.md` file
- [ ] `mode` in frontmatter matches global table (`all`, `subagent`, `primary`)
- [ ] `description` in frontmatter matches "Responsibility" column

---

## Output Format

Present the audit report directly in chat — no file output.

Skeleton:

```markdown
# Agents Audit — {project}
{YYYY-MM-DD} · {N} files audited · {total} issues (🔴 x · 🟢 y · ⚪ z)

| File | Type | Issues |
|------|------|--------|
| AGENTS.md | core | 🔴1 🟢2 ⚪1 |
| opencode.jsonc | core | ✅ |
| architect.md | agent | 🟢3 ⚪1 |

### 🔴 MUST (1)
1. **AGENTS.md:18** [Contradictions] — {issue} → {fix} ({refs})

### 🟢 SHOULD (9)
2. **architect.md:50 ↔ developer.md:82** [Duplications] — {issue} → {fix} ({refs})

### ⚪ MAY (5)
…
```

Rules:
- **Header:** exactly 2 lines (title + counters). No overall verdict (✅/⚠️/🔴) — severity groups and counts convey priority.
- **Files:** ONE table for the whole audit scope — core files first, then agent files (discovered dynamically). `Issues` = severity counts or ✅; a finding touching several files is counted in the primary one, so column totals equal the header counts. No notes column.
- **Issues:** one line per finding — `**{file}:{line}** [{Category}] — {issue} → {fix} ({rule refs})`. Detail lives in the audited files, not in the report: if a finding does not fit one line — split it. Numbering continuous across groups; groups with zero issues are omitted entirely.
- **No duplication:** there is NO separate "Action Items" section — the Issues list IS the action list.
- **Zero issues:** after the table write one line `All checks passed ✅` and stop.

---

## Execution

1. **Discover** — List `.opencode/agents/*.md`, read `AGENTS.md` table
2. **Detect** — Extract project's rule prefix from `AGENTS.md` (e.g., `ESI-`, `PROJ-`)
3. **Read** — All core files + agent files fresh
4. **Build** — Reference graph for circular detection
5. **Grep** — Search for duplicated phrases across files
6. **Compare** — Frontmatter vs `AGENTS.md` table
7. **Present** — Full report in chat (no file)

---

## Post-Audit

After presenting findings:

1. Ask user which issues to fix (🔴 only / all / specific)
2. If confirmed, apply fixes using `edit` tool
3. Verify changes with `git diff`

---

## Portability Notes

This command is designed for projects with consistent agent structure.

| Element | Portable? | Notes |
|---------|-----------|-------|
| `.opencode/agents/*.md` | ✅ | Standard OpenCode v2 structure |
| `AGENTS.md` | ✅ | Global rules file |
| `AGENTS_RULES_DEPRECATED.md` | ✅ | Deprecated rules registry |
| `opencode.jsonc` | ✅ | OpenCode v2 config |
| `.opencode/AGENT_TEMPLATE.md` | ✅ | Agent template |
| Structure (A/B/C/D/E) | ✅ | Consistent across projects |
| RFC 2119 + emoji | ✅ | Standard convention |
| Rule prefix | ✅ | **Auto-detected from `AGENTS.md`** |

**No adaptation required** — command automatically detects project's rule prefix from `AGENTS.md`.

**Optional adaptation:**

- If global rules file has different name (e.g., `RULES.md`), update references

---

**Start audit now.**
