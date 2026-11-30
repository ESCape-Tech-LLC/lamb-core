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

## 5. Design Patterns and Architecture Patterns

### 5.1 Dual-Mode Architecture

Components are designed to work in both synchronous and asynchronous contexts:
- Automatic detection of execution context via `iscoroutinefunction`
- Shared interfaces with mode-specific implementations
- Zero-cost switching between modes
- Context preservation across sync/async boundaries

### 5.2 Lazy Evaluation

Heavy computations and resource allocations are deferred until needed:
- Property decorators for computed attributes (`@lazy`)
- Connection pooling with just-in-time allocation
- Configuration loading on first access
- Cached computation results for expensive operations

### 5.3 Configuration Registry Pattern

Centralized configuration management:
- Settings-based configuration with sensible defaults
- Runtime-configurable components
- Environment-aware configuration loading
- Secure credential handling with masking

### 5.4 Service Locator Pattern

External service access through managed clients:
- Centralized connection management
- Context-aware client provisioning
- Graceful degradation and error handling
- Connection pooling and reuse strategies

### 5.5 Middleware Chain Pattern

Request/response processing pipeline:
- Ordered execution of processing stages
- Context preservation across middleware
- Short-circuit capabilities for early returns
- Error delegation and handling strategies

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

### 7.1 Connection Management

- Persistent connection pooling for databases and Redis
- Lazy connection establishment to minimize startup cost
- Automatic connection health checking and recovery
- Context-aware connection sharing

### 7.2 Memory Efficiency

- Object reuse through pooling patterns
- Lazy loading to defer memory allocation
- Circular reference prevention in long-running processes
- Efficient serialization with multiple engine support

### 7.3 Computational Optimization

- Cached computation results for expensive operations
- Batch processing capabilities for bulk operations
- Algorithmic optimizations in critical paths
- Just-in-time compilation where applicable

## 8. Extensibility Points

### 8.1 Middleware Chain

- Pluggable request/response processing stages
- Order-independent middleware design patterns
- Context preservation across middleware boundaries
- Custom error handling and recovery strategies

### 8.2 Serialization Pipeline

- Swappable JSON encoders with performance characteristics
- Custom type serialization registration
- Response formatting hooks
- Compression and optimization strategies

### 8.3 Database Abstraction

- Multiple database backend support
- Custom dialect implementations
- Session customization hooks
- Query optimization and caching strategies

### 8.4 Service Integration

- Adapter patterns for new external services
- Authentication mechanism extensions
- Retry and circuit breaker customization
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

## 11. Agent-Specific Guidance

### 11.1 Architect Agents (`@architect`)

Focus on structural relationships:
- Module dependencies and coupling points
- Interface contracts between components
- Extension points and customization mechanisms
- Performance and scalability implications

### 11.2 Test Engineers (`@test-engineer`)

Understand testing boundaries with deep implementation analysis:
- Read and integrate TESTING.md guidelines before test creation
- Analyze implementation logic to understand expected vs actual behavior
- Unit test isolation strategies with realistic test data
- Integration test service mocking with proper fixture setup
- Characterization test requirements for refactoring with edge case coverage
- Performance and load testing approaches with diagnostic focus
- Treat tests as specifications of behavior, not just validation tools
- Ensure failing tests provide actionable diagnostic information

### 11.3 Python Developers (`@python-dev`)

Identify core implementation details:
- Performance-critical code paths
- Concurrency and thread safety concerns
- Memory management patterns
- Error handling and recovery strategies

### 11.4 Breaking Change Guards (`@breaking-guard`)

Monitor API stability:
- Public interface boundaries
- Backward compatibility commitments
- Extension point contracts
- Migration path requirements

## 12. Conclusion

Lamb's architecture balances the power of Django with modern async capabilities while maintaining clean separation of concerns. Its modular design enables agents to work on isolated components while preserving system integrity through well-defined interfaces and contracts.

The framework's dual-mode architecture, lazy evaluation patterns, and service locator implementations provide a solid foundation for building scalable, maintainable REST APIs while maintaining the familiarity of Django's ecosystem.