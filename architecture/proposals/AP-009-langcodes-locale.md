# AP-009: Langcodes Locale — Simple Single-Engine BCP 47 Locale Handling

> **Target Version: v3.8** — MINOR release carrying documented breaking changes, per project convention for breaking acceptance (see §A.2).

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
- [Appendix A: Industry Practice Research](#appendix-a-industry-practice-research)
- [Appendix B: Cross-Project Usage Inventory](#appendix-b-cross-project-usage-inventory)
- [Appendix C: Verified Engine Facts](#appendix-c-verified-engine-facts)
- [Appendix D: Rejected Options](#appendix-d-rejected-options)
- [Appendix E: Feasibility Review Record & Conventions](#appendix-e-feasibility-review-record--conventions)

---

## A. Status & Annotation

### A.1 Status
**Implemented** — All decisions F.1–F.6 approved by stakeholder (Vladimir Konev, 2026-12-16); implementation complete per §G.3 (characterization tests first, then implementation + tests; dependencies last; @breaking-guard audit per ARCH-203 — COMPATIBLE-WITH-DISCLOSURES); docs track complete. Remaining: v3.8 release + host coordination (§J).

**Implementation sign-off (2026-12-17):**
- Implementation complete: `LambLocale` thin wrapper over `langcodes` — constructor single parse path, `en-US-posix` shim pin (D-SHIM), unbounded `Unicode` storage (F.2), `LanguageTagError` contract with boundary wrappers unchanged, setting rename + `VALID_SEPS` removal; `babel` removed from the dependency set (zero references in `lamb/` and `pyproject.toml`).
- Test surface green: 71 contract tests (`tests/unit/types/test_lamb_locale_contract.py`, incl. D-SHIM pins + @breaking-guard §3 coverage); `uv run pytest tests/unit/types` → `233 passed, 1 skipped`; `uv run pytest tests/unit` → `1367 passed, 1 skipped` (characterization suite skips at collection level after babel removal — double gate worked as designed); `ruff check .` + `ruff format --check .` clean (project config).
- `🔴 ARCH-203` @breaking-guard audit (2026-12-17) → **COMPATIBLE-WITH-DISCLOSURES**: contract-faithful, zero undocumented deviations, zero blockers; disclosures D-1/D-2/D-3 folded into §G.2 migration-guide scope.
- `🔴 ARCH-202` @developer feasibility consultation: recorded in Appendix E (2026-12-15); design decisions D-SHIM/D-BIND/D-DEFAULT-VALUE/D-COMPONENTS approved by parent (2026-12-16).
- Docs track complete (2026-12-17, @technical-writer): migration guide `docs/guides/migration-v3.8.md` (block-numbered v3.8 guide; Block 1 = locale: compact before/after table + behavior notes + generic checklist; disclosures D-1/D-2/D-3 folded in as unlabeled facts, per-host inventory lives in Appendix B), custom-type recipe `docs/guides/custom-locale-types.md` (authoritative final recipe), `docs/reference/types.md` (+ stale `LocaleType` section fix), `docs/reference/settings.md` (rename + `VALID_SEPS` row removal), `CHANGELOG.md` `[Unreleased]` (DOC-201–204).
- Remaining: host coordination (§J); v3.8 release.

### A.2 Target Version
**lamb v3.8** — MINOR

**Rationale for v3.8 (not other version):**
- Current release is 3.7.4 (`pyproject.toml:9`); 3.8 is the next MINOR slot.
- This project accepts breaking changes in MINOR releases (breaking → MAJOR/**MINOR**, never PATCH; precedent: AP-007 targets "v3.8 / v4.0").
- Transparency note: `architecture/proposals/TEMPLATE.md` suggests v4.0 for breaking changes. The stakeholder explicitly chose 3.8 on 2026-12-15. The proposal remains valid for v4.0 if strict SemVer preference prevails.
- `langcodes` 3.5.1 requires Python >=3.9 — compatible with `requires-python = ">=3.14"`; pure Python, no hard dependencies, MIT.

**What is NOT breaking:**
- HTTP device header names (`LAMB_DEVICE_INFO_HEADER_*`) and the `LambDeviceInfoMiddleware` contract.
- `DeviceInfo` field names and dataclass shape; `to_json()` / `to_log_json()` keys.
- JSONB storage shape of `DeviceInfoType` columns (locale remains a string inside JSON).
- `convert_locale_or_default` graceful-fallback contract (invalid/missing → default locale, logged at ERROR).
- DB read policy: graceful normalization of malformed stored locales — status quo of the current `fix/device_info` working tree (§D.4); AP-009 does not change it.
- `LambLocaleType` boundary exception types (`ServerError`, `InvalidParamValueError`) — only the inner exception they wrap changes.
- DB schema: no forced migrations. Legacy underscore-form locale strings remain readable; new writes use BCP 47 hyphen form; mixed state is accepted and re-rolls over time.

### A.3 Annotation
Replace the babel-coupled `LambLocale` (a subclass of `babel.Locale`, `lamb/types/locale_type.py:17`) with a **simple single-engine implementation on `langcodes`**: structural parsing with no CLDR-coverage validation, deterministic separator handling, and BCP 47 hyphen serialization. `babel` is removed from the dependency set entirely. Hosts needing a different locale model declare their own type and attach it to their own `DeviceInfo` subclass via the existing `LAMB_DEVICE_INFO_CLASS` hook, with a documented recipe — the framework ships exactly one opinionated locale type and no extension abstraction in core. The locale contract is redesigned freely (old-style surface is not preserved — breaking change accepted by stakeholder, 2026-12-15). Breaking changes ship with a migration guide and a @breaking-guard audit.

---

## B. Problem

### B.1 Coverage-dependent validation: silent degradation of valid tags
`LambLocale.parse` delegates to `babel.Locale.parse`, which requires the tag to exist in babel's CLDR-derived locale dataset. Example: `ru_CY` (Russian for Cyprus) is a syntactically valid, IANA-valid BCP 47 tag, but it is absent from babel's locale data (present: `ru`, `ru_BY`, `ru_KG`, `ru_KZ`, `ru_MD`, `ru_RU`, `ru_UA`; the CY territory is covered for other languages — `el_CY`, `en_CY`, `tr_CY`) → `UnknownLocaleError` (a plain `Exception`, not a `ValueError` — babel/core.py:130). babel's own likely-subtag retry does not rescue it (it preserves the original territory — babel/core.py:444-458).

Both consumption paths normalize parse failures gracefully — the input path (`convert_locale_or_default`, `lamb/types/device_info_type.py:30-66`) and the storage read path (`DeviceInfo.__post_init__` → the same helper; the current `fix/device_info` working tree implements "validate-on-write, degrade-on-read" — `device_info_type.py:87-119`, `docs/reference/types.md:101`), so the 500-exhaustion scenario of the committed baseline is already defused. **What remains is the root defect: valid user language intent is silently replaced.** A `ru-CY` header becomes `en_US` (an ERROR log aside), and downstream consumers of `device_locale.language` — billing payment-provider tokens, info-channel logic (Appendix B.2) — see the wrong language. Coverage-dependent validation on untrusted input is the outlier in the industry (B.5) and is exactly what produces this degradation.

### B.2 Separator nondeterminism
`LambLocale.parse` iterates `seps = {sep, *settings.LAMB_DEVICE_INFO_LOCALE_VALID_SEPS}` — a **set** (`lamb/types/locale_type.py:46`). For a tag like `ru-CY`, one separator produces `ValueError` and the other produces `UnknownLocaleError`; the escaping exception type depends on set iteration order (PYTHONHASHSEED). Nondeterministic logs and test flakiness.

### B.3 Serialization format mismatch
babel `__str__` produces POSIX-style underscore identifiers (`ru_RU` — babel/core.py:486-489, `get_locale_identifier` at :1384), while client-facing APIs speak BCP 47 hyphen form (`ru-RU`). Hosts expose `device_locale` as a plain string in public API schemas (Appendix B), so the storage format is a de facto wire contract.

### B.4 The wrong tool: a heavyweight localization library for tag exchange
Three facets of the same mismatch:

- **Coupling.** `LambLocale` is a **subclass** of `babel.Locale` — the public type is frozen to babel's dataset, exception semantics (`UnknownLocaleError` is not a `ValueError`), and release cycle; babel's incidental surface (`display_name`, `.modifier`, `negotiate`) leaks into lamb's public API; coverage-dependent validation is baked into the parse contract itself.
- **Weight vs actual needs.** The project consumes exactly one capability of babel: locale-tag parsing. Everything else the library drags in — the full CLDR-derived locale dataset shipped as pickled `.dat` files, message/number/date formatting machinery — serves application-localization tooling that lamb does not use and does not plan to use. A dependency this heavy for a single parsing utility is disproportionate to the project's real needs.
- **Standard alignment.** The standard for API-level locale exchange is **BCP 47 / RFC 4647** (hyphen-separated canonical tags — `ru-RU`): HTTP headers, public API schemas, and client ecosystems speak it. `langcodes` is built around exactly this standard — native serialization is the BCP 47 tag, canonicalization follows the IANA/BCP 47 registry. `babel`, by contrast, is fundamentally an **application-localization toolkit**: its native identifier form is the POSIX underscore style (`ru_RU`) — a convenience for filesystem/resource identifiers — and its data model is oriented toward locale *content* (CLDR coverage, display names, formatting) rather than tag *exchange*. That mismatch is the root of B.3.

The industry convergence documented in B.5 shows the correct model is *structural parse + explicit fallback chain + defined default* — which is precisely a single-purpose language-tag library, and no more. `langcodes` (3.5.1) provides exactly that model and nothing else.

### B.5 Industry context (summary — details in Appendix A)
All studied implementations converge on "structural parse + explicit fallback chain + defined default": RFC 4647 §3.4 Lookup (progressive truncation; §3.4.1 requires a defined default), ICU (no validation at construction; resource fallback variant→country→script→default), ECMA-402/`Intl` (syntactically invalid → `RangeError`; well-formed but unknown → silently ignored), Django (base-language fallback `de-at`→`de`), Java (`Locale.forLanguageTag` never validates; ill-formed subtags are ignored). Coverage-dependent validation on untrusted input is the outlier — and it is exactly what produces B.1.

---

## C. Implementation Requirements

All changes must meet the following requirements:
- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (except documented breaking changes)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and the `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`

---

## D. Solution Overview

### D.1 New locale contract — `LambLocale`
A thin immutable wrapper over `langcodes.Language`. One concrete public class; no abstract base, no factories, no engine-selection indirection — the contract is a class, so `isinstance`, annotations (`device_locale: LambLocale | None`), and `LambLocaleType.python_type` all keep working unchanged.

- **Construction:** `LambLocale("ru-RU")` — the constructor is the single entry point. The `parse` classmethod is **removed** along with the `sep` / `resolve_likely_subtags` kwargs (breaking change) — with structural parsing there is nothing left to parameterize. Hosts migrate `LambLocale.parse(tag)` → `LambLocale(tag)` (migration guide).
- **Components:** `.language` (`str`), `.script` / `.territory` (`str | None`), `.variants` (tuple). The singular `.variant` and the babel-style attribute surface are not preserved; hosts read `.variants` or the tag string.
- **String forms:** `.tag` → canonical BCP 47 (`ru-RU`); `__str__` == `.tag`; `.posix` → underscore form (`ru_RU`) — both forms available.
- **Equality/hash:** by canonical tag — an object parsed from `ru_RU` equals one parsed from `ru-RU`; `__hash__` consistent with `__eq__`.
- **Serialization:** `response_encode` unchanged (returns the tag string; REST contract preserved).

### D.2 Parse semantics
- **Structural only — no coverage validation.** `LambLocale("ru-CY")` succeeds; the B.1 failure class disappears. Such tags store in normalized BCP form.
- **Normalization at parse time:** underscores→hyphens natively; legacy-code canonicalization (`iw`→`he`, `in`→`id`, territory `QU`→`EU`, grandfathered `en-gb-oed`→`en-GB-oxendict`) — IANA/CLDR-aligned.
- **Compat shim (from the feasibility review):** strip encoding suffixes (`en_US.UTF-8` → `en-US`) and map the `C` / `POSIX` stems to the langcodes-valid POSIX locale tag (babel maps these to `en_US_POSIX` today — babel/core.py:379-382, 1347-1349; langcodes rejects them). Without the shim, exotic `LAMB_DEVICE_INFO_DEFAULT_LOCALE` values would crash **import time** (`device_info_type.py:27` parses at module import). Pinned replacement tag: `en-US-posix` (D-SHIM, approved 2026-12-16) — the canonical langcodes form; legacy `en_US_POSIX` rows converge on the same canonical tag.
- **Determinism:** a single parse path handles both separators natively — the B.2 set-iteration bug disappears; no `PYTHONHASHSEED`-dependent behavior.
- **Malformed input** (ill-formed tags, e.g. single-character language after the shim) raises `LanguageTagError` (§D.3).
- **No likely-subtag expansion:** `zh-TW` stays `zh-TW` (babel resolved it to `zh_Hant_TW` by default). Behavior change for hosts relying on expansion — documented in the migration guide; `Language.maximize()` remains available for hosts that need it in their own types.

### D.3 Exception contract — engine errors propagate as-is
- **No new exception type is introduced** (stakeholder position: the practice of special error types is not justified here). Malformed input raises langcodes' own `langcodes.tag_parser.LanguageTagError`, which **is a `ValueError` subclass** — every existing `except (ValueError, ...)` block in lamb and hosts keeps working unchanged, and the error is honestly classified as a parse failure with no HTTP status semantics.
- **Existing boundary wrappers are preserved:** `ServerError("Invalid object type received for store as locale")` (`process_bind_param`, locale_type.py:178), `ServerError("Locale fields configured invalid")` (`process_result_value`, locale_type.py:201), `InvalidParamValueError("Unknown or unsupported locale value {value}")` (`_coerce`, locale_type.py:224) — `raise ... from e` chains unchanged; the wrapped `__cause__` is now `LanguageTagError`. The DeviceInfo layer keeps its broad graceful catch (fallback to default, §D.4). Full chain depth documented in `Raises:` sections per `architecture/overview.md` §A.2.
- Lamb-internal handlers tighten from `except (ValueError, UnknownLocaleError)` to `except LanguageTagError`; the graceful path in `convert_locale_or_default` keeps its broad `Exception` catch (documented degradation contract).
- Consequence for hosts: `except ValueError` keeps working; code catching `babel.core.UnknownLocaleError` must be adapted (migration guide).

### D.4 Storage & TypeDecorator — coupled to `LambLocaleType`
Storage stays coupled to the shared `LambLocaleType`: the BCP wire form and read behavior are properties of the framework's TypeDecorator, not per-host options. Hosts needing a different DB-level contract (e.g., keeping the legacy `ru_RU` form in storage) customize the pair themselves — subclass `DeviceInfo` **and** `LambLocaleType` (bind/result override) and attach via `LAMB_DEVICE_INFO_CLASS` (recipe: D.6, extended snippet in Appendix C.3). **No storage-format setting is introduced** (stakeholder position, 2026-12-15): explicit subclassing is the extension mechanism.

- `process_bind_param` → BCP hyphen form. Wire-format flip `ru_RU` → `ru-RU` for all hosts; Kafka consumers and log analytics see both forms during the re-roll — accepted mixed state, migration-guide note.
- `process_result_value` → parse; legacy underscore rows remain readable (langcodes normalizes) — no forced DB migration.
- **DB read policy: unchanged (status quo).** The current `fix/device_info` working tree already normalizes malformed stored locales gracefully (ERROR log → default; `device_info_type.py:87-119`, "validate-on-write, degrade-on-read"); AP-009 does not reopen that choice — it replaces the engine underneath it.
- **Column width: decision F.2.** Current `Unicode(10)` is narrower than practical BCP tags (`en-GB-oxendict` = 14, `sr-Latn-EU` = 11); stakeholder decision (F.2, approved 2026-12-16): drop the length limit entirely — in modern databases a VARCHAR length limit carries practically no performance meaning and only provides weak error protection. Dialect divergence noted either way: SQLite ignores VARCHAR length, PostgreSQL enforces.
- `_DEFAULT_LOCALE` (import-time, `device_info_type.py:27`) and `convert_locale_or_default` (`@lru_cache`, :30) keep their contracts unchanged; with a single engine there is no class-binding indirection and no engine-switch staleness.

### D.5 Dependency migration
- `uv add langcodes` → `[project.dependencies]` (base, `langcodes>=3.5`).
- `uv remove babel` → **complete removal; no optional extra**. babel's sole lamb consumer is `lamb/types/locale_type.py:3` (grep-verified); hosts relying on transitive babel declare it themselves if their custom type needs it (migration note).
- Clean up the stale `# babel — candidate to isolate/remove` comments (`pyproject.toml:80`, `:99`) in the same diff.

### D.6 Extensibility — custom locale types (documentation recipe)
The framework ships one opinionated locale type and **no extension abstraction in core**. Hosts needing a different locale model (babel-based display names, project-specific normalization, richer validation) do the following — documented as a copy-paste snippet:

1. Declare their own locale type (any implementation — a babel subclass, a plain dataclass, a wrapper).
2. Subclass `DeviceInfo` and redeclare the `device_locale` field with their type, converting in `__post_init__`.
3. Point `LAMB_DEVICE_INFO_CLASS` (dotted path, `lamb/settings.py:18`) at their subclass — the existing, already-proven hook (used today by Project Messenger, Appendix B.2).

This keeps core surface minimal while giving hosts full freedom: the extension point already exists, needs no new machinery, and the snippet (Appendix C.3) shows the pattern.

### D.7 Out of scope
- **`display_name` / `get_display_name`, `.modifier`, `Locale.negotiate`** — babel surface not preserved anywhere in lamb; available to hosts via their own custom type (D.6).
- **`normalize_language` relocation** — stays host-side for now; revisit later (potential synergy with the AP-002 `lamb/utils` refactor).
- **Forced DB data migrations** — storage re-rolls naturally; read paths accept both forms.

Nearest-match / language-distance resolution is **not** fixed as out-of-scope — see decision point F.6 (langcodes primitives `broader_tags()`, `closest_supported_match()`, `tag_distance()`; CLDR v38.1 data).

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **Coverage-gap failure class eliminated** | Valid-but-uncovered tags (`ru-CY`) no longer 500 on read paths; input keeps user language intent instead of silently degrading to `en_US` |
| **Deterministic parsing** | Set-iteration separator bug (B.2) eliminated; one parse path, no `PYTHONHASHSEED`-dependent behavior |
| **BCP 47 wire format** | Storage/API aligned with the ecosystem (RFC 4647 canonical form); POSIX form remains available via `.posix` |
| **Dependency removal** | `babel` leaves the install set entirely — smaller dependency graph, one purpose-built language-tag library instead |
| **Canonicalization correctness** | IANA/CLDR legacy-code replacement (`iw`→`he`, deprecated territory `QU`→`EU`, grandfathered tags) |
| **Simplicity** | One concrete class; no abstract contract, no engine registry, no factory indirection; annotations and `isinstance` work unchanged |
| **Clean extension path** | Custom types attach via the existing `LAMB_DEVICE_INFO_CLASS` hook + documented snippet — freedom without core machinery |
| **Future-ready** | langcodes distance primitives unlock a nearest-match feature later without public-surface breakage |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Breaking public API changes** (`parse` classmethod + kwargs removed, `.variant` singular removed, serialization format, exception types `UnknownLocaleError` → `LanguageTagError`) | Migration guide (G.2); @breaking-guard audit (ARCH-203); v3.8 MINOR per project convention |
| **babel surface gone for in-framework consumers** | Documented custom-type recipe (D.6, Appendix C.3); hosts needing it declare their own type |
| **Mixed DB formats during re-roll** (`ru_RU` legacy vs `ru-RU` new) | Read paths accept both (langcodes normalizes); analytics/equality note in migration guide |
| **No likely-subtag expansion** (`zh-TW` stays `zh-TW`; babel expanded to `zh_Hant_TW`) | Behavior change documented; hosts needing expansion use `maximize()` in their own type |
| **Column width vs long BCP tags** (`en-GB-oxendict` = 14 > 10) | Decision F.2 (stakeholder lean: drop the limit); host varchar migration note |
| **Exotic default locales depend on the shim** (`C`, `POSIX`, `.UTF-8` suffixes) | Shim in parse (D.2), behavior pinned by characterization/contract tests |

---

## F. Decisions Required

All decisions F.1–F.6 approved by stakeholder (2026-12-16); status-colored per house style (AP-010).

### F.1 Public Type Shape — ✅ APPROVED (2026-12-16)

**Decision #1:** Should `LambLocale` be a thin wrapper over `langcodes.Language`, or expose `Language` directly?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Thin wrapper** | `LambLocale` wraps `Language`; components exposed as properties | Stable lamb-owned contract point; single home for equality-by-tag, bind format, future evolution; `isinstance`/annotations natural | One extra layer to maintain |
| **B: Expose `Language` directly** | `LambLocale` removed; `TypeDecorator` binds `Language` | Zero wrapper code | No lamb-owned contract point; equality/bind logic scattered into the TypeDecorator; public API becomes a third-party class |

**Recommendation:** Option A — the wrapper is where the lamb contract lives (tag forms, equality, error boundary); the cost is one small immutable class.

**Outcome: A — approved by stakeholder (2026-12-16):** thin wrapper over `langcodes.Language`.

### F.2 Column Width for Long BCP Tags — ✅ APPROVED (2026-12-16)

**Decision #2:** What should `LambLocaleType.impl` width be? Current `Unicode(10)` is narrower than practical BCP tags (`en-GB-oxendict` = 14).

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: No length limit** | Unbounded `Unicode` (no length arg) | In modern databases a VARCHAR length limit carries practically no performance meaning; no future "widen again" problem; weak error protection is not worth a recurring migration | Loses the cheap DB-level guard against oversized junk values |
| **B: `Unicode(35)` + bind validation** | Widen; explicit length check at bind with a clear lamb error | Covers practical BCP tags incl. variants; keeps error protection | Hosts with varchar(10) must migrate; the width constant invites the next "need to widen" conversation |
| **C: Keep `Unicode(10)`** | No widening; long tags rejected at bind/storage | No host column migrations | Legitimate BCP tags rejected at the worst possible moment (storage) |

**Recommendation:** Option A — stakeholder leaning direction (2026-12-15): limits here protect against little and cost a future migration conversation. Dialect divergence noted either way (SQLite ignores VARCHAR length; PostgreSQL enforces).

**Outcome: A — approved by stakeholder (2026-12-16):** drop the length limit entirely (unbounded `Unicode`).

### F.3 `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS` Lifecycle — ✅ APPROVED (2026-12-16)

**Decision #3:** Remove the setting outright in v3.8, or deprecate-with-no-op first?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Remove outright** | Setting deleted in v3.8; lamb stops reading it | Clean break consistent with the single-engine direction; no dead config surface | Leftover host settings silently unused (harmless) |
| **B: Deprecate (no-op) → remove in v4.0** | Setting stays one release with a deprecation note | Gentler signal | Dead setting shipped for a release; the old contract is not preserved anyway |

**Recommendation:** Option A — the old contract is not preserved; a no-op deprecation cycle for a setting with no remaining meaning adds noise. Hosts with a leftover setting (Project Databases sets `[]`) are unaffected — migration-guide note.

**Outcome: A — approved by stakeholder (2026-12-16):** remove the setting outright in v3.8.

### F.4 Compat Shim for Exotic Locales — ✅ APPROVED (2026-12-16)

**Decision #4:** Should parse normalize `C` / `POSIX` stems and strip encoding suffixes (`.UTF-8`)?

**Occurrence analysis — where can these values realistically appear:**
- **Misconfigured default** (`LAMB_DEVICE_DEFAULT_LOCALE="C"`-style) — the only hard-failure surface: `_DEFAULT_LOCALE` is parsed at import time without a guard (`device_info_type.py:27`); langcodes rejects `C`/`POSIX` (babel maps them to `en_US_POSIX` today — babel/core.py:379-382).
- **Server-side locale derived from the system locale** — e.g., Project Special's test client builds the header from `locale.getlocale()[0]` (`tests/api/_client.py:71`), which can return `C.UTF-8` or `None` in containers without locale configuration.
- **Browser `Accept-Language` headers** — `C`/`POSIX`/`.UTF-8` effectively never occur; such values only ever reach the graceful input path (`convert_locale_or_default` catches everything → default) with or without the shim — the shim changes only *what gets stored* for pathological headers (`en-US` vs the default).

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Include shim** | Strip `.UTF-8` suffixes; map `C`/`POSIX` to the langcodes-valid POSIX tag | Preserves today's behavior for exotic defaults; prevents the import-crash regression class; a few lines, pinned by tests | lamb-specific magic beyond raw langcodes; realistic occurrence is low |
| **B: Drop support** | Exotic values raise at parse/import | Purest langcodes surface; no hidden normalization | New import-crash class for `C`/`POSIX`-style defaults; relies on host self-discipline |

**Recommendation:** Option A — the occurrence analysis shows the input path is already graceful, so the shim's real job is protecting the import-time default; that is cheap insurance for a few lines.

**Outcome: A — approved by stakeholder (2026-12-16):** include the shim (strip encoding suffixes; map `C`/`POSIX` to the langcodes-valid POSIX locale tag — pinned: `en-US-posix`, D-SHIM).

### F.5 Setting Rename `LAMB_DEVICE_DEFAULT_LOCALE` → `LAMB_DEVICE_INFO_DEFAULT_LOCALE` — ✅ APPROVED (2026-12-16)

**Decision #5:** Rename the default-locale setting for family consistency?

**Facts (collected 2026-12-15):**
- **lamb:** declared `lamb/settings.py:16` (`= "en_US"`); consumed `lamb/types/device_info_type.py:27` (import-time parse) and `:134` (docstring); documented `docs/reference/types.md:81,101,247`, `docs/reference/settings.md:30`; referenced in tests (`tests/e2e/middleware/test_device_info_chain.py:138,176,299,345`; `tests/unit/types/test_device_info_type.py:421`).
- **Naming family:** sibling device-info settings use the `LAMB_DEVICE_INFO_*` prefix (`LAMB_DEVICE_INFO_HEADER_LOCALE`, `LAMB_DEVICE_INFO_CLASS`, plus the soon-removed `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS`) — `LAMB_DEVICE_DEFAULT_LOCALE` is the odd one out.
- **Hosts** (read-only grep, 2026-12-15): Project Databases `lola_backend/settings.py:77` (`= "en"`); Project Messenger `chattti/settings.py:1079` (`= CHT_INFO_CHANNEL_DEFAULT_LANGUAGE`); Project Special — not set. A rename breaks both host settings at upgrade (one line each).

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Rename now** | `LAMB_DEVICE_INFO_DEFAULT_LOCALE` in v3.8 | Consistent family naming; one-line host updates inside an already-breaking release window | One more breaking rename; hosts must touch settings at upgrade |
| **B: Keep** | No change | Zero migration burden | Permanent naming inconsistency in the device-info family |
| **C: Rename + one-release alias** | Old name honored for one release | Gentle transition | Dead alias surface in a release that otherwise removes dead surface |

**Recommendation:** no strong lean — needs discussion. Option A if family consistency is valued (the breaking window is open anyway, cost is one line per host); Option B if minimizing settings churn wins.

**Outcome: A — approved by stakeholder (2026-12-16, decided in discussion):** rename now in v3.8, no alias — the breaking window is open anyway (hosts touch settings at upgrade regardless), the cost is one line per host, and the `LAMB_DEVICE_INFO_*` family becomes consistent.

### F.6 Nearest-Match Locale Resolution — ✅ APPROVED (2026-12-16)

**Decision #6:** Keep nearest-match / language-distance resolution out of scope (follow-up proposal), or make it available in v3.8?

**Facts:** langcodes provides the primitives — `closest_supported_match(desired, supported, max_distance=25)` → tag|None; `closest_match` → (tag, dist)|('und', 1000); `broader_tags()` (UTR 35 chain: `ru-CY → ru → und`); `tag_distance()` (CLDR v38.1 data, 0..134, asymmetric). There is **no built-in supported-locale list** — any nearest-match feature needs a caller-provided target set (a setting, Django's `LANGUAGES`, or an explicit argument).

**Use case:** map a device locale to the application's supported locales instead of silent degradation — `ru-CY` → nearest supported `ru-RU` rather than the default `en-US`. Potentially very useful for hosts; the primitives are already available, so the question is only whether lamb first-party-izes them.

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A: Follow-up proposal** | Keep out of AP-009 scope; hosts use the langcodes primitives directly meanwhile | Slim v3.8; the target-set-source design can be decided later with real demand data | Feature delayed; hosts write their own glue |
| **B: Ship a helper in v3.8** | First-party helper (e.g., a `LambLocale` method or `lamb.utils` function taking a target set) | Useful feature lands with the engine change | Needs a target-set-source decision (new setting? Django `LANGUAGES`? argument?); scope growth; new public surface to maintain |
| **C: Documentation recipe only** | Docs snippet showing hosts how to use the primitives with their own target set | Zero new API; immediately useful | Not a first-party feature |

**Recommendation:** C now, with A as the follow-up path if a first-party helper proves worthwhile — zero-cost usefulness without growing v3.8 scope.

**Outcome: C + A — approved by stakeholder (2026-12-16):** documentation recipe now (hosts use the langcodes primitives with their own target set); follow-up proposal if a first-party helper proves worthwhile.

---

## G. Implementation & Release Strategy

### G.1 Release Strategy

> **Version Strategy** — clean break within a MINOR: the locale contract is replaced wholesale; no deprecation cycle for the removed surface, because the breaking acceptance is already granted and the old surface is not preserved.

| Aspect | Approach |
|--------|----------|
| **Version** | v3.7.4 → v3.8 (MINOR, breaking documented per project convention — §A.2) |
| **Deprecation** | None for removed surface (`sep`/`resolve_likely_subtags` kwargs, `.variant`, `VALID_SEPS`, babel inheritance); the migration guide is the transition instrument |
| **Migration** | Documentation-driven (migration guide + custom-type snippet); no forced DB migrations (storage re-rolls; read paths accept both forms) |

**Rationale:** the stakeholder accepted breaking changes in a MINOR and explicitly chose the simple single-engine direction with a freely redesigned contract (2026-12-15).

### G.2 Documentation Strategy
Documentation will include:
1. **Migration Guide** — Before/After: `parse` classmethod removed — constructor only (`LambLocale.parse(tag)` → `LambLocale(tag)`); `.variant` → `.variants` / tag parsing; serialization format (`ru_RU` → `ru-RU`, `.posix` available); exception types (`babel UnknownLocaleError` → langcodes `LanguageTagError` ⊂ `ValueError`; boundary wrappers unchanged; chains per overview §A.2); `VALID_SEPS` removal; setting rename per F.5 (approved 2026-12-16); `C`/`POSIX`/encoding-suffix shim; likely-subtag expansion difference (`zh-TW` class); column-width change per F.2 (host varchar migration note); wire-format flip visibility for Kafka/log consumers; POSIX-form storage recipe for hosts that need `ru_RU` at the DB level (§D.4). Audit disclosures (@breaking-guard, 2026-12-17): **D-1** — silent settings-rename fallback (a host keeping `LAMB_DEVICE_DEFAULT_LOCALE` loses its custom default silently — Django tolerates unknown settings; call out explicitly in per-host checklists with the one-line fix); **D-2** — `und`/`root` edge (unspecified tags now parse: `.language` → `None`, `.tag == "und"`; babel rejected → graceful default; downstream `.language` consumers receive `None` on such headers; pinned in contract tests); **D-3** — immutability nuance ("immutable" = no-public-mutator design, not runtime enforcement — `__slots__` unenforced via the base class; note in the custom-type recipe; do not pin `AttributeError` on attr-assignment). Per-host checklists: Project Messenger (`normalize_language` adaptation — `parse` kwargs and `.variant` reads, equality validation, OpenAPI examples); Project Databases (leftover `VALID_SEPS=[]` becomes unused; dash headers now parse → stored values change, e.g. `"en"` → `"en-US"` — improvement, but a stored-value change); Project Special (Kafka serializer validation, varchar width).
2. **API Documentation** — `docs/reference/types.md` update (coordinate — under edit on the `fix/device_info` branch; also fix the stale `LocaleType` section at :107-118, which documents a nonexistent class); `docs/reference/settings.md` (remove `VALID_SEPS` row); packaging docs (`langcodes` base dependency; babel removal note for hosts relying on transitive babel).
3. **Code Examples** — custom locale type + `DeviceInfo` subclass recipe (D.6, Appendix C.3) attached via `LAMB_DEVICE_INFO_CLASS`.

### G.3 Implementation Checklist
- [x] Stakeholder confirmation of F.1–F.6 (§F — all approved 2026-12-16)
- [x] Characterization tests locking current babel-engine behavior (DEV-004 — 70 tests; baseline recorded 2026-12-16)
- [x] New `LambLocale` implementation (wrapper, constructor parse semantics + shim, `LanguageTagError` propagation) + unit/contract tests
- [x] Exception contract: `LanguageTagError` (⊂ `ValueError`) propagation + `Raises:` chain documentation (overview §A.2)
- [x] Rewire `LambLocaleType` (bind/result; width per F.2) and `device_info_type.py` (`_DEFAULT_LOCALE`, `convert_locale_or_default`, `__post_init__`) — boundary wrappers unchanged
- [x] Setting rename `LAMB_DEVICE_DEFAULT_LOCALE` → `LAMB_DEVICE_INFO_DEFAULT_LOCALE` (F.5 — approved 2026-12-16)
- [x] Remove babel import (`locale_type.py:3`) and `VALID_SEPS` handling; update `lamb/settings.py`
- [x] Dependencies: `uv add langcodes`, `uv remove babel` — @developer, with explicit user approval (LMB-03M003/M004), after code green; clean up stale pyproject comments
- [x] @breaking-guard audit (ARCH-203; GUARD-001–004; exception surface per overview §A.2) — COMPATIBLE-WITH-DISCLOSURES (2026-12-17; zero undocumented deviations; disclosures D-1/D-2/D-3 → §G.2)
- [x] Migration guide + `docs/reference/types.md` + `docs/reference/settings.md` + custom-type snippet + CHANGELOG (DOC-201–204) — complete 2026-12-17 (@technical-writer)
- [ ] Host coordination tasks (§J): Project Messenger, Project Databases, Project Special
- [ ] Registry update on completion (`architecture/registry.md`)

**Sequencing:** characterization tests first (legacy contract), then implementation + tests in parallel, dependencies last so the current engine remains available until code is green. **Estimate** (revised down from the dual-engine feasibility estimate of 10–15 dev-days — no parity matrix, no engine plumbing): characterization 2 d · implementation + exceptions 2–3 d · rewire + settings 1 d · deps + width 0.5 d · tests 1–2 d · docs 1–2 d · guard + fixes 1 d → **~8–11 dev-days**, partially parallelizable across roles.

---

## H. Success Metrics
- [ ] Zero production 500s attributable to locale coverage gaps after v3.8 rollout (telemetry/log review)
- [ ] Test suites green in CI: characterization (legacy contract, pre-refactor) + new unit/contract/integration suites
- [x] `ru-CY`-class tags parse, store in normalized BCP form, and hydrate without errors (integration test) — e2e round-trip test added 2026-12-17 (`test_device_info_ru_cy_class_header_store_read_roundtrip`, green)
- [ ] Host device-info mismatch noise (Project Messenger equality path) stays at baseline after upgrade
- [ ] Migration guide + custom-type snippet published before release; @breaking-guard audit passed
- [ ] Parse performance parity under caching (no per-request regression; benchmark note — langcodes instance caching + existing `lru_cache` hot path)

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| F.1 | Public type shape (wrapper vs raw `Language`) | Thin wrapper (option A) | ✅ Approved (2026-12-16) |
| F.2 | Column width for long BCP tags | No limit (option A) | ✅ Approved (2026-12-16) |
| F.3 | `VALID_SEPS` lifecycle | Remove outright (option A) | ✅ Approved (2026-12-16) |
| F.4 | Compat shim (`C`/`POSIX`/encoding suffixes) | Include (option A) | ✅ Approved (2026-12-16) |
| F.5 | Setting rename `LAMB_DEVICE_DEFAULT_LOCALE` → `LAMB_DEVICE_INFO_DEFAULT_LOCALE` | Rename now, no alias (option A) | ✅ Approved (2026-12-16) |
| F.6 | Nearest-match locale resolution | Docs recipe now + follow-up path (option C+A) | ✅ Approved (2026-12-16) |

> The DB read policy is **not** a decision point: the current working tree already implements graceful normalization; AP-009 preserves it (§D.4).

---

## J. Related Tasks
- [x] @test-engineer: characterization tests (DEV-004) against the current babel engine, including the verified coverage gaps: `convert_locale_or_default` direct tests (graceful fallback, `None`→default identity, lru_cache); import-time `_DEFAULT_LOCALE` parse/crash; **the motivating `ru-CY`/`ru_CY` failure on both read paths (currently untested)**; separator nondeterminism pinning; equality/hash + `DeviceInfo` dataclass equality; `process_bind_param` output format as contract; length-overflow dialect divergence (SQLite vs PG); variant & likely-subtag handling; actual outcomes of `iw`/`in`/`zh_TW`/`C`/`C.UTF-8` on babel (record, don't assume). Then: new unit/contract suites for the langcodes implementation (71 tests, green 2026-12-17); e2e/integration adaptation complete (2026-12-17): wire-flip asserts, settings-name refs, ru-CY round-trip (§H#3) — e2e 10 passed, integration 10 passed, unit 1367 passed / 1 skipped, ruff clean.
- [x] @developer: implementation per §G.3 (wrapper, constructor parse + shim, `LanguageTagError` contract, TypeDecorator/device_info rewire, settings); dependencies via `uv` with explicit user approval
- [x] @breaking-guard: compatibility audit (ARCH-203; GUARD-001–004; exception surface per overview §A.2) — mandatory (breaking) → COMPATIBLE-WITH-DISCLOSURES (2026-12-17)
- [x] @technical-writer: migration guide, custom-type snippet, `docs/reference/types.md` (+ stale `LocaleType` fix), `docs/reference/settings.md`, CHANGELOG (DOC-201–204) — complete 2026-12-17
- [ ] Host coordination: Project Messenger (`normalize_language` adaptation, equality validation, OpenAPI examples); Project Databases (leftover `VALID_SEPS` unused, stored-value change on dash headers); Project Special (Kafka serializer validation, varchar width)
- [x] Nearest-match feature — F.6 decided (2026-12-16): docs recipe delivered (langcodes `broader_tags` / `closest_supported_match` / `tag_distance` with host-provided target set) in `docs/guides/custom-locale-types.md`; follow-up proposal if a first-party helper proves worthwhile
- Related: AP-002 (lamb/utils refactor — `normalize_language` synergy), AP-007 (v3.8 slot precedent), AP-008 (Implemented; docstring/exception-chain conventions per overview §A.1–A.2), AP-010 (same v3.8 train — `ScalarCoercible` re-base of `LambLocaleType`: coordinate implementation order; its `db_events_log` removal will require a wording fix of the Appendix B.1 citation)

---

## K. Owner & Dates

### K.1 Owner
Vladimir Konev & Principal Python Framework Architect

### K.2 Creation Date
15 December 2026

### K.3 Last Updated
17 December 2026

---

## Appendix A: Industry Practice Research

**Pattern found across all studied implementations: structural parse + explicit fallback chain + defined default. Coverage-dependent validation of untrusted input is the outlier.**

| Source | Key facts | URL |
|--------|-----------|-----|
| RFC 4647 (BCP 47) §3.4, §3.4.1 | Lookup = progressive truncation from the end until a match (`zh-Hant-CN-x… → … → zh → default`); §3.4.1: implementations MUST define defaulting behavior; the default is treated as appended at the end of the preference list | https://www.rfc-editor.org/rfc/rfc4647.txt |
| ICU User Guide — Locale | Locale construction performs no validity check ("no validity check is performed"); resource fallback: variant → country → script → default locale; canonicalization levels 1/2; `uloc_acceptLanguageFromHTTP` for negotiation | https://unicode-org.github.io/icu/userguide/locale/ |
| ECMA-402 / `Intl` (MDN) | Syntactically invalid identifier → `RangeError`; well-formed but unrecognized → silently ignored, next candidate or system locale; warning that subtag support varies by implementation | https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl |
| Django i18n documentation | Language discovery: URL → cookie → `Accept-Language` → `LANGUAGE_CODE`; base-language fallback ("if a base language is available but the sublanguage specified is not, Django uses the base language", e.g. `de-at`→`de`); only languages from `LANGUAGES` are selectable | https://docs.djangoproject.com/en/stable/topics/i18n/translation/ |
| Java `Locale` javadoc (SE 21) | `forLanguageTag` performs no data validation: ill-formed subtags — "the first such subtag and all following subtags are ignored"; a well-formed tag is not necessarily a valid BCP 47 tag (`xx-YY` round-trips); `Locale.lookup` implements RFC 4647 lookup | https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html |

---

## Appendix B: Cross-Project Usage Inventory

> Reference projects are identified by codenames from the `.local-references.md` registry (LMB-11M001/M002). Citations reflect the lamb working tree at draft time (branch `fix/device_info`, uncommitted docstring edits present); line numbers may shift.

### B.1 lamb core (definitions)
`lamb/types/locale_type.py:17,19-54,56-66,70-158`; `lamb/types/device_info_type.py:27,30-66,79,87-119,279,356+`; columns `lamb/execution_time/model.py:56-60`, `lamb/contrib/db_events_log.py:35`; assignment `lamb/middleware/execution_time.py:164`; settings `lamb/settings.py` (`LAMB_DEVICE_INFO_HEADER_LOCALE`, `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS`, `LAMB_DEVICE_DEFAULT_LOCALE`, `LAMB_DEVICE_INFO_CLASS`). Note: `lamb/types/__init__.py` does not export `locale_type` — the public import path is `lamb.types.locale_type.LambLocale`.

### B.2 Project Messenger — the only consumer reading locale as an object

| Usage | Location |
|-------|----------|
| `ChtDeviceInfo(DeviceInfo)` subclass; own `__post_init__` duplicating parse (no `super()`) | modules/core/contrib/device_info.py:25-31 |
| `User.device_info` DeviceInfoType column (hydration → graceful normalization path per the current working tree) | modules/core/models.py:142-144 |
| Billing: `cht_app_locale or device_locale` → `.language` → payment-provider token | modules/billing/views.py:508-509 |
| Info channel: `.language` | modules/info_channel/views.py:37 |
| `normalize_language`: `LambLocale.parse(value, sep="-", resolve_likely_subtags=False)` + `.language`/`.script`/`.territory`/`.variant` | modules/deep_link_attribution/utils.py:245-257 |
| `cht_app_locale: LambLocale \| None`; parsed via `LambLocale.parse` | modules/core/hints.py:32; modules/core/middleware.py:21-23,40,49 |
| Equality `user.device_info != request.lamb_device_info` | modules/main/views.py:333 |
| Logs: `to_log_json()`, `cht_app_locale` extra | modules/core/log.py:68-79 |
| Public API schema `device_locale: str` + OpenAPI specs | modules/core/schemas.py:116; docs/specifications/openapi.{json,yaml} |
| Config: seps `("_","-")`, default = channel language, `LAMB_DEVICE_INFO_CLASS` | settings.py:80-82,1079,1635 |

### B.3 Project Databases — storage only
`AuthRequest.device_info` DeviceInfoType column (modules/alice/models.py:208-212; write modules/alice/views.py:128); settings `LAMB_DEVICE_DEFAULT_LOCALE="en"`, `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS=[]` (settings.py:77-80). No `.device_locale` reads; no `LambLocale` imports. Post-migration notes: the `"en"` default keeps language/territory unchanged (babel does **not** expand bare codes on the parse path — Appendix C.2); `VALID_SEPS` becomes unused (leftover setting harmless); dash-form headers now parse instead of degrading to the default → stored values change (e.g. `"en"` → `"en-US"`) — improvement, but a stored-value change to list in the migration guide.

### B.4 Project Special — storage + Kafka
Two DeviceInfoType columns (modules/role/model.py:272,305); `device_info` → Kafka event record (modules/main/views.py:298,316; producer modules/voting/utils.py:815 — serializer validation is a host-side task; wire form flips `ru_RU`→`ru-RU`); test header from `locale.getlocale()[0]` (tests/api/_client.py:71). No `.device_locale` reads; no `LambLocale` imports.

### B.5 Others
lamb-template: settings + middleware only. esc-translate: no usage. `langcodes` is not currently used in any related project; `babel` in lamb-core is imported only at `lamb/types/locale_type.py:3`.

---

## Appendix C: Verified Engine Facts

### C.1 langcodes 3.5.1 (the engine this proposal adopts)
- MIT, pure Python, no hard dependencies since 3.0; optional `langcodes[data]` = `language-data>=1.2` (names/populations — not needed here); requires-python >=3.9; PyPI classifiers stop at 3.13 (metadata cosmetics; code is stdlib-only).
- `Language.get(tag, normalize=True)`: canonicalizes legacy codes (`iw`→`he`, `in`→`id`, `en-gb-oed`→`en-GB-oxendict`, `sh-QU`→`sr-Latn-EU`, territory `QU`→`EU`), underscores→hyphens natively; instance-cached (`_PARSE_CACHE`, `_INSTANCES`); raises `LanguageTagError` (⊂ `ValueError`) on ill-formed tags (e.g., `'C'` — single-character language rejected; hence the shim, F.4).
- Attributes: `language`/`script`/`territory` (`str | None`), `variants` (list — no singular `.variant`), `extlangs`/`extensions`/`private`.
- `__eq__` compares `_str_tag` (returns `False` for non-`Language`, not `NotImplemented`); `__hash__` = `hash(_str_tag)`; `str()` = `to_tag()` (hyphen BCP).
- Future nearest-match primitives (see F.6): `distance()`/`tag_distance()` (CLDR v38.1 data, 0..134, asymmetric), `closest_supported_match(desired, supported, max_distance=25)` → tag|None, `closest_match` → (tag, dist)|('und', 1000), `broader_tags()` (UTR 35 chain: `ru-CY → ru → und`), `maximize()` (likely subtags). No built-in supported-locale list — the caller provides the target set.
- Sources: https://pypi.org/project/langcodes/ ; https://github.com/georgkrause/langcodes

### C.2 babel 2.19.0 (the engine being replaced — facts relevant to the problem statement and migration)
- `UnknownLocaleError` is a plain `Exception`, not a `ValueError` (babel/core.py:130).
- Coverage: locale dataset lacks `ru_CY` (has `ru`, `ru_BY`, `ru_KG`, `ru_KZ`, `ru_MD`, `ru_RU`, `ru_UA`); likely-subtag retry preserves the original territory (core.py:444-458) → does not resolve `ru_CY`.
- `LOCALE_ALIASES` (`'ru'→'ru_RU'` etc., core.py:118-127) is applied **only** by `default()` and `negotiate` — **not** by `Locale.parse` (verified: no alias logic on the parse path; `en.dat`/`ru.dat`/`no.dat` exist). Bare `en`/`ru`/`no` survive parse unchanged — relevant to Project Databases' `"en"` default (Appendix B.3).
- `C`/`POSIX` map to `en_US_POSIX` (core.py:379-382); `.UTF-8` encoding suffixes are stripped (core.py:1347-1349) — the shim targets (F.4).
- Likely-subtag resolution (e.g. `zh_TW`→`zh_Hant_TW`) happens by default on parse (core.py:346-349, 410-458) — behavior difference documented (§D.2).
- `__eq__`/`__hash__` attribute-based (core.py:460-476); `__str__` = `get_locale_identifier` → underscore form (core.py:486-489, :1384).
- Unverified cells (data-dependent, pickle `global.dat`): outcomes of `parse('iw')`, `parse('in')`, `parse('zh_TW')` rescue paths — pin empirically during characterization, do not assume.

### C.3 Custom-type recipe (documentation snippet sketch — lands in `docs/` per G.2)

**Final recipe (authoritative):** `docs/guides/custom-locale-types.md` (2026-12-17) — refined from this sketch (adds `response_encode()` to the host locale class and an explicit `super().__post_init__()` call; source-verified against langcodes 3.5.1). The sketch below is kept as the design record.
```python
# Host-side custom locale type + DeviceInfo/DeviceInfoType subclasses (sketch).
# Any implementation is allowed — babel subclass, dataclass, wrapper.
from django.db import models

from lamb.types.device_info_type import DeviceInfo
from lamb.types.locale_type import LambLocaleType


class ProjectLocale:
    """Host-specific locale model (example: babel-backed with display names)."""

    def __init__(self, tag: str) -> None:
        self.tag = tag  # host-defined normalization/parsing here

    def __str__(self) -> str:
        return self.tag


class ProjectLambLocaleType(LambLocaleType):
    """Storage customization: e.g. keep the legacy POSIX (ru_RU) form in the DB.

    Override bind/result to translate between the host locale model and
    the stored string. (§D.4 — no framework setting for this; the
    TypeDecorator subclass IS the extension point.)
    """

    def process_bind_param(self, value, dialect):
        return str(value).replace("-", "_") if value is not None else None


class ProjectDeviceInfo(DeviceInfo):
    """Subclass redeclaring the locale field with the custom type."""

    device_locale: ProjectLocale | None = None
    # Point the column at the custom TypeDecorator as well, if storage
    # format differs from the framework default.

    def __post_init__(self) -> None:
        # Convert/validate device_locale into ProjectLocale
        # (mirrors the existing host-subclass pattern in production use).
        ...


# settings.py:
# LAMB_DEVICE_INFO_CLASS = "apps.core.device_info.ProjectDeviceInfo"
```

---

## Appendix D: Rejected Options

| Option | Description | Verdict |
|--------|-------------|---------|
| **A — Status quo** | Committed baseline at draft time: graceful input + fail-fast read (the working tree has since moved reads to graceful — see option B note) | Rejected: asymmetry persisted; 500s on legacy rows; silent `en_US` degradation |
| **B — Graceful everywhere** | Fallback to default in `__post_init__`/`process_result_value` as well | Rejected at draft time (hides data corruption; contradicted the stored-value fail-fast precedent); **note:** the current `fix/device_info` working tree has since moved the locale read path to graceful normalization (validate-on-write, degrade-on-read) — AP-009 preserves that policy as status quo (§D.4) and does not reopen it |
| **C — Mapping/normalization layer on babel** | Alias table / likely-subtags / negotiate against an available list | Rejected: alias tables are a maintenance burden with a long-tail uncovered; likely-subtags verified unable to resolve `ru_CY` (preserves territory); keeps coverage-dependent validation in the contract (B.1 root cause) |
| **D — Lazy parsing** | Store raw string, parse on access | Rejected: moves errors to serialization time; breaks the dataclass contract; solves nothing |
| **E — Dual-engine (langcodes + babel behind an abstract contract)** | langcodes default engine + babel optional engine + abstract contract + engine-selection setting | Set aside (stakeholder, 2026-12-15): the abstraction, engine-selection setting, and optional-extra machinery are unnecessary for lamb's needs — hosts needing more can declare their own type via the existing `LAMB_DEVICE_INFO_CLASS` hook (D.6). The langcodes substance is retained in full. |

---

## Appendix E: Feasibility Review Record & Conventions

### E.1 @developer feasibility consultation (ARCH-202) — record
Conducted 2026-12-15 (subagent session `ses_d863e36b5ffeTAqv8QeOIh0Yss`; read-only, source-level verification — shell/empirical run unavailable, all runtime claims source-derived). Verdict: feasible as scoped, with corrections; the following findings **are incorporated in this document**:

| Finding | Where incorporated |
|---------|--------------------|
| babel `LOCALE_ALIASES` not applied on the parse path (core.py:235,257,266,1157,1219; `en/ru/no.dat` exist) — bare codes survive parse in both engines | §C.2; §B.3 (Project Databases `"en"` keeps language/territory) |
| `C`/`POSIX`/encoding-suffix regression class: babel maps them, langcodes rejects → import-time crash risk | §D.2 shim; §F.4 |
| Determinism fix must not rely on set iteration | §D.2 |
| Exception design — a new `LocaleParseError(ValueError)` type was proposed; **revised by stakeholder (2026-12-15): no new error type — `LanguageTagError` (⊂ `ValueError`) propagates as-is**; boundary wrappers unchanged, internal handlers tighten, graceful path keeps broad catch | §D.3 |
| Direct construction `LambLocale("en_US")` is a live pattern (tests + docs) | §D.1 (constructor is the single parse path) |
| Column width vs long BCP tags (`en-GB-oxendict` = 14 > 10); SQLite/PG divergence | §D.4; §F.2 (stakeholder lean: no limit) |
| Characterization coverage map + 9 gaps (incl. untested motivating `ru-CY` failure; unverified babel cells for `iw`/`in`/`zh_TW`) | §J; §C.2 |
| Stale `LocaleType` docs section (types.md:107-118); `lamb/types/__init__.py` does not export `locale_type` | §G.2; §B.1 |
| Host checklist items (Databases `VALID_SEPS=[]` stored-value change; Special Kafka wire flip; Messenger `normalize_language`) | §G.2; §B.2–B.4 |
| Effort estimate — revised down for single-engine | §G.3 |

### E.2 Conventions & Interpretation Notes
- **LMB-11M002**: host projects are referenced by codenames only (`.local-references.md` registry); real names/paths do not appear in this document. Public standards and libraries (RFC 4647, CLDR, ICU, ECMA-402, Django, Java, babel, langcodes) are named per explicit stakeholder instruction requiring source citations — interpretation confirmed in discussion (2026-12-15).
- **Citation snapshot**: lamb `file:line` references reflect the working tree at draft time (branch `fix/device_info`, uncommitted docstring edits in `lamb/types/locale_type.py`, `lamb/types/device_info_type.py`); re-verify line numbers at implementation time.
- **Verification basis**: langcodes facts verified against 3.5.1 upstream sources + PyPI metadata; babel facts against the installed 2.19.0 sources. Empirical confirmation of data-dependent cells (babel `iw`/`in`/`zh_TW`, langcodes shim edge cases) is deferred to the characterization/contract phase — record actual behavior, never assume.
- **Related conventions**: `architecture/overview.md` §A.1 (Google-style docstrings), §A.2 (exception-chain tracking — applies to §D.3), §A.5 (lint config provenance).