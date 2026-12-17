"""
Characterization tests for the legacy (pre-refactor) babel locale engine.

LEGACY BASELINE: the babel engine pinned below has been swapped for
langcodes. This suite is kept UNMODIFIED (assertions untouched) as the
before-state reference for the migration guide and is skipped wholesale via
the module-level ``pytestmark`` below; the current contract lives in
``tests/unit/types/test_lamb_locale_contract.py``.

These tests pin the babel-based contract of ``LambLocale`` /
``LambLocaleType`` / ``convert_locale_or_default`` / ``DeviceInfo`` as the
reference baseline for the langcodes replacement (characterization first,
then implementation).

Scope (legacy gap list):
1. ``convert_locale_or_default`` — graceful fallback, ``None``→default identity, ``lru_cache``
2. Import-time ``_DEFAULT_LOCALE`` parse — exotic values (``C``, ``POSIX``, ``.UTF-8`` suffixes)
3. The motivating ``ru-CY``/``ru_CY`` refusal on BOTH read paths (input + ``__post_init__`` hydration)
4. Separator nondeterminism (``LAMB_DEVICE_INFO_LOCALE_VALID_SEPS`` set iteration / PYTHONHASHSEED)
5. ``LambLocale`` equality/hash + ``DeviceInfo`` dataclass equality
6. ``process_bind_param`` wire format (underscore POSIX form) as contract
7. ``Unicode(10)`` length overflow vs dialect divergence (declarative pin only — see class docstring)
8. Variants attribute + likely-subtag expansion (``zh_TW`` → ``zh_Hant_TW``)
9. Empirical babel 2.19.0 matrix for the migration-guide "unverified cells"
   (``iw``/``in``/``zh_TW``/``C``/``C.UTF-8``/bare ``en``/``ru``/``no``) — recorded, not assumed.

Every expectation below was empirically verified against babel 2.19.0 on
CPython 3.14 (2026-12-16) before being written — see the session report in
``tmp_docs/test-engineer/``. These tests document the legacy contract and
must NOT be re-pointed at the new engine; the new engine gets its own suites.
"""

import logging
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from django.test import override_settings

from lamb.types.device_info_type import _DEFAULT_LOCALE, DeviceInfo, convert_locale_or_default
from lamb.types.locale_type import LambLocale, LambLocaleType

# Legacy guard: babel is no longer a dependency — skip collection cleanly
# when it is absent (the suite is skipped regardless).
babel = pytest.importorskip(
    "babel",
    reason="Legacy babel characterization suite; babel removed from dependencies",
)

# Whole-module legacy skip: every test below touches the swapped-out babel
# engine; assertions are NOT re-pointed at the langcodes implementation
# (the new engine has its own contract suite).
pytestmark = pytest.mark.skip(
    reason=(
        "Legacy pre-refactor babel contract baseline — before-state reference for "
        "the migration guide; current contract: test_lamb_locale_contract.py"
    )
)

_REPO_ROOT = Path(__file__).resolve().parents[3]


def _run_locale_subprocess(script: str, env_extra: dict[str, str] | None = None) -> str:
    """Run a lamb-locale snippet in an isolated subprocess and return its outcome line.

    Used for behaviors that must not leak into the test session: PYTHONHASHSEED
    variations and module import-time side effects (``_DEFAULT_LOCALE`` parse).
    """
    env = {**os.environ, **(env_extra or {})}
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        cwd=_REPO_ROOT,
        env=env,
        timeout=120,
        # check=False is intentional: the probe scripts report their own
        # outcome lines (including expected failures) on stdout
        check=False,
    )
    return proc.stdout.strip() or proc.stderr.strip()[-300:]


_SEED_PROBE_SCRIPT = """
import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
django.setup()
from lamb.types.locale_type import LambLocale
try:
    r = LambLocale.parse("ru-CY")
    print("OK:" + str(r))
except Exception as e:
    print(type(e).__name__)
"""


def _import_time_probe_script(default_setting: str) -> str:
    return f"""
import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
django.setup()
from django.conf import settings
settings.LAMB_DEVICE_DEFAULT_LOCALE = {default_setting!r}
try:
    import lamb.types.device_info_type as dit
    print("OK:" + str(dit._DEFAULT_LOCALE))
except Exception as e:
    print("IMPORT-EXC:" + type(e).__name__ + ":" + str(e))
"""


