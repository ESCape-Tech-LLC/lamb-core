# Lamb Framework Architecture Overview

## 1. Introduction

Lamb is an async-first web framework built on top of Django, designed specifically for building high-performance REST APIs. Unlike traditional Django applications, Lamb emphasizes asynchronous operations, clean separation of concerns, and seamless integration with external services.

This document serves as a foundational reference for AI agents working on the Lamb framework, providing a structural map of the codebase and relationships between components.

## 2. Core Architecture Principles

### 2.1 Async-First Design
All framework components are designed to work efficiently in both synchronous and asynchronous contexts, with automatic mode detection and zero-cost switching between modes.

### 2.2 Modular Architecture
The framework is organized into loosely coupled modules, each responsible for a specific aspect of web application development.

### 2.3 Convention Over Configuration
Sensible defaults and established patterns reduce boilerplate code while maintaining flexibility for customization.

### 2.4 Dual-Mode Compatibility
Components automatically detect and adapt to sync/async execution contexts without requiring explicit configuration.

## 3. Framework Structure

```
lamb/
├── __init__.py              # Framework version and initialization
├── exc.py                   # Exception hierarchy
├── settings.py              # Default framework settings
├── rest/                    # REST-focused views and decorators
├── middleware/              # Custom middleware implementations
├── db/                      # Database session management
├── json/                    # JSON serialization and response handling
├── service/                 # External service integrations
│   ├── aws/                 # Amazon Web Services (S3, etc.)
│   ├── redis/               # Redis integration
│   └── kafka/               # Kafka messaging
├── utils/                   # Utility functions and helpers
├── types/                   # Type definitions and extensions
├── contrib/                 # Optional contributed modules
├── ext/                     # External library wrappers
├── log/                     # Logging utilities
├── execution_time/          # Performance monitoring
└── management/              # Django management commands
```

## 4. Core Modules

### 4.1 REST Layer (`lamb.rest`)

Provides high-level abstractions for building REST APIs:
- `RestView` base class for implementing REST endpoints with automatic HTTP method dispatching
- Decorators for HTTP method restriction and validation (`@a_rest_allowed_http_methods`)
- Request body parsing and validation utilities
- Response processing and formatting

**Key Features:**
- Automatic sync/async method detection
- Built-in request body parsing with content-type awareness
- Database session injection via `self.db_session`
- Device information access via `self.request.lamb_device_info`

### 4.2 Middleware System (`lamb.middleware`)

Implements a dual-mode middleware system supporting both sync and async operations:
- `LambMiddlewareMixin`: Base class with automatic mode detection and context switching
- `LambRestApiJsonMiddleware`: JSON serialization and error handling for API responses
- Specialized middleware for CORS, database sessions, device detection, execution time tracking

**Design Patterns:**
- Middleware chain with before/after request hooks
- Automatic adaptation to sync/async context
- Error handling delegation to `process_exception` method

### 4.3 Database Abstraction (`lamb.db`)

Manages database connectivity and session lifecycle with SQLAlchemy integration:
- Session factory with support for sync/async operations
- Connection pooling and engine management
- Configuration system for multiple database backends
- Declarative base classes for ORM models

**Key Components:**
- `lamb_db_session_maker`: Factory for creating database sessions
- Configuration registry for multiple database connections
- Engine management with pooling strategies
- Session lifecycle management in request context

### 4.4 JSON Processing (`lamb.json`)

Handles response serialization and encoding with performance optimization:
- `JsonResponse`: Django-compatible JSON response class with multiple engine support
- Configurable encoder selection (ujson, orjson, stdlib json)
- Integration with framework-wide serialization settings
- Response compression and optimization

### 4.5 External Services (`lamb.service`)

Provides consistent interfaces to external systems with async/sync support:

#### AWS Services (`lamb.service.aws`)
- `S3Engine`: Synchronous S3 operations with path normalization
- `AsyncS3Engine`: Asynchronous S3 operations with context manager support
- Configuration management for multiple S3 buckets
- URL generation and presigned URL support

#### Redis Integration (`lamb.service.redis`)
- Connection pooling for sync/async Redis clients
- Configuration registry for multiple Redis instances
- Caching utilities with TTL management
- Throttling and rate limiting implementations

#### Kafka Messaging (`lamb.service.kafka`)
- Producer/consumer abstractions
- Secure configuration handling
- Message serialization and deserialization

### 4.6 Utilities (`lamb.utils`)

