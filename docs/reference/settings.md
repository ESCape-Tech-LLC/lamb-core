# Settings Reference

All Lamb settings are configured in your Django `settings.py`.

## Application Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_APP_NAME` | Application name for internal tracking | `None` | `"myapp"` |
| `LAMB_RESPONSE_JSON_ENGINE` | Custom JSON engine (reserved for future use) | `None` | - |
| `LAMB_RESPONSE_JSON_INDENT` | JSON indentation (None = compact, 2 = pretty-printed) | `None` | `2` |
| `LAMB_RESPONSE_DATE_FORMAT` | Date serialization format | `"%Y-%m-%d"` | `"%Y-%m-%d"` |
| `LAMB_RESPONSE_APPLY_TO_APPS` | List of Django app names where JSON middleware applies. `"*"` = all apps | `["*"]` | `["api", "web"]` |
| `LAMB_RESPONSE_ENCODER` | Custom JSON encoder class path | `"lamb.json.encoder.JsonEncoder"` | `"myapp.encoders.CustomEncoder"` |
| `LAMB_RESPONSE_EXCEPTION_SERIALIZER` | Custom exception serializer function path | `None` | `"myapp.serializers.error_serializer"` |
| `LAMB_RESPONSE_DATETIME_TRANSFORMER` | Function path for datetime transformation before JSON encoding | `"lamb.utils.transformers.transform_datetime_seconds_int"` | `"myapp.transformers.custom_dt_transformer"` |

## Device Information Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_DEVICE_INFO_HEADER_FAMILY` | HTTP header name for device family | `"HTTP_X_LAMB_DEVICE_FAMILY"` | `"HTTP_X_MYAPP_DEVICE_FAMILY"` |
| `LAMB_DEVICE_INFO_HEADER_PLATFORM` | HTTP header name for device platform | `"HTTP_X_LAMB_DEVICE_PLATFORM"` | `"HTTP_X_MYAPP_PLATFORM"` |
| `LAMB_DEVICE_INFO_HEADER_OS_VERSION` | HTTP header name for OS version | `"HTTP_X_LAMB_DEVICE_OS_VERSION"` | `"HTTP_X_MYAPP_OS_VERSION"` |
| `LAMB_DEVICE_INFO_HEADER_LOCALE` | HTTP header name for device locale | `"HTTP_X_LAMB_DEVICE_LOCALE"` | `"HTTP_X_MYAPP_LOCALE"` |
| `LAMB_DEVICE_INFO_HEADER_APP_VERSION` | HTTP header name for app version | `"HTTP_X_LAMB_APP_VERSION"` | `"HTTP_X_MYAPP_VERSION"` |
| `LAMB_DEVICE_INFO_HEADER_APP_BUILD` | HTTP header name for app build | `"HTTP_X_LAMB_APP_BUILD"` | `"HTTP_X_MYAPP_BUILD"` |
| `LAMB_DEVICE_INFO_HEADER_APP_ID` | HTTP header name for app ID | `"HTTP_X_LAMB_APP_ID"` | `"HTTP_X_MYAPP_ID"` |
| `LAMB_DEVICE_INFO_LOCALE_VALID_SEPS` | Valid separators for locale values (e.g., `en_US` or `en-US`) | `("_", "-")` | `("_", "-")` |
| `LAMB_DEVICE_DEFAULT_LOCALE` | Default locale when not provided | `"en_US"` | `"en_GB"` |
| `LAMB_DEVICE_INFO_CLASS` | Class path for device info object | `"lamb.types.device_info_type.DeviceInfo"` | `"myapp.types.MyDeviceInfo"` |
| `LAMB_DEVICE_INFO_COLLECT_IP` | Enable/disable IP collection | `True` | `False` |
| `LAMB_DEVICE_INFO_COLLECT_GEO` | Enable/disable GeoIP collection | `True` | `False` |

