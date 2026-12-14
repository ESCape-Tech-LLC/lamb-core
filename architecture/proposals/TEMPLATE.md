# AP-XXX: Brief Proposal Title

> **Target Version: vX.Y** — Specify the target version (e.g., v3.x for backward-compatible, v4.0 for breaking changes)

## Table of Contents

- [A. Status & Annotation](#a-status--annotation)
- [B. Problem](#b-problem)
- [C. Implementation Requirements](#c-implementation-requirements)
- [D. Solution Overview](#d-solution-overview)
- [E. Benefits & Drawbacks](#e-benefits--drawbacks)
- [F. Decisions Required](#f-decisions-required)
- [G. Implementation & Release Strategy](#g-implementation--release-strategy)
- [H. Success Metrics](#h-success-metrics)
- [I. Decision Points Summary](#i-decision-points-summary)
- [J. Related Tasks](#j-related-tasks)
- [K. Owner & Dates](#k-owner--dates)
- [Appendix A: ...](#appendix-a-)

---

## A. Status & Annotation

### A.1 Status
**New** | **Draft** | **In Review** | **Approved** | **Implemented** | **Rejected**

### A.2 Target Version
**lamb vX.Y** — Specify version and whether it's MAJOR/MINOR/PATCH

**Rationale for vX.Y (not other version):**
- List specific reasons for version choice
- For MAJOR: breaking changes, structural refactoring
- For MINOR: new features, backward-compatible
- For PATCH: bug fixes only

**What is NOT breaking:**
- List what remains backward compatible
- Clarify scope of changes

### A.3 Annotation
Brief description of the proposal essence (2-3 sentences)

---

## B. Problem

Description of the problem the proposal solves. Include:
- Current state and its issues
- Impact on developers/users
- Code references (file:line) where applicable

---

## C. Implementation Requirements

All changes must meet the following requirements:
- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (except documented breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`

---

## D. Solution Overview

Detailed description of the proposed solution.

### D.1 [Component/Feature Name]

Description of the first component or feature.

### D.2 [Component/Feature Name]

Description of the second component or feature.

### D.3 [Additional Components]

Add more subsections as needed.

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Benefit 1** | Description of impact |
| **Benefit 2** | Description of impact |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Drawback 1** | How to mitigate |
| **Drawback 2** | How to mitigate |

---

## F. Decisions Required

This section contains all decisions requiring stakeholder approval before implementation.

**For proposals with open decisions:** Use the format below with options and recommendations.

**For proposals with approved decisions:** List each decision with its final outcome.

### F.1 [Decision Topic 1]

**Decision #X:** Brief description of what needs to be decided.

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | Description | Pros | Cons |
| **B** | Description | Pros | Cons |

**Recommendation:** Preferred option with rationale.

### F.2 [Decision Topic 2]

Additional decisions as needed.

---

## G. Implementation & Release Strategy

### G.1 Release Strategy

> **Version Strategy** — Describe whether this is a gradual migration or clean break.

| Aspect | Approach |
|--------|----------|
| **Version** | vX.Y → vX.Z (MINOR/PATCH) or v3.x → v4.0 (MAJOR) |
| **Deprecation** | Deprecation cycle or immediate removal |
| **Migration** | Documentation-driven, automated tools, or manual |

**Rationale:** Why this approach was chosen.

### G.2 Documentation Strategy

Documentation will include:
1. **Migration Guide** — Before/After examples
2. **API Documentation** — Updated for new version
3. **Code Examples** — Usage patterns

### G.3 Implementation Checklist

- [ ] Task 1
- [ ] Task 2
- [ ] Task 3

---

## H. Success Metrics

- [ ] Metric 1 (quantifiable)
- [ ] Metric 2 (quantifiable)
- [ ] Metric 3 (quantifiable)

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Question 1? | **Decision** | ✅ Approved / ⏳ TBD |
| 2 | Question 2? | **Decision** | ✅ Approved / ⏳ TBD |

---

## J. Related Tasks

- [ ] Task 1
- [ ] Task 2
- [ ] Task for @role: Description

---

## K. Owner & Dates

### K.1 Owner
Principal Python Framework Architect & [Co-authors]

### K.2 Creation Date
DD Month YYYY

### K.3 Last Updated
DD Month YYYY

---

## Appendix A: [Title]

Additional supporting material, examples, or detailed analysis.

### A.1 [Subsection]

Content as needed.
