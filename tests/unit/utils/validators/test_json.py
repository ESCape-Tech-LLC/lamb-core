"""
Tests for validate_json() in lamb/utils/validators.py (AP-008, G.3 Phase 3).

Covers the Phase 3 checklist:
1. Characterization of the delegation contract (validate_not_empty / validate_length
   on None / empty / whitespace with allow_none True/False) — locks the exact
   exception types and dict-shaped error_details that validate_json inherits on those
   paths (🔴 DEV-004 / 🔴 TEST-006). Existing loose coverage lives in
   TestValidateNotEmpty / TestValidateLength in tests/unit/utils/validators/
   and is intentionally NOT duplicated — only exact-type / error_details assertions
   are added here.
2. Basic JSON parsing (valid/invalid, key=None path, __cause__ preservation)
3. JSON Schema validation (valid/invalid instances; required/type/minimum/enum,
   Appendix A patterns)
4. allow_none semantics (F.4 Option C: None + empty string + whitespace-only)
5. Whitespace preservation (predicate return discarded — trimming must NOT
   corrupt parsed values)
6. Type contract — str | bytes (Amendment 4) + invalid input types
7. dpath_value integration (transform / partial(schema=...) / AP-001 semantics)
8. Security (abstract public messages, safe error_details — no raw values)

All tests are pure sync/CPU — plain `def test_*` per 🔴 TEST-004.
"""

import json
from functools import partial

import jsonschema
import pytest

from lamb.exc import InvalidParamTypeError, InvalidParamValueError
from lamb.utils.dpath import dpath_value
from lamb.utils.validators import validate_json, validate_length, validate_not_empty

# =========================================================================
# Test data (AP-008 Appendix A patterns)
# =========================================================================

OBJECT_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer", "minimum": 0, "maximum": 150},
    },
    "required": ["name"],
}

ARRAY_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"id": {"type": "integer"}, "name": {"type": "string"}},
        "required": ["id", "name"],
    },
    "minItems": 1,
    "maxItems": 100,
}

ENUM_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["pending", "active", "completed", "cancelled"]},
    },
}

# Sentinel used by the security tests to prove raw values never leak publicly.
SECRET = "sup3r-s3cr3t-password"


# =========================================================================
# 1. CHARACTERIZATION — delegation contract (validate_not_empty / validate_length)
# =========================================================================


