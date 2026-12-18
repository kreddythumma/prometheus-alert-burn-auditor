# ADR-003: Offline Trace Measurement Boundary and Unobservable Production Effects

- **Status:** Accepted
- **Date:** 2026-12-18
- **Author:** Keerthi Reddy Thumma

## Context

An offline alert auditor can produce exact, reproducible precision, recall, detection-delay, and
cardinality calculations, yet a production observability stack introduces timing and ingestion
behaviors that an offline minute-resolution trace cannot observe. Publishing offline numbers
without stating what they cannot establish misleads operators.

## Decision

Explicitly document and bound what this repository can and cannot establish:

### Claims identical between offline trace and production
- Mathematical burn-rate threshold crossings for a given minute-aggregated request/error stream.
- Structural vulnerability of single-window static thresholds to 2-minute transient spikes.
- Combinatorial cardinality multiplication from adding unbounded labels (`user_id`, `trace_id`)
  to metric dimensions.
- The 1/N resolution floor: observing 0 false positives over 630 clean hourly windows cannot prove
  a false-positive rate below 1/630 (0.001587), regardless of whether the trace is synthetic or
  captured from production.

### Claims that genuinely require a live Prometheus and CloudWatch deployment
1. **Scrape interval jitter and counter resets:** Prometheus scrapes at 15s or 30s intervals, and
   pod restarts reset `http_server_requests_seconds_count`. PromQL `rate()` extrapolation across
   scrape boundaries can shift alert firing by 1 to 2 scrape intervals.
2. **Alertmanager evaluation and notification latency:** Rule group `interval`, `for:` pending
   duration, `group_wait`, and PagerDuty/Slack webhook delivery add real-world latency not present
   in offline window math.
3. **CloudWatch Metric Math eventual consistency:** CloudWatch custom metrics experience 1 to 3
   minute ingestion delays and `TreatMissingData` edge behavior during traffic drops.
4. **TSDB head-block compression and WAL compaction:** Our 3,072 bytes/series RAM estimate is a
   conservative linear model; real Prometheus memory usage depends on label string interning,
   churn rate, and out-of-order ingestion windows.

## Consequences

- Every README claim and experiment JSON clearly separates exact offline mathematical results from
  declared cost/memory assumptions (`config/policy.json`).
- A v2 production rollout must run in shadow mode against live Prometheus recording rules and
  compare real Alertmanager firing timestamps against offline predictions before retiring legacy
  alerts.
