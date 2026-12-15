# AP-010: Data Types Cleanup

> **Target Version: v3.8** — MINOR bump with stakeholder-approved breaking changes (see A.2)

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
- [Appendix A: PhoneNumber Trap Register](#appendix-a-phone-number-trap-register)
- [Appendix B: Downstream Migration Inventory](#appendix-b-downstream-migration-inventory)
- [Appendix C: Analysis Provenance](#appendix-c-analysis-provenance)

---

## A. Status & Annotation

### A.1 Status
**Draft** — brainstorming-stage analysis complete (three parallel subagent audits); pending @developer feasibility consult (🔴 ARCH-202) before promotion to **In Review**.

### A.2 Target Version
**lamb v3.8** — MINOR bump carrying approved breaking changes.

**Rationale for v3.8 (not other version):**
- Stakeholder decision (2026-12-15): drop the `sqlalchemy-utils` compatibility window entirely; land the replacement as an approved breaking change in 3.8 (per `.opencode/agents/architect.md` §D.2 — breaking changes require a major/minor bump and explicit stakeholder approval, both satisfied).
- Both downstream projects (**Project Databases**, **Project Special**) receive `sqlalchemy-utils` **only transitively through lamb** (neither declares it directly); once lamb drops it, their imports break at install time regardless — a compatibility window would not have protected them without them declaring the dependency themselves.
- v3.8 is already an active release train (AP-009 targets v3.8, status Draft).
- Strict semver would place breaking changes at v4.0; the stakeholder explicitly chose the 3.7 → 3.8 MINOR route for this coordinated internal-release window. Recorded here for auditability.

**What is NOT breaking:**
- `validate_phone_number` net public exception surface: only `InvalidParamValueError` escapes, same three message variants (`lamb/utils/validators.py::validate_phone_number`, `architecture/overview.md` §A.2 worked example). Only the `__cause__` type changes (su `PhoneNumberParseException` → lamb `PhoneNumberParseException`; both subclass `phonenumbers.NumberParseException`).
- `JsonEncoder` output for phone numbers: byte-identical (`+358401234567`, `+358401234567(ext. 123)`).
- `_coerce` methods on `IntEnumType` / `IntStrEnumType` / `LambLocaleType`: bodies unchanged; tests calling them directly keep passing.
- `docs/reference/types.md` already documents `from lamb.types import PhoneNumber` — an API that does not exist today; this proposal makes the documentation true (additive from the docs' perspective).

**What IS breaking (all in 3.8):**
1. `validate_phone_number` return class: `sqlalchemy_utils.PhoneNumber` → `lamb.types.phone_type.PhoneNumber`.
2. MRO of `IntEnumType` / `IntStrEnumType` / `LambLocaleType`: su `ScalarCoercible` → lamb `ScalarCoercible` (class-identity change; `isinstance(x, su.ScalarCoercible)` on lamb types becomes `False`).
3. `sqlalchemy-utils` removed from lamb dependencies → hard import-time breakage for any downstream `from sqlalchemy_utils import ...` site (full inventory: Appendix B).
4. `lamb.types` image API removed (`ImageSlice`, `ImageSlicesType`, `ImageListSlicesType`, `Mode`, `SliceRule`); `lamb.contrib.image` removed; `LAMB_IMAGE_UPLOAD_ENGINE` setting removed.
5. `lamb.contrib.db_events_log` removed (moved to documentation as a pattern example).

### A.3 Annotation
Removes the `sqlalchemy-utils` runtime dependency from lamb by first-party reimplementation of exactly the surface lamb uses (`PhoneNumber`/`PhoneNumberType`, `ScalarCoercible`), migrates two valuable type stacks into the framework (`ltree`, `interval` from **Project Special**), and deletes two dead pattern-blocks (`image` types + contrib, `db_events_log` contrib) while salvaging two generic helpers into root utils.

---

## B. Problem

### B.1 `sqlalchemy-utils` coupling in lamb (complete, verified)

| # | Usage | Location |
|---|-------|----------|
| 1 | `PhoneNumber` (parse/format/validate) | `lamb/utils/validators.py` (`validate_phone_number`); `lamb/json/encoder.py` (`JsonEncoder.default`, incl. **private** `obj._phone_number.extension` access) |
| 2 | `ScalarCoercible` mixin | `lamb/types/intenum_type.py`, `lamb/types/intstrenum_type.py`, `lamb/types/locale_type.py` — only `_coerce` implemented; `coercion_listener` never wired anywhere (su's auto-coercion requires an explicit `force_auto_coercion()` call that neither lamb nor either downstream project ever makes — verified by grep across all three repos) |
| 3 | `UUIDType(binary=True, native=True)` | `lamb/contrib/db_events_log.py` (3 columns) |
| 4 | Dependency declaration | `pyproject.toml` (`sqlalchemy-utils>=0.43.0`) |

Supporting facts:
- `phonenumbers>=9.0.45` is already a **direct** lamb dependency (`pyproject.toml`); su's `PhoneNumber` is a ~50-line wrapper over it (`sqlalchemy_utils/types/phone_number.py`).
- su's `ScalarCoercible` is 6 lines (`sqlalchemy_utils/types/scalar_coercible.py`); its activation machinery (`force_auto_coercion`, `sqlalchemy_utils/listeners.py`) is opt-in and unused in this ecosystem.
- su's `UUIDType(binary=True, native=True)` on postgres resolves to exactly `sqlalchemy.dialects.postgresql.UUID()` (`sqlalchemy_utils/types/uuid.py`), which SQLAlchemy 2.0 provides natively.

### B.2 Downstream exposure
**Project Databases** and **Project Special** do not declare `sqlalchemy-utils`; they import it only because lamb pulls it in transitively (`lamb[boost]` git rev `v3.7.1`). Every `sqlalchemy_utils` import site there breaks at import time the moment lamb drops the dependency (full inventory: Appendix B). Two runtime failure classes were identified by the breaking-guard audit beyond import errors:
- **Flush/bind failures**: lamb validator output assigned into su `PhoneNumberType` columns — su's `process_bind_param` isinstance-misses foreign instances and calls `phonenumbers.parse(instance)` → `TypeError` → `StatementError`, or (worse, non-deterministic) silent column skip via ORM change-detection equality.
- **Encoder `TypeError` → HTTP 500**: DB-loaded su instances reaching `JsonEncoder` (e.g. **Project Special** PCR payloads in `modules/voting/model.py`; **Project Databases** `modules/alice/models.py`).

### B.3 Dead / broken pattern blocks in lamb
- **Image types + contrib** (`lamb/types/image_type.py`, `lamb/contrib/image/`): a storage/upload *pattern*, not a data type. Its setting default is already broken: `LAMB_IMAGE_UPLOAD_ENGINE = "lamb.service.image.ImageUploadServiceDisk"` (`lamb/settings.py`) points at a module that does not exist (real uploaders live in `lamb/contrib/image/uploaders.py`). Carries Known Failure #3 in `tests/TODO.md` (`S3Engine()` without config in `image_type.py`). Zero production consumers downstream (one test DTO in **Project Databases**: `tests/models/system/dto.py`).
- **`lamb/contrib/db_events_log.py`**: zero consumers in lamb and both downstream projects (verified by grep); one-line placeholder test. Its `UUIDType` usage is the module's only reason to exist.

### B.4 Valuable code stranded downstream
- **Interval support** (**Project Special** `modules/core/contrib/interval.py`, 191 lines) carries an explicit migration marker at the top of the module: `logger.warning("modules.corecontrib.interval - migrate into lamb-core")`. Provides `pg_relativedelta` (relativedelta + `response_encode` + human `__str__`), ISO-8601 PG INTERVAL codecs (`asyncpg_encoder`/`asyncpg_decoder`), `PG_INTERVAL` TypeDecorator, and driver registration (asyncpg `set_type_codec`, psycopg2 `register_type`, `INTERVALSTYLE='iso_8601'`). All its framework dependencies are lamb APIs (`get_engine`, `ResponseConformProtocol`, `v_opt_string`, `compact`).
- **Ltree stack** (**Project Databases** `modules/pythia/ltree.py`, ~335 lines) is a full vendored copy of su's ltree implementation (primitive + `LTREE`/`LQUERY`/`LTXTQUERY` + global registrations); only two su imports remain (`ScalarCoercible`, `str_coercible`). Live usage: `CasbinRule.g_path` computed column + GiST index (`gist_ltree_ops`), `ancestor_of` (`@>`) operators in queries and raw SQL.

---

## C. Implementation Requirements

All changes must meet the following requirements:
- Testing according to `🔴 TEST-001`–`TEST-006` and `tests/TESTING.md`
- New modules must have full test coverage (parity/characterization suites per DEV-004 **before** rewiring)
- Preservation of public interfaces per `🔴 DEV-007`, `🔴 DEV-006`, `🔴 ARCH-203`, `GUARD-001`–`GUARD-004` (except the breaking changes documented in A.2 and F)
- CHANGELOG documentation per `🔴 DOC-201`–`DOC-204` and `@lamb-changelog-collect` skill
- Characterization tests before refactoring (per `🔴 DEV-004`)
- Documentation updates per `🔴 DEV-005`, `🔴 LMB-04M001`, `DOC-001`–`DOC-101`
- Exception-chain tracking per `architecture/overview.md` §A.2 (full depth, `__cause__` notes, worked-example updates)
- Dependency removal exclusively via `uv remove` with explicit stakeholder approval (🔴 LMB-03M003/004, @developer)
- Docstrings Google-style per `architecture/overview.md` §A.1 for every new public symbol

---

## D. Solution Overview

Three sections, one release. Naming convention: every new type module is `lamb/types/*_type.py` (matching `device_info_type.py`, `image_type.py`, `locale_type.py`, …); value classes and their column types live together in one module (precedent: `image_type.py`).

### D.1 Section A — Removal of `sqlalchemy-utils`

#### D.1.1 `lamb/types/phone_type.py` — first-party `PhoneNumber`

Subclasses `phonenumbers.phonenumber.PhoneNumber` (same base as su's class). Constructor `(raw_number, region=None, check_region=True)`. Precomputes `national` / `international` / `e164` (E.164/NATIONAL/INTERNATIONAL formats via `phonenumbers.format_number`). Public `extension` (base class field). `is_valid_number()` validates the **inner parsed object** (trap T3, Appendix A). Explicit `__str__` → `national` (trap T4). `__hash__ = hash(e164)` (trap T5). `__composite_values__` kept for parity.

Exceptions: `PhoneNumberParseException(NumberParseException, sqlalchemy.exc.DontWrapMixin)` — mirrors su (`sqlalchemy_utils/types/phone_number.py`) so SQLAlchemy never masks parse failures as `StatementError`, and downstream `except NumberParseException` keeps working.

Simplifications vs su (safe because `phonenumbers` is a hard dependency): no optional-import guard; `__str__` defined directly instead of the `@str_coercible` decorator machinery.

#### D.1.2 `lamb/types/phone_type.py` — first-party `PhoneNumberType`

Parity port of su's column type (`sqlalchemy_utils/types/phone_number.py`): `STORE_FORMAT = "e164"`, `impl = Unicode(max_length=20)`, `python_type = PhoneNumber`, `cache_ok = True`, constructor `(region="US", max_length=20, ...)`, extension storage convention `f"{e164};ext={extension}"` (preserved: existing production rows use it; `phonenumbers.parse` natively understands the RFC 3966 `;ext=` prefix), falsy passthrough semantics, `process_result_value` re-parses with the configured region, `_coerce` normalization (`value or None`).

No interop bridge for foreign (su) instances: the compatibility window was rejected (Decision #1), so after 3.8 no su instances exist in the ecosystem.

#### D.1.3 Rewiring

- `lamb/utils/validators.py` — import lamb `PhoneNumber`; net exception surface unchanged (three `InvalidParamValueError` variants, §A.2 structure preserved: empty-string delegation before `try`, wrap-all `except Exception`, direct invalid-region raise outside `try`).
- `lamb/json/encoder.py` — isinstance against lamb class; **public** `.extension` replaces private `._phone_number.extension`; output format unchanged.
- `lamb/types/intenum_type.py`, `intstrenum_type.py`, `locale_type.py` — re-base onto lamb `ScalarCoercible` (D.1.4); `_coerce` bodies and docstrings' hook semantics unchanged (locale docstring wording "ScalarCoercible hook" stays valid — the hook name is preserved).

#### D.1.4 `lamb/types/scalar_coercible.py` — passive mixin + opt-in activation

```python
class ScalarCoercible:
    """Passive mixin; inheritance alone changes no runtime behaviour."""

    def _coerce(self, value):
        raise NotImplementedError


def lamb_force_auto_coercion() -> None:
    """Opt-in activation. Call once at startup BEFORE model configuration.

    Registers a mapper_configured listener that attaches a `set` event
    listener to every mapped attribute whose column type is a
    ScalarCoercible instance, coercing values at assignment time.

    Side effect: _coerce exceptions (e.g. InvalidParamValueError) are
    raised AT ASSIGNMENT, not at flush.
    """
```

Design constraints (from the stakeholder-reviewed snippet):
- Activation is a **named function** `lamb_force_auto_coercion` (stakeholder-specified prefix), never an import-time decorator — import of the module must not mutate global SQLAlchemy state.
- Implementation: `event.listens_for(Mapper, "mapper_configured")` → iterate `mapper.column_attrs` → `isinstance(col_type, ScalarCoercible)` → `event.listen(getattr(class_, prop.key), "set", lambda t, v, o, i, ct=col_type: ct._coerce(v), retval=True)`.
- Idempotency guard required: calling `lamb_force_auto_coercion()` twice must not double-register listeners (guard flag or documented single-call contract — decided with @developer, see F.3).
- The su-style `coercion_listener` method is NOT reproduced (dead in this ecosystem); `_coerce` is the single hook.

#### D.1.5 `str_coercible` — drop (⏳ reopened, see F.8)

Not exported by lamb (pending F.8 final call). Downstream vendored code that needs `str(x)` semantics defines `__str__` (or a 5-line local decorator) inside its own module — **Project Databases**' vendored ltree file is already self-contained apart from its two su imports.

#### D.1.6 `UUIDType` — no replacement; `db_events_log` → documentation example

`lamb/contrib/db_events_log.py` is removed (zero consumers, B.3). With it, the only `UUIDType` usage disappears — **no first-party UUIDType is shipped**. The module is rewritten as a documentation pattern example (event track/record log: JSONB + INET + PG ENUM + native `sqlalchemy.dialects.postgresql.UUID(as_uuid=True)` + `gen_random_uuid()` server defaults) under `docs/`. The stale reference in `AP-009` (`architecture/proposals/AP-009-langcodes-locale.md`, Appendix B.1, citing `db_events_log.py`) gets a wording fix.

#### D.1.7 Dependency removal

`uv remove sqlalchemy-utils` (🔴 LMB-03M003/004 — @developer only, explicit stakeholder approval at execution time), after grep-verifies zero remaining references in `lamb/`, `tests/`, `docs/`, `architecture/`.

### D.2 Section B — Type migration into lamb

#### D.2.1 `lamb/types/ltree_type.py` — Ltree stack

Ports the vendored implementation from **Project Databases** (`modules/pythia/ltree.py`, public surface `__all__ = ["Ltree", "LTREE", "LQUERY", "LTXTQUERY"]` — preserved as the lamb public API) and/or su's (`types/ltree.py` + `primitives/ltree.py`):
- Value class `Ltree`: str-or-Ltree construction with validation (regex `^[A-Za-z0-9_\-]+(\.[A-Za-z0-9_\-]+)*$`), `.path`, `validate()`, `__len__`, `index`, `descendant_of`/`ancestor_of` (Python-side), `__getitem__` (int/slice), `lca`, `__add__`/`__radd__`, `__eq__`/`__ne__` (vs Ltree and str), `__hash__`, `__repr__`, `__contains__`, ordering dunders, **explicit `__str__` → path** (pending F.8: drop `str_coercible`).
- Types `LTREE`, `LQUERY`, `LTXTQUERY` (vendored naming; `LtreeType` may ship as an alias): `Concatenable` + `UserDefinedType`; comparator ops `ancestor_of` (`@>`), `descendant_of` (`<@`), `lquery` (`?`/`~`), `ltxtquery` (`@`), incl. list→`ARRAY` cast branches; bind/result/literal processors; `cache_ok = True`.
- **Key design improvement over su**: global registrations (`ischema_names["ltree"/"lquery"/"ltxtquery"]`, `PGTypeCompiler.visit_*`) must be **idempotent and guarded** — su mutates them at import time with last-import-wins semantics; lamb's registration runs once behind a guard flag and is safe against double import/activation. (Stakeholder-approved deviation from drop-in su parity: the registration mechanism differs; the observable behavior does not.)
- Postgres-only by nature (`CREATE EXTENSION ltree` is a server-side prerequisite, documented as in su); no index DDL helpers beyond what the vendored version has.
- Optional: `LtreeType` may inherit the new `ScalarCoercible` (its `_coerce` is used by `result_processor` in the vendored version).

#### D.2.2 `lamb/types/interval_type.py` — PG INTERVAL support (from **Project Special**)

Ports `modules/core/contrib/interval.py` with enrichment:
- `pg_relativedelta` (dateutil relativedelta + `ResponseConformProtocol.response_encode` + human-readable `__str__`), `asyncpg_encoder` / `asyncpg_decoder` (ISO 8601 PG INTERVAL), `PG_INTERVAL` TypeDecorator (`impl = INTERVAL`, `python_type = pg_relativedelta`, `cache_ok = True`).
- **Enrichment 1 — opt-in driver registration**: the source module registers asyncpg type codecs, psycopg2 types, and engine `connect`/`begin` listeners at import time, hardcoded to engine names `"default"`/`"replica"`. In lamb this becomes an explicit activation function (same pattern as `lamb_force_auto_coercion`), with engine names as parameters/settings — no import-time global mutation.
- **Enrichment 2 — bind-path cleanup**: source `process_bind_param` calls `asyncpg_decoder(value)` for non-relativedelta inputs — naming/semantics clarified during port.
- **Enrichment 3 — coercion hook**: source carries a `# TODO: add normal coercion support` marker; `PG_INTERVAL` may inherit `ScalarCoercible` (Decision F.4).
- Dependencies all present: `python-dateutil`, `psycopg2-binary` (already direct deps).

### D.3 Section C — Image pattern removal

#### D.3.1 Removal

| Artifact | Action |
|---|---|
| `lamb/types/image_type.py` (`ImageSlice`, `ImageSlicesType`, `ImageListSlicesType`, `Mode`, `SliceRule`) | delete |
| `lamb/types/__init__.py` (`from .image_type import *`) | delete line |
| `lamb/contrib/image/` (model, uploaders Disk/S3, utils) | delete block |
| `lamb/settings.py` (`LAMB_IMAGE_UPLOAD_ENGINE`) | delete (default already points at a non-existent module) |
| `docs/reference/types.md` ImageType section | delete |
| `tests/unit/types/test_image_type.py`, `tests/integration/types/test_image_types.py` | delete |
| `tests/TODO.md` Known Failure #3 (`image_type.py`) | mark obsolete (dies with the module) |
| `tests/TESTING.md` contrib note | unaffected (contrib was already out of coverage scope) |

#### D.3.2 Salvage into root utils (`lamb/utils/`)

| Source | New public utility | Rationale |
|---|---|---|
| `_is_base64(sb) -> bool` (`contrib/image/uploaders/base.py`) — strict round-trip validation | `is_base64` | No root equivalent (`image_decode_base64` decodes but does not validate round-trip). Public name (no underscore), §A.1 docstring, tests. |
| `_get_bytes_image_mime_type(data) -> str \| None` (`uploaders/base.py`) — PIL-based (`Image.verify()` + `PILImage.MIME[format]`, `None` on `UnidentifiedImageError`) | PIL-based image-mime sibling utility (naming decided in F.2) | Complements existing root `get_file_mime_type` (`utils/__init__.py`, libmagic-based, raises `InvalidParamTypeError`): different library, different failure policy; PIL additionally verifies image integrity. Keeps `python-magic` dep justified and offers a libmagic-free path. |
| `parse_static_url` (`contrib/image/utils.py`) | — dropped | Niche, settings-coupled, no consumers (Decision D-7). |

Everything else in the image block (uploaders, `create_image_slices`, `upload_images`, `remove_image_from_storage`, `AbstractImage`, `ImageMixin`, `construct_relative_path`, `get_presigned_url`) is dropped — pure upload pattern; S3 presigning is already covered by `lamb/service/aws/s3engine.py`.

Downstream note: **Project Databases** `tests/models/system/dto.py` uses `ImageSlice` in a test DTO — migration note: replace with a local dataclass or plain dict (test-only usage).

---

## E. Benefits & Drawbacks

### E.1 Benefits

| Benefit | Impact |
|---------|--------|
| **One less runtime dependency** | `sqlalchemy-utils` removed from the dependency tree of lamb and both downstream projects; smaller supply chain, no su upstream-maintenance coupling |
| **Dead-code elimination** | `ScalarCoercible` becomes an honest opt-in mechanism instead of an imported-but-never-activated mixin; `coercion_listener` dead branch gone |
| **Private-attribute access removed** | encoder stops reaching into `._phone_number.extension` |
| **Documentation made true** | `docs/reference/types.md` already promises `lamb.types.PhoneNumber`; 3.8 delivers it |
| **Valuable downstream code promoted** | interval (explicitly marked "migrate into lamb-core") and ltree become first-party, with better global-state hygiene than su/vendored versions |
| **Dead pattern blocks removed** | image types/contrib (broken setting default, Known Failure #3) and `db_events_log` (zero consumers) deleted; two generic helpers salvaged |
| **Opt-in auto-coercion available** | `lamb_force_auto_coercion()` gives downstream a clean DX option (assignment-time coercion + validation) without import-time surprises |

### E.2 Drawbacks

| Drawback | Mitigation |
|----------|------------|
| **Breaking change for downstream** (return class, encoder isinstance, MRO, dependency removal) | Stakeholder-approved for 3.8 (A.2); Appendix B inventory with one-line fixes per site; coordinated migration in the same release window; @breaking-guard final audit (ARCH-203) |
| **First-party `PhoneNumber` must reproduce su parity exactly** (8 traps) | Trap register Appendix A; parity test corpus (valid/invalid, regions, extensions, Italian leading zeros); characterization tests before rewire (DEV-004) |
| **`lamb_force_auto_coercion` double-registration risk** | Idempotency guard or documented single-call contract (F.3); dedicated tests |
| **Ltree global registrations still mutate SA state** | Guarded idempotent registration (D.2.1); unlike su, no last-import-wins collision since su is removed |
| **Interval opt-in registration is new API surface** | Explicit activation function; engine names parameterized; tests for codec round-trips |
| **Image removal breaks one downstream test DTO** | Migration note (D.3.1); trivial replacement |
| **Scope: three workstreams in one release** | Sectioned design (A/B/C); each section independently revertable until the shared release cut |

---

## F. Decisions Required

### F.1 Breaking-change strategy — ✅ APPROVED (2026-12-15)

**Decision #1:** Compatibility window or clean break?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | Compat window (base-class isinstance bridges) | Lazy downstream migration | Dead interop code; downstream breaks anyway (transitive dep) |
| **B** | Clean break in 3.8 | No interop surface; honest API | Coordinated downstream migration required |

**Outcome: B — approved by stakeholder** ("не обязательно, мы можем целиться в 3.8 и там будет брейкинг допустим").

### F.2 Salvaged PIL-mime utility naming — ⏳ TBD (with @developer)

**Decision #2:** Name and placement of the salvaged PIL-based image-mime helper (complement to libmagic-based `get_file_mime_type`).

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | `get_image_mime_type(data: bytes) -> str \| None` in `lamb/utils/` | Parallel naming with existing util; `None`-policy signals "not an image" vs exception | Slight confusion risk with `get_file_mime_type` |
| **B** | Merge into `get_file_mime_type` as a `verify_image=True` mode | Single entry point | Changes existing public behavior; PIL/libmagic failure policies differ |

**Recommendation: A** (additive, zero risk to existing callers). Final naming with @developer (ARCH-202).

### F.3 `lamb_force_auto_coercion` idempotency — ⏳ TBD (with @developer)

**Decision #3:** Guard against double registration?

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | Module-level guard flag; second call is a no-op (+ debug log) | Safe by construction | Slightly "magic" |
| **B** | Document single-call contract only | Simplest code | Double call → duplicate listeners → double coercion (mostly harmless but confusing) |

**Recommendation: A.**

### F.4 `PG_INTERVAL` inherits `ScalarCoercible`? — ⏳ TBD (with @developer)

**Decision #4:** Wire the source module's `# TODO: add normal coercion support` into the new mixin?

**Recommendation:** Yes — `PG_INTERVAL(ScalarCoercible, TypeDecorator)` with `_coerce` = decode-if-string; gives assignment-time decoding for free when opt-in activation is on.

### F.5 Image block removal — ✅ APPROVED (2026-12-15)

**Decision #5:** Remove `image_type.py` + `contrib/image` + setting; salvage `is_base64` + PIL-mime into root utils; drop `parse_static_url`. **Approved by stakeholder** ("удалять будем вместе с контриб блоком, это паттерн, а не тип данных" + "поискал, что полезного можно утащить в утилиты... конвертнуть их у утилиты корневые").

### F.6 `db_events_log` — ✅ APPROVED (2026-12-15)

**Decision #6:** Drop vs documentation example. **Outcome: documentation example** (stakeholder: "docs"), rewritten with native `postgresql.UUID(as_uuid=True)`; AP-009 stale references fixed.

### F.7 Ltree/LtreeType scope — ✅ APPROVED (2026-12-15)

**Decision #7:** Out of scope (architect recommendation, based on vendored downstream copy + su import-time global mutation) vs migrate into lamb. **Outcome: MIGRATE** (stakeholder: "Ltree/LtreeType+все типы переносим - полезное"), with the guarded-registration design improvement (D.2.1) as a recorded deviation from su drop-in parity.

**Port source (clarified 2026-12-15):** the vendored `modules/pythia/ltree.py` in **Project Databases** — it is a self-contained copy whose public surface is `__all__ = ["Ltree", "LTREE", "LQUERY", "LTXTQUERY"]`; only two su imports remain in it (`ScalarCoercible`, `str_coercible`). The lamb port preserves this public surface (naming note: vendored types are `LTREE`/`LQUERY`/`LTXTQUERY`, not `LtreeType`).

### F.8 `str_coercible` — ⏳ REOPENED (2026-12-15, stakeholder review)

**Decision #8:** Export from lamb vs drop. Originally approved as DROP ("вероятно вообще лишнее и можно дропнуть, не вижу реальных использований"); reopened by stakeholder: "сейчас видимо используется как раз в Ltree (питонячий тип в отрыве от ORM структуру) - надо посмотреть потребность реальную, возможно оставить надо".

**Real-need inspection (2026-12-15, direct source):** the only consumer in the ecosystem is the vendored `Ltree` value class (`@str_coercible` decorator). su's `str_coercible` (`sqlalchemy_utils/utils.py`) is a thin py2/py3 bridge — it sets `__str__ = __unicode__`; the vendored `Ltree.__unicode__` returns `self.path`. In other words, the actual requirement is "`str(Ltree)` returns the path", which the lamb port satisfies with a single explicit `__str__` — the decorator machinery itself is not needed.

| Option | Behavior | Pros | Cons |
|--------|----------|------|------|
| **A** | DROP; lamb `Ltree` defines explicit `__str__` → path | Zero dead machinery; behavior identical | Slight API-surface difference vs su |
| **B** | Keep a lamb `str_coercible` utility for parity | Drop-in familiarity for su users | Decorator over an already-explicit dunder; py2 bridge obsolete in Python 3.14-only lamb |

**Recommendation: A** — the real need (str→path) is covered by the explicit dunder; keeping the decorator adds surface without capability. Final call: stakeholder (this row) — decision pending.

---

## G. Implementation & Release Strategy

### G.1 Release Strategy

> **Version Strategy** — clean break, coordinated release. No deprecation cycle, no compat window (Decision #1).

| Aspect | Approach |
|--------|----------|
| **Version** | v3.7 → v3.8 (MINOR with approved breaking changes; bump is manual by the human, 🔴 LMB-01M002) |
| **Deprecation** | Immediate removal of `sqlalchemy-utils`, image block, `db_events_log` |
| **Migration** | Documentation-driven: migration guide (Appendix B inventory) + coordinated import swaps in both downstream projects against the new lamb git rev |

**Rationale:** both downstream projects get su only transitively through lamb — a compat window could not have protected them; the breaking-guard audit shows every affected site has a one-line fix; 3.8 is already a shared release train (AP-009).

**Ordering constraint:** Section A rewiring (validators/encoder/types) and Sections B/C may land in any order within 3.8 development; the dependency removal (`uv remove`) lands **last**, after parity/characterization suites are green and the downstream migration inventory is attached to the CHANGELOG.

### G.2 Documentation Strategy

1. **Migration Guide** — before/after for: `validate_phone_number` consumers, `JsonEncoder` phone handling, `ScalarCoercible` imports (lamb vs su), image-block replacement options, `db_events_log` → docs example pointer.
2. **API Documentation** — `docs/reference/types.md`: new PhoneNumber/PhoneNumberType section (making the existing `lamb.types.PhoneNumber` promise real), Ltree section, interval section, ImageType section removal; `docs/reference/json-encoding.md` encoder rows.
3. **Pattern examples** — event track/record log example under `docs/` (from `db_events_log`, native UUID); image-upload pattern, if deemed worth keeping, moves to a docs recipe instead of framework code (decision deferred to @technical-writer with stakeholder).
4. **Overview updates** — `architecture/overview.md` §A.2 worked example (cause-type wording: lamb `PhoneNumberParseException`); module map additions (`phone_type.py`, `ltree_type.py`, `interval_type.py`, `scalar_coercible.py`); removals noted.

### G.3 Implementation Checklist

**Section A — sqlalchemy-utils removal**
- [ ] Parity/characterization tests FIRST (DEV-004): PhoneNumber attribute/format/hash/str parity corpus vs su (incl. Italian leading zeros T3, extension parsing, `;ext=` round-trip); `validate_phone_number` three-variant contract + `__cause__` types; encoder extension formatting with real instances (no mocks)
- [ ] `lamb/types/phone_type.py`: `PhoneNumber`, `PhoneNumberType`, `PhoneNumberParseException` (§A.1 docstrings, §A.2 exception depth) — @developer
- [ ] `lamb/types/scalar_coercible.py`: passive mixin + `lamb_force_auto_coercion()` with idempotency guard — @developer
- [ ] Re-base `IntEnumType` / `IntStrEnumType` / `LambLocaleType`; rewire `validators.py`, `encoder.py` (public `.extension`) — @developer
- [ ] `db_events_log` removal + docs pattern example (native `UUID(as_uuid=True)`) + AP-009 reference fix — @developer + @technical-writer
- [ ] Re-point tests: `test_phone_number.py` (~30 isinstance sites), `test_encoder.py` (mocks → real instances), `test_intenum_type.py` / `test_intstrenum_type.py` / `test_locale_type.py` (unchanged bodies, new import paths if needed) — @test-engineer
- [ ] New tests: `lamb_force_auto_coercion` (registration, retval coercion, assignment-time exceptions, idempotency) — @test-engineer
- [ ] @breaking-guard final audit (ARCH-203/GUARD-004): exception surface, MRO change, encoder broadening; migration notes sign-off
- [ ] `uv remove sqlalchemy-utils` + grep-verify zero references — @developer (explicit stakeholder approval at execution, LMB-03M003)
- [ ] CHANGELOG [Unreleased]→3.8: Added (phone_type, scalar_coercible, lamb_force_auto_coercion), Changed (return class, MRO, encoder), Removed (sqlalchemy-utils, image block, db_events_log) — @technical-writer

**Section B — type migration**
- [ ] `lamb/types/ltree_type.py` port with guarded idempotent global registration; parity tests vs vendored **Project Databases** implementation (validation regex, dunders, comparators, bind/result/literal processors, ARRAY cast branches) — @developer + @test-engineer
- [ ] `lamb/types/interval_type.py` port + enrichment (opt-in driver registration with parameterized engine names; bind-path cleanup; ScalarCoercible wiring per F.4); codec round-trip tests (ISO 8601, asyncpg/psycopg2 paths in docker test env) — @developer + @test-engineer
- [ ] Docs: types reference sections for ltree/interval; `CREATE EXTENSION ltree` prerequisite note — @technical-writer

**Section C — image removal**
- [ ] Salvage `is_base64` + PIL-mime utility into `lamb/utils/` with §A.1 docstrings + tests — @developer + @test-engineer
- [ ] Delete image artifacts (table in D.3.1); mark `tests/TODO.md` Known Failure #3 obsolete — @developer
- [ ] Migration note for **Project Databases** test DTO — @technical-writer

**Downstream (coordinated, human-led per repo)**
- [ ] **Project Special**: 5 import sites + `ScalarCoercible` + characterization test rewrite (`tests/unit/core/test_core_validators.py`) + interval module deletion (re-point to lamb)
- [ ] **Project Databases**: 8 import sites + `get_mapper` → `sqlalchemy.inspect(model).mapper` + vendored ltree → `lamb.types.ltree_type` (collapse ~335 lines) + test DTO fix

---

## H. Success Metrics

- [ ] Zero `sqlalchemy_utils` references in lamb `lamb/`, `tests/`, `docs/`, `architecture/` (grep-verified) and `sqlalchemy-utils` absent from resolved dependency tree of both downstream projects
- [ ] PhoneNumber parity corpus: 100% attribute/format equality vs su on the test corpus (valid/invalid, RU/US/FI/IT leading-zero, extensions, `;ext=` storage round-trip)
- [ ] `validate_phone_number` contract tests green: three `InvalidParamValueError` variants + documented `__cause__` chains (§A.2)
- [ ] `lamb_force_auto_coercion`: coercion-at-assignment verified for all three rebased types + `PG_INTERVAL`; idempotency test green
- [ ] Ltree parity: vendored **Project Databases** test suite (casbin permission tree, GiST index DDL, `@>`/`<@` operators) green against `lamb.types.ltree_type`
- [ ] Interval: ISO 8601 codec round-trip green on asyncpg and psycopg2 paths (docker test env, PostgreSQL 18)
- [ ] Both downstream full test suites green after coordinated migration
- [ ] ruff project-config clean on all touched files (§A.5 provenance rule)

---

## I. Decision Points Summary

| # | Question | Decision | Status |
|---|----------|----------|--------|
| 1 | Compat window or clean break? | **Clean break in 3.8, stakeholder-approved breaking change** | ✅ Approved (2026-12-15) |
| 2 | Salvaged PIL-mime utility naming/placement | Parallel additive utility (recommendation A) | ⏳ TBD with @developer |
| 3 | `lamb_force_auto_coercion` idempotency | Guard flag (recommendation A) | ⏳ TBD with @developer |
| 4 | `PG_INTERVAL` inherits `ScalarCoercible` | Yes (recommendation) | ⏳ TBD with @developer |
| 5 | Image block removal + salvage scope | **Remove; salvage `is_base64` + PIL-mime; drop `parse_static_url`** | ✅ Approved (2026-12-15) |
| 6 | `db_events_log` drop vs docs | **Docs pattern example (native UUID)** | ✅ Approved (2026-12-15) |
| 7 | Ltree/LtreeType scope | **Migrate into lamb (guarded registration)** | ✅ Approved (2026-12-15) |
| 8 | `str_coercible` export | Reopened 2026-12-15 — real-need inspection done (F.8): only consumer is vendored `Ltree`; recommendation A (drop, explicit `__str__`) | ⏳ Stakeholder decision pending |
| 9 | `PhoneNumberType` public in `lamb.types` | **Yes** (closes the flush-bind blocker; migration target for downstream) | ✅ Approved (implied 2026-12-15) |
| 10 | One AP vs three | **One AP-010, three sections** | ✅ Approved (2026-12-15) |
| 11 | Version route | **3.7 → 3.8 MINOR with approved breaking changes** | ✅ Approved (2026-12-15) |

---

## J. Related Tasks

- [ ] @developer: feasibility consult on D.1–D.3 design + decisions F.2–F.4 (🔴 ARCH-202) — **before status moves to In Review/Approved**
- [ ] @breaking-guard: final compatibility audit pass at implementation time (🔴 ARCH-203, GUARD-004) — exception surface, MRO, encoder, dependency removal
- [ ] @test-engineer: parity/characterization suites (G.3) before any rewire (DEV-004)
- [ ] @technical-writer: migration guide, types reference updates, CHANGELOG (🔴 LMB-04M001; DOC-201–DOC-204)
- [ ] Downstream **Project Special**: coordinated import migration + interval module removal (Appendix B)
- [ ] Downstream **Project Databases**: coordinated import migration + ltree vendored-collapse + test DTO fix (Appendix B)
- [ ] Related proposals: **AP-009** (same v3.8 train; touches `locale_type.py` — coordination needed on the ScalarCoercible re-base; one stale `db_events_log` reference to fix in AP-009 Appendix B.1); **AP-002** (refactor `lamb/utils` — salvage targets land in that module; coordinate placement/naming)

---

## K. Owner & Dates

### K.1 Owner
Vladimir Konev & Principal Python Framework Architect

### K.2 Creation Date
15 December 2026

### K.3 Last Updated
15 December 2026

---

## Appendix A: PhoneNumber Trap Register

Traps identified by the breaking-guard audit for the first-party class (all must be covered by parity tests):

| # | Trap | Consequence if missed | Mitigation |
|---|------|----------------------|------------|
| T1 | Validator pass-through isinstance matches only the first-party class | Foreign instances fall to parse path → `TypeError` → wrapped `InvalidParamValueError` | Accepted: no compat window (Decision #1); documented in migration guide |
| T2 | Encoder reads private `._phone_number.extension` | Private-attribute coupling; breaks on class swap | Public `.extension`; JSON output byte-identical (verified: su copies extension into base field, `sqlalchemy_utils/types/phone_number.py`) |
| T3 | su does NOT copy `number_of_leading_zeros` into `super().__init__`; `is_valid_number` validates the inner parsed object | Italian leading-zero numbers flip valid→invalid | Keep inner `_phone_number`; validate it (as su does) |
| T4 | Base class has no `__str__`; Python 3 ignores `__unicode__` | `str()`/f-strings/logging downstream silently change to repr | Explicit `__str__` → `national` |
| T5 | Base defines `__eq__` without `__hash__` → unhashable | `TypeError` on any set/dict use | `__hash__ = hash(e164)` (as su) |
| T6 | repr shows new class name | Cosmetic log-output shift | Note in CHANGELOG |
| T7 | Pickle state incompatible across classes | Negligible (no long-lived pickled caches found) | Note only |
| T8 | Parse exception must keep `DontWrapMixin` | SQLAlchemy masks parse errors as `StatementError` | `PhoneNumberParseException(NumberParseException, DontWrapMixin)` |

## Appendix B: Downstream Migration Inventory

Full file-level inventory produced by the breaking-guard audit (2026-12-15), summarized (exact line numbers intentionally omitted — they drift while the draft is in progress; the audit reports carry the file:line detail):

**Project Special** (codename; repo path in `.local-references.md`):
- `modules/role/model.py`, `modules/registries/model.py`, `modules/voting/model.py`, `modules/voting/controllers/voter.py` — `PhoneNumber`/`PhoneNumberType` imports → lamb
- `modules/core/contrib/intstrenum.py` — `ScalarCoercible` → lamb (or local 6-line copy)
- `modules/core/contrib/interval.py` — whole module → replaced by `lamb.types.interval_type` (module itself carries "migrate into lamb-core" marker)
- `tests/unit/core/test_core_validators.py` — characterization test rewrite (`issubclass(lamb.PhoneNumber, phonenumbers.PhoneNumber)`)
- Commented-out su imports: `modules/main/management/commands/_esi_admin_mobile_voters_parse.py`, `modules/registries/management/commands/regs_load_csv_mobile_statement.py` — optional cleanup
- Runtime-sensitive sites (flush/bind + encoder): `modules/voting/utils.py`, `modules/registries/management/commands/regs_load_csv_phones_mosru.py`, `modules/voting/model.py`, `modules/registries/model.py` — all resolved by the lamb `PhoneNumberType` + lamb `PhoneNumber` swap

**Project Databases** (codename):
- `modules/mia/views.py`, `modules/pythia/formula.py`, `modules/core/validators.py`, `modules/alice/models.py` — `PhoneNumber`/`PhoneNumberType` imports → lamb
- `modules/core/query/data_types.py` — `PhoneNumberType` bare-class usage in dynamic DDL registry → lamb type must work uninstantiated (verified: su type does; parity port keeps this)
- `modules/alice/utils.py` — `get_mapper` → `sqlalchemy.inspect(model).mapper` (no lamb API needed)
- `modules/pythia/ltree.py` — vendored stack → collapse to `lamb.types.ltree_type` imports (~335 lines removed)
- `tests/models/system/dto.py` — `ImageSlice` test DTO → local dataclass/dict (image removal)
- isinstance sites needing re-point: `modules/mia/views.py` (`.international`), `modules/pythia/formula.py` (`.e164`)

**Project Messenger**: zero usage confirmed (two full-repo greps).

## Appendix C: Analysis Provenance

Three parallel read-only subagent audits (2026-12-15), sessions:
- **breaking-guard** `ses_d863a42e0ffeNLs6AU8GntEbv9` — exception-surface & breaking-change audit; downstream runtime failure classes; trap register (Appendix A); migration inventory (Appendix B)
- **explore** `ses_d863a3e13ffdvtKCvf7JSJEukj` — downstream API-surface inventory; vendored ltree discovery; `force_auto_coercion` non-usage verification (its "auto-coercion machinery is active downstream" claim was corrected by direct source inspection: `sqlalchemy_utils/listeners.py` + zero `force_auto_coercion` call sites in all three repos)
- **architect** `ses_d863a3acfffd3h884qxNtE56Zq` — replacement design sketches; ltree feasibility; sequencing