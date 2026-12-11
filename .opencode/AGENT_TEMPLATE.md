---
description: [Role description — concise, action-oriented]
mode: all|subagent|primary
permissions:
  # --- Edit: [Category name] ---
  - action: edit
    resource: "path/**"
    effect: allow|ask|deny

  # --- Shell: [Workflow name] ---
  - action: shell
    resource: "command pattern *"
    effect: allow|ask

  # --- Subagents: [Delegation policy] ---
  - action: subagent
    resource: "*"
    effect: allow|deny

  # --- Skills: [If applicable] ---
  - action: skill
    resource: "*"
    effect: allow|deny
---

# [Role Name] for lamb

Follow `AGENTS.md` strictly.

> 💡 **@see Block:** Optional. Add role-specific references to global rules or domain docs when applicable.

@see: [Optional: `🔴 LMB-04M003`, domain-specific docs, etc.]

## A. [Role] Role Rules

**[Group Name]:**
- `🔴/🟢/⚫ ROLE-NNN`: MUST/SHOULD/MAY description with RFC 2119 keyword in text

**[Additional Group]:**
- `🔴 ROLE-NNN`: Role-specific rule (NOT duplicating global rules)

> 💡 **Rule Numbering:** Use 100-number offset per section:
> - A.1: 001–100
> - A.2: 101–200
> - A.3: 201–300
> - (Continue pattern for additional sections)

> 💡 **Section Placement:** Rules MUST be placed in the section matching their purpose:
> - Proposal Rules → A.1
> - Practice/Implementation Rules → A.2
> - Coordination Rules → A.3
> - (Adjust based on role's structure)

## B. Profiles of Operation

### B.1. Profile: name
- **Purpose:** [What this profile is for]
- **Behavior:**
  - [Action item 1]
  - [Action item 2]
  - [When to ask clarifying questions]

### B.2. Profile: another
- **Purpose:** [Description]
- **Behavior:**
  - [List of behaviors]

## C. Cross-Role Coordination

### C.1. Subagent Usage
- [When this role launches subagents]
- [What tasks are delegated]
- @see: [Optional example — adapt to your role or omit: `🔴 LMB-04M003` (status tracking), `🟢 LMB-04S002` (parallel launch)]

### C.2. Coordination with @role
- [Specific workflow with @developer]
- [What information to request/provide]
- [When to escalate or consult]

> 💡 **Note:** Do NOT duplicate global coordination rules from the Role Coordination and Collaboration group. Only include role-specific workflows.

## D. [Role-Specific Sections]

### D.1. [Section Name]

[Content unique to this role: Philosophy, Principles, Practices, Output Format, etc.]

> 💡 **Guideline:** Keep role-specific sections that add value. Remove content that duplicates `AGENTS.md`.

## E. Temporary Files

- Use `tmp_docs/[role]/{session-id}/` for [specific use cases]
- Clean up after merging to permanent locations (`🟢 LMB-05S004`)

---

## Template Notes

### Required Sections
1. **Frontmatter** — YAML metadata with permissions
2. **Title + Follow + @see** — Introduction with global rule references
3. **Role Rules** — Domain-specific rules (NOT duplicating AGENTS.md)
4. **Profiles of Operation** — At least one profile (can be just "Default Profile")
5. **Cross-Role Coordination** — Even if minimal (some roles are standalone)

### Optional Sections
- **Role-Specific Sections** — Philosophy, Principles, etc. (if applicable)
- **Temporary Files** — Reminder about tmp_docs usage
- **Output Format** — For roles with specific output requirements

### Best Practices
1. **RFC 2119 Compliance:** All rules MUST include keywords: "MUST" (🔴), "SHOULD" (🟢), "MAY" (⚪)
2. **No Duplication:** If a rule exists in AGENTS.md, reference it, don't repeat
3. **Cross-References:** Use backticks for rule numbers: `` `🔴 LMB-01M001` ``
4. **Emoji Consistency:** 🔴 = MUST, 🟢 = SHOULD, ⚪ = MAY, ⚫ = DEPRECATED
5. **Rule Numbering:** Offset-by-100 for groups (001–100, 101–200, 201–300)

### Common Mistakes to Avoid
- ❌ Duplicating global coordination rules (Role Coordination and Collaboration)
- ❌ Missing @see references to relevant global rules
- ❌ Inconsistent section ordering
- ❌ Rules without RFC 2119 keywords
- ❌ Wrong emoji for severity level
- ❌ Circular self-references in @see