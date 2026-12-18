<p align="center">
  <img src="docs/banner.svg" alt="prometheus-alert-burn-auditor hero banner" width="100%">
</p>

<p align="center">
  <a href="https://github.com/kreddythumma/prometheus-alert-burn-auditor/actions/workflows/ci.yml"><img src="https://github.com/kreddythumma/prometheus-alert-burn-auditor/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://kreddythumma.github.io/prometheus-alert-burn-auditor/"><img src="https://img.shields.io/badge/Interactive_Explorer-GitHub_Pages-0284c7?style=flat" alt="Interactive Explorer"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11--3.13-3776ab?style=flat" alt="Python 3.11-3.13"></a>
  <a href="docs/metrics.json"><img src="https://img.shields.io/badge/Tests-84_passing-16a34a?style=flat" alt="84 tests"></a>
  <a href="docs/metrics.json"><img src="https://img.shields.io/badge/Coverage-99.84%25-16a34a?style=flat" alt="99.84% line coverage"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-475569?style=flat" alt="MIT License"></a>
</p>

<p align="center">
  <strong>Offline Prometheus SLO burn-rate, CloudWatch alarm, and label-cardinality auditor for banking APIs.</strong>
</p>

## The structural impossibility

Static threshold alerts on averaged error rates cannot separate a fast SLO-burning outage from a
harmless transient spike without paging too late or causing alert fatigue, because point thresholds
discard cumulative error-budget burn rate and label cardinality.

Four questions this repository answers that a Prometheus YAML file or CloudWatch alarm JSON alone
cannot:

1. Across a 30-day banking traffic trace (`43,200 minutes`), how many false-positive pages does a
   legacy `5m error rate > 1%` rule fire on harmless 2-minute spikes, and how much fast-outage
   detection latency does multi-window burn-rate alerting spend to eliminate them?
2. On a chronic 0.6% slow-burn leak (1.2x burn on a 99.5% SLO), how many hours pass before the
   72-hour ticket tier finally fires, while static 1% rules remain silent?
3. When zero false positives are observed across 630 clean hourly windows, what is the honest
   worst-case precision at a 1% incident base rate under the 1/N resolution floor?
4. When a developer adds `user_id` or `trace_id` to a metric label instead of SLF4J MDC logs, how
   many active time series and monthly CloudWatch dollars does that single line create?

## The uncomfortable numbers

- **Chronic 0.6% slow-burn leaks take 3,565 minutes (59.42 hours) to trigger** even on 3-tier MWMBR
  (and static 5m > 1% thresholds miss them completely).
- **Zero false positives over 630 clean hourly windows cannot prove 90% precision:** at a realistic
  1.0% incident base rate, precision drops from 100.0% observed precision to **86.42% under the 1/N**
  resolution floor. Proving >= 90% precision requires **892 clean windows (37.2 days)**, and proving
  <= 0.1% FPR requires **1,000 clean windows (41.7 days)**.
- **Eliminating 24 false-positive pages costs 17.0 minutes on fast outages:** MWMBR cuts false
  pages from 24 to 0 across 24 harmless 2-minute spikes, but the 60-minute long window delays fast
  outage paging from 0.0 minutes to 17.0 minutes.
- **One unbounded `user_id` dimension explodes 96 bounded series into 24,000,000 custom metrics**
  (estimated **$7,200,000.00/month** in Amazon CloudWatch custom metric charges).

Credibility baseline: **84 tests** at **99.84% line coverage**, **4 contract violations** caught
across Prometheus and CloudWatch fixtures, and every figure above is re-verified against
`docs/metrics.json` by CI.

## Quickstart

Prerequisites: Python 3.11+ and `PyYAML>=6.0` (no cloud credentials, no network calls, no Docker
required).

### Linux / macOS

```bash
git clone https://github.com/kreddythumma/prometheus-alert-burn-auditor.git
cd prometheus-alert-burn-auditor
python3 -m pip install "PyYAML>=6.0"
PYTHONPATH=src python3 -m prometheus_alert_burn_auditor.cli compare
make verify
```