Foundational utilities used throughout the framework:
- `dpath`: Dictionary path extraction with multiple backend support
- `core`: Essential helpers like lazy evaluation, import utilities, request processing
- `filters`: Data transformation and validation functions
- `transformers`: Structured data conversion routines
- `validators`: Input validation and sanitization
- Pagination and response filtering utilities

### 4.7 Type System (`lamb.types`)

Enhanced type definitions and extensions:
- Custom field types for database models
- Dataclass implementations for structured data
- Annotation helpers for type checking
- Device information and image type definitions

### 4.8 Extensions (`lamb.ext`)

Wrappers and integrations for third-party libraries:
- `openpyxl_utils`: Excel processing utilities
- `geoip`: Geographic IP lookup
- `lxml`: XML processing helpers

## 5. Design Patterns

**Dual-Mode Architecture:** Components detect execution context via `iscoroutinefunction` and adapt automatically with shared interfaces.

**Lazy Evaluation:** Heavy computations deferred via `@lazy` property decorators, connection pooling with just-in-time allocation, cached results.

**Configuration Registry:** Centralized settings-based configuration with runtime customization, environment-aware loading, secure credential masking.

**Service Locator:** Managed external service clients with centralized connection management, context-aware provisioning, graceful degradation.

**Middleware Chain:** Ordered request/response processing with context preservation, short-circuit capabilities, error delegation strategies.

## 6. Integration Architecture

### 6.1 Django Integration

Lamb extends Django without replacing it:
- Uses Django's URL routing and middleware system
- Leverages Django's settings and configuration
- Integrates with Django's ORM through SQLAlchemy bridge
- Maintains compatibility with Django management commands

### 6.2 ASGI Compliance

Full compatibility with ASGI specification:
- Native async support for request handling
- WebSocket and HTTP/2 readiness
- Standard middleware interface compliance
- Contextvar support for request-scoped data

### 6.3 External Service Contracts

Consistent patterns for service integration:
- Context manager protocols for resource management
- Unified error handling and retry logic
- Configuration-driven service instantiation
- Connection pooling and lifecycle management

## 7. Performance Characteristics

- **Connection Management:** Persistent pooling for databases/Redis, lazy establishment, automatic health checking, context-aware sharing
- **Memory Efficiency:** Object reuse through pooling, lazy loading, circular reference prevention, efficient serialization
- **Computational Optimization:** Cached results, batch processing, algorithmic optimizations in critical paths

## 8. Extensibility Points

### 8.1 Middleware Chain
- Pluggable request/response processing stages
- Order-independent middleware design patterns
- Context preservation across middleware boundaries

### 8.2 Serialization Pipeline
- Swappable JSON encoders with performance characteristics
- Custom type serialization registration
- Response formatting hooks

### 8.3 Database Abstraction
- Multiple database backend support
- Custom dialect implementations
- Session customization hooks

### 8.4 Service Integration
- Adapter patterns for new external services
- Authentication mechanism extensions
- Monitoring and observability integration points

## 9. Security Model

### 9.1 Input Validation
- Centralized validation utilities in `lamb.utils`
- Type-safe data transformation pipelines
- Sanitization at trust boundaries
- SQL injection and XSS prevention

### 9.2 Configuration Security
- Credential masking in logs and debug output
- Secure configuration loading from environment
- Separation of secrets from code
- Encryption at rest for sensitive data

### 9.3 Error Information Control
- User-facing error messages without system details
- Structured error logging for diagnostics
- Exception wrapping to prevent information leakage
- Audit trails for security-relevant operations

## 10. Monitoring and Observability

### 10.1 Performance Tracking
- Built-in execution time measurement middleware
- Granular timing of framework operations
- Custom metric collection points
- Distributed tracing support

### 10.2 Structured Logging
- Consistent log format across components
- Contextual information enrichment
- Log level management for production deployment
- Security event logging and alerting

### 10.3 Health Checking
- Service availability verification
- Dependency health status reporting
- Graceful degradation strategies
- Self-healing and auto-recovery mechanisms

## 11. Conclusion

Lamb's architecture balances the power of Django with modern async capabilities while maintaining clean separation of concerns. Its modular design enables agents to work on isolated components while preserving system integrity through well-defined interfaces and contracts.

The framework's dual-mode architecture, lazy evaluation patterns, and service locator implementations provide a solid foundation for building scalable, maintainable REST APIs while maintaining the familiarity of Django's ecosystem.
