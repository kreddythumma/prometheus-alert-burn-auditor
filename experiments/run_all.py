"""Deterministic experiment suite writing JSON artifacts to docs/experiments/.

Runs three reproducible experiments against config/policy.json:
1. Static threshold false-page storm vs MWMBR precision/recall on 30-day trace.
2. Uncomfortable truth: sub-1% chronic leak detection delay and cardinality cost.
3. Clean-period resolution floor (1/N) and precision at real incident base rate.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from prometheus_alert_burn_auditor.cardinality import (
    audit_all_contracts,
    compute_base_series,
    estimate_series_impact,
)
from prometheus_alert_burn_auditor.config import load_policy
from prometheus_alert_burn_auditor.evaluator import (
    compute_resolution_floor,
    evaluate_mwmbr,
    evaluate_static_threshold,
)
from prometheus_alert_burn_auditor.trace_generator import (
    generate_banking_trace,
    generate_flapping_outage_trace,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "experiments"


def run_all() -> dict[str, dict]:
    """Execute all three experiments, write JSON files, and return combined dict."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    policy = load_policy(ROOT / "config" / "policy.json")
    trace = generate_banking_trace(policy)
    flapping_trace = generate_flapping_outage_trace(policy)

    # Experiment 1: Static threshold false-page storm vs MWMBR on 30-day trace.
    static_res = evaluate_static_threshold(trace, policy)
    mwmbr_res = evaluate_mwmbr(trace, policy, use_hysteresis=True)
    naive_flap = evaluate_mwmbr(flapping_trace, policy, use_hysteresis=False)
    fixed_flap = evaluate_mwmbr(flapping_trace, policy, use_hysteresis=True)

    exp1 = {
        "experiment": "exp1_static_vs_mwmbr",
        "service_name": policy.service_name,
        "seed": trace.seed,
        "window_minutes": trace.window_minutes,
        "transient_spikes_injected": policy.trace_generation.transient_spike_count,
        "real_page_incidents_injected": (
            policy.trace_generation.fast_outage_count
            + policy.trace_generation.medium_degradation_count
        ),
        "static_threshold": {
            "page_alerts": static_res.page_alerts,
            "true_positive_pages": static_res.true_positive_pages,
            "false_positive_pages": static_res.false_positive_pages,
            "page_precision_pct": round(static_res.page_precision * 100.0, 2),
            "page_recall_pct": round(static_res.page_recall * 100.0, 2),
            "mean_fast_detection_delay_min": static_res.mean_fast_detection_delay_min,
            "chronic_leak_detected": static_res.chronic_leak_detected,
        },
        "mwmbr_3_tier": {
            "page_alerts": mwmbr_res.page_alerts,
            "ticket_alerts": mwmbr_res.ticket_alerts,
            "true_positive_pages": mwmbr_res.true_positive_pages,
            "false_positive_pages": mwmbr_res.false_positive_pages,
            "page_precision_pct": round(mwmbr_res.page_precision * 100.0, 2),
            "page_recall_pct": round(mwmbr_res.page_recall * 100.0, 2),
            "mean_fast_detection_delay_min": mwmbr_res.mean_fast_detection_delay_min,
            "chronic_leak_detected": mwmbr_res.chronic_leak_detected,
            "chronic_leak_detection_delay_min": mwmbr_res.chronic_leak_detection_delay_min,
        },
        "flapping_war_story": {
            "naive_short_window_reset_extra_pages": naive_flap.flapping_extra_pages,
            "hysteresis_hold_down_extra_pages": fixed_flap.flapping_extra_pages,
        },
    }

    # Experiment 2: Uncomfortable truth (slow-burn delay + cardinality explosion).
    contract_report = audit_all_contracts(
        policy,
        prometheus_path=ROOT / "contracts" / "prometheus" / "banking_slo_alerts.yml",
        cloudwatch_path=ROOT / "contracts" / "cloudwatch" / "payment_alarms.json",
        logback_path=ROOT / "contracts" / "logback" / "logback-spring.xml",
        java_path=ROOT / "contracts" / "java" / "StructuredMetricFilter.java",
    )
    base_series = compute_base_series(policy)
    scenarios = []
    for name, labels in [
        ("bounded_baseline", []),
        ("add_account_number", ["account_number"]),
        ("add_user_id", ["user_id"]),
        ("add_trace_id", ["trace_id"]),
        ("add_user_id_and_trace_id", ["user_id", "trace_id"]),
    ]:
        series, ram_mb, cw_usd = estimate_series_impact(labels, policy)
        scenarios.append(
            {
                "scenario": name,
                "labels_added": labels,
                "active_series": series,
                "multiplier": series // base_series,
                "tsdb_ram_gb": round(ram_mb / 1024.0, 2),
                "cloudwatch_monthly_usd": cw_usd,
            }
        )

    leak_delay_min = mwmbr_res.chronic_leak_detection_delay_min or 0
    exp2 = {
        "experiment": "exp2_slow_burn_and_cardinality",
        "chronic_leak_error_rate_pct": round(
            policy.trace_generation.chronic_slow_leak_error_rate * 100.0, 2
        ),
        "chronic_leak_burn_rate_x": round(
            policy.trace_generation.chronic_slow_leak_error_rate
            / policy.slo.error_budget_rate,
            2,
        ),
        "static_threshold_catches_chronic_leak": static_res.chronic_leak_detected,
        "mwmbr_chronic_leak_delay_min": leak_delay_min,
        "mwmbr_chronic_leak_delay_hours": round(leak_delay_min / 60.0, 2),
        "base_bounded_series": base_series,
        "contract_findings_count": len(contract_report.findings),
        "user_id_cloudwatch_series": scenarios[2]["active_series"],
        "user_id_cloudwatch_monthly_usd": scenarios[2]["cloudwatch_monthly_usd"],
        "user_id_and_trace_id_multiplier": scenarios[4]["multiplier"],
        "cardinality_scenarios": scenarios,
    }

    # Experiment 3: Honest 1/N resolution floor over clean windows.
    floor_report = compute_resolution_floor(trace, mwmbr_res, policy)
    exp3 = {
        "experiment": "exp3_resolution_floor",
        **asdict(floor_report),
        "precision_at_measured_fpr_pct": round(
            floor_report.precision_at_measured_fpr * 100.0, 2
        ),
        "precision_at_floor_fpr_pct": round(
            floor_report.precision_at_floor_fpr * 100.0, 2
        ),
    }

    outputs = {
        "exp1_static_vs_mwmbr": exp1,
        "exp2_slow_burn_and_cardinality": exp2,
        "exp3_resolution_floor": exp3,
    }
    for key, payload in outputs.items():
        (OUT_DIR / f"{key}.json").write_text(
            json.dumps(payload, indent=2) + "\n", encoding="utf-8"
        )

    print("Experiment 1 (Static vs MWMBR):")
    print(
        f"  Static FP pages: {exp1['static_threshold']['false_positive_pages']} "
        f"(precision {exp1['static_threshold']['page_precision_pct']}%) | "
        f"MWMBR FP pages: {exp1['mwmbr_3_tier']['false_positive_pages']} "
        f"(precision {exp1['mwmbr_3_tier']['page_precision_pct']}%, "
        f"fast delay {exp1['mwmbr_3_tier']['mean_fast_detection_delay_min']} min)"
    )
    print("Experiment 2 (Uncomfortable Truth: Slow Burn + Cardinality):")
    print(
        f"  Chronic 0.6% leak delay: {exp2['mwmbr_chronic_leak_delay_min']} min "
        f"({exp2['mwmbr_chronic_leak_delay_hours']} h) | "
        f"user_id CloudWatch cost: ${exp2['user_id_cloudwatch_monthly_usd']:,.2f}/mo | "
        f"Contract findings: {exp2['contract_findings_count']}"
    )
    print("Experiment 3 (Honest 1/N Resolution Floor):")
    print(
        f"  Clean windows: {exp3['clean_windows_observed']} | "
        f"1/N floor FPR: {exp3['resolution_floor_fpr']:.6f} | "
        f"Floor precision @ 1% base rate: {exp3['precision_at_floor_fpr_pct']}% | "
        f"Days needed for 90% precision: {exp3['days_needed_for_target_precision']}"
    )
    return outputs


if __name__ == "__main__":
    run_all()