## GeoIP Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_GEOIP2_DB_CITY` | Path to MaxMind GeoIP2 city database file | `None` | `"/var/lib/GeoIP/GeoLite2-City.mmdb"` |
| `LAMB_GEOIP2_DB_COUNTRY` | Path to MaxMind GeoIP2 country database file | `None` | `"/var/lib/GeoIP/GeoLite2-Country.mmdb"` |
| `LAMB_GEOIP2_DB_ASN` | Path to MaxMind GeoIP2 ASN database file | `None` | `"/var/lib/GeoIP/GeoLite2-ASN.mmdb"` |

## Request Processing Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_REQUEST_MULTIPART_PAYLOAD_KEY` | Key name for multipart form payload | `"payload"` | `"data"` |

## Pagination Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_PAGINATION_LIMIT_DEFAULT` | Default items per page | `100` | `50` |
| `LAMB_PAGINATION_LIMIT_MAX` | Maximum allowed items per page | `5000` | `1000` |
| `LAMB_PAGINATION_KEY_OFFSET` | Query parameter name for offset | `"offset"` | `"page_offset"` |
| `LAMB_PAGINATION_KEY_LIMIT` | Query parameter name for limit | `"limit"` | `"page_size"` |
| `LAMB_PAGINATION_KEY_ITEMS` | Response field name for items | `"items"` | `"results"` |
| `LAMB_PAGINATION_KEY_ITEMS_EXTENDED` | Response field name for extended items | `"items_extended"` | `"results_extended"` |
| `LAMB_PAGINATION_KEY_TOTAL` | Response field name for total count | `"total_count"` | `"total"` |
| `LAMB_PAGINATION_KEY_OMIT_TOTAL` | Query parameter name to omit total | `"total_omit"` | `"skip_total"` |
| `LAMB_SORTING_KEY` | Query parameter name for sorting | `"sorting"` | `"sort"` |

## Image Processing Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_IMAGE_UPLOAD_QUALITY` | JPEG quality for image uploads (1-100) | `87` | `90` |
| `LAMB_IMAGE_UPLOAD_ENGINE` | Image upload backend class path | `"lamb.service.image.ImageUploadServiceDisk"` | `"myapp.services.S3ImageUploadService"` |

## AWS/S3 Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_AWS_ACCESS_KEY` | AWS access key | `None` | `"AKIA..."` |
| `LAMB_AWS_SECRET_KEY` | AWS secret key | `None` | `"wJal..."` |
| `LAMB_AWS_BUCKET_NAME` | AWS S3 bucket name | `None` | `"myapp-media"` |
| `LAMB_AWS_REGION_NAME` | AWS region name | `None` | `"us-east-1"` |
| `LAMB_AWS_BUCKET_URL` | AWS bucket URL | `None` | `"https://myapp-media.s3.amazonaws.com"` |
| `LAMB_AWS_ENDPOINT_URL` | AWS endpoint URL | `None` | `"https://s3.us-east-1.amazonaws.com"` |

## Execution Time Tracking Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_EXECUTION_TIME_COLLECT_MARKERS` | Collect execution time markers | `False` | `True` |
| `LAMB_EXECUTION_TIME_LOG_TOTAL_LEVEL` | Log level for total execution time | `logging.INFO` | `logging.DEBUG` |
| `LAMB_EXECUTION_TIME_LOG_MARKERS_LEVEL` | Log level for markers | `None` | `logging.DEBUG` |
| `LAMB_EXECUTION_TIME_STORE_RATES` | Rate limits for storage | `{}` | `{"default": 0.1}` |
| `LAMB_EXECUTION_TIME_STORE` | Enable execution time tracking | `True` | `False` |
| `LAMB_EXECUTION_TIME_SKIP_METHODS` | HTTP methods to skip tracking | `"OPTIONS"` | `"OPTIONS,HEAD"` |
| `LAMB_EXECUTION_TIME_SKIP_URLS` | URL patterns to skip tracking | `[]` | `["/health", "/metrics"]` |
| `LAMB_EXECUTION_TIME_TIMESCALE` | Store metrics in TimescaleDB | `False` | `True` |
| `LAMB_EXECUTION_TIME_TIMESCALE_CHUNK_INTERVAL` | TimescaleDB chunk interval | `"7 days"` | `"1 day"` |
| `LAMB_EXECUTION_TIME_TIMESCALE_RETENTION_INTERVAL` | Data retention interval | `"180 days"` | `"30 days"` |
| `LAMB_EXECUTION_TIME_TIMESCALE_COMPRESS_AFTER` | Compression interval | `"60 days"` | `"30 days"` |

