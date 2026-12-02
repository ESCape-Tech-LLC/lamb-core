"""
Kafka integration test fixtures.

Provides fixtures for aiokafka and confluent-kafka backends via FastStream.
"""

import pytest


@pytest.fixture(scope="function")
async def aiokafka_broker(kafka_config_dict):
    """FastStream KafkaBroker with aiokafka backend.
    
    Creates a KafkaBroker instance for testing.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_broker_ops(aiokafka_broker):
            await aiokafka_broker.publish("test", "test-topic")
    """
    try:
        from faststream.kafka import KafkaBroker
    except ImportError:
        pytest.skip("faststream[kafka] not installed")
    
    broker = KafkaBroker(kafka_config_dict["bootstrap_servers"])
    yield broker
    await broker.close()


@pytest.fixture(scope="function")
async def confluent_broker(kafka_config_dict):
    """FastStream KafkaBroker with confluent-kafka backend.
    
    Creates a ConfluentKafkaBroker instance for testing.
    
    Usage::
    
        @pytest.mark.asyncio
        async def test_broker_ops(confluent_broker):
            await confluent_broker.publish("test", "test-topic")
    """
    try:
        from faststream.confluent import KafkaBroker as ConfluentKafkaBroker
    except ImportError:
        pytest.skip("faststream[confluent] not installed")
    
    broker = ConfluentKafkaBroker(kafka_config_dict["bootstrap_servers"])
    yield broker
    await broker.close()
