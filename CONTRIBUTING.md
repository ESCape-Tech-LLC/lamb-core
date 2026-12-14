# Contributing to Lamb

First off, thank you for considering contributing to Lamb! This document provides guidelines to help you contribute effectively while maintaining our development standards and practices.

**For AI Agents:** This project uses OpenCode agents with specialized roles. See the [AI Agent Assistance](#ai-agent-assistance-optional) section below and the global rule grid in `AGENTS.md`.

## Setup

**Python Version:** Ensure your Python version matches `.python-version` in the repository root. This file must match `requires-python` in `pyproject.toml`. Do not modify `.python-version` without explicit user confirmation.

```bash
# Clone repository
git clone https://github.com/ESCape-Tech-LLC/lamb-core.git
cd lamb-core

# Install Python version from .python-version
uv python install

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
- **Integration tests:** Use real Docker services (PostgreSQL, Valkey, MinIO, Kafka) — not mocks (`TEST-003`)
- **Test philosophy:** See [tests/TESTING.md](tests/TESTING.md) for detailed guidelines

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

Before running integration tests, ensure Docker services are running. The test environment is managed exclusively through the canonical scripts (`DEV-101`/`TEST-101` — no ad-hoc docker compose mutations):

```bash
# Start the test environment (clean init: containers, volumes, Valkey cluster, MinIO buckets, Kafka topics)
./scripts/start-test-env.sh

# Verify services are healthy before integration tests (DEV-102/TEST-102)
./scripts/wait-for-healthy.sh postgres 120

# Stop the environment when done
./scripts/stop-test-env.sh
```

**Test Philosophy:** Integration tests MUST use real Docker services (PostgreSQL, Valkey, MinIO, Kafka) — not mocks (`TEST-003`). See [tests/TESTING.md](tests/TESTING.md) for detailed guidelines.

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

**For AI Agents:** Use the `@lamb-changelog-collect` skill for git-based CHANGELOG updates. This skill merges git commits, code diffs, and existing content automatically.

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

**For AI Agents:** Agents follow `🔴 LMB-01M001`, `🔴 LMB-01M002`, `🔴 LMB-01M003`, `🔴 LMB-01M004`:
- No `git commit`, `push`, `add`, or any VCS mutation
- Git read-only: `status`, `diff`, `log` only
- Leave files unstaged for manual review/commit in PyCharm
- Provide suggested commit message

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

## Rust (PyO3) Development

For performance-critical code, modules may be ported to Rust using PyO3 and maturin:

```bash
# Build and install Rust extensions in development mode
uv run maturin develop

# Run Rust tests, then Python tests
cargo test && uv run pytest -q --tb=short
```

**Rules:**
- `🔴 DEV-004`: Never port a module to Rust without characterization tests in `pytest` first
- `🔴 DEV-201`: Never use `.unwrap()` or `.expect()` on user-derived input in Rust extensions


## AI Agent Assistance (Optional)

This project provides specialized agent roles for developers using OpenCode. These roles help maintain consistency and quality when using AI-assisted development:

- **Architect** — System design and architectural analysis
- **Developer** — Core implementation and refactoring
- **Test Engineer** — Test planning and implementation
- **Breaking Guard** — Compatibility verification
- **Technical Writer** — Documentation updates
- **Agents Maintainer** — Agent configuration and rule system maintenance

These roles are **optional** and designed for OpenCode users. Developers using other AI assistants or working manually should follow the same principles:
- Separate concerns (architecture, implementation, testing, documentation)
- Verify backward compatibility for public API changes
- Update documentation for all public interfaces
- Ensure comprehensive test coverage

For OpenCode-specific configuration, see `AGENTS.md` and `.opencode/agents/`.

## Questions

Open an issue on GitHub or contact maintainers directly.