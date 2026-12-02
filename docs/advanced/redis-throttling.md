# Redis Throttling

Lamb provides a comprehensive Redis-based rate limiting implementation with support for multiple limits, atomic operations, and automatic cleanup.

---

## Overview

The throttling module (`lamb.service.redis.throttling`) provides three main functions:

| Function | Purpose | Use Case |
|----------|---------|----------|
| `redis_rate_check_lua()` | Atomic rate limiting with Lua scripting | Production (recommended) |
| `redis_rate_check_pipelined()` | Simple rate limiting with pipelines | Simple cases, testing |
| `redis_rate_clear_lua()` | Clear throttling buckets | Maintenance, testing |

**Key Features:**

- ✅ **Multiple limits** — Support for multiple time windows (e.g., 10/min, 100/hour, 1000/day)
- ✅ **Atomic operations** — Lua scripting ensures no race conditions
- ✅ **Automatic expiry** — Buckets auto-expire after time window
- ✅ **Detailed feedback** — Returns current usage for all limits
- ✅ **Time-slot based** — Efficient bucket naming with time slots

---

## Installation

Requires Redis connection:

```python
from redis import Redis

redis_conn = Redis(
    host="localhost",
    port=6379,
    db=0,
    password="redis_pass",  # Optional
)
```

For production throttling, use Redis Cluster or Sentinel for high availability:

```python
from lamb.service.redis.config import RedisConfig, Mode

# See Redis Configuration for setup details
LAMB_REDIS_CONFIG = {
    "throttling": RedisConfig(
        host="node1,node2,node3",
        port=[6379, 6379, 6379],
        mode=Mode.CLUSTER_101,
        password="cluster_pass",
    ),
}
```

---

## API Reference

### redis_rate_check_lua()

Atomic rate limiting using Lua scripting.

**Signature:**
```python
def redis_rate_check_lua(
    conn: redis.Redis,
    bucket_name_base: str,
    limits: list[tuple[int, int]] | None = None,
    increment: bool = True,
) -> list[_RateLimit]:
```

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `conn` | `redis.Redis` | Required | Redis connection |
| `bucket_name_base` | `str` | Required | Base name for throttling buckets |
| `limits` | `list[tuple[int, int]]` | `None` | List of `(limit, duration)` tuples |
| `increment` | `bool` | `True` | Increment counters (set `False` for read-only check) |

**Returns:**
- `list[_RateLimit]` — List of rate limit objects with current usage

**Raises:**
- `ThrottlingError` — When any limit is exceeded (includes `limits` parameter with details)
- `ExternalServiceError` — On Redis connection/execution errors

**Example:**
```python
from lamb.service.redis.throttling import redis_rate_check_lua
from lamb.exc import ThrottlingError

try:
    redis_rate_check_lua(
        conn=redis_conn,
        bucket_name_base="api:user_create",
        limits=[
            (10, 60),  # 10 requests per minute
            (100, 3600),  # 100 requests per hour
            (1000, 86400),  # 1000 requests per day
        ],
    )
    # Proceed with request
except ThrottlingError as e:
    # e.error_details['limits'] contains detailed rate limit info
    raise
```

---

### redis_rate_check_pipelined()

Simple rate limiting using Redis pipelines.

**Signature:**
```python
def redis_rate_check_pipelined(
    conn: redis.Redis,
    bucket_name_base: str,
    limits: list[tuple[int, int]] | None = None,
):
```

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `conn` | `redis.Redis` | Required | Redis connection |
| `bucket_name_base` | `str` | Required | Base name for throttling buckets |
| `limits` | `list[tuple[int, int]]` | `None` | List of `(limit, duration)` tuples |

**Raises:**
- `ThrottlingError` — When limit is exceeded (without `limits` parameter)

**Example:**
```python
from lamb.service.redis.throttling import redis_rate_check_pipelined

try:
    redis_rate_check_pipelined(
        conn=redis_conn,
        bucket_name_base="api:simple",
        limits=[(100, 60)],  # 100 requests per minute
    )
    # Proceed with request
except ThrottlingError:
    # No detailed limits in error
    raise
```