class TestCharacterizationDelegationContract:
    """Locks the EXACT behavior validate_json delegates to via validate_not_empty.

    validate_json calls validate_not_empty(value, key=key, trimming=True,
    allow_none=allow_none) as a predicate and discards its return. On failure
    paths the exception type and the dict-shaped error_details come from
    validate_length (lamb/utils/validators.py:74-141, Amendment 5), NOT from
    validate_json itself (AP-008 F.3 note, rev. 2026-12-12).
    """

    # ------------------------------------------------------------------
    # validate_not_empty
    # ------------------------------------------------------------------

    def test_validate_not_empty_non_empty_string_returns_value(self):
        """Non-empty string passes the predicate unchanged"""
        result = validate_not_empty("hello")

        assert result == "hello"

    def test_validate_not_empty_empty_string_allow_none_false_raises_invalid_param_value_error(self):
        """Empty string with allow_none=False -> InvalidParamValueError, dict-shaped details"""
        # Arrange/Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_not_empty("")

        # Assert — exact validate_length message for key=None ("Field " + "" + " have...")
        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}

    def test_validate_not_empty_whitespace_string_allow_none_false_raises_invalid_param_value_error(self):
        """Whitespace-only string is trimmed to empty -> same InvalidParamValueError path"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_not_empty("   ")

        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}

    def test_validate_not_empty_none_allow_none_false_raises_invalid_param_type_error(self):
        """None with allow_none=False -> InvalidParamTypeError (len(None) fails in validate_length)"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_not_empty(None)

        assert exc_info.value.message == "Invalid param type for None, that not support length info"
        assert exc_info.value.error_details == {"key": None, "reason": "type_mismatch"}

    def test_validate_not_empty_none_allow_none_true_returns_none(self):
        """None with allow_none=True -> early return None"""
        result = validate_not_empty(None, allow_none=True)

        assert result is None

    def test_validate_not_empty_empty_string_allow_none_true_returns_none(self):
        """Empty string with allow_none=True -> trimmed to None via empty_as_none"""
        result = validate_not_empty("", allow_none=True)

        assert result is None

    def test_validate_not_empty_whitespace_string_allow_none_true_returns_none(self):
        """Whitespace-only string with allow_none=True -> None"""
        result = validate_not_empty("   ", allow_none=True)

        assert result is None

    def test_validate_not_empty_error_details_is_dict_key_and_reason(self):
        """Dict-shaped contract (Amendment 5): error_details is {"key", "reason"}, not a bare key"""
        # Arrange/Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_not_empty("", key="config", allow_none=False)

        # Assert
        assert exc_info.value.message == "Field config have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": "config", "reason": "empty_value"}

    def test_validate_not_empty_none_error_details_is_dict_key_and_reason(self):
        """Dict-shaped contract (Amendment 5) on the None/type path as well"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_not_empty(None, key="config", allow_none=False)

        assert exc_info.value.message == "Invalid param type for config, that not support length info"
        assert exc_info.value.error_details == {"key": "config", "reason": "type_mismatch"}

    # ------------------------------------------------------------------
    # validate_length (direct — same contract validate_json inherits)
    # ------------------------------------------------------------------

    def test_validate_length_empty_string_allow_none_false_raises_invalid_param_value_error(self):
        """validate_length("") -> InvalidParamValueError (empty_as_none path)"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_length("")

        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}

    def test_validate_length_empty_string_allow_none_true_returns_none(self):
        """validate_length("", allow_none=True) -> None"""
        result = validate_length("", allow_none=True)

        assert result is None

    def test_validate_length_whitespace_allow_none_false_raises_invalid_param_value_error(self):
        """validate_length("   ") -> trimmed to empty -> InvalidParamValueError"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_length("   ")

        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}

    def test_validate_length_whitespace_allow_none_true_returns_none(self):
        """validate_length("   ", allow_none=True) -> None"""
        result = validate_length("   ", allow_none=True)

        assert result is None

    def test_validate_length_none_allow_none_false_raises_invalid_param_type_error(self):
        """validate_length(None) -> InvalidParamTypeError (len(None) fails)"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_length(None)

        assert exc_info.value.message == "Invalid param type for None, that not support length info"
        assert exc_info.value.error_details == {"key": None, "reason": "type_mismatch"}

    def test_validate_length_none_allow_none_true_returns_none(self):
        """validate_length(None, allow_none=True) -> None (early return)"""
        result = validate_length(None, allow_none=True)

        assert result is None


# =========================================================================
# 2. BASIC PARSING
# =========================================================================


class TestValidateJsonBasicParsing:
    """Checklist item 2 — valid/invalid JSON, key parameter, __cause__"""

    def test_validate_json_valid_object(self):
        """Valid JSON object parses to dict"""
        result = validate_json('{"name": "Alice", "age": 30}')

        assert result == {"name": "Alice", "age": 30}

    def test_validate_json_valid_array(self):
        """Valid JSON array parses to list"""
        result = validate_json("[1, 2, 3]")

        assert result == [1, 2, 3]

    def test_validate_json_valid_string_primitive(self):
        """JSON string primitive parses to str"""
        result = validate_json('"hello"')

        assert result == "hello"

    def test_validate_json_valid_number_primitive(self):
        """JSON number primitive parses to int"""
        result = validate_json("42")

        assert result == 42

    def test_validate_json_valid_bool_primitive(self):
        """JSON bool primitive parses to bool"""
        result = validate_json("true")

        assert result is True

    def test_validate_json_null_literal_returns_none(self):
        """Quirk characterization: 'null' parses to None via json.loads (predicate passed
        the 4-char string through; this is a parsed value, NOT an allow_none path)"""
        result = validate_json("null")

        assert result is None

    def test_validate_json_invalid_json_raises_invalid_param_value_error(self):
        """Invalid JSON -> InvalidParamValueError with abstract message, key=None details,
        and __cause__ preserved as json.JSONDecodeError"""
        # Arrange/Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("{invalid")

        # Assert
        assert exc_info.value.message == "Invalid JSON format"
        assert exc_info.value.error_details == {"key": None, "reason": "invalid_json"}
        assert isinstance(exc_info.value.__cause__, json.JSONDecodeError)

    def test_validate_json_invalid_json_with_key_populates_error_details(self):
        """key= propagates into error_details on the invalid_json path"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("not json at all", key="config_json")

        assert exc_info.value.message == "Invalid JSON format"
        assert exc_info.value.error_details == {"key": "config_json", "reason": "invalid_json"}
        assert isinstance(exc_info.value.__cause__, json.JSONDecodeError)

    def test_validate_json_trailing_comma_raises_invalid_param_value_error(self):
        """Structurally plausible but invalid JSON is rejected"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"a": 1,}')

        assert exc_info.value.message == "Invalid JSON format"
        assert isinstance(exc_info.value.__cause__, json.JSONDecodeError)


