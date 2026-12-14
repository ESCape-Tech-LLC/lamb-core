"""Django management entrypoint for the test harness.

Run from the repository root::

    uv run python tests/manage.py check
    uv run python tests/manage.py test
"""

import os
import sys
from pathlib import Path

# ``python tests/manage.py`` puts tests/ (not the repository root) on
# sys.path[0], so add the root explicitly to make ``tests.*`` importable.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Is it installed and available on your "
            "PYTHONPATH? Did you forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
