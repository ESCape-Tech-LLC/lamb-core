"""
AWS S3/MinIO integration test fixtures — EMPTY (both fixtures removed 2026-12-16, wave-2 dead-fixture cleanup).

`s3_engine` and `async_s3_engine` had zero consumers: `test_s3engine_integration.py` defines its
own module-level `s3_engine` fixture (backed by local `s3_config`/`s3_bucket`), and no test ever
requested `async_s3_engine`. File kept as a tombstone; safe to `git rm`.
See tests/TODO.md Recently Fixed #18.
"""