# =========================================================================
# 3. SCHEMA VALIDATION
# =========================================================================


class TestValidateJsonSchemaValidation:
    """Checklist item 3 — jsonschema-backed validation (Appendix A patterns)"""

    def test_validate_json_schema_valid_object_passes(self):
        """Valid instance against OBJECT_SCHEMA returns parsed value"""
        result = validate_json('{"name": "Alice", "age": 30}', schema=OBJECT_SCHEMA)

        assert result == {"name": "Alice", "age": 30}

    def test_validate_json_schema_missing_required_property(self):
        """Missing required property -> InvalidParamValueError with schema_validation_failed details"""
        # Arrange/Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"age": 30}', schema=OBJECT_SCHEMA, key="config")

        # Assert
        assert exc_info.value.message == "Validation failed for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    def test_validate_json_schema_key_none_uses_unknown_in_message(self):
        """key=None -> abstract message falls back to 'unknown', details keep key=None"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"age": 30}', schema=OBJECT_SCHEMA)

        assert exc_info.value.message == "Validation failed for field 'unknown'"
        assert exc_info.value.error_details == {"key": None, "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    def test_validate_json_schema_type_mismatch(self):
        """Property type violation (age as string) fails validation"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"name": "Alice", "age": "thirty"}', schema=OBJECT_SCHEMA, key="config")

        assert exc_info.value.message == "Validation failed for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    def test_validate_json_schema_minimum_violation(self):
        """Minimum violation (age=-1 < 0) fails validation"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"name": "Alice", "age": -1}', schema=OBJECT_SCHEMA, key="config")

        assert exc_info.value.message == "Validation failed for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_validation_failed"}

    def test_validate_json_schema_enum_violation(self):
        """Enum violation (status not in allowed set) fails validation"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"status": "unknown"}', schema=ENUM_SCHEMA, key="config")

        assert exc_info.value.message == "Validation failed for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    def test_validate_json_schema_valid_array_passes(self):
        """Valid instance against ARRAY_SCHEMA (Appendix A.2) returns parsed value"""
        result = validate_json('[{"id": 1, "name": "x"}]', schema=ARRAY_SCHEMA)

        assert result == [{"id": 1, "name": "x"}]

    def test_validate_json_schema_array_min_items_violation(self):
        """Empty array violates minItems=1 -> schema validation failure"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("[]", schema=ARRAY_SCHEMA, key="items")

        assert exc_info.value.message == "Validation failed for field 'items'"
        assert exc_info.value.error_details == {"key": "items", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    def test_validate_json_no_schema_skips_schema_validation(self):
        """schema=None -> any valid JSON passes without schema checks"""
        result = validate_json('{"anything": "goes"}')

        assert result == {"anything": "goes"}

    def test_validate_json_bytes_valid_instance_schema_passes(self):
        """bytes instance validated against schema (Amendment 4): valid bytes pass"""
        result = validate_json(b'{"name": "Alice", "age": 30}', schema=OBJECT_SCHEMA)

        assert result == {"name": "Alice", "age": 30}

    def test_validate_json_bytes_invalid_instance_schema_fails(self):
        """bytes instance violating the schema -> schema_validation_failed (Amendment 4)"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json(b'{"age": 30}', schema=OBJECT_SCHEMA, key="config")

        assert exc_info.value.message == "Validation failed for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)


# =========================================================================
# 4. allow_none SEMANTICS (F.4 Option C)
# =========================================================================