**Difference from Lua version:**
- ❌ No detailed `limits` in `ThrottlingError`
- ❌ No atomic guarantee across multiple limits
- ✅ Simpler, no Lua script compilation overhead

---

### redis_rate_clear_lua()

Utility function to clear throttling buckets.

**Signature:**
```python
def redis_rate_clear_lua(
    conn: redis.Redis,
    bucket_name_base: str,
    limits: list[tuple[int, int]] | None = None,
):
```

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `conn` | `redis.Redis` | Required | Redis connection |
| `bucket_name_base` | `str` | Required | Base name for throttling buckets |
| `limits` | `list[tuple[int, int]]` | `None` | List of `(limit, duration)` tuples |

**What it does:**
- Calculates bucket keys using same logic as `redis_rate_check_lua()`
- Calls `conn.delete(*keys)` to remove all bucket keys
- Useful for testing, manual resets, or maintenance

**Example:**
```python
from lamb.service.redis.throttling import redis_rate_clear_lua

# Clear all buckets for a given base name
redis_rate_clear_lua(
    conn=redis_conn,
    bucket_name_base="api:user_create",
    limits=[
        (10, 60),
        (100, 3600),
    ],
)
```

---

## Data Structures

### _RateLimit

Dataclass representing rate limit state.

**Structure:**
```python
@dataclasses.dataclass(frozen=True)
class _RateLimit:
    key: str  # Bucket name: "api:user_create:60:123456"
    limit: int  # Maximum allowed requests
    current: int  # Current request count (includes this request)
    duration: int  # Time window in seconds
    time_slot: int  # Time slot number (timestamp // duration)

    @property
    def success(self) -> bool:
        return self.current <= self.limit
```

**Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `key` | `str` | Full bucket name including time slot |
| `limit` | `int` | Maximum allowed requests in time window |
| `current` | `int` | Current request count (after this request) |
| `duration` | `int` | Time window in seconds |
| `time_slot` | `int` | Time slot number (`timestamp // duration`) |

**Example:**
```python
[
    _RateLimit(
        key="api:user_create:60:123456",
        limit=10,
        current=11,  # Exceeded!
        duration=60,
        time_slot=123456,
    ),
    _RateLimit(
        key="api:user_create:3600:7890",
        limit=100,
        current=45,  # OK
        duration=3600,
        time_slot=7890,
    ),
]
```

---

## How It Works

### Bucket Naming

Buckets are named using the pattern:
```
{bucket_name_base}:{duration}:{time_slot}
```

**Example:**
- Base name: `"api:user_create"`
- Duration: `60` seconds
- Current timestamp: `1704067200`
- Time slot: `1704067200 // 60 = 28401120`
- **Bucket name:** `"api:user_create:60:28401120"`

**Hash tagging:**
- Bucket names are wrapped in `{}` for Redis Cluster compatibility
- Ensures all buckets for same base name go to same cluster node
- Example: `"{api:user_create}:60:28401120"`

---

### Time Slot Logic

Time slots divide time into fixed windows:

```python
now = int(time.time())
time_slot = now // duration
bucket_name_slot = f"{bucket_name_base}:{duration}:{time_slot}"
```

**Example for 1-minute limits:**
- Timestamp `1704067200` → slot `28401120` → bucket `:...:28401120`
- Timestamp `1704067259` → slot `28401120` → same bucket (still in same minute)
- Timestamp `1704067260` → slot `28401121` → new bucket (new minute)

**Automatic expiry:**
- Each bucket has TTL equal to its duration
- Old buckets auto-delete after time window expires
- No manual cleanup required

---

### Lua Script (Atomic Operations)

The Lua script ensures atomic increment and check:

```lua
-- Decode arguments
local bucket_params = cjson.decode(ARGV[1])
local increment = tonumber(ARGV[2])

local result = {}

for idx, bparam in ipairs(bucket_params) do
    bname = bparam[1]  -- bucket name
    limit = bparam[2]  -- max requests
    duration = bparam[3]  -- time window
    
    -- Get current count
    current = redis.call('GET', bname)
    if (not current) then
        current = 0
    else
        current = tonumber(current)
    end
    
    -- Check and increment
    if current < limit then
        if increment == 1 then
            redis.call('INCR', bname)
            redis.call('EXPIRE', bname, duration)
        end
    end
    current = current + 1
    
    -- Store result
    local result_record = {}
    result_record['limit'] = limit
    result_record['current'] = current
    result[bname] = result_record
end

return cjson.encode(result)
```

