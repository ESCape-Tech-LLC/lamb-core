# Contributing to Lamb

First off, thank you for considering contributing to Lamb! This document provides guidelines to help you contribute effectively while maintaining our development standards and practices.

## Setup

```bash
# Clone repository
git clone https://github.com/ESCape-Tech-LLC/lamb-core.git
cd lamb-core

# Install dependencies
uv sync --all-extras
```

## Development Workflow

### 1. Create Branch

Follow the naming convention for different types of changes:
- `feature/your-feature-name` for new features
- `fix/issue-description` for bug fixes
- `docs/update-description` for documentation updates
- `refactor/component-name` for refactoring work

```bash
git checkout -b feature/your-feature-name
```

### 2. Make Changes

#### Code Style Guidelines
- Follow existing code style throughout the project
- Use type hints for all function signatures
- Write docstrings for public APIs using the project's documentation template
- Maintain consistency with surrounding code

#### Testing Requirements
- Add comprehensive tests for new features
- Update existing tests when modifying functionality
- Ensure all tests pass before submitting changes

#### Documentation Updates
- Update or create documentation for all public APIs
- Follow the documentation template in `docs/template.md`
- Include practical examples for complex features

### 3. Run Tests

```bash
# All tests
uv run pytest -q --tb=short

# Unit tests only
uv run pytest -m unit

# Integration tests (requires Docker)
uv run pytest -m integration
```

Before running integration tests, ensure Docker services are running:
```bash
# Start required services (run in project root)
docker-compose up -d postgres valkey minio kafka

# Verify services are healthy
docker-compose ps
```

### 4. Code Quality

We use Ruff for linting and code formatting. All code must pass quality checks before submission.

```bash
# Check for issues
uv run ruff check .

# Format code
uv run ruff format .

# Auto-fix common issues and format
uv run ruff check --fix . && uv run ruff format .
```

### 5. Update CHANGELOG

For user-facing changes, update the `CHANGELOG.md` file in the `## [Unreleased]` section using these categories:
- **Breaking Changes** - For incompatible API changes
- **Features** - For new functionality
- **Bug Fixes** - For bug corrections
- **Refactoring** - For code improvements without functional changes
- **Deprecations** - For soon-to-be-removed features
- **Documentation** - For documentation improvements
- **Dependencies** - For dependency updates
- **Chores** - For maintenance tasks
- **Tools** - For tooling improvements

Format: `- type: `module` - description`

Example entries:
```md
- Feature: `lamb.rest.views` - Added support for bulk operations
- Bug Fix: `lamb.db.session` - Fixed connection leak in long-running transactions
- Breaking Change: `lamb.middleware.auth` - Removed deprecated `get_user` method
```

### 6. Commit

We follow conventional commits specification for our commit messages.

```bash
git add .
git commit -m "feat: description"
```

**Commit message format:**
- `feat:` — New feature
- `fix:` — Bug fix
- `docs:` — Documentation
- `style:` — Formatting (white-space, semi-colons, etc)
- `refactor:` — Refactoring
- `test:` — Tests
- `chore:` — Maintenance
- `perf:` — Performance improvement
- `ci:` — CI related changes
- `build:` — Build system changes

Structure your commit message as:
```
type(scope): brief description

Detailed explanation (optional)
```

Example:
```
feat(rest): add bulk operation support

Added support for bulk POST operations in RestView with automatic
transaction management and partial failure handling.
```

### 7. Push & PR

```bash
git push origin feature/your-feature-name
```

Then create a Pull Request on GitHub.

#### Pull Request Guidelines

1. **Title**: Use conventional commit format
2. **Description**: Explain what changed and why
3. **Link Issues**: Reference related issues with `#123`
4. **Breaking Changes**: Clearly mark any breaking changes
5. **Testing**: Note what testing was performed

## PR Checklist

- [ ] All tests pass (unit and integration)
- [ ] Code is properly formatted
- [ ] No linting errors
- [ ] Documentation updated for public APIs
- [ ] CHANGELOG updated for user-facing changes
- [ ] Breaking changes clearly documented
- [ ] Branch is up to date with main

## Code Review Process

All submissions require code review. Our process:

1. **Automated Checks**: CI runs all tests and quality checks
2. **Peer Review**: At least one team member reviews
3. **Documentation**: Technical writer reviews documentation changes
4. **Security**: Breaking guard verifies API compatibility
5. **Merge**: Author merges after approval

Reviewers focus on:
- Code correctness and efficiency
- API design and consistency
- Test coverage and quality
- Documentation completeness
- Security implications

## Questions

Open an issue on GitHub or contact maintainers directly.