class TestConvertLocaleOrDefaultCharacterization:
    """Legacy baseline — ``convert_locale_or_default`` (device_info_type.py:30-66)."""

    def test_none_maps_to_default_locale_identity(self):
        """``None`` input returns the module-level ``_DEFAULT_LOCALE`` object itself."""
        result = convert_locale_or_default(None)

        assert result is _DEFAULT_LOCALE
        assert isinstance(result, LambLocale)

    def test_valid_string_parsed_equivalent_to_direct_parse(self):
        """A valid locale string parses to the same locale as ``LambLocale.parse``."""
        result = convert_locale_or_default("pt_BR")

        assert result == LambLocale.parse("pt_BR")
        assert str(result) == "pt_BR"

    def test_invalid_string_degrades_to_default_with_error_log(self, caplog):
        """Any parse failure is contained: ERROR log + ``_DEFAULT_LOCALE`` (graceful by contract)."""
        # Arrange — unique string: the function is lru_cached, a cache hit would skip the ERROR log
        invalid_locale = f"char_invalid_{uuid.uuid4().hex[:8]}"

        with caplog.at_level(logging.ERROR, logger="lamb.types.device_info_type"):
            result = convert_locale_or_default(invalid_locale)

        assert result is _DEFAULT_LOCALE
        assert "parsing failed" in caplog.text
        assert invalid_locale in caplog.text

    def test_bare_language_codes_survive_without_expansion(self):
        """Bare ``en``/``ru``/``no`` are NOT alias-expanded on the parse path (babel LOCALE_ALIASES
        applies only to ``default()``/``negotiate``) — relevant to hosts keeping a bare-code default."""
        for bare, expected_str in (("en", "en"), ("ru", "ru"), ("no", "no")):
            result = convert_locale_or_default(bare)
            assert str(result) == expected_str
            assert result.territory is None

    def test_lru_cache_memoizes_by_argument_value(self):
        """``@lru_cache`` (default maxsize=128): repeated calls return the identical object;
        a new unique string costs one miss, a repeat costs one hit."""
        info_before = convert_locale_or_default.cache_info()
        assert info_before.maxsize == 128

        # Arrange — unique key so the assertion is independent of session cache state
        unique_locale = f"char_memo_{uuid.uuid4().hex}"

        first = convert_locale_or_default(unique_locale)
        second = convert_locale_or_default(unique_locale)

        assert first is second
        info_after = convert_locale_or_default.cache_info()
        assert info_after.misses == info_before.misses + 1
        assert info_after.hits == info_before.hits + 1

    def test_unhashable_input_raises_type_error_at_cache_layer(self):
        """Unhashable arguments raise ``TypeError`` at the ``lru_cache`` layer — before the
        internal ``try`` (documented contract; unreachable from ``__post_init__``, which guards types)."""
        with pytest.raises(TypeError):
            convert_locale_or_default(["en_US"])


class TestDefaultLocaleImportTimeCharacterization:
    """Legacy baseline — import-time ``_DEFAULT_LOCALE`` parse (device_info_type.py:27)."""

    def test_default_locale_parsed_from_settings(self):
        """``_DEFAULT_LOCALE`` is ``LambLocale.parse(settings.LAMB_DEVICE_DEFAULT_LOCALE)``."""
        assert str(_DEFAULT_LOCALE) == "en_US"
        assert _DEFAULT_LOCALE.language == "en"
        assert _DEFAULT_LOCALE.territory == "US"

    def test_exotic_values_parse_under_current_engine(self):
        """The exotic ``LAMB_DEVICE_DEFAULT_LOCALE`` class parses fine on babel 2.19.0:
        ``C``/``POSIX`` map to ``en_US_POSIX``; encoding suffixes are stripped.
        (These are the cells the langcodes compatibility shim must preserve.)"""
        for raw, expected_str in (
            ("C", "en_US_POSIX"),
            ("POSIX", "en_US_POSIX"),
            ("C.UTF-8", "en_US_POSIX"),
            ("en_US.UTF-8", "en_US"),
        ):
            assert str(LambLocale.parse(raw)) == expected_str, f"unexpected outcome for {raw!r}"

    @pytest.mark.parametrize(
        ("default_setting", "expected_stdout"),
        [
            pytest.param("C", "OK:en_US_POSIX", id="c-maps-to-posix"),
            pytest.param("POSIX", "OK:en_US_POSIX", id="posix-maps-to-posix"),
            pytest.param("C.UTF-8", "OK:en_US_POSIX", id="encoding-suffix-stripped"),
            pytest.param(
                "bogus_default_999",
                "IMPORT-EXC:ValueError",
                id="invalid-default-crashes-import",
            ),
        ],
    )
    def test_import_time_parse_of_default_setting(self, default_setting, expected_stdout):
        """Module import re-parses the default in an isolated subprocess:
        exotic-but-babel-known values import cleanly; an invalid default raises at
        IMPORT time (ValueError) — the crash class the compatibility shim must prevent on langcodes."""
        stdout = _run_locale_subprocess(_import_time_probe_script(default_setting))

        assert stdout.startswith(expected_stdout)


