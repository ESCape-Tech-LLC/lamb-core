# Documentation Requirements

**Purpose:** Quality standards and values for Lamb framework documentation.

**Status:** Active  
**Last Updated:** 2026-12-11  
**Next Review:** Q1 2027  
**Rule System:** Two-level — global rules in `AGENTS.md`, domain rules `DOC-001`–`DOC-204` in `.opencode/agents/technical-writer.md` (this file is enforced via `🔴 DOC-101`)

---

## Core Values

These three values guide all documentation decisions:

### 1. Completeness (Полнота) 📚

**Goal:** All public APIs and features documented.

**Definition:**
- Every public module has documentation
- All functions/classes have examples
- Configuration options are listed
- Error cases are covered
- Cross-references link related topics

**Target:** 90%+ coverage of public APIs

**Checklist:**
- [ ] All public modules documented
- [ ] All functions/classes have examples
- [ ] Configuration options listed
- [ ] Error cases covered
- [ ] Cross-references to related docs

---

### 2. Conciseness (Лаконичность) ✂️

**Goal:** Clear, direct documentation without fluff.

**Definition:**
- Active voice preferred
- One concept per paragraph
- Code examples over prose
- Tables for comparisons
- No redundancy between documents
- No unnecessary introductions

**Target:** Readers find answers in <30 seconds

**Guidelines:**
```markdown
# ✅ Good
## Configuration

```python
LAMB_SETTING = "value"  # Description
```

# ❌ Bad
## Configuration

In this section, we will explore the various configuration options
that are available to users. It is important to note that...
```
```

---

### 3. Structure (Структурность) 🏗️

**Goal:** Consistent, predictable organization.

**Definition:**
- Follow `ARTICLE_TEMPLATE.md` structure
- Consistent formatting across docs
- Predictable section ordering
- Clear hierarchy and navigation

**Standard Structure:**
1. Overview (1-2 sentences)
2. Configuration (if applicable)
3. Usage examples
4. API reference
5. Settings reference
6. Best practices
7. Troubleshooting
8. Related documentation

**Template:** See `docs/ARTICLE_TEMPLATE.md`

---

## Quality Metrics

### Documentation Quality Score

| Criterion | Weight | Target | Current |
|-----------|--------|--------|---------|
| **Completeness** | 25% | 90% | 85% |
| **Accuracy** | 25% | 95% | 95% |
| **Examples** | 20% | 95% | 95% |
| **Cross-references** | 15% | 90% | 90% |
| **Troubleshooting** | 10% | 85% | 85% |
| **Best Practices** | 5% | 90% | 90% |

**Overall Target:** 90/100  
**Current Score:** 90/100

**Calculation:**
```
Score = Σ(Criterion × Weight)
Example: 85%×0.25 + 95%×0.25 + 95%×0.20 + 90%×0.15 + 85%×0.10 + 90%×0.05 = 90.5%
```

---

### Coverage Targets

| Category | Target | Current | Status |
|----------|--------|---------|--------|
| **Core** | 100% | 100% | ✅ |
| **Services** | 100% | 100% | ✅ |
| **Utilities** | 80% | 70% | ⚠️ |
| **Types** | 80% | 40% | ⚠️ |
| **Middleware** | 90% | 89% | ✅ |
| **Contrib** | 50% | 13% | ⚠️ |
| **Advanced** | 100% | 100% | ✅ |
| **Reference** | 100% | 100% | ✅ |

**Overall Target:** 85%  
**Current:** 85%

---

## Documentation Standards

### Code Examples

**Requirements:**
- ✅ Copy-paste ready
- ✅ Import statements included
- ✅ Realistic variable names
- ✅ Show expected output
- ✅ Cover common use cases

**Example:**
```python
# ✅ Good
from lamb.utils.validators import validate_email

email = validate_email("user@example.com")

