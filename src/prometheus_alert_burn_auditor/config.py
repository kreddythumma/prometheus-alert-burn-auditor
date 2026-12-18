"""Configuration loader and boundary validator for alert burn-rate policies.

Separates all SLO targets, burn-rate tiers, trace generation seeds, and
cardinality limits into config/policy.json so nothing is hardcoded in logic.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class PolicyError(ValueError):
    """Raised when policy configuration violates schema or domain invariants."""


@dataclass(frozen=True)
class SloConfig:
    """Service-level objective definition over a rolling calendar window."""

    target_availability: float
    window_days: int
    window_minutes: int
    error_budget_rate: float


@dataclass(frozen=True)
class TraceConfig:
    """Deterministic traffic and fault injection parameters for 30-day synthesis."""

    seed: int
    base_rpm_day: int
    base_rpm_night: int
    baseline_error_rate: float
    transient_spike_count: int
    transient_spike_duration_minutes: int
    transient_spike_error_rate: float
    fast_outage_count: int
    fast_outage_duration_minutes: int
    fast_outage_error_rate: float
    medium_degradation_count: int
    medium_degradation_duration_minutes: int
    medium_degradation_error_rate: float
    chronic_slow_leak_duration_minutes: int
    chronic_slow_leak_error_rate: float


@dataclass(frozen=True)
class StaticThresholdConfig:
    """Legacy single-window static error-rate alert rule."""

    window_minutes: int
    error_rate_threshold: float
    severity: str


@dataclass(frozen=True)
class BurnRateTier:
    """Single multi-window multi-burn-rate (MWMBR) alerting tier."""

    name: str
    severity: str
    burn_rate: float
    long_window_minutes: int
    short_window_minutes: int
    budget_consumed_pct: float
    min_resolve_minutes: int


@dataclass(frozen=True)
class CardinalityPolicy:
    """Metric label cardinality guardrails and TSDB/CloudWatch cost factors."""

    max_allowed_series_per_metric: int
    bytes_per_active_series: int
    cloudwatch_usd_per_metric_month: float
    base_bounded_cardinality: dict[str, int]
    forbidden_high_cardinality_labels: dict[str, int]


@dataclass(frozen=True)
class ResolutionFloorConfig:
    """Parameters for honest 1/N clean-period resolution floor accounting."""

    clean_window_minutes: int
    target_max_fpr: float
    target_min_precision: float
    real_incident_base_rate: float


@dataclass(frozen=True)
class AuditPolicy:
    """Top-level validated policy object for the burn-rate auditor."""

    service_name: str
    slo: SloConfig
    trace_generation: TraceConfig
    static_threshold: StaticThresholdConfig
    mwmbr_tiers: tuple[BurnRateTier, ...]
    cardinality_policy: CardinalityPolicy
    resolution_floor: ResolutionFloorConfig


def _require_key(raw: dict[str, Any], key: str, section: str) -> Any:
    if key not in raw:
        raise PolicyError(f"Missing required key '{key}' in section '{section}'")
    return raw[key]


def parse_policy(raw: dict[str, Any]) -> AuditPolicy:
    """Validate a raw dictionary into an immutable AuditPolicy."""
    if not isinstance(raw, dict):
        raise PolicyError("Policy payload must be a JSON object")

    service_name = str(_require_key(raw, "service_name", "root")).strip()
    if not service_name:
        raise PolicyError("service_name must be non-empty")

    slo_raw = _require_key(raw, "slo", "root")
    target = float(_require_key(slo_raw, "target_availability", "slo"))
    window_days = int(_require_key(slo_raw, "window_days", "slo"))
    window_minutes = int(_require_key(slo_raw, "window_minutes", "slo"))
    budget_rate = float(_require_key(slo_raw, "error_budget_rate", "slo"))
    if not (0.0 < target < 1.0):
        raise PolicyError("slo.target_availability must be strictly between 0 and 1")
    if window_days <= 0 or window_minutes <= 0:
        raise PolicyError("slo window_days and window_minutes must be positive")
    if abs((1.0 - target) - budget_rate) > 1e-9:
        raise PolicyError("slo.error_budget_rate must equal 1 - target_availability")

    slo = SloConfig(
        target_availability=target,
        window_days=window_days,
        window_minutes=window_minutes,
        error_budget_rate=budget_rate,
    )

    tr_raw = _require_key(raw, "trace_generation", "root")
    trace_cfg = TraceConfig(
        seed=int(_require_key(tr_raw, "seed", "trace_generation")),
        base_rpm_day=int(_require_key(tr_raw, "base_rpm_day", "trace_generation")),
        base_rpm_night=int(_require_key(tr_raw, "base_rpm_night", "trace_generation")),
        baseline_error_rate=float(
            _require_key(tr_raw, "baseline_error_rate", "trace_generation")
        ),
        transient_spike_count=int(
            _require_key(tr_raw, "transient_spike_count", "trace_generation")
        ),
        transient_spike_duration_minutes=int(
            _require_key(tr_raw, "transient_spike_duration_minutes", "trace_generation")
        ),
        transient_spike_error_rate=float(
            _require_key(tr_raw, "transient_spike_error_rate", "trace_generation")
        ),
        fast_outage_count=int(
            _require_key(tr_raw, "fast_outage_count", "trace_generation")
        ),
        fast_outage_duration_minutes=int(
            _require_key(tr_raw, "fast_outage_duration_minutes", "trace_generation")
        ),
        fast_outage_error_rate=float(
            _require_key(tr_raw, "fast_outage_error_rate", "trace_generation")
        ),
        medium_degradation_count=int(
            _require_key(tr_raw, "medium_degradation_count", "trace_generation")
        ),
        medium_degradation_duration_minutes=int(
            _require_key(tr_raw, "medium_degradation_duration_minutes", "trace_generation")
        ),
        medium_degradation_error_rate=float(
            _require_key(tr_raw, "medium_degradation_error_rate", "trace_generation")
        ),
        chronic_slow_leak_duration_minutes=int(
            _require_key(tr_raw, "chronic_slow_leak_duration_minutes", "trace_generation")
        ),
        chronic_slow_leak_error_rate=float(
            _require_key(tr_raw, "chronic_slow_leak_error_rate", "trace_generation")
        ),
    )
    if trace_cfg.base_rpm_day <= 0 or trace_cfg.base_rpm_night <= 0:
        raise PolicyError("trace_generation RPM values must be positive")
    if trace_cfg.base_rpm_night > trace_cfg.base_rpm_day:
        raise PolicyError("base_rpm_night cannot exceed base_rpm_day")

    st_raw = _require_key(raw, "static_threshold", "root")
    static_cfg = StaticThresholdConfig(
        window_minutes=int(_require_key(st_raw, "window_minutes", "static_threshold")),
        error_rate_threshold=float(
            _require_key(st_raw, "error_rate_threshold", "static_threshold")
        ),
        severity=str(_require_key(st_raw, "severity", "static_threshold")),
    )
    if static_cfg.window_minutes <= 0:
        raise PolicyError("static_threshold.window_minutes must be positive")
    if not (0.0 < static_cfg.error_rate_threshold < 1.0):
        raise PolicyError("static_threshold.error_rate_threshold must be in (0, 1)")

    tiers_raw = _require_key(raw, "mwmbr_tiers", "root")
    if not isinstance(tiers_raw, list) or not tiers_raw:
        raise PolicyError("mwmbr_tiers must be a non-empty list")
    tiers: list[BurnRateTier] = []
    for idx, item in enumerate(tiers_raw):
        sec = f"mwmbr_tiers[{idx}]"
        tier = BurnRateTier(
            name=str(_require_key(item, "name", sec)),
            severity=str(_require_key(item, "severity", sec)),
            burn_rate=float(_require_key(item, "burn_rate", sec)),
            long_window_minutes=int(_require_key(item, "long_window_minutes", sec)),
            short_window_minutes=int(_require_key(item, "short_window_minutes", sec)),
            budget_consumed_pct=float(_require_key(item, "budget_consumed_pct", sec)),
            min_resolve_minutes=int(_require_key(item, "min_resolve_minutes", sec)),
        )
        if tier.burn_rate <= 0:
            raise PolicyError(f"{sec}.burn_rate must be positive")
        if tier.short_window_minutes <= 0 or tier.long_window_minutes <= 0:
            raise PolicyError(f"{sec} window durations must be positive")
        if tier.short_window_minutes >= tier.long_window_minutes:
            raise PolicyError(f"{sec}.short_window_minutes must be < long_window_minutes")
        if tier.min_resolve_minutes < 0:
            raise PolicyError(f"{sec}.min_resolve_minutes cannot be negative")
        tiers.append(tier)

    card_raw = _require_key(raw, "cardinality_policy", "root")
    card_cfg = CardinalityPolicy(
        max_allowed_series_per_metric=int(
            _require_key(card_raw, "max_allowed_series_per_metric", "cardinality_policy")
        ),
        bytes_per_active_series=int(
            _require_key(card_raw, "bytes_per_active_series", "cardinality_policy")
        ),
        cloudwatch_usd_per_metric_month=float(
            _require_key(card_raw, "cloudwatch_usd_per_metric_month", "cardinality_policy")
        ),
        base_bounded_cardinality={
            str(k): int(v)
            for k, v in _require_key(
                card_raw, "base_bounded_cardinality", "cardinality_policy"
            ).items()
        },
        forbidden_high_cardinality_labels={
            str(k): int(v)
            for k, v in _require_key(
                card_raw, "forbidden_high_cardinality_labels", "cardinality_policy"
            ).items()
        },
    )
    if card_cfg.max_allowed_series_per_metric <= 0:
        raise PolicyError("cardinality_policy.max_allowed_series_per_metric must be positive")

    rf_raw = _require_key(raw, "resolution_floor", "root")
    rf_cfg = ResolutionFloorConfig(
        clean_window_minutes=int(
            _require_key(rf_raw, "clean_window_minutes", "resolution_floor")
        ),
        target_max_fpr=float(_require_key(rf_raw, "target_max_fpr", "resolution_floor")),
        target_min_precision=float(
            _require_key(rf_raw, "target_min_precision", "resolution_floor")
        ),
        real_incident_base_rate=float(
            _require_key(rf_raw, "real_incident_base_rate", "resolution_floor")
        ),
    )
    if rf_cfg.clean_window_minutes <= 0:
        raise PolicyError("resolution_floor.clean_window_minutes must be positive")
    if not (0.0 < rf_cfg.real_incident_base_rate < 1.0):
        raise PolicyError("resolution_floor.real_incident_base_rate must be in (0, 1)")

    return AuditPolicy(
        service_name=service_name,
        slo=slo,
        trace_generation=trace_cfg,
        static_threshold=static_cfg,
        mwmbr_tiers=tuple(tiers),
        cardinality_policy=card_cfg,
        resolution_floor=rf_cfg,
    )


def load_policy(path: str | Path = "config/policy.json") -> AuditPolicy:
    """Load and validate an AuditPolicy JSON file from disk."""
    policy_path = Path(path)
    if not policy_path.is_file():
        raise PolicyError(f"Policy file not found: {policy_path}")
    try:
        raw = json.loads(policy_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PolicyError(f"Invalid JSON in policy file {policy_path}: {exc}") from exc
    return parse_policy(raw)