class TestRuCYMotivatingFailureCharacterization:
    """Legacy baseline — the motivating ``ru-CY``/``ru_CY`` refusal on BOTH read paths.

    ``ru_CY`` is IANA-valid but absent from babel's CLDR dataset → parse failure on
    every path. Current (pre-refactor) outcome: graceful degradation to the default
    locale on both the input path (``convert_locale_or_default``) and the storage
    hydration path (``DeviceInfo.__post_init__``) — the user's language intent is
    silently replaced (the root defect the migration fixes).
    """

    def test_input_path_degrades_to_default_with_error_log(self, caplog):
        """Input path: ``convert_locale_or_default("ru-CY")`` → default locale + ERROR log."""
        # Arrange — clear the cache so the parse failure (and its ERROR log) is observable
        convert_locale_or_default.cache_clear()

        with caplog.at_level(logging.ERROR, logger="lamb.types.device_info_type"):
            result = convert_locale_or_default("ru-CY")

        assert result is _DEFAULT_LOCALE
        assert "parsing failed" in caplog.text
        assert "ru-CY" in caplog.text
        # The silent-degradation fact: user intent "ru" is replaced
        # by the default locale's language.
        assert result.language == _DEFAULT_LOCALE.language == "en"

    def test_input_path_underscore_form_degrades_to_default(self):
        """Input path, underscore form: same graceful degradation."""
        result = convert_locale_or_default("ru_CY")

        assert result is _DEFAULT_LOCALE

    def test_hydration_path_degrades_to_default(self):
        """Storage hydration path: ``DeviceInfo.__post_init__`` normalizes an unparseable
        stored locale to the default — no exception escapes construction (degrade-on-read)."""
        for stored in ("ru-CY", "ru_CY"):
            device_info = DeviceInfo(device_locale=stored)
            assert isinstance(device_info.device_locale, LambLocale)
            assert device_info.device_locale == _DEFAULT_LOCALE

    def test_direct_parse_failure_type_is_seed_dependent(self):
        """``LambLocale.parse`` on the motivating tags always FAILS, but the escaping
        exception type is nondeterministic (set-iteration over the separator union —
        pinned per-separator in ``TestSeparatorNondeterminismCharacterization`` and
        demonstrated across PYTHONHASHSEEDs below)."""
        from babel.core import UnknownLocaleError

        for tag in ("ru-CY", "ru_CY"):
            with pytest.raises((ValueError, UnknownLocaleError)):
                LambLocale.parse(tag)


