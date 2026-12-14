"""Django settings for the lamb-core test harness.

Classic project layout: settings (this file) + root urlconf (``tests/urls.py``)
at the harness root, the ``tests.api`` package as the application
(``apps.py``/``urls.py``/``views.py``/``models.py``).
"""

import os

from lamb.log.formatters import RequestJsonFormatter
from lamb.service.aws.config import S3BucketConfig
from lamb.service.kafka.config import KafkaConfig
from lamb.service.redis.config import Mode, RedisConfig

SECRET_KEY = "fake-key-for-testing"
DEBUG = True
ALLOWED_HOSTS = ["testserver"]

# Upload-size threshold for the S3 e2e upload tests (tests/integration/api):
# Django's MemoryFileUploadHandler.handle_raw_input compares the WHOLE request
# body (multipart overhead included) against this value, not the file size.
# 512 bytes sits between the ~250-byte body of a 12-byte payload (stays in
# memory → InMemoryUploadedFile) and the ~2300-byte body of a 2 KiB payload
# (spills to disk → TemporaryUploadedFile) — deterministic for both
# `_prepare_body` ladder branches.
FILE_UPLOAD_MAX_MEMORY_SIZE = 512

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "lamb.LambAppConfig",
    "tests.api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "lamb.middleware.db.LambSQLAlchemyMiddleware",
    "lamb.middleware.rest.LambRestApiJsonMiddleware",
]

ROOT_URLCONF = "tests.urls"

LAMB_RESPONSE_APPLY_TO_APPS = [
    "api",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": ["templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
            "debug": True,
        },
    },
]

# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.sqlite3",
#         "NAME": ":memory:",
#     },
# }
LAMB_DB_CONFIG = {
    # postgresql
    "default": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.environ.get("TEST_DB_HOST", "localhost"),
        "db_name": os.environ.get("TEST_DB_NAME", "lamb_test"),
        "port": int(os.environ.get("TEST_DB_PORT", "35432")),
        "username": os.environ.get("TEST_DB_USER", "lamb_test"),
        "password": os.environ.get("TEST_DB_PASS", "lamb_test_pass"),
        "connect_options": {"target_session_attrs": "read-write"},
        "aconnect_options": {"target_session_attrs": "read-write"},
    },
    "replica": {
        "driver": "postgresql+psycopg",
        "async_driver": "postgresql+psycopg",
        "host": os.environ.get("TEST_DB_HOST", "localhost"),
        "db_name": os.environ.get("TEST_DB_NAME", "lamb_test"),
        "port": int(os.environ.get("TEST_DB_PORT", "35432")),
        "username": os.environ.get("TEST_DB_USER", "lamb_test"),
        "password": os.environ.get("TEST_DB_PASS", "lamb_test_pass"),
        "connect_options": {"target_session_attrs": "prefer-standby"},
        "aconnect_options": {"target_session_attrs": "prefer-standby"},
    },
}
LAMB_DB_CONTEXT_POOLED_METRICS = True
LAMB_DB_CONTEXT_POOLED_SETTINGS = True

LAMB_VALKEY_CONFIG = {
    # Primary cache (standalone)
    "a-cache": RedisConfig(
        host=os.environ.get("TEST_VALKEY_HOST", "localhost"),
        port=int(os.environ.get("TEST_VALKEY_PORT", "36379")),
        password=os.environ.get("TEST_VALKEY_PASSWORD", "testpass123"),
        default_db=int(os.environ.get("TEST_VALKEY_DB", "0")),
        mode=Mode.GENERIC,
    ),
    # Celery broker (standalone)
    "c-broker": RedisConfig(
        host=os.environ.get("TEST_VALKEY_HOST", "localhost"),
        port=int(os.environ.get("TEST_VALKEY_PORT", "36379")),
        password=os.environ.get("TEST_VALKEY_PASSWORD", "testpass123"),
        default_db=int(os.environ.get("TEST_VALKEY_DB", "1")),
        mode=Mode.GENERIC,
    ),
    # Celery result backend (standalone)
    "c-result": RedisConfig(
        host=os.environ.get("TEST_VALKEY_HOST", "localhost"),
        port=int(os.environ.get("TEST_VALKEY_PORT", "36379")),
        password=os.environ.get("TEST_VALKEY_PASSWORD", "testpass123"),
        default_db=int(os.environ.get("TEST_VALKEY_DB", "2")),
        mode=Mode.GENERIC,
    ),
    # Sentinel mode
    "sentinel": RedisConfig(
        host="localhost",
        port=int(os.environ.get("TEST_VALKEY_SENTINEL_PORT", "36382")),
        password=os.environ.get("TEST_VALKEY_PASSWORD", "testpass123"),
        mode=Mode.SENTINEL,
        sentinel_service_name=os.environ.get("TEST_VALKEY_SENTINEL_MASTER", "mymaster"),
        default_db=3,
    ),
    # Cluster mode (3 nodes) - CLUSTER_101 is the internal name
    "cluster": RedisConfig(
        host=os.environ.get("TEST_VALKEY_HOST", "localhost"),
        port=int(os.environ.get("TEST_VALKEY_CLUSTER_PORT", "36390")),
        password=os.environ.get("TEST_VALKEY_PASSWORD", "testpass123"),
        mode=Mode.CLUSTER_101,
        default_db=0,
    ),
}

