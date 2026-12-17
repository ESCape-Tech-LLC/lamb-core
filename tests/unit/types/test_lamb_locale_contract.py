"""
AP-009 contract tests for the langcodes-based locale engine.

These tests pin the POST-AP-009 contract of ``LambLocale`` / ``LambLocaleType``
as specified in ``architecture/proposals/AP-009-langcodes-locale.md`` §D
(decisions F.1–F.6):

- single deterministic parse path: the constructor (F.1/F.3 — no ``.parse``,
  no separator-set nondeterminism)
- langcodes structural parsing + normalization; no CLDR coverage model
  (``ru-CY`` parses; ``zh-TW`` is NOT expanded)
- C/POSIX compatibility shim → pinned tag ``en-US-posix`` (F.4/D-SHIM)
- BCP 47 hyphen wire form via ``str()``/``.tag``/JSON (F.4)
- unbounded ``Unicode`` storage (F.2)
- ``LanguageTagError`` exception contract (D.3)

Companion legacy suite: ``tests/unit/types/test_locale_type_legacy_characterization.py``
(pre-AP-009 babel baseline, kept as the before-state reference).
"""

import pytest
from langcodes.tag_parser import LanguageTagError

from lamb.exc import ServerError
from lamb.types.device_info_type import DeviceInfo
from lamb.types.locale_type import LambLocale, LambLocaleType


class TestConstructorSingleParsePath:
    """F.1/F.3: the constructor IS the parse path; ``.parse`` and the separator
    settings are gone."""

    def test_constructor_accepts_hyphen_form(self):
        assert LambLocale("en-US").tag == "en-US"

    def test_constructor_accepts_legacy_underscore_form(self):
        assert LambLocale("en_US").tag == "en-US"

    def test_constructor_is_case_insensitive(self):
        assert LambLocale("EN-us").tag == "en-US"
        assert LambLocale("EN_US") == LambLocale("en_us")

    def test_no_parse_classmethod(self):
        assert not hasattr(LambLocale, "parse")

    def test_default_locale_value_parses_deterministically(self):
        # LAMB_DEVICE_INFO_DEFAULT_LOCALE default "en_US" → canonical "en-US"
        assert LambLocale("en_US").tag == "en-US"


class TestBabelSurfaceRemoved:
    """F.1: the babel-specific surface is removed."""

    def test_no_babel_in_mro(self):
        assert not any(cls.__module__.startswith("babel") for cls in LambLocale.__mro__)

    def test_no_variant_attribute(self):
        # old babel exposed .variant (single string); the contract exposes .variants (tuple)
        with pytest.raises(AttributeError):
            LambLocale("en-US").variant

    def test_no_display_name_or_language_name(self):
        locale = LambLocale("en-US")
        assert not hasattr(locale, "display_name")
        assert not hasattr(locale, "language_name")

    def test_no_modifier(self):
        with pytest.raises(AttributeError):
            LambLocale("en-US").modifier

    def test_no_negotiate(self):
        assert not hasattr(LambLocale, "negotiate")


class TestStructuralParse:
    """langcodes structural parsing: no coverage-based refusal, no likely-subtag
    expansion."""

    def test_ru_cy_accepted(self):
        # the motivating babel failure (nondeterministic ru-CY refusal) is gone
        assert LambLocale("ru-CY").tag == "ru-CY"
        assert LambLocale("ru_CY").tag == "ru-CY"

    def test_zh_tw_not_expanded(self):
        # babel expanded zh_TW → zh_Hant_TW; langcodes get() does not expand
        assert LambLocale("zh-TW").tag == "zh-TW"

    def test_bare_codes_not_expanded(self):
        assert LambLocale("en").tag == "en"
        assert LambLocale("ru").tag == "ru"
        assert LambLocale("no").tag == "no"


