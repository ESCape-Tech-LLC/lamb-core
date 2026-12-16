"""
Tests for lamb/json/encoder.py
Covers: JsonEncoder class with custom type encoding
"""

import dataclasses
import datetime
import uuid
from decimal import Decimal

import pytest
from sqlalchemy_utils import PhoneNumber

from lamb.json.encoder import JsonEncoder


class TestJsonEncoderBasicTypes:
    """Test basic type encoding"""

    def test_encode_datetime(self):
        """Test datetime encoding with default transformer"""
        encoder = JsonEncoder()
        dt = datetime.datetime(2024, 1, 15, 10, 30, 45)
        result = encoder.default(dt)
        # Default transformer (transform_datetime_seconds_int) returns int timestamp
        assert isinstance(result, int)
        assert result == int(dt.timestamp())

    def test_encode_date(self):
        """Test date encoding"""
        encoder = JsonEncoder()
        date = datetime.date(2024, 1, 15)
        result = encoder.default(date)
        # Date uses LAMB_RESPONSE_DATE_FORMAT
        assert isinstance(result, str)

    def test_encode_decimal(self):
        """Test decimal to float conversion"""
        encoder = JsonEncoder()
        decimal = Decimal("123.45")
        result = encoder.default(decimal)
        assert result == 123.45
        assert isinstance(result, float)

    def test_encode_uuid(self):
        """Test UUID to string conversion"""
        encoder = JsonEncoder()
        uid = uuid.UUID("12345678-1234-5678-1234-567812345678")
        result = encoder.default(uid)
        assert result == "12345678-1234-5678-1234-567812345678"
        assert isinstance(result, str)

    def test_encode_set(self):
        """Test set to list conversion"""
        encoder = JsonEncoder()
        test_set = {1, 2, 3}
        result = encoder.default(test_set)
        assert isinstance(result, list)
        assert set(result) == test_set


class TestJsonEncoderPhoneNumber:
    """Test phone number encoding"""

    def test_encode_phone_number_without_extension(self):
        """Test phone number without extension"""
        encoder = JsonEncoder()
        # Create a mock PhoneNumber-like object
        from unittest.mock import Mock

        mock_phone = Mock(spec=PhoneNumber)
        mock_phone.e164 = "+1234567890"
        mock_phone._phone_number = Mock()
        mock_phone._phone_number.extension = None

        result = encoder.default(mock_phone)
        assert result == "+1234567890"

    def test_encode_phone_number_with_extension(self):
        """Test phone number with extension"""
        encoder = JsonEncoder()
        from unittest.mock import Mock

        mock_phone = Mock(spec=PhoneNumber)
        mock_phone.e164 = "+1234567890"
        mock_phone._phone_number = Mock()
        mock_phone._phone_number.extension = "123"

        result = encoder.default(mock_phone)
        assert result == "+1234567890(ext. 123)"


class TestJsonEncoderDataclass:
    """Test dataclass encoding"""

    def test_encode_dataclass(self):
        """Test dataclass to dict conversion"""
        encoder = JsonEncoder()

        @dataclasses.dataclass
        class Person:
            name: str
            age: int

        person = Person(name="John", age=30)
        result = encoder.default(person)
        assert result == {"name": "John", "age": 30}

    def test_encode_nested_dataclass(self):
        """Test nested dataclass encoding"""
        encoder = JsonEncoder()

        @dataclasses.dataclass
        class Address:
            city: str
            street: str

        @dataclasses.dataclass
        class Person:
            name: str
            address: Address

        person = Person(name="John", address=Address(city="NYC", street="5th Ave"))
        result = encoder.default(person)
        assert result == {"name": "John", "address": {"city": "NYC", "street": "5th Ave"}}


class TestJsonEncoderUnsupported:
    """Test unsupported types"""

    def test_encode_unsupported_type_raises_error(self):
        """Test that unsupported types raise TypeError"""
        encoder = JsonEncoder()

        class UnsupportedClass:
            pass

        obj = UnsupportedClass()
        with pytest.raises(TypeError):
            encoder.default(obj)


class TestJsonEncoderCustomTransformer:
    """Test custom datetime transformer"""

    def test_encode_datetime_delegates_to_configured_transformer(self):
        """Test datetime encoding delegates to the configured transformer and uses its result verbatim"""
        from unittest.mock import MagicMock, patch

        encoder = JsonEncoder()
        dt = datetime.datetime(2024, 1, 15, 10, 30, 45, 123456)

        # explicit MagicMock via new= — the lazy proxy would otherwise make patch() pick AsyncMock
        mock_transformer = MagicMock(name="datetime_transformer")
        mock_transformer.return_value = "custom-formatted"

        # patch the lazy transformer proxy: the encoder must route through it for datetime values
        with patch("lamb.json.encoder._JSON_DATETIME_TRANSFORMER", new=mock_transformer):
            result = encoder.default(dt)

        # the transformer receives the raw datetime and its return value is used as-is
        mock_transformer.assert_called_once_with(dt)
        assert result == "custom-formatted"
