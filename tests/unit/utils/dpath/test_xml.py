"""
XML (etree) scenarios for `dpath_value`.

Ported from .tests_legacy/dpath/tests.py (EtreeTestCase) using the legacy
shared fixtures stored in tests/data/dpath/.
"""

import enum
import uuid
from datetime import date
from functools import partial
from pathlib import Path

import pytest
from lxml import etree

from lamb import exc
from lamb.utils import dpath_value, transformers

FIXTURE_PATH = Path(__file__).parents[3] / "data" / "dpath" / "fixture.xml"


class TestDpathXmlFixture:
    """Behavioral tests for dpath_value against an XML document"""

    @pytest.fixture(scope="class")
    @classmethod
    def xml_doc(cls):
        """Parse the shared XML fixture once per test class"""
        return etree.parse(FIXTURE_PATH)

    def test_simple_path_on_tree(self, xml_doc):
        """XPath-like path resolves through the whole ElementTree"""
        # Act
        result = dpath_value(xml_doc, "actor[2]/character[1]")
        # Assert
        assert result == "Sir Robin"

    def test_simple_path_on_element(self, xml_doc):
        """Relative path resolves from a located Element"""
        # Act
        result = dpath_value(xml_doc.find("actor[2]"), "./character[1]")
        # Assert
        assert result == "Sir Robin"

    def test_none_val(self, xml_doc):
        """Empty element with allow_none=True returns None"""
        # Act
        result = dpath_value(xml_doc, "actor[2]/none-val", allow_none=True)
        # Assert
        assert result is None

    def test_disallowed_none_raises(self, xml_doc):
        """Empty element without allow_none raises InvalidParamTypeError"""
        # Act / Assert
        with pytest.raises(exc.InvalidParamTypeError):
            dpath_value(xml_doc, "actor[2]/none-val", req_type=str, allow_none=False)

    def test_not_found_raises(self, xml_doc):
        """Missing element raises InvalidBodyStructureError"""
        # Act / Assert
        with pytest.raises(exc.InvalidBodyStructureError):
            dpath_value(xml_doc, "actor[1]/character[22]")

    def test_not_found_default(self, xml_doc):
        """Missing element returns the provided default"""
        # Act
        result = dpath_value(xml_doc, "actor[1]/character[22]", default=10)
        # Assert
        assert result == 10

    def test_bad_dpath_raises(self, xml_doc):
        """Non-string/list/tuple key_path raises ServerError"""
        # Act / Assert
        with pytest.raises(exc.ServerError):
            dpath_value(xml_doc, None)

    def test_reqtype(self, xml_doc):
        """req_type converts the extracted text"""
        # Act
        result = dpath_value(xml_doc, "actor[2]/character[1]", req_type=frozenset)
        # Assert
        assert result == frozenset("Sir Robin")

    def test_invalid_reqtype_wo_default_raises(self, xml_doc):
        """Unconvertible value with req_type raises InvalidParamTypeError"""
        # Act / Assert
        with pytest.raises(exc.InvalidParamTypeError):
            dpath_value(xml_doc, "actor[1]/character[1]", req_type=int)

    def test_auto_typehint(self, xml_doc):
        """typeHint attribute drives automatic bool/float/int conversion (legacy scenario)"""
        # Act / Assert
        assert dpath_value(xml_doc, "actor[1]/auto_bool") is True
        assert dpath_value(xml_doc, "actor[1]/auto_float") == 2.345
        assert dpath_value(xml_doc, "actor[1]/auto_integer") == 120

    def test_transformers(self, xml_doc):
        """Transformers apply on extracted XML text values (legacy scenario)"""

        @enum.unique
        class StringEnum(enum.StrEnum):
            FIRST = "first"
            SECOND = "second"

        # Datetime
        assert dpath_value(
            xml_doc, "actor[1]/date", transform=partial(transformers.transform_date, __format="%Y-%m-%d")
        ) == date(2017, 4, 20)

        # Boolean
        assert dpath_value(xml_doc, "actor[1]/boolean1", transform=transformers.transform_boolean) is True
        assert dpath_value(xml_doc, "actor[1]/boolean0", transform=transformers.transform_boolean) is False
        assert dpath_value(xml_doc, "actor[1]/true", transform=transformers.transform_boolean) is True

        # Enum
        assert (
            dpath_value(
                xml_doc,
                "actor[1]/enum_first",
                transform=partial(transformers.transform_string_enum, enum_class=StringEnum),
            )
            == StringEnum.FIRST
        )
        assert (
            dpath_value(
                xml_doc,
                "actor[1]/enum_second",
                transform=partial(transformers.transform_string_enum, enum_class=StringEnum),
            )
            == StringEnum.SECOND
        )

        # UUID
        assert dpath_value(xml_doc, "actor[1]/uuid", transform=transformers.transform_uuid) == uuid.UUID(
            "2752051C-1EEA-4B8C-A29C-A9C72B7DB727"
        )
