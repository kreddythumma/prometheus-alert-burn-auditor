# ADR-002: Deterministic 30-Day Minute Trace Over a Live Prometheus and Alertmanager Stack

- **Status:** Accepted
- **Date:** 2026-12-18
- **Author:** Keerthi Reddy Thumma

## Context

Evaluating 30-day SLO alerting rules (including 72-hour rolling slow-burn windows) against a live
Prometheus, Alertmanager, and CloudWatch stack requires either 30 days of wall-clock waiting,
complex TSDB backfill pipelines (`promtool tsdb create-blocks-from openmetrics`), or AWS
credentials with billable custom metrics. None of those options can be reproduced offline in a
single `make verify` command during CI or code review.

## Decision

Use the boring, deterministic choice: synthesize a seeded 43,200-minute (30-day) banking traffic
and fault trace in pure Python (`src/prometheus_alert_burn_auditor/trace_generator.py`) driven by
`config/policy.json`, and evaluate rolling windows in O(N) using integer prefix sums. Keep the
actual Prometheus YAML, CloudWatch JSON, Logback XML, and Java metric filter as static contract
files under `contracts/` that are audited offline without requiring a live cluster or JVM.

## Consequences

### What it buys
- Complete 30-day evaluation and all 84 unit tests execute offline in under 10 seconds with zero
  network calls, zero API keys, and zero Docker/cluster flake.
- Bitwise determinism across Python 3.11, 3.12, and 3.13: the same seed produces identical counts,
  detection delays, and resolution-floor bounds on every machine.
- Enables CI-enforced receipt verification (`tools/check_numbers.py`) against committed
  `docs/metrics.json`.

### What it costs
- Does not execute PromQL inside the Go Prometheus query engine or trigger live Alertmanager
  grouping/inhibition pipelines (see ADR-003 for the explicit measurement boundary).
- Does not compile or execute `contracts/java/StructuredMetricFilter.java` in a live Spring Boot
  servlet container; it audits the contract statically.