# LAMB_REDIS_CONFIG is an alias for LAMB_VALKEY_CONFIG (for backward compatibility)
# Also add 'cache' key for @json_cached decorator compatibility
LAMB_REDIS_CONFIG = dict(LAMB_VALKEY_CONFIG)
LAMB_REDIS_CONFIG["cache"] = LAMB_VALKEY_CONFIG["a-cache"]

LAMB_KAFKA_CONFIG = {
    # Primary data topic
    "a-data": KafkaConfig(
        bootstrap_servers=os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:39092,localhost:39093").split(","),
        security_protocol="PLAINTEXT",
    ),
    # DMZ topic with auth
    "a-dmz": KafkaConfig(
        bootstrap_servers=os.environ.get("TEST_KAFKA_BOOTSTRAP_SERVERS", "localhost:39092,localhost:39093").split(","),
        security_protocol="SASL_SSL",
        sasl_mechanism="PLAIN",
        sasl_plain_username=os.environ.get("TEST_KAFKA_USERNAME", "test"),
        sasl_plain_password=os.environ.get("TEST_KAFKA_PASSWORD", "test"),
    ),
}

LAMB_S3_CONFIG = {
    # Test bucket (private)
    "test-bucket": S3BucketConfig(
        endpoint_url=os.environ.get("TEST_S3_ENDPOINT", "http://localhost:39000"),
        access_key=os.environ.get("TEST_S3_ACCESS_KEY", "minio"),
        secret_key=os.environ.get("TEST_S3_SECRET_KEY", "minio123"),
        region_name=os.environ.get("TEST_S3_REGION", "us-east-1"),
        bucket_name=os.environ.get("TEST_S3_BUCKET", "test-bucket"),
    ),
    # Private bucket
    "test-bucket-private": S3BucketConfig(
        endpoint_url=os.environ.get("TEST_S3_ENDPOINT", "http://localhost:39000"),
        access_key=os.environ.get("TEST_S3_ACCESS_KEY", "minio"),
        secret_key=os.environ.get("TEST_S3_SECRET_KEY", "minio123"),
        region_name=os.environ.get("TEST_S3_REGION", "us-east-1"),
        bucket_name=os.environ.get("TEST_S3_BUCKET_PRIVATE", "test-bucket-private"),
    ),
    # Public bucket (for testing public URL generation)
    "test-bucket-public": S3BucketConfig(
        endpoint_url=os.environ.get("TEST_S3_ENDPOINT", "http://localhost:39000"),
        access_key=os.environ.get("TEST_S3_ACCESS_KEY", "minio"),
        secret_key=os.environ.get("TEST_S3_SECRET_KEY", "minio123"),
        region_name=os.environ.get("TEST_S3_REGION", "us-east-1"),
        bucket_name=os.environ.get("TEST_S3_BUCKET_PUBLIC", "test-bucket-public"),
    ),
}

# Logging settings
LAMB_LOG_FORMAT_TIME_SEP = "T"
LAMB_LOG_FORMAT_TIME_SPEC = "auto"
LAMB_LOG_FORMAT_TIME_ZONE = None
LAMB_LOG_LINES_FORMAT = "DEFAULT"
LAMB_LOG_JSON_HIDE = []
LAMB_LOG_JSON_EXTRA_MASKING = ["pass", "password", "token", "accessToken"]
LAMB_LOG_LEVEL_SEVERITY = {
    "CRITICAL": 50,
    "ERROR": 40,
    "WARNING": 30,
    "INFO": 20,
    "DEBUG": 10,
    "NOTSET": 0,
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": RequestJsonFormatter,
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "loggers": {
        "django": {"handlers": ["console"], "propagate": True, "level": "WARNING"},
        "api": {"handlers": ["console"], "propagate": True, "level": "DEBUG"},
        "lamb": {"handlers": ["console"], "propagate": True, "level": "WARNING"},
        "py.warnings": {"handlers": ["console"], "propagate": True, "level": "WARNING"},
    },
}