class TestSeparatorNondeterminismCharacterization:
    """Legacy baseline — ``LAMB_DEVICE_INFO_LOCALE_VALID_SEPS`` set-iteration nondeterminism
    (locale_type.py:46): which separator is tried first depends on PYTHONHASHSEED, so
    the escaping exception TYPE for an all-seps-fail tag depends on it.

    Strategy (pin/demonstrate, no floating tests):
    - deterministic per-separator outcomes are pinned with the settings union emptied;
    - the nondeterministic class is demonstrated empirically across fixed PYTHONHASHSEED
      values in isolated subprocesses (asserting BOTH exception types are observed —
      the seed→order mapping itself is interpreter-internal and deliberately NOT pinned).
    """

    @pytest.mark.parametrize(
        ("sep", "tag", "expected_str"),
        [
            ("_", "en_US", "en_US"),
            ("-", "en-US", "en_US"),
            ("-", "ru-RU", "ru_RU"),
        ],
        ids=["underscore-form", "dash-form", "dash-form-ru"],
    )
    def test_isolated_separator_success_outcomes(self, sep, tag, expected_str):
        """With the settings union emptied, each separator parses only its own form;
        the parsed string form is the babel POSIX underscore identifier."""
        with override_settings(LAMB_DEVICE_INFO_LOCALE_VALID_SEPS=()):
            locale = LambLocale.parse(tag, sep=sep)

        assert str(locale) == expected_str

    @pytest.mark.parametrize(
        ("sep", "tag", "expected_exc", "expected_msg"),
        [
            (
                "_",
                "ru_CY",
                "UnknownLocaleError",
                "unknown locale 'ru_CY'",
            ),
            (
                "_",
                "ru-CY",
                "ValueError",
                "expected only letters, got 'ru-cy'",
            ),
            (
                "_",
                "en-US",
                "ValueError",
                "expected only letters, got 'en-us'",
            ),
            (
                "-",
                "ru_CY",
                "ValueError",
                "expected only letters, got 'ru_cy'",
            ),
            (
                "-",
                "ru-CY",
                "UnknownLocaleError",
                # quirk: babel reports the UNDERSCORE form even for a dash-sep parse
                "unknown locale 'ru_CY'",
            ),
            (
                "-",
                "en_US",
                "ValueError",
                "expected only letters, got 'en_us'",
            ),
        ],
        ids=[
            "underscore-sep/ru_CY/unknown-locale",
            "underscore-sep/ru-CY/value-error",
            "underscore-sep/en-US/value-error",
            "dash-sep/ru_CY/value-error",
            "dash-sep/ru-CY/unknown-locale",
            "dash-sep/en_US/value-error",
        ],
    )
    def test_isolated_separator_failure_outcomes(self, sep, tag, expected_exc, expected_msg):
        """Per-separator outcomes are deterministic and DIFFER by separator for the
        motivating tag: ``ru-CY`` is ValueError under ``sep="_"`` but UnknownLocaleError
        under ``sep="-"`` (and vice versa for ``ru_CY``) — this split is exactly what
        makes the union iteration order observable."""
        with (
            override_settings(LAMB_DEVICE_INFO_LOCALE_VALID_SEPS=()),
            pytest.raises((ValueError, babel.core.UnknownLocaleError)) as excinfo,
        ):
            LambLocale.parse(tag, sep=sep)

        assert type(excinfo.value).__name__ == expected_exc
        assert str(excinfo.value) == expected_msg

    @pytest.mark.parametrize("sep", ["_"], ids=["empty-union-with-unknown-sep"])
    def test_empty_setting_union_keeps_only_explicit_sep(self, sep):
        """Guard for the isolation technique itself: with ``VALID_SEPS=()`` the union
        is exactly ``{sep}``, so outcomes above are single-separator outcomes."""
        with (
            override_settings(LAMB_DEVICE_INFO_LOCALE_VALID_SEPS=()),
            # ru-RU parses ONLY under sep="-"; under sep="_" it must fail (syntax),
            # proving no second separator sneaked in.
            pytest.raises(ValueError),
        ):
            LambLocale.parse("ru-RU", sep=sep)

    @pytest.mark.parametrize("seed", ["0", "1", "2", "3", "4", "5"])
    def test_escape_type_depends_on_pythonhashseed(self, seed):
        """Demonstration (not pin): under the real settings union ``{"_", "-"}``, the
        escaping exception type for ``ru-CY`` varies with PYTHONHASHSEED. Each seed is
        run in an isolated subprocess; the companion aggregate test asserts both types
        appear across the sampled seeds."""
        seed_env = {"PYTHONHASHSEED": seed}

        stdout = _run_locale_subprocess(_SEED_PROBE_SCRIPT, env_extra=seed_env)

        assert stdout in {"ValueError", "UnknownLocaleError"}

    def test_both_exception_types_observed_across_seeds(self):
        """Aggregate demonstration of the separator-nondeterminism defect: across fixed
        PYTHONHASHSEED values 0–5, ``LambLocale.parse("ru-CY")`` escapes BOTH
        ``ValueError`` (when the ``"_"`` separator is iterated first) and
        ``UnknownLocaleError`` (when ``"-"`` is first). Deterministic fix target:
        a single parse path."""
        observed = set()
        for seed in ("0", "1", "2", "3", "4", "5"):
            stdout = _run_locale_subprocess(_SEED_PROBE_SCRIPT, env_extra={"PYTHONHASHSEED": seed})
            observed.add(stdout)

        assert observed == {"ValueError", "UnknownLocaleError"}


