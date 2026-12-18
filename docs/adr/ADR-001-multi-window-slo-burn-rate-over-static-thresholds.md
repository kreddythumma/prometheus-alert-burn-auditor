# ADR-001: Multi-Window SLO Burn-Rate Alerting with Hold-Down Hysteresis Over Static Thresholds

- **Status:** Accepted
- **Date:** 2026-12-18
- **Author:** Keerthi Reddy Thumma

## Context

Core banking payment APIs experience two distinct error patterns: brief 2-minute transient spikes
(cache warmups, downstream connection resets) that self-heal with negligible error-budget impact,
and sustained SLO-burning failures (payment gateway outages, ledger timeouts, or chronic sub-1%
leaks). A legacy static threshold rule (`5m error rate > 1%`) treats every point-in-time error
rate identically without accounting for cumulative error-budget consumption.

On our deterministic 30-day banking trace (43,200 minutes, 99.5% availability SLO), the static
5-minute threshold fires 30 page alerts, of which 24 are false-positive pages triggered by
harmless 2-minute spikes (20.0% precision), while completely missing a chronic 0.6% slow-burn
leak that burns 1.2x the monthly error budget.

## Decision

Adopt a 3-tier Multi-Window Multi-Burn-Rate (MWMBR) alerting policy configured in
`config/policy.json` and mirrored in `contracts/prometheus/banking_slo_alerts.yml`:

1. **Fast Burn (Page):** 14.4x burn rate (7.2% error rate on a 99.5% SLO) across 60m long and 5m
   short windows, consuming 2% of the 30-day budget in 1 hour.
2. **Medium Burn (Page):** 6.0x burn rate (3.0% error rate) across 360m long and 30m short windows,
   consuming 5% of the 30-day budget in 6 hours.
3. **Slow Burn (Ticket):** 1.0x burn rate (0.5% error rate) across 72h long and 6h short windows,
   consuming 10% of the 30-day budget in 3 days.

In addition, enforce a configurable `min_resolve_minutes` hold-down hysteresis on each tier so a
brief short-window dip during an active outage does not prematurely clear and re-page on the same
incident.

## Consequences

### What it buys
- Cuts false-positive pages on harmless 2-minute spikes from 24 to 0 across the 30-day trace.
- Maintains 100.0% recall on real fast outages and medium degradations.
- Eliminates alert flapping during partial-failover dips (reducing duplicate pages from 1 to 0 in
  the pinned regression test).
- Detects chronic 0.6% slow-burn leaks via the ticket tier where static 1% rules are blind.

### What it costs
- **Fast outage detection delay:** Mean time to page on 24% fast outages increases from 0.0 minutes
  (static threshold) to 17.0 minutes because the 60-minute long window must accumulate enough
  failed requests to cross the 7.2% burn gate.
- **Chronic slow-burn delay:** A 0.6% steady leak (1.2x burn) requires 3,565 minutes (59.42 hours)
  before the 72-hour rolling average crosses 0.5% and opens a ticket.
- **Operational complexity:** Rules must be maintained across both Prometheus YAML and Amazon
  CloudWatch Metric Math JSON via `translator.py`.
