# Changelog

## [Unreleased]

### Fixed
- `simulate` no longer prints short delays such as 0.04s as `0.0s`.
- `analyze` prints the `backoff_max` it used next to the other policy settings.

## [0.2.0] - 2026-12-28

### Added
- Committed `uv.lock`, Dependabot automation, and tag-triggered release workflow (`.github/workflows/release.yml`).
- Enforced Ruff linting/formatting, Mypy type checks, Bandit SAST, `pip-audit`, and coverage threshold in GitHub Actions.
- Added `py.typed`, `.editorconfig`, `CONTRIBUTING.md`, `SECURITY.md`, and structured `logging` support.