class TestLambLocaleEqualityHashCharacterization:
    """Legacy baseline — ``LambLocale`` equality/hash (babel attribute-based __eq__/__hash__)."""

    def test_separator_forms_produce_equal_locales_with_equal_hash(self):
        """Locales parsed from ``en_US`` and ``en-US`` are equal and hash-equal
        (babel compares parsed attributes, not the source string)."""
        underscore = LambLocale.parse("en_US")
        dash = LambLocale.parse("en-US")

        assert underscore == dash
        assert hash(underscore) == hash(dash)

    def test_equal_to_self_and_not_to_non_locale(self):
        """Equality is reflexive for same-tag parses and False against non-Locale values."""
        locale = LambLocale.parse("en_US")

        assert locale == LambLocale.parse("en_US")
        assert locale != "en_US"  # babel __eq__ returns False for non-Locale (not NotImplemented)

    def test_device_info_dataclass_equality(self):
        """``DeviceInfo`` is a plain dataclass: field-wise equality; locales equal across
        separator forms (post-normalization); inequality for different locales; equality
        against foreign/None values is False."""
        same_form = DeviceInfo(device_locale="en_US") == DeviceInfo(device_locale="en_US")
        cross_form = DeviceInfo(device_locale="en_US") == DeviceInfo(device_locale="en-US")
        different = DeviceInfo(device_locale="en_US") == DeviceInfo(device_locale="ru_RU")

        assert same_form is True
        assert cross_form is True
        assert different is False
        assert (DeviceInfo() == object()) is False
        assert (DeviceInfo() == None) is False


class TestWireFormatContractCharacterization:
    """Legacy baseline — ``LambLocaleType`` wire format: the CURRENT storage/API form
    is the babel POSIX underscore identifier (the form that flips to BCP 47 in v3.8)."""

    def test_impl_is_unicode_with_length_10(self):
        """Declarative storage contract: ``Unicode(10)`` (width decision deferred to the migration)."""
        locale_type = LambLocaleType()

        assert locale_type.impl.length == 10
        assert locale_type.python_type is LambLocale

    def test_process_bind_param_formats(self):
        """Bind contract: None passes through; raw strings pass through UNCHANGED (no
        normalization — a stored dash-form row stays dash-form); locale objects are
        rendered via ``str()`` (underscore form); other objects via ``str()`` too."""
        locale_type = LambLocaleType()

        assert locale_type.process_bind_param(None, dialect=None) is None
        assert locale_type.process_bind_param("de-DE", dialect=None) == "de-DE"
        assert locale_type.process_bind_param(LambLocale.parse("en_US"), dialect=None) == "en_US"
        assert locale_type.process_bind_param(12345, dialect=None) == "12345"

    def test_response_encode_is_underscore_form(self):
        """REST contract: ``response_encode`` returns the POSIX underscore string."""
        assert LambLocale.parse("ru_RU").response_encode() == "ru_RU"

    def test_device_info_to_json_locale_is_underscore_string(self):
        """Storage/API form: ``DeviceInfo.to_json()`` serializes the locale to the
        underscore string regardless of the separator used on input."""
        stored = DeviceInfo(device_locale="en-US").to_json()

        assert stored["device_locale"] == "en_US"

    def test_process_result_value_boundary_wrapping(self):
        """Read boundary: an unparseable stored value raises ``ServerError("Locale fields
        configured invalid")`` with ``__cause__`` chained. The empty string fails under
        BOTH separators (deterministic ValueError cause); for coverage-gap tags the
        cause TYPE is seed-dependent (see separator tests)."""
        from lamb.exc import ServerError

        locale_type = LambLocaleType()

        with pytest.raises(ServerError, match="Locale fields configured invalid") as excinfo:
            locale_type.process_result_value("", dialect=None)

        assert isinstance(excinfo.value.__cause__, ValueError)

    def test_coerce_boundary_wrapping(self):
        """Coercion boundary: ``_coerce`` wraps parse failures in
        ``InvalidParamValueError("Unknown or unsupported locale value {value}")``."""
        from lamb.exc import InvalidParamValueError

        locale_type = LambLocaleType()

        with pytest.raises(InvalidParamValueError, match="Unknown or unsupported locale value") as excinfo:
            locale_type._coerce("")

        assert isinstance(excinfo.value.__cause__, ValueError)


