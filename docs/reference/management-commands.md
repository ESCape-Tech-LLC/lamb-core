# Management Commands

Lamb provides Django management commands for database operations, SQL migrations, and file processing with SQLAlchemy integration.

## Overview

Lamb extends Django's management command system with:

- **SQLAlchemy integration** — Database sessions and metadata access
- **Async support** — Native async/await for database operations
- **Multi-database** — Support for multiple database connections via `--db-key`
- **CSV processing** — Built-in mixin for local and S3-hosted CSV files
- **Jinja2 templating** — Environment variable substitution for migrations

Management commands are located in `lamb/management/commands/` and can be extended in your project.

---

## Configuration

Management commands use standard Lamb database configuration:

```python
# settings.py
LAMB_DB_CONFIG = {
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "db_name": os.getenv("DB_NAME", "app_db"),
        "username": os.getenv("DB_USER", "app_user"),
        "password": os.getenv("DB_PASSWORD", ""),
    },
    "replica": {
        # Replica configuration
    },
}

LAMB_DB_CONTEXT_POOLED_METRICS = True
LAMB_DB_CONTEXT_POOLED_SETTINGS = True
```

**No additional configuration required** — commands automatically use `LAMB_DB_CONFIG`.

---

## Usage

### Built-in Commands

#### `lamb_alchemy_create`

Creates database tables for specified modules using SQLAlchemy metadata.

```bash
# Create tables for myapp.models
python manage.py lamb_alchemy_create myapp.models

# Force recreate (drop + create)
python manage.py lamb_alchemy_create myapp.models --force

# Exclude specific tables
python manage.py lamb_alchemy_create myapp.models --exclude-tables=audit_log,temp_data

# Use replica database
python manage.py lamb_alchemy_create myapp.models --db-key=replica
```

**Arguments:**
- `label` — Module path to import (e.g., `myapp.models`)

**Options:**
- `--force` — Force drop all tables before creating
- `--exclude-tables` — Comma-separated list of tables to exclude
- `-D, --db-key` — Database key to use (default: `default`)
- `-l, --log-level` — Log level override
- `--db-async` — Use async database session

---

#### `lamb_apply_migration`

Executes plain SQL migration scripts against configured databases.

```bash
# Simple migration
python manage.py lamb_apply_migration -f migrations/001_add_column.sql

# Migration with environment variables
python manage.py lamb_apply_migration -f migrations/002_seed.sql --env-bust

# Autocommit mode with split statements
python manage.py lamb_apply_migration -f migrations/003_complex.sql --autocommit --split

# With PostgreSQL notices
python manage.py lamb_apply_migration -f migrations/004_verbose.sql --postgresql-notice-loglevel=INFO
```

**Options:**
- `-f, --migration-file` — **Required.** Path to SQL migration file
- `--autocommit` — Enable autocommit mode (no transaction wrapper)
- `--split` — Split SQL by semicolons in autocommit mode
- `--env-bust` — Render file as Jinja2 template with environment variables
- `--postgresql-notice-loglevel` — PostgreSQL notice log level (e.g., `INFO`, `DEBUG`)
- `-D, --db-key` — Database key to use (default: `default`)
- `-l, --log-level` — Log level override

**Migration File Template Example:**

```sql
-- migrations/002_seed.sql
INSERT INTO users (id, name) VALUES ({{ DEFAULT_USER_ID }}, '{{ DEFAULT_USER_NAME }}');
```

---

#### `lamb_env_bust`

Renders Jinja2 templates with environment variables substitution.

```bash
# Render to stdout
python manage.py lamb_env_bust -f templates/config.yml

# Render with .env file
python manage.py lamb_env_bust -f templates/config.yml --env-file .env.prod

# Render to file
python manage.py lamb_env_bust -f templates/config.yml --env-file .env.prod -o config.yml

# Copy to clipboard
python manage.py lamb_env_bust -f templates/config.yml --env-file .env.prod --clipboard

# Strict mode (fail on missing variables)
python manage.py lamb_env_bust -f templates/config.yml --env-file .env.prod --strict
```

**Arguments:**
- `input_file` — Path to input template file

**Options:**
- `--env-file` — Path to .env file(s) for variables (space-separated for multiple)
- `-o, --output-file` — Output file path (default: stdout)
- `-c, --clipboard` — Copy output to clipboard (requires `clipboard` package)
- `-s, --strict` — Strict mode: fail on undefined variables
- `-l, --log-level` — Log level override

**Template Example:**

```jinja2
# templates/config.yml
database:
  host: {{ DB_HOST }}
  port: {{ DB_PORT | default(5432) }}
  name: {{ DB_NAME }}
```

---

### Creating Custom Commands

#### Basic Command

```python
# myapp/management/commands/my_command.py
from lamb.management.base import LambCommand


class Command(LambCommand):
    help = "Description of what the command does"
    
    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.add_argument(
            "--option",
            type=str,
            help="Description of option",
        )
    
    def handle(self, *args, **options):
        # Access database
        session = self.db_session
        
        # Your logic here
        option_value = options.get("option")
        self.stdout.write(self.style.SUCCESS(f"Command completed: {option_value}"))
```