**Atomic guarantees:**
- ✅ GET + INCR + EXPIRE happen atomically
- ✅ No race conditions between concurrent requests
- ✅ Multiple limits checked in single round-trip

---

## Usage Patterns

### Pattern 1: API Rate Limiting

```python
from lamb.service.redis.throttling import redis_rate_check_lua
from lamb.exc import ThrottlingError


async def create_user(request, data):
    # Rate limit: 10 requests per minute, 100 per hour
    try:
        redis_rate_check_lua(
            conn=request.redis,
            bucket_name_base=f"api:user_create:{request.user_id}",
            limits=[
                (10, 60),  # 10 per minute
                (100, 3600),  # 100 per hour
            ],
        )
    except ThrottlingError as e:
        # Return 429 with detailed limits
        raise ThrottlingError(
            "Rate limit exceeded",
            limits=e.error_details.get("limits"),
        )

    # Proceed with user creation
    user = await User.create(**data)
    return user
```

---

### Pattern 2: Read-Only Check

Use `increment=False` to check limits without incrementing:

```python
# Check current usage without incrementing
usage = redis_rate_check_lua(
    conn=redis_conn,
    bucket_name_base="api:check",
    limits=[(100, 60)],
    increment=False,  # Don't increment counters
)

# Log or display current usage
for rl in usage:
    logger.info(f"Current usage: {rl.current}/{rl.limit} per {rl.duration}s")
```

---

### Pattern 3: Dynamic Bucket Names

Use dynamic bucket names for per-user or per-IP throttling:

```python
# Per-user throttling
bucket_name = f"api:action:{user_id}"

# Per-IP throttling
bucket_name = f"api:login:{ip_address}"

# Per-endpoint throttling
bucket_name = f"api:{endpoint_name}:{user_id}"
```

---

### Pattern 4: Testing

Clear buckets before/after tests:

```python
import pytest
from lamb.service.redis.throttling import redis_rate_clear_lua, redis_rate_check_lua


@pytest.fixture
def clean_throttling(redis_conn):
    # Clean before test
    redis_rate_clear_lua(
        conn=redis_conn,
        bucket_name_base="test:api",
        limits=[(10, 60)],
    )
    yield
    # Clean after test
    redis_rate_clear_lua(
        conn=redis_conn,
        bucket_name_base="test:api",
        limits=[(10, 60)],
    )


def test_rate_limiting(clean_throttling, redis_conn):
    # Should pass first 10 requests
    for i in range(10):
        redis_rate_check_lua(
            conn=redis_conn,
            bucket_name_base="test:api",
            limits=[(10, 60)],
        )
    
    # 11th request should fail
    with pytest.raises(ThrottlingError):
        redis_rate_check_lua(
            conn=redis_conn,
            bucket_name_base="test:api",
            limits=[(10, 60)],
        )
```

---

## Error Handling

### ThrottlingError

When limits are exceeded, `ThrottlingError` is raised with detailed information:

```python
from lamb.exc import ThrottlingError

try:
    redis_rate_check_lua(...)
except ThrottlingError as e:
    # Access detailed limits
    limits = e.error_details.get("limits", [])

    for rl in limits:
        if not rl.success:
            logger.warning(f"Rate limit exceeded: {rl.current}/{rl.limit} for {rl.duration}s window")

    # Re-raise or handle
    raise
```

**Error response format:**
```json
{
  "error_code": 101,
  "error_message": "Rate limit exceeded",
  "error_details": {
    "limits": [
      {
        "key": "api:user_create:60:123456",
        "limit": 10,
        "current": 11,
        "duration": 60,
        "time_slot": 123456
      }
    ]
  }
}
```

---

### ExternalServiceError

On Redis connection or execution errors:

```python
from lamb.exc import ExternalServiceError

try:
    redis_rate_check_lua(...)
except ExternalServiceError as e:
    # Log Redis error
    logger.error(f"Redis throttling failed: {e}")
    
    # Decide: fail open or closed?
    # Fail open (allow request):
    return proceed_with_request()
    
    # Fail closed (block request):
    raise ThrottlingError("Throttling service unavailable")
```