class TestColumnWidthDialectDivergenceCharacterization:
    """Legacy baseline — ``Unicode(10)`` overflow vs dialect divergence.

    LIMITATION (documented per task): actual SQLite-vs-PostgreSQL divergence cannot be
    exercised in unit scope — SQLite ignores VARCHAR length, PostgreSQL enforces it, so
    observing the failure requires real DBs (integration scope, TEST-003: real Docker
    services). Pinned here: the declarative width and the concrete overflow candidates;
    the divergence itself is a migration-guide fact."""

    def test_declarative_width_and_overflow_candidates(self):
        """Concrete overflow candidates against ``Unicode(10)`` under an enforcing dialect:
        - ``C``/``POSIX`` default → wire form ``en_US_POSIX`` = 11 chars > 10
        - practical BCP form ``en-GB-oxendict`` = 14 chars > 10 (note: babel drops the
          OXENDICT variant on parse, storing short ``en_GB`` — the overflow exposure is
          engine-specific; langcodes would preserve it)"""
        locale_type = LambLocaleType()
        width = locale_type.impl.length

        posix_wire_form = str(LambLocale.parse("C"))
        assert len(posix_wire_form) == 11
        assert len(posix_wire_form) > width

        bcp_long_tag = "en-GB-oxendict"
        assert len(bcp_long_tag) == 14
        assert len(bcp_long_tag) > width

        # babel quirk: the grandfathered variant is dropped on parse — stored form fits
        assert str(LambLocale.parse("en-GB-oxendict")) == "en_GB"


class TestVariantsAndLikelySubtagsCharacterization:
    """Legacy baseline — variants attribute + likely-subtag expansion on the parse path."""

    def test_likely_subtag_expansion_default_on(self):
        """``resolve_likely_subtags=True`` (default): ``zh_TW``/``zh-TW`` expand to
        ``zh_Hant_TW`` (script Hant) — the behavior the langcodes engine drops
        (zh-TW stays zh-TW on langcodes)."""
        for tag in ("zh_TW", "zh-TW"):
            locale = LambLocale.parse(tag)
            assert str(locale) == "zh_Hant_TW"
            assert locale.script == "Hant"

        # bare ``zh`` is NOT expanded (no likely-subtag for a bare code here)
        assert str(LambLocale.parse("zh")) == "zh"

    def test_likely_subtag_resolution_off(self):
        """``resolve_likely_subtags=False`` (Messenger ``normalize_language`` path):
        expansion-disabled parse FAILS for ``zh_TW``/``iw`` — they are not raw dataset
        entries; only the resolved forms exist."""
        with override_settings(LAMB_DEVICE_INFO_LOCALE_VALID_SEPS=()):
            # underscore-only union: deterministic UnknownLocaleError cells
            with pytest.raises(babel.core.UnknownLocaleError, match="unknown locale 'zh_TW'"):
                LambLocale.parse("zh_TW", sep="_", resolve_likely_subtags=False)
            with pytest.raises(babel.core.UnknownLocaleError, match="unknown locale 'iw'"):
                LambLocale.parse("iw", sep="_", resolve_likely_subtags=False)

            # a plain known locale still parses with resolution off
            assert str(LambLocale.parse("en_US", sep="_", resolve_likely_subtags=False)) == "en_US"

    def test_variants_attribute_is_engine_registry_not_parse_derived(self):
        """Quirk: ``LambLocale.variants`` is babel's locale-data variant registry —
        NON-EMPTY and identical in spirit across locales regardless of the parsed
        identifier (``en_US`` "contains" VALENCIA although no variant subtag was given).
        The langcodes type removes this surface (hosts read ``.variants``/tag on the new type)."""
        en_us = LambLocale.parse("en_US")
        ru_ru = LambLocale.parse("ru_RU")

        assert len(en_us.variants) > 0
        assert "VALENCIA" in en_us.variants
        assert "VALENCIA" in ru_ru.variants