class TestValidateJsonAllowNone:
    """Checklist item 4 — allow_none=True covers None, empty string, whitespace-only.
    allow_none=False failures delegate to validate_length (dict-shaped error_details,
    Amendment 5)."""

    def test_validate_json_none_allow_none_true_returns_none(self):
        """None input with allow_none=True -> None"""
        result = validate_json(None, allow_none=True)

        assert result is None

    def test_validate_json_empty_string_allow_none_true_returns_none(self):
        """Empty string input with allow_none=True -> None"""
        result = validate_json("", allow_none=True)

        assert result is None

    def test_validate_json_whitespace_string_allow_none_true_returns_none(self):
        """Whitespace-only input with allow_none=True -> None"""
        result = validate_json("   \t\n ", allow_none=True)

        assert result is None

    def test_validate_json_none_allow_none_false_raises_invalid_param_type_error(self):
        """None input with allow_none=False -> InvalidParamTypeError via validate_length (dict-shaped details)"""
        # Arrange/Act
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json(None)

        # Assert — delegated validate_length contract (Amendment 5 dict-shaped details)
        assert exc_info.value.message == "Invalid param type for None, that not support length info"
        assert exc_info.value.error_details == {"key": None, "reason": "type_mismatch"}

    def test_validate_json_empty_string_allow_none_false_raises_invalid_param_value_error(self):
        """Empty string with allow_none=False -> InvalidParamValueError via validate_length"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("")

        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}

    def test_validate_json_whitespace_string_allow_none_false_raises_invalid_param_value_error(self):
        """Whitespace-only with allow_none=False -> same validate_length empty path"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("   ")

        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}

    def test_validate_json_empty_string_allow_none_false_error_details_is_dict_key_and_reason(self):
        """key= propagates as dict-shaped error_details on the delegated empty path (Amendment 5)"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("", key="config", allow_none=False)

        assert exc_info.value.message == "Field config have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": "config", "reason": "empty_value"}

    def test_validate_json_none_allow_none_false_error_details_is_dict_key_and_reason(self):
        """key= propagates as dict-shaped error_details on the delegated None path (Amendment 5)"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json(None, key="config", allow_none=False)

        assert exc_info.value.message == "Invalid param type for config, that not support length info"
        assert exc_info.value.error_details == {"key": "config", "reason": "type_mismatch"}

    def test_validate_json_valid_json_unaffected_by_allow_none(self):
        """allow_none=True does not short-circuit valid JSON parsing"""
        result = validate_json('{"a": 1}', allow_none=True)

        assert result == {"a": 1}


# =========================================================================
# 5. WHITESPACE PRESERVATION
# =========================================================================


class TestValidateJsonWhitespacePreservation:
    """Checklist item 5 — the predicate's return value is discarded on purpose:
    trimming collapses internal whitespace, so the ORIGINAL value must reach
    json.loads unchanged (AP-008 E.1 / G.3 Phase 3)."""

    def test_validate_json_preserves_internal_whitespace_in_string_literals(self):
        """'hello   world' keeps its triple space — trimming would corrupt it to 'hello world'"""
        # Arrange/Act
        result = validate_json('{"msg": "hello   world"}')

        # Assert
        assert result == {"msg": "hello   world"}

    def test_validate_json_preserves_multiple_internal_space_runs(self):
        """Multiple distinct space runs inside literals survive parsing"""
        result = validate_json('{"a": "x  y   z    w"}')

        assert result == {"a": "x  y   z    w"}

    def test_validate_json_tolerates_outer_whitespace(self):
        """Leading/trailing whitespace around the JSON document is fine"""
        result = validate_json('  \n  {"a": 1}\n  ')

        assert result == {"a": 1}

    def test_validate_json_tolerates_newlines_between_tokens(self):
        """Pretty-printed JSON (newlines/indentation between tokens) parses"""
        result = validate_json('{\n  "a": 1,\n  "b": 2\n}')

        assert result == {"a": 1, "b": 2}


# =========================================================================
# 6. TYPE CONTRACT — str | bytes (Amendment 4) + invalid input types
# =========================================================================


