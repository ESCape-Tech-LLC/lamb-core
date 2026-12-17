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

## Release Process (Temporary — Manual)

> ⚠️ **Temporary instruction** describing the current manual release flow.
> No GitHub Actions or other automation is involved — every step below is
> performed by hand by a maintainer. Do not run these commands from AI agents
> (`🔴 LMB-01M001`, `🔴 LMB-01M002`).

### Preconditions

1. Working tree is clean; `master` is up to date with `origin`.
2. All changes intended for the release are merged into `master`
   (feature branches / `dev`).
3. The `## [Unreleased]` section of `CHANGELOG.md` is filled in for this
   release (use the `@lamb-changelog-collect` skill in finalize mode — see
   [Update CHANGELOG](#5-update-changelog)).
4. Version sources agree before the bump: `VERSION`, `lamb/__init__.py`,
   `pyproject.toml` `[project].version`, and `[tool.bumpversion].current_version`
   all hold the same value.

> **Known issue:** `bump.sh` / `bump-my-version` updates only `VERSION` and
> `lamb/__init__.py` (see `[tool.bumpversion].files` in `pyproject.toml`);
> `[project].version` in `pyproject.toml` is **not** updated automatically.
> Step 3 below covers the manual fix.

### Steps

1. **Checkout and update `master`.** `bump.sh` commits directly but no longer
   pushes, so the manual push in step 3 must happen on an up-to-date `master`
   with push access.
2. **Run the bump:** `./bump.sh patch|minor|major`. The script:
   - renames `## [Unreleased]` → `## [X.Y.Z] - <date>` in `CHANGELOG.md`
     (it does NOT create a new Unreleased section);
   - commits the changelog (`docs: prepare changelog for vX.Y.Z`);
   - bumps `VERSION` and `lamb/__init__.py`, creates the bump commit and the
     `vX.Y.Z` tag;
   - does not push — push is manual (step 3).
3. **Manual follow-up on `master`:**
   - set `[project].version` in `pyproject.toml` to the new version (the
     script does not touch it); commit as
     `fix: sync pyproject version for vX.Y.Z`;
   - push manually: `git push && git push --tags`.
4. **Verify the release state:** the `vX.Y.Z` tag exists and points at the bump
   commit; `VERSION`, `lamb/__init__.py`, and `pyproject.toml` agree.
5. **Distribution:** the library is consumed directly from the git URL at tag
   `vX.Y.Z`; there is no package-registry publish step.
6. **Reverse-merge `master` → `dev`** (keeps `dev` as the long-lived
   integration branch):
   - merge `master` into `dev`; expect a conflict at the top of
     `CHANGELOG.md` (master no longer carries any Unreleased section);
   - resolution recipe: keep `dev`'s `## [Unreleased]` entries (they are not
     released yet), keep `master`'s `## [X.Y.Z] - <date>` section below them.
     Resulting order: `# Changelog` → `## [Unreleased]` (dev entries) →
     `## [X.Y.Z] - <date>` → older sections;
   - `dev` continues accumulating changes under its own Unreleased section.

> **Note (next release cycle):** after the first release, `master` carries no
> `## [Unreleased]` section. Restoring it requires merging `dev` → `master`,
> which will conflict at the top of `CHANGELOG.md` as well; the resolution is
> symmetric: keep `master`'s released `## [X.Y.Z] - <date>` section and
> `dev`'s `## [Unreleased]` entries above it. The `## [Unreleased]` section
> MUST exist on `master` before running `bump.sh` (Precondition #3) —
> otherwise the script's changelog step produces no changes.

### End-to-end example

```bash
# 0. Preconditions: clean tree, master up to date, Unreleased filled in
git checkout master
git pull origin master
cat VERSION  # e.g. 3.7.4 — must match lamb/__init__.py and pyproject [project].version

# 1. Bump (creates commits + tag; push is NOT automatic)
./bump.sh minor  # patch | minor | major

# 2. Sync [project].version in pyproject.toml (bump-my-version does not touch it)
#    version = "3.8.0"
git add pyproject.toml
git commit -m "fix: sync pyproject version for v3.8.0"

# 3. Push manually (commits + tags)
git push && git push --tags

# 4. Verify
git describe --tags --abbrev=0  # expect: v3.8.0 (tag is on the bump commit, not HEAD)
cat VERSION; grep __version__ lamb/__init__.py; grep -E '^version' pyproject.toml

# 5. Reverse-merge master into dev (dev stays the integration branch)
git checkout dev
git pull origin dev
git merge master
#    CHANGELOG.md conflict at the top — resolution:
#    - keep dev's ## [Unreleased] entries (unreleased work continues on dev)
#    - keep master's ## [3.8.0] - <date> section
git add CHANGELOG.md
git commit
git push origin dev
```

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