**Usage:**
```bash
python manage.py my_command --option=value
```

---

#### Async Command

```python
# myapp/management/commands/async_command.py
from lamb.management.base import AsyncLambCommand
from sqlalchemy import select


class Command(AsyncLambCommand):
    help = "Async command example"
    
    async def async_handle(self, *args, **options):
        # Use async session
        result = await self.db_session.execute(select(MyModel))
        items = result.scalars().all()
        
        self.stdout.write(self.style.SUCCESS(f"Found {len(items)} items"))
```

---

#### CSV Processing Command

```python
# myapp/management/commands/import_csv.py
from lamb.management.csv_command import CsvCommandMixin
from lamb.management.base import LambCommand


class Command(CsvCommandMixin, LambCommand):
    help = "Import data from CSV"
    
    def handle(self, *args, **options):
        self.parse_csv_options(*args, **options)
        
        if self.cleanup:
            # Cleanup logic
            self.db_session.execute("TRUNCATE TABLE my_table")
        
        # Process rows
        for row in self.dict_stream_reader():
            # Insert each row
            pass
```

**Usage:**
```bash
python manage.py import_csv --file data.csv --delimiter="," --cleanup
```

---

## Settings Reference

| Setting Name | Purpose | Default Value |
|--------------|---------|---------------|
| `LAMB_DB_CONFIG` | Database configurations for `--db-key` option | `{}` |
| `LAMB_DB_CONTEXT_POOLED_METRICS` | Enable connection pool metrics | `False` |
| `LAMB_DB_CONTEXT_POOLED_SETTINGS` | Enable pooled sessions | `False` |

---

## Best Practices

### 1. Use LambCommand Base Class

Always inherit from `LambCommand` or `AsyncLambCommand` for automatic database session management:

```python
from lamb.management.base import LambCommand


class Command(LambCommand):
    def handle(self, *args, **options):
        # self.db_session is automatically available
        pass
```

### 2. Validate Input Files

For commands that accept file paths, validate existence:

```python
from pathlib import Path
from django.core.management.base import CommandError

input_file = Path(options["input_file"])
if not input_file.exists():
    raise CommandError(f"File not found: {input_file}")
```

### 3. Use Batched Processing for Large Files

For CSV files with many rows, use batched reading:

```python
for batch in self.dict_stream_reader_batched(batch_size=100):
    # Process 100 rows at a time
    pass
```

### 4. Support S3 URLs

Use `CsvCommandMixin` for automatic S3 support:

```bash
python manage.py import_csv --file s3://my-bucket/data.csv
```

### 5. Log Appropriately

Use `self.stdout.write()` for user-facing output and `logging` for debug info:

```python
import logging

logger = logging.getLogger(__name__)


class Command(LambCommand):
    def handle(self, *args, **options):
        logger.info("Starting command")
        self.stdout.write(self.style.SUCCESS("Completed"))
```

---

## Troubleshooting

### Issue: "Unknown db_key" Error

**Cause:** Specified `--db-key` not found in `LAMB_DB_CONFIG`

**Solution:**
```bash
# Check available databases in settings.py
# Use one of the configured keys
python manage.py my_command --db-key=default  # or "replica", "analytics", etc.
```

---

### Issue: SQLAlchemy Table Already Exists

**Cause:** Running `lamb_alchemy_create` without `--force` on existing tables

**Solution:**
```bash
# Force drop and recreate
python manage.py lamb_alchemy_create myapp.models --force

# Or exclude existing tables
python manage.py lamb_alchemy_create myapp.models --exclude-tables=existing_table
```

---

### Issue: Migration File Not Found

**Cause:** Incorrect path to migration file

**Solution:**
```bash
# Use absolute path
python manage.py lamb_apply_migration -f /absolute/path/to/migration.sql

# Or relative to project root
python manage.py lamb_apply_migration -f migrations/001_add_column.sql
```

---

### Issue: Jinja2 Template Variables Undefined

**Cause:** Environment variables not set or .env file not loaded

**Solution:**
```bash
# Load .env file
python manage.py lamb_env_bust -f template.yml --env-file .env.prod

# Or set variables explicitly
export DB_HOST=localhost
python manage.py lamb_env_bust -f template.yml

# Use strict mode to catch all undefined variables
python manage.py lamb_env_bust -f template.yml --strict
```

---

### Issue: CSV File Encoding Errors

**Cause:** File encoding doesn't match expected UTF-8

**Solution:**
```bash
# Specify encoding
python manage.py import_csv --file data.csv --encoding=latin-1

# Or convert file to UTF-8
iconv -f latin-1 -t utf-8 data.csv > data_utf8.csv
```

---

## Related Documentation

- [Django Management Commands](https://docs.djangoproject.com/en/stable/howto/custom-management-commands/)
- [Database Configuration](../services/database.md)
- [S3 Configuration](../services/s3.md)
- [SQLAlchemy Sessions](../core/models.md#usage-in-views)