### Windows

```bat
git clone https://github.com/kreddythumma/prometheus-alert-burn-auditor.git
cd prometheus-alert-burn-auditor
python -m pip install "PyYAML>=6.0"
set PYTHONPATH=src && python -m prometheus_alert_burn_auditor.cli compare
verify.bat
```

## Claim 1: Static 5-minute thresholds cause a false-page storm while MWMBR trades fast-outage speed for zero false pages

On the seeded 30-day banking trace (`43,200 minutes`, 99.5% availability SLO, 0.5% error budget)
containing 24 transient spikes, 4 fast 24% outages, 2 medium 6.8% degradations, and 1 chronic 0.6%
slow-burn leak:

| Metric | Static 5m > 1% | MWMBR (3-Tier) | What it costs vs what it buys |
| :--- | :---: | :---: | :--- |
| Page alerts fired | 30 page alerts | 6 pages on real incidents | Cuts total page volume by 80% |
| False-positive pages | 24 false-positive pages | 0 false-positive pages | Eliminates all 24 harmless 2-minute spike pages |
| Observed page precision | 20.0% precision | 100.0% observed precision | Bounded by 1/630 floor (see Claim 3) |
| Fast outage mean delay | 0.0 min | 17.0 minutes on fast outages | Cost: 60m long window takes 17m to cross 7.2% |
| Chronic 0.6% leak caught | No | Yes (ticket tier) | Cost: 3,565 minutes (59.42 hours) delay |

![Static vs MWMBR alert comparison](docs/charts/burn_vs_static.png)

## Claim 2: Chronic sub-1% leaks hide for days, and unbounded labels multiply series by 300 billion

A 0.6% error leak burns 1.2x of a 99.5% SLO error budget. Because 0.6% stays below a 1.0% static
threshold and below the 14.4x/6.0x MWMBR page tiers, only the 72-hour 1.0x ticket tier catches it,
and only after **3,565 minutes (59.42 hours)** of continuous leaking.

Simultaneously, auditing `contracts/` detects **4 contract violations** across legacy Prometheus
and CloudWatch rules while confirming `contracts/logback/logback-spring.xml` and
`contracts/java/StructuredMetricFilter.java` keep `trace_id` and `user_id` strictly inside SLF4J
MDC logs rather than metric labels:

| Label Scenario | Active Series | Multiplier | Est. TSDB RAM | Est. CloudWatch / Month |
| :--- | :---: | :---: | :---: | :---: |
| Bounded baseline (`service`, `endpoint`, `status_class`, `region`) | 96 bounded series | 1x | 0.00 GB | $28.80/month |
| Add `account_number` | 17,280,000 series | 180,000x | 50.63 GB | $5,184,000.00/month |
| Add `user_id` | 24,000,000 custom metrics | 250,000x | 70.31 GB | $7,200,000.00/month |
| Add `trace_id` | 115,200,000 series | 1,200,000x | 337.50 GB | $34,560,000.00/month |
| Add `user_id` + `trace_id` | 28,800,000,000,000 series | 300,000,000,000x | 82,397,460.94 GB | $8,640,000,000,000.00/month |

![Slow-burn delay and label cardinality explosion](docs/charts/slow_burn_and_cardinality.png)

## Claim 3: Zero false positives over 30 days cannot justify a 90% precision claim

Treating `0 / 630 = 0.0%` false-positive rate as literal zero produces a misleading 100.0%
precision claim at any incident base rate. Applying the honest `1/N` resolution floor across the
**630 clean hourly windows** in the 30-day trace yields a floor FPR of `0.001587` (`1 / 630`). At a
realistic 1.0% incident base rate, Bayes precision drops to **86.42% under the 1/N** floor, which
fails a 90% precision policy target:

