# ASGI Runners

## Granian (Recommended)

High-performance ASGI server written in Rust.

```bash
# Production
granian modules.main.asgi:application --host 0.0.0.0 --port 8000 --workers 4

# Development
granian modules.main.asgi:application --host 0.0.0.0 --port 8000 --reload
```

### Advantages

- Rust-based, high performance
- Native async support
- Multi-worker and multi-threading
- Low memory footprint
- Hot reload for development

---

## Uvicorn

```bash
# Development
uvicorn modules.main.asgi:application --reload

# Production (with gunicorn)
gunicorn modules.main.asgi:application -w 4 -k uvicorn.workers.UvicornWorker
```

---

## Runner Detection

Lamb automatically detects the runner from command-line arguments:

```python
# modules/main/settings.py
import sys


def get_runner() -> str:
    if any("uvicorn" in arg for arg in sys.argv):
        return "uvicorn"
    elif any("granian" in arg for arg in sys.argv):
        return "granian"
    else:
        return "unknown"


LAMB_APP_RUNNER = get_runner()
```

---

## Recommendation

| Environment | Runner | Reason |
|-------------|--------|--------|
| **Production** | Granian | Best performance |
| **Development** | Uvicorn | Fast reload |
