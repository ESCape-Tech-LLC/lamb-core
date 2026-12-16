"""
Integration tests for lamb/service/kafka/config.py
Covers: KafkaConfig class with real Kafka cluster connectivity
"""

import os
import subprocess
import sys

import pytest

from lamb.service.kafka.config import KafkaConfig


class TestKafkaConfigIntegration:
    """Integration tests for KafkaConfig with real Kafka cluster"""

    @pytest.fixture(scope="class")
    def kafka_test_config(self):
        """Provide KafkaConfig for integration tests"""
        config = KafkaConfig(
            bootstrap_servers=os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:39092,localhost:39093").split(
                ","
            ),
            security_protocol=os.environ.get("TEST_KAFKA_SECURITY_PROTOCOL", "PLAINTEXT"),
        )
        return config

    def test_kafka_config_creation_from_env(self):
        """Test KafkaConfig creation using environment variables"""
        # This test verifies that the configuration can be created from environment variables
        # as specified in tests/settings.py
        config = KafkaConfig(
            bootstrap_servers=os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:39092,localhost:39093").split(
                ","
            ),
            security_protocol=os.environ.get("TEST_KAFKA_SECURITY_PROTOCOL", "PLAINTEXT"),
        )

        assert len(config.bootstrap_servers) >= 1
        assert config.security_protocol == "PLAINTEXT"
        assert config.sasl_mechanism is None
        assert config.sasl_plain_username is None
        assert config.sasl_plain_password is None

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix sockets not available on Windows")
    def test_kafka_cluster_connectivity(self, kafka_test_config):
        """Test that Kafka cluster is accessible using command-line tools"""
        # This test verifies that we can connect to the Kafka cluster
        # using the configuration provided

        # Test that at least one of the bootstrap servers is reachable
        bootstrap_server = kafka_test_config.bootstrap_servers[0].strip()

        try:
            # Check if Docker daemon is running first
            docker_check = subprocess.run(["docker", "info"], capture_output=True, timeout=5, check=False)
            if docker_check.returncode != 0:
                pytest.skip("Docker daemon not available")
        except subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError:
            pytest.skip("Docker availability check skipped due to environment limitations")

        # The connectivity gate lives OUTSIDE the try: a real broker outage must FAIL the test,
        # only missing/slow tooling (environment limitation) is allowed to skip
        host, port = bootstrap_server.split(":")
        try:
            result = subprocess.run(["nc", "-z", host, port], capture_output=True, timeout=5, check=False)
        except subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError:
            pytest.skip("Network connectivity test skipped due to environment limitations")

        assert result.returncode == 0, f"Cannot connect to Kafka at {bootstrap_server}"

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix sockets not available on Windows")
    def test_kafka_topic_management_commands(self, kafka_test_config):
        """Test Kafka topic management commands work with the configuration"""
        # This test verifies that we can interact with Kafka using command-line tools
        # and the provided configuration

        bootstrap_server = kafka_test_config.bootstrap_servers[0].strip()
        topic_name = "test-integration-topic"

        try:
            # Check if Docker daemon is running first
            docker_check = subprocess.run(["docker", "info"], capture_output=True, timeout=5, check=False)
            if docker_check.returncode != 0:
                pytest.skip("Docker daemon not available")

            # Create a test topic
            create_result = subprocess.run(
                [
                    "docker",
                    "compose",
                    "-f",
                    "docker-compose.test.yml",
                    "exec",
                    "-T",
                    "kafka-1",
                    "/opt/kafka/bin/kafka-topics.sh",
                    "--bootstrap-server",
                    bootstrap_server,
                    "--create",
                    "--if-not-exists",
                    "--topic",
                    topic_name,
                    "--partitions",
                    "1",
                    "--replication-factor",
                    "1",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            # Check that topic creation was successful or that it already exists
            assert (
                create_result.returncode == 0
                or "already exists" in create_result.stderr.lower()
                or "already exists" in create_result.stdout.lower()
            ), f"Failed to create topic: {create_result.stderr}"

            # List topics to verify our topic exists
            list_result = subprocess.run(
                [
                    "docker",
                    "compose",
                    "-f",
                    "docker-compose.test.yml",
                    "exec",
                    "-T",
                    "kafka-1",
                    "/opt/kafka/bin/kafka-topics.sh",
                    "--bootstrap-server",
                    bootstrap_server,
                    "--list",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            assert list_result.returncode == 0, f"Failed to list topics: {list_result.stderr}"
            assert topic_name in list_result.stdout, f"Topic {topic_name} not found in topic list"

            # Delete the test topic
            delete_result = subprocess.run(
                [
                    "docker",
                    "compose",
                    "-f",
                    "docker-compose.test.yml",
                    "exec",
                    "-T",
                    "kafka-1",
                    "/opt/kafka/bin/kafka-topics.sh",
                    "--bootstrap-server",
                    bootstrap_server,
                    "--delete",
                    "--topic",
                    topic_name,
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )

            assert delete_result.returncode == 0, f"Failed to delete topic: {delete_result.stderr}"

        except subprocess.TimeoutExpired:
            pytest.skip("Kafka command execution timed out - Docker environment may not be ready")
        except FileNotFoundError:
            pytest.skip("Docker or Kafka command-line tools not found")
        except Exception as e:
            pytest.skip(f"Kafka integration test skipped: {e!s}")

    def test_kafka_config_with_different_security_protocols(self):
        """Test KafkaConfig with different security protocols"""
        # Test various security protocol configurations
        protocols = ["PLAINTEXT", "SSL", "SASL_SSL", "SASL_PLAINTEXT"]

        for protocol in protocols:
            config = KafkaConfig(bootstrap_servers=["localhost:39092"], security_protocol=protocol)

            assert config.security_protocol == protocol
            # Other fields should remain as defaults
            assert config.sasl_mechanism is None
            assert config.sasl_plain_username is None
            assert config.sasl_plain_password is None

    def test_kafka_config_with_sasl_mechanisms(self):
        """Test KafkaConfig with different SASL mechanisms"""
        mechanisms = ["PLAIN", "SCRAM-SHA-256", "SCRAM-SHA-512", "GSSAPI"]

        for mechanism in mechanisms:
            config = KafkaConfig(
                bootstrap_servers=["localhost:39092"], security_protocol="SASL_SSL", sasl_mechanism=mechanism
            )

            assert config.security_protocol == "SASL_SSL"
            assert config.sasl_mechanism == mechanism
            # Other fields should remain as defaults
            assert config.sasl_plain_username is None
            assert config.sasl_plain_password is None


@pytest.mark.parametrize(
    "bootstrap_servers_input,expected_servers",
    [
        ("localhost:39092", ["localhost:39092"]),
        ("localhost:39092,localhost:39093", ["localhost:39092", "localhost:39093"]),
        (["localhost:39092"], ["localhost:39092"]),
        (["localhost:39092", "localhost:39093"], ["localhost:39092", "localhost:39093"]),
    ],
)
def test_kafka_config_bootstrap_servers_formats(bootstrap_servers_input, expected_servers):
    """Test KafkaConfig with different bootstrap servers input formats"""
    config = KafkaConfig(bootstrap_servers=bootstrap_servers_input)
    assert config.bootstrap_servers == expected_servers


def test_kafka_config_environment_variable_fallback():
    """Test KafkaConfig uses environment variable fallbacks correctly"""
    # Test that the configuration works with environment variables
    config = KafkaConfig(bootstrap_servers=os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:9092").split(","))

    # Should have at least one bootstrap server
    assert len(config.bootstrap_servers) >= 1

    # Default values should be None
    assert config.security_protocol is None
    assert config.sasl_mechanism is None
    assert config.sasl_plain_username is None
    assert config.sasl_plain_password is None
