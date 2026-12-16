"""
Preparation tests for Kafka client integration
Covers: Configuration tests for faststream kafka/confluent backends
"""

import pytest

from lamb.service.kafka.config import KafkaConfig


class TestKafkaClientPreparation:
    """Tests for Kafka configuration - faststream backends"""

    def test_kafka_config_compatibility_with_aiokafka(self):
        """Test that KafkaConfig carries the structure aiokafka (via faststream[kafka]) needs"""
        # faststream[kafka] provides aiokafka backend
        try:
            __import__("faststream.kafka")
        except ImportError:
            pytest.skip("faststream[kafka] (aiokafka) not installed - skipping aiokafka compatibility test")

        config = KafkaConfig(bootstrap_servers=["localhost:39092"], security_protocol="PLAINTEXT")

        # the dataclass contract aiokafka's bootstrap servers rely on
        assert isinstance(config.bootstrap_servers, list)
        assert config.bootstrap_servers == ["localhost:39092"]
        assert config.security_protocol == "PLAINTEXT"

    def test_kafka_config_compatibility_with_confluent(self):
        """Test that KafkaConfig carries the structure confluent-kafka (via faststream[confluent]) needs"""
        # faststream[confluent] provides confluent-kafka backend
        try:
            __import__("faststream.confluent")
        except ImportError:
            pytest.skip("faststream[confluent] not installed - skipping confluent compatibility test")

        config = KafkaConfig(
            bootstrap_servers=["localhost:39092"],
            security_protocol="SASL_SSL",
            sasl_mechanism="PLAIN",
            sasl_plain_username="test",
            sasl_plain_password="test",
        )

        # the dataclass contract confluent-kafka's SASL config relies on
        assert config.security_protocol == "SASL_SSL"
        assert config.sasl_mechanism == "PLAIN"
        assert config.sasl_plain_username == "test"
        assert config.sasl_plain_password == "test"

    # TODO(tests): "future producer/consumer mapping" trio (producer mapping,
    # consumer mapping, serialization-for-external-clients) was REMOVED in wave 2
    # — all three only copied KafkaConfig fields into a plain dict and asserted
    # the copy back (tautologies; no lamb code under test). Bring them back only
    # when a real producer/consumer mapping lands in lamb/service/kafka/.
    # See tests/TODO.md Recently Fixed #18.


@pytest.mark.parametrize(
    "security_protocol,sasl_mechanism,should_require_auth",
    [
        ("PLAINTEXT", None, False),
        ("SSL", None, False),
        ("SASL_SSL", "PLAIN", True),
        ("SASL_PLAINTEXT", "PLAIN", True),
        # __post_init__ uppercases both fields, so lowercase input must normalize
        ("sasl_ssl", "plain", True),
    ],
)
def test_kafka_config_security_requirements(security_protocol, sasl_mechanism, should_require_auth):
    """Test that KafkaConfig correctly identifies security requirements"""
    config = KafkaConfig(
        bootstrap_servers=["localhost:39092"], security_protocol=security_protocol, sasl_mechanism=sasl_mechanism
    )

    # Check that the configuration correctly reflects security requirements
    has_sasl = config.sasl_mechanism is not None
    uses_sasl = config.security_protocol in ["SASL_SSL", "SASL_PLAINTEXT"]

    if should_require_auth:
        assert uses_sasl, f"Expected SASL protocol for {security_protocol}"
        assert has_sasl, f"Expected SASL mechanism for {security_protocol}"
        # normalization: stored values are uppercased by __post_init__
        assert config.security_protocol == security_protocol.upper()
        assert config.sasl_mechanism == sasl_mechanism.upper()
    else:
        # For non-SASL protocols, sasl_mechanism should be None
        assert not uses_sasl, f"Unexpected SASL protocol for {security_protocol}"
        assert config.sasl_mechanism is None
