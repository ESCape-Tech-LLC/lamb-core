"""
Local pytest fixtures for Kafka service tests — EMPTY (both fixtures removed 2026-12-16, wave-2 dead-fixture cleanup).

`kafka_test_config` and `kafka_bootstrap_servers` had zero consumers in tests/unit/service/kafka/
(the integration test test_integration_config.py defines its own class-scoped `kafka_test_config`).
File kept as a tombstone; safe to `git rm`. See tests/TODO.md Recently Fixed #18.
"""