class TestValidateJsonNonStringInputs:
    """Checklist item 6 — type contract widened to str | bytes (Amendment 4).

    bytes inputs now PARSE (json.loads accepts UTF-8 bytes natively); every other
    non-str/non-bytes input raises InvalidParamTypeError.

    DIVERGENCE NOTE vs. task scope wording: the {"key", "reason": "type_mismatch"}
    error_details shape only appears for values that PASS the validate_not_empty
    predicate (len()-able: non-empty list/dict) and then hit validate_json's
    explicit isinstance check (lamb/utils/validators.py:305-311). Values that FAIL
    the predicate first surface validate_length's own exceptions with dict-shaped
    error_details (Amendment 5: reason "type_mismatch" for no-len() inputs like
    int, "too_short" for empty containers, "empty_value" for whitespace-trimmed
    bytes) — see AP-008 A.7. The tests below characterize the ACTUAL
    implementation behavior.
    """

    def test_validate_json_bytes_parses_successfully(self):
        """bytes input is accepted (Amendment 4): json.loads parses UTF-8 bytes natively"""
        # Arrange/Act
        result = validate_json(b'{"a": 1}', key="config")

        # Assert
        assert result == {"a": 1}

    def test_validate_json_list_raises_invalid_param_type_error(self):
        """Non-empty list passes the predicate via len(), then fails the isinstance check"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json([1, 2], key="config")

        assert exc_info.value.message == "Invalid type for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "type_mismatch"}

    def test_validate_json_dict_raises_invalid_param_type_error(self):
        """Non-empty dict passes the predicate via len(), then fails the isinstance check"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json({"a": 1})

        assert exc_info.value.message == "Invalid type for field 'unknown'"
        assert exc_info.value.error_details == {"key": None, "reason": "type_mismatch"}

    def test_validate_json_int_raises_invalid_param_type_error_via_predicate(self):
        """int has no len() — fails the predicate BEFORE the isinstance check,
        so the exception carries validate_length's dict-shaped error_details"""
        # Arrange/Act
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json(42, key="count")

        # Assert — delegated (dict-shaped) format, reason "type_mismatch" (Amendment 5)
        assert exc_info.value.message == "Invalid param type for count, that not support length info"
        assert exc_info.value.error_details == {"key": "count", "reason": "type_mismatch"}

    def test_validate_json_empty_list_raises_invalid_param_value_error_via_predicate(self):
        """Empty list violates min_length=1 in the predicate -> InvalidParamValueError (too_short)"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json([])

        assert exc_info.value.message == "Field None have invalid length. Minimum = 1"
        assert exc_info.value.error_details == {"key": None, "reason": "too_short"}

    def test_validate_json_empty_dict_raises_invalid_param_value_error_via_predicate(self):
        """Empty dict violates min_length=1 in the predicate -> InvalidParamValueError (too_short)"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json({}, key="config")

        assert exc_info.value.message == "Field config have invalid length. Minimum = 1"
        assert exc_info.value.error_details == {"key": "config", "reason": "too_short"}

    def test_validate_json_empty_bytes_raises_invalid_param_value_error_via_predicate(self):
        """Empty bytes now trim to empty (Amendment 5 bytes-aware trimming) — symmetric
        with "": "Could not be empty" path instead of the old "Minimum = 1" mismatch"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json(b"")

        assert exc_info.value.message == "Field  have invalid length. Could not be empty"
        assert exc_info.value.error_details == {"key": None, "reason": "empty_value"}


# =========================================================================
# 7. dpath_value INTEGRATION (AP-001 semantics)
# =========================================================================


class TestValidateJsonDpathIntegration:
    """Checklist item 7 — dpath_value(dict, key_path, transform=validate_json) and
    interaction semantics per current documented dpath_value behavior (AP-001)."""

    def test_dpath_value_transform_validate_json_simple(self):
        """Simple parsing through dpath_value transform"""
        # Arrange
        body = {"config_json": '{"name": "Alice", "age": 30}'}

        # Act
        result = dpath_value(body, "config_json", transform=validate_json)

        # Assert
        assert result == {"name": "Alice", "age": 30}

    def test_dpath_value_transform_partial_with_schema_valid_passes(self):
        """functools.partial(validate_json, schema=...) passes for a valid instance"""
        # Arrange
        body = {"config_json": '{"name": "Alice", "age": 30}'}
        transform = partial(validate_json, schema=OBJECT_SCHEMA, key="config_json")

        # Act
        result = dpath_value(body, "config_json", transform=transform)

        # Assert
        assert result == {"name": "Alice", "age": 30}

    def test_dpath_value_transform_partial_with_schema_failure_propagates(self):
        """Schema failure inside dpath_value propagates as InvalidParamValueError
        (ApiError re-raise branch, dpath.py:153-159)"""
        # Arrange
        body = {"config_json": '{"age": 30}'}  # missing required "name"
        transform = partial(validate_json, schema=OBJECT_SCHEMA, key="config_json")

        # Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            dpath_value(body, "config_json", transform=transform)

        # Assert
        assert exc_info.value.message == "Validation failed for field 'config_json'"
        assert exc_info.value.error_details == {"key": "config_json", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    def test_dpath_value_none_field_allow_none_true_returns_none(self):
        """None field + dpath allow_none=True -> None BEFORE transform runs (dpath.py:136-138)"""
        result = dpath_value({"config_json": None}, "config_json", allow_none=True, transform=validate_json)

        assert result is None

    def test_dpath_value_none_field_allow_none_false_raises_invalid_param_type_error(self):
        """None field + dpath allow_none=False -> InvalidParamTypeError from dpath itself,
        before validate_json is ever invoked (AP-001 current semantics)"""
        # Arrange/Act
        with pytest.raises(InvalidParamTypeError) as exc_info:
            dpath_value({"config_json": None}, "config_json", transform=validate_json)

        # Assert — dpath's own message/details shape, not validate_json's
        assert exc_info.value.message == "Invalid data type for param: config_json"
        assert exc_info.value.error_details == {"key_path": "config_json"}

    def test_dpath_value_default_swallows_transform_errors(self):
        """AP-001 current semantics: ANY exception (incl. ApiError) is swallowed when
        default= is present — returns the default instead of propagating (dpath.py:153-155)"""
        # Arrange
        body = {"config_json": "{invalid"}

        # Act
        result = dpath_value(body, "config_json", transform=validate_json, default={"fallback": True})

        # Assert
        assert result == {"fallback": True}

    def test_dpath_value_req_type_applied_before_transform(self):
        """req_type runs before transform: identity str conversion lets validate_json parse"""
        # Arrange
        body = {"config_json": '{"a": 1}'}

        # Act
        result = dpath_value(body, "config_json", req_type=str, transform=validate_json)

        # Assert
        assert result == {"a": 1}

    def test_dpath_value_req_type_converts_before_transform_reaches_validate_json(self):
        """req_type=int converts the raw string first, so transform receives an int and
        validate_json's predicate rejects it (proves req_type-before-transform ordering)"""
        # Arrange
        body = {"config_json": "42"}

        # Act
        with pytest.raises(InvalidParamTypeError) as exc_info:
            dpath_value(body, "config_json", req_type=int, transform=validate_json)

        # Assert — validate_json got 42 (no len()), not the original "42" string
        assert exc_info.value.message == "Invalid param type for None, that not support length info"


