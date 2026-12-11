---
name: lamb-docker-orchestrate
description: Docker orchestration skill for lamb — start, stop, and health-check the test environment (docker-compose.test.yml)
status: draft
---

# ⚠️ DRAFT SKILL — UNVERIFIED

**Status:** Draft (not yet debugged)  
**Created:** 2026-12-11  
**Verification:** Pending

> This skill has been drafted during agent-config migration but not yet debugged in production. Use with caution and report any issues.

---

# Lamb Docker Orchestrate Skill

## Purpose

Manage the local Docker test environment for lamb development and integration testing. All operations go through the canonical scripts in `scripts/` (`DEV-101`, `TEST-101`) — no ad-hoc docker compose mutations.

## Infrastructure Services

All ports are shifted by +30000 to avoid conflicts with production services. Configuration: `docker-compose.test.yml`.

| Service | Ports | Purpose |
|---------|-------|---------|
| **PostgreSQL 18 + TimescaleDB** | 35432 | Main test database (`lamb_test`) |
| **Valkey standalone** | 36379 | Cache / session store |
| **Valkey Sentinel** (master / replica / sentinel) | 36380–36382 | Sentinel-topology tests |
| **Valkey Cluster** (3 nodes) | 36390–36392 | Cluster-topology tests |
| **MinIO/S3** | 39000 (API), 39001 (Console) | Object storage; buckets auto-initialized |
| **Kafka** (2 brokers) | 39092, 39093 | Messaging; `test-topic` auto-created |

Credentials (test-only): PostgreSQL `lamb_test` / `lamb_test_pass`, Valkey `testpass123`, MinIO `minio` / `minio123`.

## Modes

### `start` — Clean Start (default)

**Steps (encapsulated in `scripts/start-test-env.sh`):**
1. Check Docker availability
2. `docker compose -f docker-compose.test.yml down -v --remove-orphans` — clean slate
3. `up -d` — start all services
4. Wait for health: postgres, valkey, sentinel master/replica/sentinel, cluster nodes 1–3, minio, kafka-1/2 (via `scripts/wait-for-healthy.sh`, timeouts 120–180s)
5. Initialize Valkey Cluster (3 nodes, 0 replicas) and verify `cluster_state: ok`
6. Initialize MinIO buckets (`test-bucket` public, `test-bucket-private`, `test-bucket-public`) + policies
7. Create Kafka `test-topic` (3 partitions)

**Use when:** starting work, corrupted state, after major compose changes.

### `stop` — Stop and Clean

`scripts/stop-test-env.sh` — stops containers and cleans up the test environment.

**Use when:** finishing a test session, freeing resources.

### `health` — Verify a Single Service

`scripts/wait-for-healthy.sh <service> [timeout]` — wait for one service to become healthy. Exit codes: 0 healthy, 1 timeout/unhealthy, 99 error.

**Use when:** before integration tests (`DEV-102`, `TEST-102`), debugging a specific service.

## Usage

```bash
# Recommended: via scripts (the only sanctioned path — DEV-101 / TEST-101)
./scripts/start-test-env.sh
./scripts/stop-test-env.sh
./scripts/wait-for-healthy.sh postgres 120
```

## Health Checks

After `start`, the script already verifies all services. Manual spot-checks:

- PostgreSQL: `docker compose -f docker-compose.test.yml exec postgres pg_isready -U lamb_test`
- Valkey: `docker compose -f docker-compose.test.yml exec valkey valkey-cli -a testpass123 ping`
- MinIO: `curl http://localhost:39000/minio/health/live`
- Kafka: `docker compose -f docker-compose.test.yml exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:39092 --list`

## Run Tests Against the Environment

```bash
uv run pytest tests/unit -v
uv run pytest tests/integration -v -m integration
uv run pytest tests/ -v --cov=lamb --cov-report=html
```

## Related Rules

- `DEV-101` / `TEST-101`: test environment lifecycle managed exclusively through `scripts/`
- `DEV-102` / `TEST-102`: verify service health before integration tests
- `TEST-003`: real Docker services preferred over mocks

## Post-Activation TODO

- [ ] Debug the skill end-to-end (start/stop/health on a clean machine)
- [ ] Decide shell permissions: `./scripts/*.sh` currently denied by baseline `shell "*": deny` — add role allows (developer/test-engineer) if agents should run the scripts directly
- [ ] Promote `status: draft` → active and update the `developer.md` A.2 TODO note