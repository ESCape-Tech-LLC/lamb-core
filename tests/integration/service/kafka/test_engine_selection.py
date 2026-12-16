"""
Tests for Kafka engine selection and configuration
Covers: aiokafka vs confluent-kafka backends via FastStream
"""

import pytest

try:
    from faststream.kafka import KafkaBroker

    FASTSTREAM_KAFKA_AVAILABLE = True
except ImportError:
    FASTSTREAM_KAFKA_AVAILABLE = False

try:
    from faststream.confluent import KafkaBroker as ConfluentKafkaBroker

    FASTSTREAM_CONFLUENT_AVAILABLE = True
except ImportError:
    FASTSTREAM_CONFLUENT_AVAILABLE = False


@pytest.mark.skipif(not FASTSTREAM_KAFKA_AVAILABLE, reason="faststream[kafka] (aiokafka backend) not installed")
class TestAiokafkaBackend:
    """Test aiokafka backend via FastStream"""

    def test_aiokafka_broker_creation(self):
        """Test creating KafkaBroker with aiokafka backend"""
        broker = KafkaBroker("localhost:9092")

        assert broker is not None
        assert hasattr(broker, "connect")
        assert hasattr(broker, "publish")

    def test_aiokafka_broker_configuration(self):
        """Test aiokafka broker configuration — real attributes: bootstrap URL list and client identity"""
        broker = KafkaBroker(
            "localhost:9092",
            client_id="test-client",
            request_timeout_ms=5000,
        )

        # bootstrap servers are stored in the broker's connection kwargs
        assert broker._connection_kwargs["bootstrap_servers"] == ["localhost:9092"]
        # client identity is exposed on the public config object
        assert broker.config.client_id == "test-client"

    @pytest.mark.asyncio
    async def test_aiokafka_broker_connection_attempt(self):
        """Test aiokafka broker connects to the live Kafka service and answers ping"""
        from aiokafka.errors import NoBrokersAvailable

        broker = KafkaBroker("localhost:39092")

        try:
            await broker.connect()
        except (OSError, TimeoutError, NoBrokersAvailable) as e:
            pytest.skip(f"Kafka not available for connection test: {e}")

        # a live broker must answer ping (real describe_cluster round-trip);
        # stop() is the canonical teardown — it closes producer and admin clients
        try:
            assert await broker.ping(timeout=10) is True
        finally:
            await broker.stop()

    def test_aiokafka_publisher_decorator(self):
        """Test aiokafka publisher decorator"""
        broker = KafkaBroker("localhost:9092")

        @broker.publisher("test-topic")
        async def test_publisher(msg: str):
            return msg

        assert test_publisher is not None
        # Decorator returns KafkaHandlerCallWrapper
        assert callable(test_publisher)

    def test_aiokafka_subscriber_decorator(self):
        """Test aiokafka subscriber decorator"""
        broker = KafkaBroker("localhost:9092")

        @broker.subscriber("test-topic")
        async def test_subscriber(msg: str):
            return msg

        assert test_subscriber is not None


@pytest.mark.skipif(
    not FASTSTREAM_CONFLUENT_AVAILABLE, reason="faststream[confluent] (confluent-kafka backend) not installed"
)
class TestConfluentKafkaBackend:
    """Test confluent-kafka backend via FastStream"""

    def test_confluent_broker_creation(self):
        """Test creating KafkaBroker with confluent-kafka backend"""
        broker = ConfluentKafkaBroker("localhost:9092")

        assert broker is not None
        assert hasattr(broker, "connect")
        assert hasattr(broker, "publish")

    def test_confluent_broker_configuration(self):
        """Test confluent-kafka broker configuration — real attributes: bootstrap URL list and client identity"""
        broker = ConfluentKafkaBroker(
            "localhost:9092",
            client_id="test-client",
            request_timeout_ms=5000,
        )

        # confluent wraps its connection parameters in a ConfluentFastConfig
        # attached to the public config object; raw_consumer_config keeps the
        # bootstrap server list in faststream's own key namespace
        assert broker.config.connection_config.raw_consumer_config["bootstrap_servers"] == ["localhost:9092"]
        # the confluent-native view exposes it under librdkafka's key
        assert broker.config.connection_config.consumer_config["bootstrap.servers"] == "localhost:9092"
        # client identity is exposed on the public config object
        assert broker.config.client_id == "test-client"

    @pytest.mark.asyncio
    async def test_confluent_broker_connection_attempt(self):
        """Test confluent-kafka broker connects to the live Kafka service and answers ping"""
        import confluent_kafka

        broker = ConfluentKafkaBroker("localhost:39092")

        try:
            await broker.connect()
        except (OSError, TimeoutError, confluent_kafka.KafkaException) as e:
            pytest.skip(f"Kafka not available for connection test: {e}")

        # a live broker must answer ping (real producer round-trip);
        # stop() is the canonical teardown — it closes producer and admin clients
        try:
            assert await broker.ping(timeout=10) is True
        finally:
            await broker.stop()

    def test_confluent_publisher_decorator(self):
        """Test confluent-kafka publisher decorator"""
        broker = ConfluentKafkaBroker("localhost:9092")

        @broker.publisher("test-topic")
        async def test_publisher(msg: str):
            return msg

        assert test_publisher is not None
        # Decorator returns KafkaHandlerCallWrapper
        assert callable(test_publisher)

    def test_confluent_subscriber_decorator(self):
        """Test confluent-kafka subscriber decorator"""
        broker = ConfluentKafkaBroker("localhost:9092")

        @broker.subscriber("test-topic")
        async def test_subscriber(msg: str):
            return msg

        assert test_subscriber is not None


@pytest.mark.skipif(
    not (FASTSTREAM_KAFKA_AVAILABLE and FASTSTREAM_CONFLUENT_AVAILABLE),
    reason="Both Kafka backends required for comparison",
)
class TestBackendComparison:
    """Compare aiokafka and confluent-kafka backends"""

    def test_both_brokers_have_same_interface(self):
        """Test that both backends expose the same core API — real callable/coroutine contract"""
        import inspect

        # connect/publish are coroutines on BOTH backends
        for method in ["connect", "publish"]:
            assert inspect.iscoroutinefunction(getattr(KafkaBroker, method))
            assert inspect.iscoroutinefunction(getattr(ConfluentKafkaBroker, method))

        # subscriber/publisher are decorators (callables returning wrappers) on BOTH backends
        for method in ["subscriber", "publisher"]:
            assert callable(getattr(KafkaBroker, method))
            assert callable(getattr(ConfluentKafkaBroker, method))
