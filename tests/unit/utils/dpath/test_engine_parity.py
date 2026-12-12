"""
Engine parity tests for `dpath_value` dictionary extraction.

Ported from .tests_legacy/dpath/tests.py (DictionaryTestMixin), which ran the
full scenario suite against both `dpath` and `reduce` engines. The same
scenarios must produce identical results on both engines.
"""

import enum
import json
import uuid
from datetime import date
from functools import partial
from pathlib import Path

import pytest

from lamb import exc
from lamb.utils import dpath_value, transformers

FIXTURE_PATH = Path(__file__).parents[3] / "data" / "dpath" / "fixture.json"

ENGINE_FIXTURES = ["dpath_dict_engine_reduce", "dpath_dict_engine_dpath"]


@pytest.fixture(scope="module")
def json_doc():
    """Load the shared JSON fixture once per module"""
    with open(FIXTURE_PATH) as fixture_file:
        return json.load(fixture_file)


class TestDpathEngineParity:
    """Identical dict scenarios parametrized over both dict engines"""

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_simple_nested_path(self, json_doc, engine_fixture, request):
        """List path with integer indexes resolves on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, ["actors", "actor", 1, "character", 0])

        # Assert
        assert result == "Sir Robin"

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_string_key_path(self, json_doc, engine_fixture, request):
        """Single string key path resolves on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, "date")

        # Assert
        assert result == "2017-04-20"

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_none_val_allow_none(self, json_doc, engine_fixture, request):
        """Null value with allow_none=True returns None on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, ["actors", "actor", 1, "none-val"], allow_none=True)

        # Assert
        assert result is None

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_disallowed_none_raises(self, json_doc, engine_fixture, request):
        """Null value without allow_none raises InvalidParamTypeError on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act / Assert
        with pytest.raises(exc.InvalidParamTypeError):
            dpath_value(json_doc, ["actors", "actor", 1, "none-val"], req_type=str, allow_none=False)

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_not_found_raises(self, json_doc, engine_fixture, request):
        """Missing path raises InvalidBodyStructureError on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act / Assert
        with pytest.raises(exc.InvalidBodyStructureError):
            dpath_value(json_doc, ["actors", "bad_actor", 1, "character", 0])

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_not_found_default(self, json_doc, engine_fixture, request):
        """Missing path returns default on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, ["actors", "bad_actor", 1, "character", 0], default=10)

        # Assert
        assert result == 10

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_bad_dpath_type_raises(self, json_doc, engine_fixture, request):
        """Non-string/list/tuple key_path raises ServerError on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act / Assert
        with pytest.raises(exc.ServerError):
            dpath_value(json_doc, None)

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_reqtype(self, json_doc, engine_fixture, request):
        """req_type converts the extracted value on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, ["actors", "actor", 1, "character", 0], req_type=frozenset)

        # Assert
        assert result == frozenset("Sir Robin")

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_invalid_reqtype_raises(self, json_doc, engine_fixture, request):
        """Unconvertible value with req_type raises InvalidParamTypeError on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act / Assert
        with pytest.raises(exc.InvalidParamTypeError):
            dpath_value(json_doc, ["actors", "actor", 1, "character", 0], req_type=int)

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_transform_boolean(self, json_doc, engine_fixture, request):
        """Boolean transformer applies identically on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act / Assert
        assert dpath_value(json_doc, "boolean1", transform=transformers.transform_boolean) is True
        assert dpath_value(json_doc, "boolean0", transform=transformers.transform_boolean) is False
        assert dpath_value(json_doc, "true", transform=transformers.transform_boolean) is True

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_transform_string_enum(self, json_doc, engine_fixture, request):
        """String enum transformer applies identically on both engines"""

        @enum.unique
        class StringEnum(enum.StrEnum):
            FIRST = "first"
            SECOND = "second"

        request.getfixturevalue(engine_fixture)

        # Act / Assert
        assert (
            dpath_value(
                json_doc, "enum_first", transform=partial(transformers.transform_string_enum, enum_class=StringEnum)
            )
            == StringEnum.FIRST
        )
        assert (
            dpath_value(
                json_doc, "enum_second", transform=partial(transformers.transform_string_enum, enum_class=StringEnum)
            )
            == StringEnum.SECOND
        )

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_transform_uuid(self, json_doc, engine_fixture, request):
        """UUID transformer applies identically on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, "uuid", transform=transformers.transform_uuid)

        # Assert
        assert result == uuid.UUID("2752051C-1EEA-4B8C-A29C-A9C72B7DB727")

    @pytest.mark.parametrize("engine_fixture", ENGINE_FIXTURES)
    def test_transform_date(self, json_doc, engine_fixture, request):
        """Date transformer applies identically on both engines"""
        request.getfixturevalue(engine_fixture)

        # Act
        result = dpath_value(json_doc, "date", transform=partial(transformers.transform_date, __format="%Y-%m-%d"))

        # Assert
        assert result == date(2017, 4, 20)