class TestEmpiricalBabelMatrixCharacterization:
    """Legacy baseline — empirical pin of the babel 2.19.0 matrix for the
    migration-guide "unverified cells" (``iw``/``in``/``zh_TW``/``C``/``C.UTF-8``/
    bare ``en``/``ru``/``no``). Values recorded empirically 2026-12-16
    (CPython 3.14, babel 2.19.0) — not assumed."""

    @pytest.mark.parametrize(
        ("tag", "expected_str", "expected_language", "expected_territory"),
        [
            # legacy codes: babel resolves via likely-subtags to modern form + default territory
            ("iw", "he_IL", "he", "IL"),
            ("in", "id_ID", "id", "ID"),
            # likely-subtag expansion
            ("zh_TW", "zh_Hant_TW", "zh", "TW"),
            # exotic POSIX stems
            ("C", "en_US_POSIX", "en", "US"),
            ("POSIX", "en_US_POSIX", "en", "US"),
            ("C.UTF-8", "en_US_POSIX", "en", "US"),
            # encoding suffix stripped
            ("en_US.UTF-8", "en_US", "en", "US"),
            # bare codes survive unchanged (no LOCALE_ALIASES expansion on the parse path)
            ("en", "en", "en", None),
            ("ru", "ru", "ru", None),
            ("no", "no", "no", None),
            # modern forms round-trip
            ("he", "he", "he", None),
            ("id", "id", "id", None),
            # grandfathered tag: OXENDICT variant DROPPED on parse
            ("en-GB-oxendict", "en_GB", "en", "GB"),
            # POSIX variant preserved in the identifier form
            ("en_US_POSIX", "en_US_POSIX", "en", "US"),
        ],
        ids=[
            "iw",
            "in",
            "zh_TW",
            "C",
            "POSIX",
            "C.UTF-8",
            "en_US.UTF-8",
            "en",
            "ru",
            "no",
            "he",
            "id",
            "en-GB-oxendict",
            "en_US_POSIX",
        ],
    )
    def test_lamb_locale_parse_matrix(self, tag, expected_str, expected_language, expected_territory):
        """``LambLocale.parse`` (settings separator union) — full component pin."""
        locale = LambLocale.parse(tag)

        assert str(locale) == expected_str
        assert locale.language == expected_language
        assert locale.territory == expected_territory

    @pytest.mark.parametrize(
        ("tag", "expected_str"),
        [
            ("iw", "he_IL"),
            ("in", "id_ID"),
            ("zh_TW", "zh_Hant_TW"),
            ("C", "en_US_POSIX"),
            ("C.UTF-8", "en_US_POSIX"),
            ("en", "en"),
            ("ru", "ru"),
            ("no", "no"),
        ],
    )
    def test_direct_babel_locale_parse_matrix(self, tag, expected_str):
        """Direct ``babel.Locale.parse`` (default ``sep="_"``) — the migration-guide cells
        at the engine level; identical outcomes to the ``LambLocale`` path for these tags."""
        locale = babel.Locale.parse(tag)

        assert str(locale) == expected_str

    @pytest.mark.parametrize(
        ("tag", "expected_exc"),
        [
            ("ru_CY", "UnknownLocaleError"),
            ("ru-CY", "ValueError"),
        ],
        ids=["ru_CY-unknown-locale", "ru-CY-value-error"],
    )
    def test_direct_babel_locale_parse_failure_matrix(self, tag, expected_exc):
        """Direct ``babel.Locale.parse`` with the DEFAULT ``sep="_"``: the motivating tag
        fails as UnknownLocaleError (underscore form) / ValueError (dash form). The
        ``LambLocale`` union path is seed-dependent (see separator tests)."""
        with pytest.raises((ValueError, babel.core.UnknownLocaleError)) as excinfo:
            babel.Locale.parse(tag)

        assert type(excinfo.value).__name__ == expected_exc
