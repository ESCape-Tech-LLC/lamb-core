"""
Local pytest fixtures for Kafka service tests.
"""

import os

import pytest

from lamb.service.kafka.config import KafkaConfig


@pytest.fixture(scope="session")
def kafka_test_config():
    """Fixture providing KafkaConfig for testing with test environment settings."""
    config = KafkaConfig(
        bootstrap_servers=os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:39092,localhost:39093").split(","),
        security_protocol=os.environ.get("TEST_KAFKA_SECURITY_PROTOCOL", "PLAINTEXT"),
    )
    return config


@pytest.fixture(scope="session")
def kafka_bootstrap_servers():
    """Fixture providing Kafka bootstrap servers for testing."""
    servers = os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:39092,localhost:39093").split(",")
    return [server.strip() for server in servers]