class TestNormalization:
    """langcodes normalization (deprecated/replaced codes are mapped)."""

    def test_iw_to_he(self):
        assert LambLocale("iw").tag == "he"
        assert LambLocale("iw").language == "he"

    def test_in_to_id(self):
        assert LambLocale("in").tag == "id"

    def test_sh_qu_to_sr_latn_eu(self):
        assert LambLocale("sh-QU").tag == "sr-Latn-EU"

    def test_en_gb_oed_to_oxendict(self):
        assert LambLocale("en-gb-oed").tag == "en-GB-oxendict"
        assert LambLocale("en-gb-oed").variants == ("oxendict",)


class TestUnspecifiedTagEdge:
    """D-2 (disclosure, audit §3.4): langcodes PARSES the unspecified tag
    ``und`` (babel refused it → graceful default); ``root`` normalizes to it.
    The unspecified language subtag yields ``language is None`` (handoff §0).
    """

    def test_und_language_is_none(self):
        assert LambLocale("und").language is None

    def test_und_tag_and_posix(self):
        assert LambLocale("und").tag == "und"
        assert LambLocale("und").posix == "und"

    def test_root_normalizes_to_und(self):
        assert LambLocale("root").tag == "und"
        assert LambLocale("root").posix == "und"
        assert LambLocale("root").language is None


class TestCompatShim:
    """F.4/D-SHIM: C/POSIX compatibility shim — pinned tag ``en-US-posix``.

    langcodes canonicalizes variant subtags to lowercase (case is restored for
    script/territory only), so ``en_US_POSIX``/``POSIX`` inputs converge on the
    same canonical tag the shim emits.
    """

    PINNED_POSIX_TAG = "en-US-posix"

    def test_c_maps_to_pinned_tag(self):
        assert LambLocale("C").tag == self.PINNED_POSIX_TAG

    def test_posix_maps_to_pinned_tag(self):
        assert LambLocale("POSIX").tag == self.PINNED_POSIX_TAG

    def test_c_and_posix_agree(self):
        assert LambLocale("C").tag == LambLocale("POSIX").tag == self.PINNED_POSIX_TAG

    def test_stem_match_is_case_and_separator_insensitive(self):
        assert LambLocale("c").tag == self.PINNED_POSIX_TAG

    def test_encoding_suffix_stripped_for_posix(self):
        assert LambLocale("C.UTF-8").tag == self.PINNED_POSIX_TAG

    def test_legacy_posix_rows_converge(self):
        # babel-stored en_US_POSIX re-parses to the SAME canonical tag
        assert LambLocale("en_US_POSIX").tag == self.PINNED_POSIX_TAG
        assert LambLocale("en-US-POSIX").tag == self.PINNED_POSIX_TAG

    def test_posix_rendering_and_components(self):
        locale = LambLocale("C")
        assert locale.posix == "en_US_posix"
        assert locale.language == "en"
        assert locale.territory == "US"
        assert locale.variants == ("posix",)

    def test_encoding_suffix_stripped_for_regular_tags(self):
        # babel parsed en_US.UTF-8 → en_US; preserved via suffix stripping
        assert LambLocale("en_US.UTF-8").tag == "en-US"


class TestStringForms:
    """F.4/D.4: BCP 47 hyphen wire form; ``.posix`` renders legacy underscores."""

    def test_tag_is_hyphen_form(self):
        assert LambLocale("ru_RU").tag == "ru-RU"

    def test_str_equals_tag(self):
        assert str(LambLocale("ru_RU")) == "ru-RU"

    def test_posix_underscore_form(self):
        assert LambLocale("ru_RU").posix == "ru_RU"

    def test_posix_roundtrip(self):
        # legacy underscore storage hydrates to the same canonical tag
        assert LambLocale(LambLocale("ru-RU").posix).tag == "ru-RU"

    def test_repr_contains_tag(self):
        assert "ru-RU" in repr(LambLocale("ru_RU"))

    def test_str_and_repr_exact_forms(self):
        # audit §3.2: exact wire/debug forms (locale_type.py:109-115)
        locale = LambLocale("en_US")
        assert str(locale) == "en-US"
        assert repr(locale) == "LambLocale('en-US')"


