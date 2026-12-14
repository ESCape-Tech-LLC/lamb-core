# Glossary

Key terms and concepts used in the Lamb framework.

## Core Concepts

### AppBase
Custom SQLAlchemy declarative base class that combines mixins (TimeMarksMixinTZ, ResponseEncodableMixin) for all application models.

### DeclarativeBase
SQLAlchemy 2.0 declarative base class used as foundation for model definitions.

### TimeMarksMixinTZ
Mixin that adds automatic `time_created` and `time_updated` timestamp columns with timezone support to models.

### xray
Distributed tracing identifier used to track requests across services. Generated automatically for each incoming request and included in log messages.

### xline
Distributed tracing line number within an xray trace. Used to maintain ordering of operations within a single trace.

### LambRequest
Extended Django request object with additional Lamb framework features. Provides access to database sessions, device information, and other framework utilities.

### RestView
Base class for REST API views in Lamb. Provides async support, automatic JSON serialization, and integration with Lamb middleware.

### lamb_db_session
Database session attached to each request. Provides access to SQLAlchemy sessions for database operations.

## Middleware

### LambGRequestMiddleware
Middleware that provides global request access via context variable. Allows access to the current request from anywhere in the application.

### LambExecutionTimeMiddleware
Middleware that collects execution time metrics for requests. Can track timing information for different parts of request processing.

### LambDeviceInfoMiddleware
Middleware that parses device information from HTTP headers. Extracts platform, OS version, locale, and other device details.

### LambXRayMiddleware
Middleware that manages distributed tracing identifiers (xray and xline). Generates and propagates trace identifiers for request tracking.

### LambSQLAlchemyMiddleware
Middleware that injects database sessions into requests. Manages SQLAlchemy session lifecycle for each request.

### LambRestApiJsonMiddleware
Middleware that automatically serializes response objects to JSON. Handles conversion of Python objects to JSON responses.

## Services

### LAMB_REDIS_CONFIG
Settings dictionary containing named Redis/Valkey configurations. Each key identifies a connection profile with mode (GENERIC, SENTINEL, CLUSTER_101).

### LAMB_KAFKA_CONFIG
Settings dictionary containing named Kafka configurations. Each configuration includes bootstrap servers, security protocol, and SASL credentials.

### LAMB_S3_CONFIG
Settings dictionary containing named S3 bucket configurations. Each configuration includes bucket name, credentials, endpoint URL, and optional signature host.

### RedisConfig
Configuration class for Redis connections. Supports standalone, Sentinel, and Cluster modes with various authentication options.

### KafkaConfig
Configuration class for Kafka connections. Supports multiple security protocols and SASL authentication mechanisms.

### S3BucketConfig
Configuration class for S3-compatible storage. Supports AWS S3, MinIO, and other S3-compatible services.

## Utilities

### dpath_value
Utility function for safe nested dictionary access with type conversion, validation, and transformation.

### response_filtered
Utility function for applying filters to SQLAlchemy queries based on request parameters.

### response_sorted
Utility function for applying sorting to SQLAlchemy queries based on request parameters.

### a_response_paginated
Async utility function for paginating SQLAlchemy query results with offset/limit support.

## Patterns

### Lifespan Manager
Pattern for managing shared resources (S3 clients, aiohttp sessions, etc.) across the application lifecycle using ASGI lifespan events.

### Device Info
Structured information about the client device extracted from HTTP headers, including platform, OS version, locale, and app details.

### FastStream Dialect
Configuration option (`ESI_B_FASTSTREAM_DIALECT`) that selects Kafka engine: `confluent` (librdkafka, production) or `aiokafka` (pure Python, development).

### ResponseEncodableMixin
Mixin that implements `ResponseConformProtocol` for automatic JSON serialization of model instances.

### ResponseConformProtocol
Protocol that defines `response_attributes()` and `response_encode()` methods for JSON serialization.