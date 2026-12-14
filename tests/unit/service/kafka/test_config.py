"""
Tests for lamb/service/kafka/config.py
Covers: KafkaConfig class, connection configuration, validation and transformation
"""

import pytest

from lamb.service.kafka.config import KafkaConfig
from lamb.utils.core import masked_string


class TestKafkaConfig:
    """Test suite for KafkaConfig class"""

    def test_kafka_config_creation_with_all_parameters(self):
        """Test KafkaConfig creation with all parameters provided"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092", "localhost:9093"],
            security_protocol="SASL_SSL",
            sasl_mechanism="PLAIN",
            sasl_plain_username="test_user",
            sasl_plain_password="test_password"
        )
        
        assert config.bootstrap_servers == ["localhost:9092", "localhost:9093"]
        assert config.security_protocol == "SASL_SSL"
        assert config.sasl_mechanism == "PLAIN"
        assert config.sasl_plain_username == "test_user"
        assert config.sasl_plain_password == "test_password"

    def test_kafka_config_with_minimum_parameters(self):
        """Test KafkaConfig creation with minimum required parameters"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"]
        )
        
        assert config.bootstrap_servers == ["localhost:9092"]
        assert config.security_protocol is None
        assert config.sasl_mechanism is None
        assert config.sasl_plain_username is None
        assert config.sasl_plain_password is None

    def test_kafka_config_bootstrap_servers_as_string(self):
        """Test KafkaConfig with bootstrap_servers as comma-separated string"""
        config = KafkaConfig(
            bootstrap_servers="localhost:9092,localhost:9093,localhost:9094"
        )
        
        assert config.bootstrap_servers == ["localhost:9092", "localhost:9093", "localhost:9094"]

    def test_kafka_config_bootstrap_servers_as_list(self):
        """Test KafkaConfig with bootstrap_servers as list"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092", "localhost:9093"]
        )
        
        assert config.bootstrap_servers == ["localhost:9092", "localhost:9093"]

    def test_kafka_config_case_normalization(self):
        """Test that security_protocol and sasl_mechanism are properly uppercased"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="sasl_ssl",
            sasl_mechanism="plain"
        )
        
        assert config.security_protocol == "SASL_SSL"
        assert config.sasl_mechanism == "PLAIN"

    def test_kafka_config_empty_string_normalization(self):
        """Test that empty strings are normalized to None"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="",
            sasl_mechanism="",
            sasl_plain_username="",
            sasl_plain_password=""
        )
        
        assert config.security_protocol is None
        assert config.sasl_mechanism is None
        assert config.sasl_plain_username is None
        assert config.sasl_plain_password is None

    def test_kafka_config_none_values_preserved(self):
        """Test that None values are preserved"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol=None,
            sasl_mechanism=None,
            sasl_plain_username=None,
            sasl_plain_password=None
        )
        
        assert config.security_protocol is None
        assert config.sasl_mechanism is None
        assert config.sasl_plain_username is None
        assert config.sasl_plain_password is None

    def test_kafka_config_repr_does_not_leak_password(self):
        """Test that __repr__ method does not leak password information"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="SASL_SSL",
            sasl_mechanism="PLAIN",
            sasl_plain_username="test_user",
            sasl_plain_password="secret_password"
        )
        
        repr_str = repr(config)
        
        # Password should be masked
        assert "secret_password" not in repr_str
        assert str(masked_string("secret_password")) in repr_str
        
        # Other values should be visible
        assert "localhost:9092" in repr_str
        assert "SASL_SSL" in repr_str
        assert "PLAIN" in repr_str
        assert "test_user" in repr_str

    def test_kafka_config_repr_structure(self):
        """Test that __repr__ returns expected structure"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="SASL_SSL"
        )
        
        repr_str = repr(config)
        
        # Should start with class name
        assert repr_str.startswith("<KafkaConfig:")
        
        # Should contain all relevant fields
        assert "bootstrap_servers=" in repr_str
        assert "security_protocol=" in repr_str
        assert "sasl_mechanism=" in repr_str
        assert "sasl_plain_username=" in repr_str


class TestKafkaConfigValidation:
    """Test validation aspects of KafkaConfig"""

    def test_kafka_config_invalid_bootstrap_servers_type(self):
        """Test KafkaConfig with invalid bootstrap_servers type"""
        from lamb.exc import InvalidParamTypeError
        with pytest.raises(InvalidParamTypeError):
            KafkaConfig(bootstrap_servers=12345)

    def test_kafka_config_none_bootstrap_servers(self):
        """Test KafkaConfig with None bootstrap_servers"""
        from lamb.exc import InvalidParamTypeError
        with pytest.raises(InvalidParamTypeError):
            KafkaConfig(bootstrap_servers=None)


@pytest.mark.parametrize("protocol,mechanism,expected_protocol,expected_mechanism", [
    ("plaintext", "plain", "PLAINTEXT", "PLAIN"),
    ("ssl", "scram-sha-256", "SSL", "SCRAM-SHA-256"),
    ("sasl_ssl", "scram-sha-512", "SASL_SSL", "SCRAM-SHA-512"),
    (None, None, None, None),
    ("", "", None, None),
])
def test_kafka_config_parameter_normalization(protocol, mechanism, expected_protocol, expected_mechanism):
    """Test various combinations of parameter normalization"""
    config = KafkaConfig(
        bootstrap_servers=["localhost:9092"],
        security_protocol=protocol,
        sasl_mechanism=mechanism
    )
    
    assert config.security_protocol == expected_protocol
    assert config.sasl_mechanism == expected_mechanism