# Migration Guide: v3.8

Guide to lamb v3.8 changes, organized in numbered blocks — one per change area. **Block 1** covers locale handling; future blocks are added as their tracks land.

> **Applies to:** breaking changes shipped in a MINOR release (project convention).

## Block 1 — Locale handling: babel → langcodes

### Changes at a Glance

| Before (≤ v3.7) | After (v3.8) | Host action |
|-----------------|--------------|-------------|
| Wire format `ru_RU` (POSIX underscore) | BCP 47 hyphen: `str()`/`.tag`/JSON → `ru-RU`; `.posix` renders the legacy form | Accept both forms during the re-roll (storage/analytics/Kafka/logs) |
| Tag parsing via `.parse` classmethod (`sep`/`resolve_likely_subtags`); component-based constructor | Constructor-only: `LambLocale(tag)` — `.parse` + kwargs **removed** (the old constructor did not parse tag strings) | `LambLocale.parse(x, ...)` → `LambLocale(x)`; `LambLocale("en", "US")` → `LambLocale("en-US")` |
| `.variant` (`str`) | `.variants` (`tuple[str, ...]`) | Update reads |
| babel surface: `display_name`, `.modifier`, `negotiate` | Removed | [Custom-type recipe](custom-locale-types.md) if needed |
| `babel.core.UnknownLocaleError` (plain `Exception`) | `langcodes.tag_parser.LanguageTagError` (⊂ `ValueError`); boundary wrappers unchanged | `except ValueError` keeps working; adapt `UnknownLocaleError` handlers |
| `LAMB_DEVICE_DEFAULT_LOCALE` | `LAMB_DEVICE_INFO_DEFAULT_LOCALE` — **no alias** (old name fails silently) | Rename in `settings.py` |
| `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS` | Removed | Remove leftovers (unused, harmless) |
| `C`/`POSIX`/`C.UTF-8` → babel `en_US_POSIX` | Shim → pinned `en-US-posix`; encoding suffix stripped | Stored-value comparisons see the change |
| `babel` dependency | `langcodes>=3.5` added; `babel` removed | Hosts relying on transitive `babel`: declare it yourself |
| `LambLocaleType` column `Unicode(10)` | Unbounded `Unicode` | Standalone `LambLocaleType` columns: migration required — switch to unbounded `VARCHAR` (11–14 char tags overflow); `DeviceInfoType` (JSONB) hosts: no migration — legacy rows remain readable |

### What to Check

- grep your host code for: `LambLocale.parse`, `.variant`, `display_name`, `negotiate`, `UnknownLocaleError`, `LAMB_DEVICE_DEFAULT_LOCALE`, `VALID_SEPS`.
- Default-locale setting rename: **no alias** — a host keeping the old name silently loses its custom default (Django tolerates unknown settings).
- Device-locale headers: names unchanged, but dash-form headers now parse instead of degrading to the default.

### Behavior Notes

- **Exceptions:** parse failures raise `langcodes.tag_parser.LanguageTagError` (⊂ `ValueError`) — `except ValueError` blocks keep working; `babel.core.UnknownLocaleError` no longer escapes lamb (boundary wrappers unchanged — only `__cause__`). Non-`str` constructor input is outside the `str` contract (`TypeError` / `AttributeError`, propagates unwrapped).
- **Compat shim:** `C`/`POSIX` stems and encoding suffixes (`C.UTF-8`, `en_US.UTF-8`) map to the pinned `en-US-posix` / suffix-stripped tags; legacy `en_US_POSIX` rows converge on the same tag; the shim also protects the import-time default (an exotic `LAMB_DEVICE_INFO_DEFAULT_LOCALE` such as `"C"` no longer crashes at import).

**Normalization divergences from babel:**

| Input | v3.7 (babel) | v3.8 (langcodes) |
|-------|--------------|------------------|
| `iw` | `he_IL` | `he` (bare) |
| `in` | `id_ID` | `id` (bare) |
| `en-GB-oxendict` | `en_GB` (variant dropped) | `en-GB-oxendict` (variant preserved) |
| `zh-TW` | `zh_Hant_TW` (likely-subtag expansion) | `zh-TW` (no expansion) |
| `ru-CY` | `UnknownLocaleError` (absent from CLDR coverage) | `ru-CY` parses |
| `und`/`root` | rejected → degraded to the default | parses: `.language` → `None`, `.tag` = `"und"` |

- Additional canonicalizations: `en-gb-oed` → `en-GB-oxendict`, `QU` → `EU`, `sh-QU` → `sr-Latn-EU`.
- Consumers of `.language` get `None` on `und`-class headers — handle explicitly.

### Dependencies

- `langcodes>=3.5` added — pure Python, MIT, no hard dependencies; compatible with Python >=3.14.
- `babel` leaves the lamb install set. Hosts that relied on transitive `babel` (custom types needing display names / formatting / negotiation): declare it yourself — `uv add babel` ([babel worked example](custom-locale-types.md#bringing-back-the-babel-engine-host-side)).

## Related Documentation

- [Custom Locale Types — recipe](custom-locale-types.md) — host-side locale type, `DeviceInfo`/`LambLocaleType` subclasses, `LAMB_DEVICE_INFO_CLASS` hook, nearest-match resolution, babel worked example
- [Types reference](../reference/types.md) — `LambLocale` / `LambLocaleType` / `DeviceInfo` contract
- [Settings reference](../reference/settings.md) — device-info settings