| Audit Quantity | Measured Value | Policy Target | Supported by 30-Day Trace? |
| :--- | :---: | :---: | :---: |
| Clean hourly windows (`N`) | 630 clean hourly windows | >= 892 clean windows | No |
| Observed vs 1/N floor FPR | 0.000000 vs 0.001587 | <= 0.001000 | No (needs 1,000 clean windows / 41.7 days) |
| Precision at 1.0% base rate | 100.0% observed vs 86.42% floor | >= 90.0% | No (needs 892 clean windows / 37.2 days) |

![Honest 1/N resolution floor curve](docs/charts/resolution_floor.png)

## The bugs the measurement found

1. **Premature short-window reset causing alert flapping (ADR-001):** In our initial MWMBR
   evaluator, clearing the active page as soon as the 5-minute short window dropped below 14.4x
   caused a 6-minute partial-failover dip during a 45-minute fast outage to clear and re-fire,
   producing **1 duplicate page** on the same incident. Adding a configurable `min_resolve_minutes`
   hold-down hysteresis reduced flapping to **0 duplicate pages** and is pinned by dedicated
   regression tests in `tests/test_evaluator.py`.
2. **Multiline PromQL `and` false positives in the contract auditor:** Checking `" and " in expr`
   flagged all three compliant MWMBR rules in `contracts/prometheus/banking_slo_alerts.yml` because
   YAML block scalars place newlines around `and`. Switching to word-boundary regex matching
   `\band\b` eliminated the 3 false contract findings while continuing to catch the single-window
   legacy rule.

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="Offline burn-rate auditor architecture diagram" width="100%">
</p>

```mermaid-source
flowchart LR
  P[config/policy.json] --> TG[trace_generator.py]
  TG --> EV[evaluator.py]
  P --> CA[cardinality.py]
  C[contracts: PromQL, CloudWatch, Logback, Java] --> CA
  CA --> TR[translator.py & cli.py]
  EV --> RC[experiments & docs/metrics.json]
  TR --> RC
  RC --> CI[tools/check_numbers.py & make verify]
```

## Evidence

Below is a terminal replay of real captured stdout from `burn-auditor compare`,
`burn-auditor audit-contracts --strict`, and `burn-auditor floor`, generated by
`tools/record_demo.py` and indexed with exact exit codes and durations in
[docs/video/manifest.json](docs/video/manifest.json) (higher-quality video:
[docs/video/demo.mp4](docs/video/demo.mp4)).

<p align="center">
  <img src="docs/video/demo.gif" alt="Captured CLI stdout terminal replay" width="90%">
</p>