# =========================================================================
# 8. SECURITY ASSERTIONS
# =========================================================================


class TestValidateJsonSecurity:
    """Checklist item 8 — public messages are abstract; error_details carries no
    raw values (AP-008 F.3 Option C / B.4). Full details go to DEBUG logs only."""

    def test_validate_json_invalid_json_message_and_details_exclude_content(self):
        """Invalid JSON containing secret data: exact abstract message, safe details only"""
        # Arrange — invalid JSON (unclosed brace) embedding a secret value
        payload = f'{{"password": "{SECRET}"'

        # Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json(payload, key="config")

        # Assert — exact abstract message, no raw content anywhere public
        assert exc_info.value.message == "Invalid JSON format"
        assert str(exc_info.value) == "Invalid JSON format"
        assert SECRET not in str(exc_info.value)
        assert exc_info.value.error_details == {"key": "config", "reason": "invalid_json"}
        assert SECRET not in repr(exc_info.value.error_details)

    def test_validate_json_schema_failure_message_and_details_exclude_instance_data(self):
        """Schema failure with secret instance data: abstract message, safe details only"""
        # Arrange — valid JSON that violates maximum=150, embedding a secret
        payload = json.dumps({"name": SECRET, "age": 200})

        # Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json(payload, schema=OBJECT_SCHEMA, key="config")

        # Assert
        assert exc_info.value.message == "Validation failed for field 'config'"
        assert SECRET not in str(exc_info.value)
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_validation_failed"}
        assert SECRET not in repr(exc_info.value.error_details)

    def test_validate_json_type_mismatch_details_exclude_value(self):
        """Non-str input: error_details carries only key/reason metadata, not the value"""
        # Arrange
        payload = {"secret_field": SECRET}

        # Act
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json(payload, key="config")

        # Assert
        assert exc_info.value.message == "Invalid type for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "type_mismatch"}
        assert SECRET not in repr(exc_info.value.error_details)


# =========================================================================
# 9. INVALID SCHEMA DEFINITIONS AND ARGUMENT TYPES (A.4 Amendment 1, A.5 Amendment 2, A.6 Amendment 3)
# =========================================================================


