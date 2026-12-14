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


@pytest.mark.skipif(
    not FASTSTREAM_KAFKA_AVAILABLE,
    reason="faststream[kafka] (aiokafka backend) not installed"
)
class TestAiokafkaBackend:
    """Test aiokafka backend via FastStream"""

    def test_aiokafka_broker_creation(self):
        """Test creating KafkaBroker with aiokafka backend"""
        broker = KafkaBroker("localhost:9092")
        
        assert broker is not None
        assert hasattr(broker, "connect")
        assert hasattr(broker, "publish")

    def test_aiokafka_broker_configuration(self):
        """Test aiokafka broker configuration"""
        broker = KafkaBroker(
            "localhost:9092",
            client_id="test-client",
            request_timeout_ms=5000,
        )
        
        assert broker is not None
        # FastStream brokers store config internally

    @pytest.mark.asyncio
    async def test_aiokafka_broker_connection_attempt(self):
        """Test aiokafka broker connection (expected to fail without Kafka)"""
        import contextlib
        
        broker = KafkaBroker("localhost:9092")
        
        # Connection attempt when Kafka is unavailable
        with contextlib.suppress(Exception):
            await broker.connect()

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
    not FASTSTREAM_CONFLUENT_AVAILABLE,
    reason="faststream[confluent] (confluent-kafka backend) not installed"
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
        """Test confluent-kafka broker configuration"""
        broker = ConfluentKafkaBroker(
            "localhost:9092",
            client_id="test-client",
            request_timeout_ms=5000,
        )
        
        assert broker is not None

    @pytest.mark.asyncio
    async def test_confluent_broker_connection_attempt(self):
        """Test confluent-kafka broker connection (expected to fail without Kafka)"""
        import contextlib
        
        broker = ConfluentKafkaBroker("localhost:9092")
        
        # Connection attempt when Kafka is unavailable
        with contextlib.suppress(Exception):
            await broker.connect()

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
    reason="Both Kafka backends required for comparison"
)
class TestBackendComparison:
    """Compare aiokafka and confluent-kafka backends"""

    def test_both_brokers_have_same_interface(self):
        """Test that both backends expose same API"""
        aiokafka_broker = KafkaBroker("localhost:9092")
        confluent_broker = ConfluentKafkaBroker("localhost:9092")
        
        # Both should have these methods
        for method in ["connect", "publish", "subscriber", "publisher"]:
            assert hasattr(aiokafka_broker, method)
            assert hasattr(confluent_broker, method)

    def test_backend_selection_via_faststream(self):
        """Test that FastStream correctly selects backends"""
        # aiokafka backend
        # confluent backend
        from faststream.confluent import KafkaBroker as ConfluentBroker
        from faststream.kafka import KafkaBroker as AiokafkaBroker
        
        # They should be different classes
        assert AiokafkaBroker is not ConfluentBroker
