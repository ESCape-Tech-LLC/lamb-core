"""
Redis integration test fixtures — EMPTY (all fixtures removed 2026-12-16, wave-2 dead-fixture cleanup).

Every fixture that lived here was dead code (verified by grep over the whole suite):
`redis_config` (its only consumers were `redis_client`/`async_redis_client`, itself dead;
`test_integration.py` defines its own module-level `redis_config`), `redis_client`,
`async_redis_client`, `redis_sentinel_client`, and `redis_cluster_client` (the latter also
carried a latent KeyError — it read `host`/`port` from `redis_cluster_config_dict`, which
only contains `startup_nodes`). Real consumers use the config-dict fixtures from
`tests/integration/service/conftest.py` directly. File kept as a tombstone; safe to `git rm`.
See tests/TODO.md Recently Fixed #18.
"""