class TestValidateJsonInvalidSchema:
    """Checklist A.4 (Amendment 1) + A.6 (Amendment 3, 2026-12-13) — invalid
    schema handling split by fault kind:

    An invalid schema DEFINITION (meta-schema violation) raises
    jsonschema.SchemaError from jsonschema.validate() (check_schema runs before
    instance validation); validate_json wraps it in InvalidParamValueError
    (lamb/utils/validators.py:341-346) — abstract public message, dict-shaped
    error_details {"key", "reason": "invalid_schema"}, __cause__ preserved.

    Non-dict schema ARGUMENT TYPES (int/str/list) take the A.5 type-guard path
    (Amendment 2, lamb/utils/validators.py:321-329): only Mapping/bool are valid
    JSON Schema documents — the guard raises InvalidParamTypeError with reason
    "schema_type_mismatch" BEFORE jsonschema runs, so __cause__ is None.
    (ImproperlyConfiguredError is reserved for system-level configuration
    errors per A.6 and is no longer raised on these paths.)
    """

    # ------------------------------------------------------------------
    # Invalid schema definitions -> InvalidParamValueError (A.6 split)
    # ------------------------------------------------------------------

    def test_validate_json_invalid_schema_type_keyword_value_wrapped_invalid_param_value_error(self):
        """Unknown type keyword value violates the meta-schema -> SchemaError -> InvalidParamValueError"""
        # Arrange/Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"name": "Alice"}', schema={"type": "not_a_real_type"}, key="config")

        # Assert
        assert exc_info.value.message == "Invalid JSON schema for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "invalid_schema"}
        assert isinstance(exc_info.value.__cause__, jsonschema.SchemaError)

    def test_validate_json_invalid_schema_required_string_wrapped_invalid_param_value_error(self):
        """required as string (not array) -> SchemaError -> InvalidParamValueError; key=None -> 'unknown'"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"name": "Alice"}', schema={"required": "name"})

        assert exc_info.value.message == "Invalid JSON schema for field 'unknown'"
        assert exc_info.value.error_details == {"key": None, "reason": "invalid_schema"}
        assert isinstance(exc_info.value.__cause__, jsonschema.SchemaError)

    def test_validate_json_invalid_schema_properties_array_wrapped_invalid_param_value_error(self):
        """properties as array (not object) -> SchemaError -> InvalidParamValueError"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"name": "Alice"}', schema={"properties": []}, key="config")

        assert exc_info.value.message == "Invalid JSON schema for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "invalid_schema"}
        assert isinstance(exc_info.value.__cause__, jsonschema.SchemaError)

    def test_validate_json_invalid_schema_negative_min_items_wrapped_invalid_param_value_error(self):
        """minItems=-1 violates the 2020-12 meta-schema (nonNegativeInteger) -> SchemaError -> InvalidParamValueError"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json("[1]", schema={"minItems": -1}, key="items")

        assert exc_info.value.message == "Invalid JSON schema for field 'items'"
        assert exc_info.value.error_details == {"key": "items", "reason": "invalid_schema"}
        assert isinstance(exc_info.value.__cause__, jsonschema.SchemaError)

    # ------------------------------------------------------------------
    # Invalid schema argument types (non-dict) — A.5 type guard, A.6 split
    # ------------------------------------------------------------------

    def test_validate_json_schema_int_argument_wrapped_invalid_param_type_error(self):
        """schema=42 (non-dict): A.5 guard intercepts int -> InvalidParamTypeError, __cause__ None"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json('{"a": 1}', schema=42, key="config")

        assert exc_info.value.message == "Invalid JSON schema for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_type_mismatch"}
        assert exc_info.value.__cause__ is None

    def test_validate_json_schema_string_argument_wrapped_invalid_param_type_error(self):
        """schema="not a schema" (non-dict): A.5 guard intercepts str -> InvalidParamTypeError, __cause__ None"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json('{"name": "Alice"}', schema="not a schema", key="config")

        assert exc_info.value.message == "Invalid JSON schema for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_type_mismatch"}
        assert exc_info.value.__cause__ is None

    def test_validate_json_schema_list_argument_wrapped_invalid_param_type_error(self):
        """schema=[1, 2] (non-dict): A.5 guard intercepts list -> InvalidParamTypeError, __cause__ None"""
        with pytest.raises(InvalidParamTypeError) as exc_info:
            validate_json('{"name": "Alice"}', schema=[1, 2], key="config")

        assert exc_info.value.message == "Invalid JSON schema for field 'config'"
        assert exc_info.value.error_details == {"key": "config", "reason": "schema_type_mismatch"}
        assert exc_info.value.__cause__ is None


# =========================================================================
# 10. BOOLEAN JSON SCHEMAS (schema=True / schema=False) — bool allowlist pin
# =========================================================================


class TestValidateJsonBooleanSchema:
    """Regression pin for the schema-type allowlist (lamb/utils/validators.py:337,
    ``isinstance(schema, (Mapping, bool))``). ``bool`` is an explicit allowlist
    member because JSON Schema permits boolean schemas (jsonschema 4.26 semantics):

    - ``schema=True`` is a VALID schema accepting EVERY instance ->
      ``jsonschema.validate()`` passes and the parsed value is returned.
    - ``schema=False`` is a VALID schema rejecting EVERY instance ->
      ``jsonschema.validate()`` raises ``jsonschema.ValidationError`` -> wrapped as
      ``InvalidParamValueError`` with reason ``"schema_validation_failed"`` and
      ``__cause__`` preserved.

    Both booleans must PASS the guard (no ``InvalidParamTypeError`` with reason
    ``"schema_type_mismatch"``) and reach ``jsonschema.validate()``.
    """

    # ------------------------------------------------------------------
    # schema=True — accepts every instance
    # ------------------------------------------------------------------

    def test_schema_true_accepts_object_instance(self):
        """schema=True accepts an object instance -> returns the parsed value, no exception"""
        # Arrange/Act
        result = validate_json('{"a": 1}', schema=True)

        # Assert
        assert result == {"a": 1}

    @pytest.mark.parametrize(
        ("payload", "expected"),
        [
            ("[1, 2]", [1, 2]),
            ('"str"', "str"),
            ("42", 42),
            ("null", None),
        ],
    )
    def test_schema_true_accepts_non_object_instances(self, payload, expected):
        """schema=True accepts non-object instances (array/string/number/null) -> parsed value"""
        result = validate_json(payload, schema=True)

        assert result == expected

    # ------------------------------------------------------------------
    # schema=False — rejects every instance
    # ------------------------------------------------------------------

    def test_schema_false_rejects_object_instance(self):
        """schema=False rejects an object instance -> InvalidParamValueError,
        reason "schema_validation_failed", __cause__ = jsonschema.ValidationError"""
        # Arrange/Act
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"a": 1}', schema=False, key="f")

        # Assert
        assert exc_info.value.message == "Validation failed for field 'f'"
        assert exc_info.value.error_details == {"key": "f", "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    @pytest.mark.parametrize("payload", ["[1, 2]", '"str"', "42", "null"])
    def test_schema_false_rejects_scalar_or_array_instances(self, payload):
        """schema=False rejects scalar/array instances identically"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json(payload, schema=False)

        assert exc_info.value.error_details == {"key": None, "reason": "schema_validation_failed"}
        assert isinstance(exc_info.value.__cause__, jsonschema.ValidationError)

    # ------------------------------------------------------------------
    # Explicit NEGATIVE pins — the bool allowlist guard must NOT fire
    # ------------------------------------------------------------------

    def test_schema_true_does_not_trigger_type_guard(self):
        """Explicit negative pin: schema=True must NOT raise InvalidParamTypeError with
        reason "schema_type_mismatch" — proves bool passes isinstance(schema, (Mapping, bool)).
        If the guard fired, InvalidParamTypeError would escape here and this test fails."""
        result = validate_json('{"a": 1}', schema=True, key="f")

        assert result == {"a": 1}

    def test_schema_false_does_not_trigger_type_guard(self):
        """Explicit negative pin: schema=False raises InvalidParamValueError (NOT
        InvalidParamTypeError) with reason "schema_validation_failed" (NOT
        "schema_type_mismatch") — proves the bool allowlist works, guard not triggered"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"a": 1}', schema=False, key="f")

        assert not isinstance(exc_info.value, InvalidParamTypeError)
        assert exc_info.value.error_details == {"key": "f", "reason": "schema_validation_failed"}
        assert exc_info.value.error_details["reason"] != "schema_type_mismatch"

    # ------------------------------------------------------------------
    # key= propagation with boolean schemas
    # ------------------------------------------------------------------

    def test_schema_false_with_key_propagates_key_into_message(self):
        """key= propagates into the failure message for schema=False"""
        with pytest.raises(InvalidParamValueError) as exc_info:
            validate_json('{"a": 1}', schema=False, key="f")

        assert exc_info.value.message == "Validation failed for field 'f'"

    def test_schema_true_with_key_produces_no_error(self):
        """schema=True with key= does not raise — returns the parsed value"""
        result = validate_json('{"a": 1}', schema=True, key="f")

        assert result == {"a": 1}
