---
name: lamb-changelog-collect
description: Two-phase skill for updating [Unreleased] section in CHANGELOG.md by merging git commits, code diffs, and existing content.
---

# Lamb Changelog Collector

## Purpose

This skill safely updates the `[Unreleased]` section in `CHANGELOG.md` by intelligently merging three data sources:

1. **Git commit messages** since last release tag
2. **Actual code changes** (git diff) to understand real modifications
3. **Existing `[Unreleased]` content** that may already contain entries

## Type Taxonomy

Entry types for `[Unreleased]` records — semantic source of truth, aligned with Conventional Commits 1.0.0; `DOC-202` categories map one-to-one onto these types.

**Conventional Commits types:**

| Type | Meaning | Category |
|------|---------|----------|
| `feat` | New functionality | Features |
| `fix` | Bug fixes | Bug Fixes |
| `refactor` | Code only: internal changes without behavior change | Refactoring |
| `docs` | ALL documentation: product (docs/**, README, guides, API reference) AND project meta (contributing, changelog-meta, WRITER-GUIDE, LICENSE) | Documentation |
| `chore` | Maintenance: formatting, pyproject, configs, dev tools and scripts (pre-commit, bump.sh) | Chores |
| `build` | Dependencies and build system (replaces retired `dep`) | Dependencies |
| `test` | Tests and test infrastructure | Tests |

**Project extensions (no Conventional Commits equivalent):**

| Type | Meaning | Category |
|------|---------|----------|
| `break` | Breaking changes — behavior or public-surface changes (in commits expressed via `!` / `BREAKING CHANGE`; kept as a changelog type for readability) | Breaking Changes |
| `deprecate` | Deprecation announcements (analog of the Deprecated section in Keep a Changelog) | Deprecations |
| `ai` | AI-agent configuration and related conventions: `.opencode/**` (agents, rules, skills, commands), architecture proposals, agent conventions (e.g., `architecture/overview.md` Appendix A) | AI |

**Decision rules for ambiguous cases:**
- Code change → `refactor`; behavior / public-surface change → `break` (regardless of the kind of work)
- Product AND meta documentation → `docs`
- `.opencode` config OR architecture proposals / agent conventions → `ai`
- Tests → `test`; pyproject / formatting → `chore`; dev tools / scripts (pre-commit, bump.sh) → `chore`; release / build scripts → `build`; dependencies → `build`

> ⚠️ RETIRED types (2026-12-14): `ref` — code refactoring → `refactor`, reference/docs work → `docs`/`ai`; `dep` → `build`, `tests` → `test`, `tools` → `chore` (Conventional Commits alignment). Do NOT use retired types in new entries. Released sections are never migrated (`DOC-201`); the historical singular `doc:` type in old releases stays as-is.

## Compliance with AGENTS.md

| Rule | Requirement | Implementation |
|------|-------------|----------------|
| `🔴 DOC-201` | Edit [Unreleased] only | Never modify released sections (below `---`) |
| `🔴 DOC-202` | Use standard categories | Breaking Changes, Features, Bug Fixes, Refactoring, Deprecations, Documentation, Dependencies, Chores, Tests, AI |
| `🔴 DOC-203` | Format: `- type: \`module\` - description` | All entries formatted exactly |
| `🔴 DOC-204` | Insert at top of Unreleased | New entries placed after header, merged with existing |
| `🔴 LMB-02M003` | Read file fresh before modify | Phase 2 re-reads CHANGELOG.md before write |
| `🔴 LMB-99M005`, `🔴 LMB-99M006` | Explicit confirmation | Phase 1 requires user "yes" before Phase 2 |

## Three-Source Merge Strategy

### Source 1: Git Commit Messages
```bash
git log <last-tag>..HEAD --oneline
```
- Extract commit type from prefix (feat:, fix:, refactor:, etc.)
- Extract module from commit message
- Use as initial semantic hint

### Source 2: Git Diff Analysis
```bash
git diff <last-tag>..HEAD --stat
git diff <last-tag>..HEAD -- <files>
```
- **Identify actual changed files** — commit messages may be incomplete
- **Understand change scope** — refactor vs feature vs fix
- **Detect breaking changes** — removed APIs, signature changes
- **Validate commit message accuracy** — diff may reveal more than message

### Source 3: Existing [Unreleased] Content
```markdown
## [Unreleased]

- existing: `module` - entry from previous run
```
- **Preserve existing entries** — do not duplicate
- **Detect overlaps** — same module+type may indicate same change
- **Merge intelligently** — add new, keep existing, deduplicate

## Merge Algorithm

### Step 1: Read Existing Content
```markdown
Parse [Unreleased] section:
- Extract existing entries by category
- Build set of (type, module, description) tuples
- Identify gaps in coverage
```

### Step 2: Analyze Git History
```markdown
For each commit since last tag:
1. Parse commit message for type/module/description
2. Get file diff for this commit
3. Validate message against actual changes
4. If message incomplete → infer from diff
5. If message wrong → correct based on diff
```

### Step 3: Classify and Group
```markdown
Categories (priority order) → entry type (see Type Taxonomy):
1. Breaking Changes — removed APIs, signature changes, behavior changes → `break`
2. Features — new functionality → `feat`
3. Bug Fixes — fixes, patches, corrections → `fix`
4. Refactoring — internal code improvements without behavior change → `refactor`
5. Deprecations — deprecated APIs → `deprecate`
6. Documentation — product docs (docs/**, README, guides, API reference) AND project meta docs → `docs`
7. Dependencies — dependency updates → `build`
8. Chores — maintenance, pyproject, formatting, configs, dev tools/scripts → `chore`
9. Tests — tests and test infrastructure → `test`
10. AI — `.opencode/**` config, architecture proposals, agent conventions → `ai`

Note: retired types (`ref`, `dep`, `tests`, `tools`) are never used for new entries (see Type Taxonomy).
```

### Step 4: Deduplicate
```markdown
For each new entry:
1. Check if (type, module) exists in existing content
2. If exists and description matches → skip (already logged)
3. If exists but description differs → merge descriptions
4. If not exists → add as new entry
```

### Step 5: Format and Insert
```markdown
Format: `- type: \`module\` - description`
Insert: After `## [Unreleased]` header, before existing entries
Preserve: All existing entries below new ones
```

## Process Work

### Phase 1: Analysis and Proposal

1. **Read CHANGELOG.md fresh from disk** (`🔴 LMB-02M003`)
2. **Parse [Unreleased] section** — extract existing entries
3. **Find last release tag** — `git describe --tags --abbrev=0`
4. **Analyze git history** — commits + diffs since tag
5. **Merge three sources** — commits + diffs + existing
6. **Classify changes** — by category
7. **Deduplicate** — remove overlaps
8. **Format entries** — `- type: \`module\` - description`
9. **Present proposal** with:
   - New entries to add
   - Existing entries preserved
   - Full preview of resulting [Unreleased] section
10. **Request explicit confirmation**: "Apply these changes to CHANGELOG.md? [yes/no]"

### Phase 2: Apply Changes (`🔴 LMB-99M006`)

**Pre-flight Check (`🔴 LMB-02M003`):**
1. **Re-read CHANGELOG.md from disk** — verify no changes since Phase 1
2. **If file changed:** Abort: "CHANGELOG.md was modified. Re-run analysis?"
3. **If file unchanged:** Proceed with write
4. **Insert formatted block** at top of `[Unreleased]` (after header)
5. **Preserve all existing content** — never recreate file (`🔴 DOC-204`)

**Post-application:**
1. Show confirmation with inserted entries
2. Suggest delegation to @technical-writer for review
3. Offer commit message suggestion (`🔴 LMB-01M004`)

## Coordination with @technical-writer

After skill completes Phase 2:
1. **Notify user** that CHANGELOG updated
2. **Suggest delegation:** "CHANGELOG.md updated with [N] entries. Delegate to @technical-writer for review? [yes/no]"
3. **@technical-writer reviews:**
   - Categorization accuracy
   - Documentation-specific entries not in git history
   - Formatting consistency

## Error Handling

| Error | Action |
|-------|--------|
| No commits since last tag | Check existing [Unreleased]. If empty: "No changes since last release." If has entries: "Existing entries preserved." |
| No [Unreleased] section | Abort: "CHANGELOG.md malformed. Missing [Unreleased] section." |
| No git tags found | Use git root commit as fallback: "No release tags found, analyzing full history." |
| Phase 2 file changed | Abort: "File modified during review. Re-run Phase 1?" |
| User declines confirmation | Abort: "No changes applied." |
| Git not available | Abort: "Git repository not accessible." |

## Output Format

### Phase 1 Output
```
## Proposed [Unreleased] Changes

**Analysis:**
- Last release: <tag>
- Commits analyzed: [N]
- Files changed: [M]
- Existing entries preserved: [K]

**New Entries:**
**Category:**
- type: `module` - description

**Existing Entries (preserved):**
- type: `module` - existing entry

**Resulting [Unreleased] Preview:**
## [Unreleased]

[new entries]
[existing entries]

Apply these changes to CHANGELOG.md? [yes/no]
```

### Phase 2 Output
```
✅ CHANGELOG.md updated

**Summary:**
- New entries added: [N]
- Existing entries preserved: [K]
- Total entries in [Unreleased]: [Total]

Delegate to @technical-writer for review? [yes/no]
```

## Examples

### Example 1: First run after release
```
Existing [Unreleased]: (empty)
Commits: 15 since v3.7.4
Result: All 15 commits formatted and added
```

### Example 2: Mid-release-cycle update
```
Existing [Unreleased]: 3 entries from previous run
Commits: 5 new since previous run
Result: 5 new entries added above 3 existing (total: 8)
```

### Example 3: Overlap detection
```
Existing: - feat: `auth` - add JWT support
Commit: feat: auth - JWT implementation
Result: Detected overlap, merge into single entry with improved description
```

### Example 4: Diff reveals more than message
```
Commit message: "fix: minor improvements"
Git diff: Changes to `lamb.middleware.security`
Result: Reclassify as `- fix: \`lamb.middleware.security\` - security middleware improvements`
```
