"""
Edge case tests for lamb/service/kafka/config.py
Covers: Error handling, edge cases, and unusual scenarios
"""

import pytest

from lamb.service.kafka.config import KafkaConfig
from lamb.utils.core import masked_string


class TestKafkaConfigEdgeCases:
    """Test edge cases and error handling for KafkaConfig"""

    def test_kafka_config_with_single_bootstrap_server_string(self):
        """Test KafkaConfig with single bootstrap server as string"""
        config = KafkaConfig(bootstrap_servers="localhost:9092")
        assert config.bootstrap_servers == ["localhost:9092"]

    def test_kafka_config_with_multiple_bootstrap_servers_string(self):
        """Test KafkaConfig with multiple bootstrap servers as comma-separated string"""
        config = KafkaConfig(bootstrap_servers="localhost:9092,localhost:9093,localhost:9094")
        assert config.bootstrap_servers == ["localhost:9092", "localhost:9093", "localhost:9094"]

    def test_kafka_config_with_whitespace_in_servers(self):
        """Test KafkaConfig handles whitespace in bootstrap servers correctly"""
        config = KafkaConfig(bootstrap_servers=" localhost:9092 , localhost:9093 ")
        # Whitespace is preserved as it comes from the transformer
        assert config.bootstrap_servers == [" localhost:9092 ", " localhost:9093 "]

    def test_kafka_config_with_empty_list_bootstrap_servers(self):
        """Test KafkaConfig behavior with empty list bootstrap servers"""
        # Empty list is actually valid - it will create an empty list
        config = KafkaConfig(bootstrap_servers=[])
        # The transformer should handle this gracefully
        assert config.bootstrap_servers == []

    def test_kafka_config_with_none_bootstrap_servers(self):
        """Test KafkaConfig behavior with None bootstrap servers"""
        from lamb.exc import InvalidParamTypeError
        with pytest.raises(InvalidParamTypeError):
            KafkaConfig(bootstrap_servers=None)

    def test_kafka_config_with_integer_bootstrap_servers(self):
        """Test KafkaConfig behavior with integer bootstrap servers"""
        from lamb.exc import InvalidParamTypeError
        with pytest.raises(InvalidParamTypeError):
            KafkaConfig(bootstrap_servers=9092)

    def test_kafka_config_with_mixed_case_protocols_and_mechanisms(self):
        """Test KafkaConfig handles mixed case protocols and mechanisms correctly"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="sasl_ssl",
            sasl_mechanism="plain"
        )
        
        # Should be uppercased
        assert config.security_protocol == "SASL_SSL"
        assert config.sasl_mechanism == "PLAIN"

    def test_kafka_config_with_unicode_characters(self):
        """Test KafkaConfig handles unicode characters in usernames/passwords"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            sasl_plain_username="пользователь",  # Russian for "user"
            sasl_plain_password="пароль123"      # Russian for "password" + numbers
        )
        
        assert config.sasl_plain_username == "пользователь"
        assert config.sasl_plain_password == "пароль123"

    def test_kafka_config_with_special_characters_in_password(self):
        """Test KafkaConfig handles special characters in passwords"""
        special_password = "p@ssw0rd!#$%^&*()"
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            sasl_plain_username="user",
            sasl_plain_password=special_password
        )
        
        assert config.sasl_plain_password == special_password

    def test_kafka_config_with_very_long_strings(self):
        """Test KafkaConfig handles very long strings"""
        long_username = "a" * 1000
        long_password = "b" * 1000
        long_server = "very-long-hostname-that-exceeds-normal-expectations.example.com:9092"
        
        config = KafkaConfig(
            bootstrap_servers=[long_server],
            sasl_plain_username=long_username,
            sasl_plain_password=long_password
        )
        
        assert config.sasl_plain_username == long_username
        assert config.sasl_plain_password == long_password
        assert config.bootstrap_servers == [long_server]

    def test_kafka_config_repr_with_none_values(self):
        """Test KafkaConfig __repr__ with None values"""
        config = KafkaConfig(bootstrap_servers=["localhost:9092"])
        
        repr_str = repr(config)
        
        # Should not fail and should contain expected parts
        assert "<KafkaConfig:" in repr_str
        assert "bootstrap_servers=" in repr_str
        assert "localhost:9092" in repr_str

    def test_kafka_config_repr_with_masked_password(self):
        """Test that KafkaConfig __repr__ masks password correctly"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            sasl_plain_username="user",
            sasl_plain_password="secret"
        )
        
        repr_str = repr(config)
        
        # Password should be masked
        assert str(masked_string("secret")) in repr_str
        # Actual password should not be visible
        assert "secret" not in repr_str.replace(str(masked_string("secret")), "")

    def test_kafka_config_with_duplicate_bootstrap_servers(self):
        """Test KafkaConfig preserves duplicate bootstrap servers"""
        config = KafkaConfig(bootstrap_servers="localhost:9092,localhost:9092")
        # Duplicates should be preserved as they might be intentional
        assert config.bootstrap_servers == ["localhost:9092", "localhost:9092"]

    def test_kafka_config_with_trailing_comma(self):
        """Test KafkaConfig handles trailing comma in bootstrap servers"""
        config = KafkaConfig(bootstrap_servers="localhost:9092,")
        # Trailing comma should be stripped due to skip_empty=True in transformer
        assert config.bootstrap_servers == ["localhost:9092"]

    def test_kafka_config_with_only_commas(self):
        """Test KafkaConfig behavior with only commas"""
        config = KafkaConfig(bootstrap_servers=",")
        # Should result in empty list due to skip_empty=True in transformer
        assert config.bootstrap_servers == []


class TestKafkaConfigTransformations:
    """Test transformations applied by KafkaConfig"""

    def test_tf_list_string_with_string_input(self):
        """Test that tf_list_string transformer works with string input"""
        config = KafkaConfig(bootstrap_servers="host1:9092,host2:9093")
        assert config.bootstrap_servers == ["host1:9092", "host2:9093"]

    def test_tf_list_string_with_list_input(self):
        """Test that tf_list_string transformer works with list input"""
        config = KafkaConfig(bootstrap_servers=["host1:9092", "host2:9093"])
        assert config.bootstrap_servers == ["host1:9092", "host2:9093"]

    def test_v_opt_string_with_empty_string(self):
        """Test that v_opt_string transformer converts empty strings to None"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="",
            sasl_mechanism=""
        )
        assert config.security_protocol is None
        assert config.sasl_mechanism is None

    def test_v_opt_string_with_none(self):
        """Test that v_opt_string transformer preserves None values"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol=None,
            sasl_mechanism=None
        )
        assert config.security_protocol is None
        assert config.sasl_mechanism is None

    def test_v_opt_string_with_valid_string(self):
        """Test that v_opt_string transformer preserves valid strings"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:9092"],
            security_protocol="PLAINTEXT",
            sasl_mechanism="PLAIN"
        )
        assert config.security_protocol == "PLAINTEXT"
        assert config.sasl_mechanism == "PLAIN"


