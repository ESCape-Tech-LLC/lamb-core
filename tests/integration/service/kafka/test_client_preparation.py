"""
Preparation tests for Kafka client integration
Covers: Configuration tests for faststream kafka/confluent backends
"""

import pytest

from lamb.service.kafka.config import KafkaConfig


class TestKafkaClientPreparation:
    """Tests for Kafka configuration - faststream backends"""

    def test_kafka_config_compatibility_with_aiokafka(self):
        """Test that KafkaConfig will be compatible with aiokafka (via faststream[kafka])"""
        # faststream[kafka] provides aiokafka backend
        try:
            __import__('faststream.kafka')
        except ImportError:
            pytest.skip("faststream[kafka] (aiokafka) not installed - skipping aiokafka compatibility test")
        
        config = KafkaConfig(
            bootstrap_servers=["localhost:39092"],
            security_protocol="PLAINTEXT"
        )
        
        # Verify the configuration structure needed by aiokafka
        assert hasattr(config, 'bootstrap_servers')
        assert isinstance(config.bootstrap_servers, list)
        assert len(config.bootstrap_servers) > 0

    def test_kafka_config_compatibility_with_confluent(self):
        """Test that KafkaConfig will be compatible with confluent-kafka (via faststream[confluent])"""
        # faststream[confluent] provides confluent-kafka backend
        try:
            __import__('faststream.confluent')
        except ImportError:
            pytest.skip("faststream[confluent] not installed - skipping confluent compatibility test")
        
        config = KafkaConfig(
            bootstrap_servers=["localhost:39092"],
            security_protocol="SASL_SSL",
            sasl_mechanism="PLAIN",
            sasl_plain_username="test",
            sasl_plain_password="test"
        )
        
        # Verify the configuration structure needed by confluent-kafka
        assert hasattr(config, 'bootstrap_servers')
        assert hasattr(config, 'security_protocol')
        assert hasattr(config, 'sasl_mechanism')
        assert hasattr(config, 'sasl_plain_username')
        assert hasattr(config, 'sasl_plain_password')

    def test_kafka_producer_configuration_mapping(self):
        """Test mapping of KafkaConfig to producer configuration"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:39092", "localhost:39093"],
            security_protocol="SASL_SSL",
            sasl_mechanism="PLAIN",
            sasl_plain_username="test_user",
            sasl_plain_password="test_pass"
        )
        
        # This would be the configuration mapping for a future Kafka producer
        # For now, just verify the structure
        producer_config = {
            'bootstrap_servers': config.bootstrap_servers,
        }
        
        if config.security_protocol:
            producer_config['security_protocol'] = config.security_protocol
            
        if config.sasl_mechanism:
            producer_config['sasl_mechanism'] = config.sasl_mechanism
            
        if config.sasl_plain_username:
            producer_config['sasl_plain_username'] = config.sasl_plain_username
            
        if config.sasl_plain_password:
            producer_config['sasl_plain_password'] = config.sasl_plain_password
            
        assert 'bootstrap_servers' in producer_config
        assert producer_config['bootstrap_servers'] == ["localhost:39092", "localhost:39093"]

    def test_kafka_consumer_configuration_mapping(self):
        """Test mapping of KafkaConfig to consumer configuration"""
        config = KafkaConfig(
            bootstrap_servers=["localhost:39092"],
            security_protocol="SSL"
        )
        
        # This would be the configuration mapping for a future Kafka consumer
        consumer_config = {
            'bootstrap_servers': config.bootstrap_servers,
        }
        
        if config.security_protocol:
            consumer_config['security_protocol'] = config.security_protocol
            
        assert 'bootstrap_servers' in consumer_config
        assert consumer_config['bootstrap_servers'] == ["localhost:39092"]


def test_kafka_config_serialization_for_external_clients():
    """Test that KafkaConfig can be serialized for external client libraries"""
    config = KafkaConfig(
        bootstrap_servers=["localhost:39092"],
        security_protocol="SASL_SSL",
        sasl_mechanism="PLAIN"
    )
    
    # Convert to dictionary format that external libraries might expect
    config_dict = {
        'bootstrap_servers': config.bootstrap_servers,
        'security_protocol': config.security_protocol,
        'sasl_mechanism': config.sasl_mechanism,
        'sasl_plain_username': config.sasl_plain_username,
        'sasl_plain_password': config.sasl_plain_password
    }
    
    assert isinstance(config_dict, dict)
    assert config_dict['bootstrap_servers'] == ["localhost:39092"]
    assert config_dict['security_protocol'] == "SASL_SSL"
    assert config_dict['sasl_mechanism'] == "PLAIN"


@pytest.mark.parametrize("security_protocol,sasl_mechanism,should_require_auth", [
    ("PLAINTEXT", None, False),
    ("SSL", None, False),
    ("SASL_SSL", "PLAIN", True),
    ("SASL_PLAINTEXT", "PLAIN", True),
])
def test_kafka_config_security_requirements(security_protocol, sasl_mechanism, should_require_auth):
    """Test that KafkaConfig correctly identifies security requirements"""
    config = KafkaConfig(
        bootstrap_servers=["localhost:39092"],
        security_protocol=security_protocol,
        sasl_mechanism=sasl_mechanism
    )
    
    # Check that the configuration correctly reflects security requirements
    has_sasl = config.sasl_mechanism is not None
    uses_sasl = config.security_protocol in ["SASL_SSL", "SASL_PLAINTEXT"]
    
    if should_require_auth:
        assert uses_sasl, f"Expected SASL protocol for {security_protocol}"
        assert has_sasl, f"Expected SASL mechanism for {security_protocol}"
    else:
        # For non-SASL protocols, sasl_mechanism should be None
        if not uses_sasl:
            assert config.sasl_mechanism is None