---

## Best Practices

### 1. Use Descriptive Bucket Names

```python
# ✅ Good
bucket_name_base = f"api:user_create:{user_id}"
bucket_name_base = f"api:login:{ip_address}"

# ❌ Bad
bucket_name_base = "throttle"  # Too generic
```

---

### 2. Set Appropriate Limits

```python
# ✅ Good - Multiple time windows
limits = [
    (10, 60),  # 10 per minute (burst protection)
    (100, 3600),  # 100 per hour (sustained rate)
    (1000, 86400),  # 1000 per day (daily cap)
]

# ❌ Bad - Single limit only
limits = [(100, 60)]  # No burst or daily protection
```

---

### 3. Use Lua for Production

```python
# ✅ Production
redis_rate_check_lua(...)  # Atomic, detailed errors

# ⚠️ Testing/Simple cases
redis_rate_check_pipelined(...)  # Simpler, less features
```

---

### 4. Handle Errors Gracefully

```python
try:
    redis_rate_check_lua(...)
except ThrottlingError as e:
    # Return 429 with details
    raise ThrottlingError(
        "Rate limit exceeded",
        limits=e.error_details.get("limits"),
    )
except ExternalServiceError:
    # Log and decide: fail open or closed
    logger.error("Redis throttling unavailable")
    # Option 1: Allow request (fail open)
    # return proceed_with_request()
    
    # Option 2: Block request (fail closed)
    raise ThrottlingError("Throttling service unavailable")
```

---

### 5. Monitor Usage

```python
# Log throttling metrics
usage = redis_rate_check_lua(
    conn=redis_conn,
    bucket_name_base="api:action",
    limits=[(100, 60)],
    increment=False,  # Read-only
)

for rl in usage:
    logger.info(f"Throttling usage: {rl.current}/{rl.limit} for {rl.duration}s window")
```

---

## Troubleshooting

### Issue: Buckets not expiring

**Cause:** TTL not set correctly

**Solution:**
- Ensure `duration` parameter is positive
- Check Redis `TTL` command on bucket keys
- Verify Lua script sets EXPIRE correctly

---

### Issue: Race conditions in throttling

**Cause:** Not using Lua version

**Solution:**
- Use `redis_rate_check_lua()` instead of `redis_rate_check_pipelined()`
- Lua ensures atomic GET + INCR + EXPIRE

---

### Issue: High Redis load

**Cause:** Too many unique bucket names

**Solution:**
- Use hash tagging for Cluster: `"{base_name}:duration:slot"`
- Aggregate users into tiers if possible
- Increase time window duration

---

### Issue: Throttling not working in Cluster mode

**Cause:** Keys distributed across nodes

**Solution:**
- Use hash tagging: `f"{{{bucket_name_base}}}:{duration}:{time_slot}"`
- Ensures all buckets for same base name go to same node
- The module does this automatically via `_hash_marked_bucket_name()`

---

## Related Documentation

- [Redis Configuration](../services/redis.md) — Redis connection setup
- [Exceptions](../core/exceptions.md) — ThrottlingError details
- [Middleware](../core/middleware.md) — Request processing pipeline

---

## Settings Reference

| Setting | Default | Description |
|---------|---------|-------------|
| `LAMB_REDIS_CONFIG` | `{}` | Redis connection configurations |
| `LAMB_THROTTLING_REDIS_CONFIG` | `"throttling"` | Default Redis config name for throttling |

---

## Implementation Details

### Module Location

```
lamb/service/redis/throttling.py
```

### Exports

```python
__all__ = [
    "redis_rate_check_lua",
    "redis_rate_check_pipelined",
    "redis_rate_clear_lua",
]
```

### Dependencies

- `redis` — Redis Python client
- `cjson` — JSON encoding for Lua script (via `redis-py`)
- `dataclasses` — `_RateLimit` dataclass

### Performance

- **Lua version:** Single round-trip to Redis
- **Pipelined version:** Multiple round-trips (one per limit)
- **Clear version:** Single `DELETE` command with multiple keys