## Utility Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_DPATH_DICT_ENGINE` | Engine for nested dict access | `"dpath"` | `"dpath"` |

## Logging Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_LOG_LINES_FORMAT` | Log line format | `"DEFAULT"` | `"JSON"` |
| `LAMB_LOG_FORMAT_TIME_SPEC` | Time specification format | `"auto"` | `"iso"` |
| `LAMB_LOG_FORMAT_TIME_SEP` | Time separator | `"T"` | `" "` |
| `LAMB_LOG_FORMAT_TIME_ZONE` | Timezone for logs | `None` | `"UTC"` |
| `LAMB_LOG_JSON_ENABLE` | Enable JSON log format | `False` | `True` |
| `LAMB_LOG_JSON_HIDE` | Fields to hide in JSON logs | `[]` | `["password", "token"]` |
| `LAMB_LOG_JSON_EXTRA_MASKING` | Field names to mask in JSON logs | `["pass", "password", "token", "accessToken"]` | `["secret", "key"]` |
| `LAMB_LOG_HEADER_XRAY` | Header name for distributed tracing ID | `"HTTP_X_LAMB_XRAY"` | `"HTTP_X_TRACE_ID"` |
| `LAMB_LOG_HEADER_XLINE` | Header name for distributed tracing line | `"HTTP_X_LAMB_XLINE"` | `"HTTP_X_TRACE_LINE"` |
| `LAMB_LOG_SQL_VERBOSE` | Enable verbose SQL query logging | `False` | `True` |
| `LAMB_LOG_SQL_VERBOSE_THRESHOLD` | Threshold for verbose SQL logging | `None` | `0.1` |
| `LAMB_LOG_LEVEL_SEVERITY` | Log level to severity mapping | `{logging.DEBUG: 7, logging.INFO: 6, logging.WARNING: 4, logging.ERROR: 3, logging.CRITICAL: 2}` | Custom mapping |
| `LAMB_LOG_XHEADERS_NAMESPACE` | UUID namespace for X-Headers | `uuid.NAMESPACE_OID` | Custom UUID namespace |

## Database Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `DB_PORT` | Default database port | `None` | `5432` |
| `DB_SESSION_OPTS` | Session options | `None` | `{"expire_on_commit": False}` |
| `LAMB_DB_CONTEXT_POOLED_METRICS` | Enable connection pool metrics | `False` | `True` |
| `LAMB_DB_CONTEXT_POOLED_SETTINGS` | Enable pooled settings | `False` | `True` |

## External Service Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_REDIS_URL` | Default Redis URL for simple configurations | `"redis://localhost:6379/0"` | `"redis://redis:6379/0"` |
| `LAMB_BROKER_URL` | Celery broker URL | `"amqp://guest:guest@localhost:5672//"` | `"redis://redis:6379/1"` |
| `LAMB_BROKER_RESULT_URL` | Celery result backend URL | `"redis://localhost:6379/1"` | `"redis://redis:6379/2"` |
| `LAMB_CARD_TYPE_PARSER` | Card type parser for acquiring | `"lamb.acquiring.rbs._default_card_type_parser"` | `"myapp.parsers.card_type_parser"` |

## Development Settings

| Setting Name | Purpose | Default Value | Example Usage |
|--------------|---------|---------------|---------------|
| `LAMB_ADD_CORS_ENABLED` | Enable CORS headers for local testing | `False` | `True` |
| `LAMB_ADD_CORS_ORIGIN` | CORS origin for local testing | `"*"` | `"http://localhost:3000"` |
| `LAMB_ADD_CORS_METHODS` | CORS methods for local testing | `"GET,POST,OPTIONS,DELETE,PATCH,COPY"` | `"GET,POST,PUT,DELETE"` |
| `LAMB_ADD_CORS_CREDENTIALS` | CORS credentials for local testing | `"true"` | `"false"` |
| `LAMB_ADD_CORS_HEADERS` | CORS headers for local testing | Long list of headers | Custom header list |