Explore the interactive zero-CDN report in your browser at
[kreddythumma.github.io/prometheus-alert-burn-auditor](https://kreddythumma.github.io/prometheus-alert-burn-auditor/).

## The corpus and awkward cases

The deterministic trace (`seed=20260415`) deliberately includes awkward cases that break naive
evaluators:

- **24 harmless 2-minute transient spikes** at 3.5% error rate: high enough to push a 5-minute
  rolling average above 1.0% (triggering static pages) while consuming negligible 30-day budget.
- **1 chronic 0.6% slow-burn leak** lasting 4,800 minutes: sits strictly below a 1.0% static
  threshold yet silently burns 1.2x of the 99.5% SLO error budget.
- **1 mid-outage partial-failover dip** (`generate_flapping_outage_trace`): drops the 5-minute
  short window to 2.0% for 6 minutes while the 60-minute window remains above 7.2%, exposing
  short-window flapping bugs.
- **Mixed compliant and non-compliant contracts** under `contracts/`: compliant multiline MWMBR
  rules sit next to legacy static rules carrying `user_id` and `trace_id`.

## What this cannot measure

See [ADR-003](docs/adr/ADR-003-offline-trace-measurement-boundary.md) for the complete boundary.
Offline minute-resolution traces cannot measure:

- Prometheus 15s/30s scrape jitter and pod-restart counter resets inside Go's `rate()` engine.
- Alertmanager `group_wait`, `repeat_interval`, and webhook notification latency.
- Amazon CloudWatch Metric Math ingestion lag (1 to 3 minutes) and `TreatMissingData` delays.
- Real Prometheus TSDB head-block compression ratios (our 3,072 bytes/series RAM figure is a
  declared linear cost model in `config/policy.json`, not a live heap profile).

## Layout, exit codes, and reproduction

```text
prometheus-alert-burn-auditor/
  config/policy.json                 # SLO, burn-rate tiers, cardinality & floor config
  contracts/
    prometheus/banking_slo_alerts.yml
    cloudwatch/payment_alarms.json
    logback/logback-spring.xml
    java/StructuredMetricFilter.java
  src/prometheus_alert_burn_auditor/ # Core engine and CLI
  tests/                             # 84 property-named unittest cases (99.84% coverage)
  experiments/run_all.py             # 3 deterministic experiments -> docs/experiments/
  tools/                             # Test runner, linter, hygiene, receipts, charts, pages
  docs/                              # ADRs, metrics.json, charts, video, index.html
  scripts/verify.sh & verify.bat     # Cross-platform offline verification
```

### CLI exit codes

| Exit Code | Meaning |
| :---: | :--- |
| `0` | Command succeeded (`compare`, `floor`, `translate`, or `audit-contracts` without strict violations). |
| `2` | Tool ran cleanly and answered **no**: `audit-contracts --strict` found policy violations. |
| `1` | Tool failed to answer (missing file, malformed JSON/YAML, or invalid `config/policy.json`). |

### Make targets

- `make hygiene` runs `tools/check_repo_hygiene.py`.
- `make lint` runs `tools/check_lint.py` (AST syntax + `<= 100` char line length).
- `make test` runs `tools/run_tests.py` (stdlib `unittest` + `trace` AST line coverage).
- `make check-numbers` runs `tools/check_numbers.py`, verifying every anchored phrase in
  `docs/metrics.json` directly against `README.md` (matching phrases rather than bare digits so
  context drift cannot silently pass).
- `make verify` runs `hygiene`, `lint`, `test`, and `check-numbers` offline.

## Tech stack and ADRs

| Technology | Role in this project | Why chosen here |
| :--- | :--- | :--- |
| Python 3.11+ stdlib (`unittest`, `trace`, `ast`) | Core evaluator, test harness, AST coverage | Zero external test/coverage dependencies for offline CI portability |
| PyYAML | Parsing Prometheus alert rule contracts | Safe YAML loading for `contracts/prometheus/` and CI workflow checks |
| Prometheus / CloudWatch / Logback / Java | Multi-language observability contracts | Mirrors real banking Spring Boot + Prometheus + AWS CloudWatch boundaries |
| Matplotlib & Pillow + ffmpeg | Charts, social preview, stdout terminal replay | Generates reproducible visual receipts directly from experiment JSON |

### Architecture Decision Records

- [ADR-001: Multi-Window SLO Burn-Rate Alerting with Hold-Down Hysteresis Over Static Thresholds](docs/adr/ADR-001-multi-window-slo-burn-rate-over-static-thresholds.md)
- [ADR-002: Deterministic 30-Day Minute Trace Over a Live Prometheus and Alertmanager Stack](docs/adr/ADR-002-deterministic-30-day-trace-over-live-stack.md)
- [ADR-003: Offline Trace Measurement Boundary and Unobservable Production Effects](docs/adr/ADR-003-offline-trace-measurement-boundary.md)

## The Pivot and future work

**Intentionally out of scope (The Pivot):** Live Alertmanager routing, PagerDuty integration, and
`promtool` binary execution are excluded to preserve zero-network, single-command reproducibility.
Trigger condition for adding them: once a team adopts these MWMBR rules in shadow mode on a
staging Prometheus cluster.

Next steps for v2:
- Add a Prometheus remote-read replay adapter to score real 45-day production error-rate exports.
- Extend `translator.py` to emit Terraform `aws_cloudwatch_metric_alarm` HCL blocks alongside raw
  JSON.
- Add multi-service error-budget dependency graphs so downstream ledger outages suppress duplicate
  upstream payment pages.
- **First metric to watch in production shadow mode:** ratio of real Alertmanager fast-burn firing
  timestamps to offline predicted firing minutes across 45+ clean days.