# ❌ Bad (missing imports)
email = validate_email(data.get("email"))
```

---

### Cross-References

**Requirements:**
- ✅ Link to related documents
- ✅ Use relative paths (`../core/models.md`)
- ✅ Descriptive link text
- ✅ "See also" sections

**Example:**
```markdown
> **See also:** 
> - [Models](../core/models.md) — SQLAlchemy model definitions
> - [Views](../core/views.md) — Using models in REST views
```

---

### Troubleshooting Sections

**Requirements:**
- ✅ Common errors covered
- ✅ Clear solutions provided
- ✅ Error messages included
- ✅ Configuration fixes shown

**Structure:**
```markdown
### Issue: [Problem description]

**Cause:** [Root cause]

**Solution:**
```python
# Fix code
```
```

---

## Review Process

### Before Publishing

1. **Code Accuracy Check**
   - [ ] Verify all code examples against actual implementation
   - [ ] Test copy-paste examples
   - [ ] Check function signatures match code

2. **Completeness Check**
   - [ ] All public APIs documented
   - [ ] Configuration options listed
   - [ ] Error cases covered

3. **Consistency Check**
   - [ ] Follows `ARTICLE_TEMPLATE.md` structure
   - [ ] Consistent formatting
   - [ ] No contradictions between documents

4. **Redundancy Check**
   - [ ] No duplicate content between docs
   - [ ] Cross-references instead of repetition
   - [ ] Single source of truth for each topic

---

## Session Requirements

### At Session Start

1. **Read this file** — Understand quality standards
2. **Read `lamb/` source** — Verify APIs before documenting (`DOC-004`)
3. **Check current metrics** — Review coverage analysis
4. **Prioritize gaps** — Focus on high-impact improvements

### During Session

1. **Follow Core Values** — Completeness, Conciseness, Structure
2. **Use templates** — `ARTICLE_TEMPLATE.md` for structure
3. **Add cross-references** — Link related documents
4. **Test examples** — Verify code works

### Before Commit

1. **Verify code accuracy** — Match actual implementation
2. **Check cross-references** — No broken links
3. **Ensure no redundancy** — Single source of truth
4. **Update CHANGELOG** — via `@lamb-changelog-collect` skill (`DOC-201`–`DOC-204`)

---

## Maintenance

### Update Triggers

Update documentation when:
- ✅ New features added
- ✅ API signatures change
- ✅ Configuration options change
- ✅ Bugs fixed that affect usage
- ✅ Best practices evolve

### Version Tracking

- Document version-specific features
- Mark deprecated items clearly
- Provide migration guides for breaking changes

---

## Tools & Resources

### Templates

- `docs/ARTICLE_TEMPLATE.md` — Standard document structure

### Related Files

- `AGENTS.md` — Global agent rules (two-level rule system)
- `.opencode/agents/technical-writer.md` — Domain rules (`DOC-001`–`DOC-204`) and role workflow
- `.opencode/AGENT_TEMPLATE.md` — Role file template
- `CHANGELOG.md` — Version history
- `pyproject.toml` — Project metadata

---

## Enforcement

### Automatic Checks

At the start of each documentation session:
1. Read this file
2. Check current quality metrics
3. Prioritize gaps based on targets

### Manual Reviews

Before major releases:
1. Full coverage audit
2. Quality score recalculation
3. Gap analysis and planning

---

## History

| Date | Event | Score | Coverage |
|------|-------|-------|----------|
| 2026-12-02 | Initial baseline | 75/100 | 75% |
| 2026-12-02 | Redundancy fix | 95/100 | 78% |
| 2026-12-02 | Integration depth | 97/100 | 80% |
| 2026-12-02 | Comprehensive analysis | 87/100 | 82% |
| 2026-12-02 | Final updates | 89/100 | 85% |
| 2026-12-11 | Two-level rule system alignment; fixed example import and score arithmetic | 90/100 | 85% |

---

**Owner:** `@technical-writer`  
**Stakeholders:** `@developer`, `@architect`, `@test-engineer`, `@breaking-guard`, `@agents-maintainer`