class TestComponents:
    """D.1: structured component access."""

    def test_language(self):
        assert LambLocale("ru-RU").language == "ru"

    def test_territory(self):
        assert LambLocale("ru-RU").territory == "RU"

    def test_script(self):
        assert LambLocale("zh-Hant").script == "Hant"

    def test_missing_components_are_none(self):
        locale = LambLocale("en")
        assert locale.script is None
        assert locale.territory is None

    def test_variants_is_tuple(self):
        assert LambLocale("de-DE-1901").variants == ("1901",)
        assert LambLocale("ja-Latn-hepburn").variants == ("hepburn",)
        assert LambLocale("en").variants == ()


class TestEqualityHash:
    """Canonical-tag equality/hash."""

    def test_separator_insensitive_equality(self):
        assert LambLocale("ru_RU") == LambLocale("ru-RU")

    def test_normalized_equality(self):
        assert LambLocale("iw") == LambLocale("he")

    def test_hash_consistent_with_equality(self):
        assert hash(LambLocale("ru_RU")) == hash(LambLocale("ru-RU"))

    def test_set_deduplication(self):
        unique = {LambLocale("ru_RU"), LambLocale("ru-RU"), LambLocale("RU-ru")}
        assert len(unique) == 1

    def test_distinct_tags_not_equal(self):
        assert LambLocale("en-US") != LambLocale("en-GB")

    def test_not_equal_to_non_locale_objects(self):
        # mirrors the langcodes convention: False for foreign objects
        assert LambLocale("en-US") != "en-US"
        assert LambLocale("en-US") != object()

    def test_eq_returns_false_not_notimplemented_for_foreign_types(self):
        # audit §3.3: __eq__ explicitly returns False (locale_type.py:119-120)
        # — NotImplemented would also evaluate `==` as False via the identity
        # fallback, so pin the dunder result directly
        locale = LambLocale("en-US")
        assert locale.__eq__("en-US") is False
        assert locale.__eq__(None) is False
        assert locale.__eq__(12345) is False
        assert locale.__eq__(object()) is False


class TestExceptionContract:
    """D.3: ``LanguageTagError`` (a ``ValueError`` subclass) for malformed tags."""

    def test_language_tag_error_is_value_error(self):
        assert issubclass(LanguageTagError, ValueError)

    @pytest.mark.parametrize("bad", ["", "x", "en-", "zh-tw-hant", "invalid_locale_12345"])
    def test_malformed_raises_language_tag_error(self, bad):
        with pytest.raises(LanguageTagError):
            LambLocale(bad)

    def test_caught_as_value_error(self):
        with pytest.raises(ValueError):
            LambLocale("en-")

    @pytest.mark.parametrize("bad", [12345, None])
    def test_non_container_non_str_input_raises_type_error(self, bad):
        # audit §3.6 (corrected per fresh-read): the shim's `"." in identifier`
        # membership check (locale_type.py:35) runs BEFORE str.split — for
        # non-container non-str it raises TypeError, not AttributeError
        with pytest.raises(TypeError):
            LambLocale(bad)

    def test_container_non_str_input_raises_attribute_error(self):
        # the AttributeError path (locale_type.py:74-75 docstring) requires a
        # container: `"." in [...]` succeeds, then `.replace`/`.split` is missing
        with pytest.raises(AttributeError):
            LambLocale(["en_US"])


class TestResponseEncode:
    """D.4: JSON/REST wire form is the hyphen tag."""

    def test_renders_hyphen_tag(self):
        assert LambLocale("ru_RU").response_encode() == "ru-RU"

    def test_accepts_request_kwarg(self):
        # ResponseEncodableMixin threads `request` through; the locale ignores it
        assert LambLocale("ru_RU").response_encode(request=None) == "ru-RU"


