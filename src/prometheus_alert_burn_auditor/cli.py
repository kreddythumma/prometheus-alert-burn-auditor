"""Command-line interface for prometheus-alert-burn-auditor.

Provides reproducible offline comparison of static thresholds vs MWMBR alerts,
cross-stack contract auditing, CloudWatch translation, and 1/N resolution floor
accounting with explicit exit codes (0 = pass, 2 = audit violation, 1 = error).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from prometheus_alert_burn_auditor.cardinality import audit_all_contracts
from prometheus_alert_burn_auditor.config import PolicyError, load_policy
from prometheus_alert_burn_auditor.evaluator import (
    compute_resolution_floor,
    evaluate_mwmbr,
    evaluate_static_threshold,
)
from prometheus_alert_burn_auditor.trace_generator import (
    generate_banking_trace,
    generate_flapping_outage_trace,
)
from prometheus_alert_burn_auditor.translator import translate_prometheus_to_cloudwatch


def _cmd_compare(policy_path: str) -> int:
    policy = load_policy(policy_path)
    trace = generate_banking_trace(policy)
    static_res = evaluate_static_threshold(trace, policy)
    mwmbr_res = evaluate_mwmbr(trace, policy, use_hysteresis=True)

    flapping_trace = generate_flapping_outage_trace(policy)
    naive_flap = evaluate_mwmbr(flapping_trace, policy, use_hysteresis=False)
    fixed_flap = evaluate_mwmbr(flapping_trace, policy, use_hysteresis=True)

    print(
        f"Service: {policy.service_name} | SLO: {policy.slo.target_availability * 100:.1f}% "
        f"| Trace: {trace.window_minutes} min (seed={trace.seed})"
    )
    print("-" * 86)
    print(
        f"{'Metric':<34} | {'Static 5m > 1%':>18} | {'MWMBR (3-Tier)':>18}"
    )
    print("-" * 86)
    rows = [
        ("Page alerts fired", str(static_res.page_alerts), str(mwmbr_res.page_alerts)),
        (
            "True positive pages",
            str(static_res.true_positive_pages),
            str(mwmbr_res.true_positive_pages),
        ),
        (
            "False positive pages",
            str(static_res.false_positive_pages),
            str(mwmbr_res.false_positive_pages),
        ),
        (
            "Page precision",
            f"{static_res.page_precision * 100:.2f}%",
            f"{mwmbr_res.page_precision * 100:.2f}%",
        ),
        (
            "Page recall",
            f"{static_res.page_recall * 100:.2f}%",
            f"{mwmbr_res.page_recall * 100:.2f}%",
        ),
        (
            "Fast outage mean delay (min)",
            str(static_res.mean_fast_detection_delay_min),
            str(mwmbr_res.mean_fast_detection_delay_min),
        ),
        (
            "Chronic 0.6% leak detected",
            "yes" if static_res.chronic_leak_detected else "no",
            "yes" if mwmbr_res.chronic_leak_detected else "no",
        ),
        (
            "Chronic leak delay (min)",
            str(static_res.chronic_leak_detection_delay_min),
            str(mwmbr_res.chronic_leak_detection_delay_min),
        ),
        (
            "Flapping extra pages (dip test)",
            "n/a",
            f"{fixed_flap.flapping_extra_pages} (naive={naive_flap.flapping_extra_pages})",
        ),
    ]
    for label, left, right in rows:
        print(f"{label:<34} | {left:>18} | {right:>18}")
    print("-" * 86)
    return 0


def _cmd_audit_contracts(policy_path: str, strict: bool) -> int:
    policy = load_policy(policy_path)
    report = audit_all_contracts(policy)
    print(
        f"Base bounded series: {report.base_bounded_series} "
        f"(limit: {report.max_allowed_series})"
    )
    print(
        f"Findings: {len(report.findings)} | Worst series: {report.worst_series_count:,} "
        f"({report.worst_series_multiplier:,}x) | Est. TSDB RAM: {report.worst_tsdb_ram_gb:,.2f} GB"
    )
    for finding in report.findings:
        print(
            f"  [{finding.severity.upper()}] {finding.rule_or_component} "
            f"({finding.finding_type}): {finding.detail}"
        )
    if strict and not report.passed:
        return 2
    return 0


def _cmd_floor(policy_path: str) -> int:
    policy = load_policy(policy_path)
    trace = generate_banking_trace(policy)
    mwmbr_res = evaluate_mwmbr(trace, policy, use_hysteresis=True)
    floor = compute_resolution_floor(trace, mwmbr_res, policy)
    print(
        f"Clean windows: {floor.clean_windows_observed} | "
        f"Observed FP: {floor.false_positives_observed} | "
        f"1/N floor FPR: {floor.resolution_floor_fpr:.6f}"
    )
    print(
        f"Precision at measured FPR (base rate {floor.real_incident_base_rate:.2%}): "
        f"{floor.precision_at_measured_fpr * 100:.2f}%"
    )
    print(
        f"Precision at 1/N floor FPR (base rate {floor.real_incident_base_rate:.2%}): "
        f"{floor.precision_at_floor_fpr * 100:.2f}%"
    )
    print(
        f"Windows needed for <= {floor.target_max_fpr:.3%} FPR: "
        f"{floor.windows_needed_for_target_fpr} ({floor.days_needed_for_target_fpr} days)"
    )
    print(
        f"Windows needed for >= {floor.target_min_precision * 100:.0f}% precision: "
        f"{floor.windows_needed_for_target_precision} "
        f"({floor.days_needed_for_target_precision} days)"
    )
    print(f"Claim supported by 30-day sample: {'yes' if floor.claim_supported_by_sample else 'no'}")
    return 0


def _cmd_translate(policy_path: str) -> int:
    policy = load_policy(policy_path)
    payload = translate_prometheus_to_cloudwatch(policy)
    print(json.dumps(payload, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build argument parser for the burn-auditor CLI."""
    parser = argparse.ArgumentParser(
        prog="burn-auditor",
        description="Offline Prometheus SLO burn-rate and cardinality auditor.",
    )
    parser.add_argument(
        "--policy",
        default="config/policy.json",
        help="Path to policy JSON configuration file.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("compare", help="Compare static threshold vs MWMBR on 30-day trace.")
    audit_p = sub.add_parser(
        "audit-contracts",
        help="Audit Prometheus, CloudWatch, Logback, and Java contracts.",
    )
    audit_p.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 2 if any contract violation is detected.",
    )
    sub.add_parser("floor", help="Compute honest 1/N clean-period resolution floor.")
    sub.add_parser("translate", help="Translate MWMBR policy to CloudWatch Metric Math JSON.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            return _cmd_compare(args.policy)
        if args.command == "audit-contracts":
            return _cmd_audit_contracts(args.policy, strict=args.strict)
        if args.command == "floor":
            return _cmd_floor(args.policy)
        if args.command == "translate":
            return _cmd_translate(args.policy)
    except (PolicyError, FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