def test_kafka_config_equality():
    """Test that KafkaConfig instances can be compared for equality"""
    config1 = KafkaConfig(bootstrap_servers=["localhost:9092"])
    config2 = KafkaConfig(bootstrap_servers=["localhost:9092"])
    config3 = KafkaConfig(bootstrap_servers=["localhost:9093"])
    
    # Configs with same values should be equal
    assert config1 == config2
    
    # Configs with different values should not be equal
    assert config1 != config3


def test_kafka_config_list_modification():
    """Test that modifying the bootstrap_servers list after creation affects the config"""
    config = KafkaConfig(bootstrap_servers=["localhost:9092"])
    
    # Store original values
    original_servers = config.bootstrap_servers[:]
    
    # Attempt to modify the list
    config.bootstrap_servers.append("another-server:9092")
    
    # Original config should be changed (no defensive copying)
    assert config.bootstrap_servers != original_servers
    assert len(config.bootstrap_servers) == 2


@pytest.mark.parametrize("invalid_input", [
    123,
    None,
    {},
    set(),
])
def test_kafka_config_invalid_bootstrap_servers_types(invalid_input):
    """Test KafkaConfig with various invalid bootstrap server types"""
    from lamb.exc import InvalidParamTypeError
    with pytest.raises(InvalidParamTypeError):
        KafkaConfig(bootstrap_servers=invalid_input)


def test_kafka_config_empty_list_bootstrap_servers():
    """Test KafkaConfig behavior with empty list bootstrap servers"""
    # Empty list is actually valid - it will create an empty list
    config = KafkaConfig(bootstrap_servers=[])
    # The transformer should handle this gracefully
    assert config.bootstrap_servers == []