class TestStorageContract:
    """F.2/D.4: unbounded storage; hyphen wire form survives the round-trip."""

    def test_impl_is_unbounded_unicode(self):
        assert LambLocaleType().impl.length is None

    def test_bind_renders_hyphen_tag(self):
        locale_type = LambLocaleType()
        assert locale_type.process_bind_param(LambLocale("ru_RU"), dialect=None) == "ru-RU"

    def test_bind_string_pass_through(self):
        # D-BIND: raw strings pass through unchanged (legacy tolerance)
        locale_type = LambLocaleType()
        assert locale_type.process_bind_param("en_US", dialect=None) == "en_US"

    def test_result_value_roundtrip(self):
        locale_type = LambLocaleType()
        stored = locale_type.process_bind_param(LambLocale("en_US"), dialect=None)
        assert locale_type.process_result_value(stored, dialect=None) == LambLocale("en_US")

    def test_legacy_underscore_rows_hydrate(self):
        # babel-era stored rows (underscore form) re-parse to canonical tags
        locale_type = LambLocaleType()
        assert locale_type.process_result_value("en_US", dialect=None) == LambLocale("en-US")

    def test_legacy_underscore_row_rerolls_to_hyphen_on_rebind(self):
        # audit §3.8: stored `en_US` → hydrate → re-bind re-rolls the value
        # to the BCP 47 hyphen form on the next store (locale_type.py:188-194)
        locale_type = LambLocaleType()
        hydrated = locale_type.process_result_value("en_US", dialect=None)
        assert locale_type.process_bind_param(hydrated, dialect=None) == "en-US"

    def test_invalid_stored_value_raises_server_error_with_cause(self):
        locale_type = LambLocaleType()
        with pytest.raises(ServerError) as excinfo:
            locale_type.process_result_value("invalid_locale_12345", dialect=None)
        # exception chain (overview §A.2): ServerError.__cause__ is the engine error
        assert isinstance(excinfo.value.__cause__, LanguageTagError)


class TestNonStrBoundaryInput:
    """Audit §3.7 (hardened boundary handlers): a non-str value is NOT a
    ``LanguageTagError``, so it escapes the handlers' ``except`` clauses
    (locale_type.py:191-193, 214-216). Baseline-equivalent — the same escape
    existed before AP-009 — characterized here, NOT changed. Actual type per
    fresh-read: ``TypeError`` (the shim's ``in`` check at :35 fires before
    ``str.split``) for non-container non-str values."""

    def test_process_result_value_non_str_raises_type_error(self):
        locale_type = LambLocaleType()
        with pytest.raises(TypeError):
            locale_type.process_result_value(12345, dialect=None)

    def test_coerce_non_str_raises_type_error(self):
        locale_type = LambLocaleType()
        with pytest.raises(TypeError):
            locale_type._coerce(12345)


class TestDeviceInfoWireForm:
    """Audit §3.1: ``DeviceInfo.to_json()["device_locale"]`` renders the BCP 47
    hyphen tag via ``response_encode`` (device_info_type.py:282-283); the JSON
    keys are unchanged. The adapted device_info suite pins only the str type —
    this is the explicit hyphen-value pin."""

    def test_to_json_device_locale_is_hyphen_tag(self):
        device = DeviceInfo(device_locale="ru_RU")
        assert device.to_json()["device_locale"] == "ru-RU"

    def test_response_encode_device_locale_is_hyphen_tag(self):
        # response_encode() delegates to to_json() (device_info_type.py:291)
        device = DeviceInfo(device_locale="en_US")
        assert device.response_encode()["device_locale"] == "en-US"


class TestImmutability:
    """D.1: components are read-only after construction."""

    def test_component_assignment_raises_attribute_error(self):
        locale = LambLocale("en-US")
        with pytest.raises(AttributeError):
            locale.language = "de"

    def test_tag_assignment_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            LambLocale("en-US").tag = "de-DE"
