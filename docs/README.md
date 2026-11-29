# Lamb Framework Documentation

This directory contains the comprehensive documentation for the Lamb framework.

## Documentation Structure

- **[Core Components](core/)** - Fundamental building blocks of the framework
  - [Models](core/models.md) - Database models using SQLAlchemy
  - [Views](core/views.md) - REST API views with async support
  - [Middleware](core/middleware.md) - Request processing middleware
  - [Exceptions](core/exceptions.md) - Error handling and custom exceptions
  - [Logging](core/logging.md) - Structured logging configuration

- **[Services](services/)** - External service integrations
  - [Database](services/database.md) - Database configuration and connection management
  - [Redis](services/redis.md) - Redis/Valkey configuration for cache, broker, and sessions
  - [Kafka](services/kafka.md) - Apache Kafka integration for event streaming
  - [S3](services/s3.md) - AWS S3 and S3-compatible storage integration

- **[Utilities](utilities/)** - Helper functions and tools
  - [dpath](utilities/dpath.md) - Safe nested dictionary access
  - [Validators & Transformers](utilities/validators.md) - Data validation and transformation
  - [Collections](utilities/collections.md) - Filtering, sorting, and pagination

- **[Reference](reference/)** - Comprehensive reference materials
  - [Settings](reference/settings.md) - Complete list of framework settings
  - [Error Codes](reference/error-codes.md) - Error code reference with HTTP status mappings
  - [Glossary](reference/glossary.md) - Key terms and concepts

- **[Advanced Topics](advanced/)** - Specialized configurations and patterns
  - [Lifespan](advanced/lifespan.md) - Resource management pattern
  - [ASGI Runners](advanced/asgi-runners.md) - Server deployment options
  - [Celery](advanced/celery.md) - Task queue integration

## Contributing

To maintain consistency across documentation:

1. Follow the structure outlined in [template.md](template.md)
2. Use clear, concise language
3. Provide practical examples
4. Link to related documentation where appropriate
5. Keep settings references up to date

For major architectural changes, see the proposals in the `architecture/` directory.