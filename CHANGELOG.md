# Changelog

All notable milestones for `prometheus-alert-burn-auditor` are documented in this file.

## [1.0.0] - 2026-12-18

### Added
- `tools/collect_metrics.py` and `tools/check_numbers.py` guarding 25 measured figures directly
  against `README.md` via `docs/metrics.json`.
- GitHub Actions CI matrix (`.github/workflows/ci.yml`) across Python 3.11, 3.12, and 3.13.
- Committed visual evidence: `docs/banner.svg`, light-background `docs/architecture.svg`,
  matplotlib charts (`docs/charts/*.png`), real-stdout terminal replay (`docs/video/demo.gif`,
  `docs/video/demo.mp4`, `docs/video/manifest.json`), and `assets/social-preview.png`.
- Zero-CDN interactive GitHub Pages report explorer (`docs/index.html` + `docs/.nojekyll`).
- Architecture Decision Records (`ADR-001`, `ADR-002`, `ADR-003`) and complete `README.md`.

## [0.3.0] - 2026-12-18

### Added
- 84 property-named unit tests across 5 modules achieving 99.84% AST line coverage via
  `tools/run_tests.py`, including pinned war-story regression tests for short-window reset
  flapping.
- Zero-dependency style linter (`tools/check_lint.py`) and hygiene verifier
  (`tools/check_repo_hygiene.py`).
- Three deterministic experiments (`experiments/run_all.py`) writing JSON outputs under
  `docs/experiments/`.

## [0.2.0] - 2026-12-18

### Added
- Core Python package (`src/prometheus_alert_burn_auditor/`): policy validator, seeded 30-day
  banking trace generator, static vs 3-tier MWMBR evaluator with hold-down hysteresis, 1/N
  resolution floor calculator, cross-stack cardinality auditor, CloudWatch Metric Math translator,
  and CLI (`compare`, `audit-contracts`, `floor`, `translate`).

### Fixed
- Multiline PromQL `and` detection in `cardinality.py` (using regex word boundaries instead of
  space-delimited matching) so multiline MWMBR rules are not falsely flagged as single-window.
- Same-tier flapping accounting in `evaluator.py` so concurrent fast and medium tiers on the same
  outage are not conflated with premature short-window alert flapping.

## [0.1.0] - 2026-12-18

### Added
- Initial repository scaffold, `pyproject.toml`, `Makefile`, `Dockerfile`, `verify.bat`,
  `scripts/verify.sh`, `.gitattributes`, `config/policy.json`, and multi-language observability
  contracts (Prometheus YAML, CloudWatch JSON, Logback XML, Java `StructuredMetricFilter.java`).
