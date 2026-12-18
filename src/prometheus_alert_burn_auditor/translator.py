"""Prometheus MWMBR to Amazon CloudWatch Metric Math alarm translator.

Converts policy-defined Prometheus multi-window burn-rate tiers into valid
Amazon CloudWatch Metric Math alarm JSON payloads using dual-period AND gates.
"""

from __future__ import annotations

from typing import Any

from prometheus_alert_burn_auditor.config import AuditPolicy, BurnRateTier


def _build_metric_stat(
    metric_id: str,
    namespace: str,
    metric_name: str,
    service_name: str,
    period_seconds: int,
) -> dict[str, Any]:
    return {
        "Id": metric_id,
        "MetricStat": {
            "Metric": {
                "Namespace": namespace,
                "MetricName": metric_name,
                "Dimensions": [{"Name": "Service", "Value": service_name}],
            },
            "Period": period_seconds,
            "Stat": "Sum",
        },
        "ReturnData": False,
    }


def translate_tier_to_cloudwatch(
    tier: BurnRateTier,
    policy: AuditPolicy,
    namespace: str = "Banking/PaymentsAPI",
) -> dict[str, Any]:
    """Translate one BurnRateTier into an Amazon CloudWatch Metric Math alarm."""
    threshold = round(tier.burn_rate * policy.slo.error_budget_rate, 6)
    long_sec = tier.long_window_minutes * 60
    short_sec = tier.short_window_minutes * 60

    expr = (
        f"IF((err_long / MAX([req_long, 1])) > {threshold} "
        f"AND (err_short / MAX([req_short, 1])) > {threshold}, 1, 0)"
    )

    return {
        "AlarmName": f"{policy.service_name}-{tier.name}",
        "AlarmDescription": (
            f"MWMBR {tier.name} ({tier.burn_rate}x burn, "
            f"{tier.long_window_minutes}m/{tier.short_window_minutes}m)"
        ),
        "ComparisonOperator": "GreaterThanThreshold",
        "EvaluationPeriods": 2 if tier.severity == "page" else 3,
        "Threshold": 0,
        "TreatMissingData": "notBreaching",
        "Metrics": [
            _build_metric_stat(
                "err_long", namespace, "Http5xxCount", policy.service_name, long_sec
            ),
            _build_metric_stat(
                "req_long", namespace, "HttpRequestCount", policy.service_name, long_sec
            ),
            _build_metric_stat(
                "err_short", namespace, "Http5xxCount", policy.service_name, short_sec
            ),
            _build_metric_stat(
                "req_short", namespace, "HttpRequestCount", policy.service_name, short_sec
            ),
            {
                "Id": "burn_gate",
                "Expression": expr,
                "Label": f"BurnGate_{tier.name}",
                "ReturnData": True,
            },
        ],
    }


def translate_prometheus_to_cloudwatch(
    policy: AuditPolicy,
    namespace: str = "Banking/PaymentsAPI",
) -> dict[str, Any]:
    """Translate all configured MWMBR tiers into a CloudWatch Alarms JSON bundle."""
    return {
        "Alarms": [
            translate_tier_to_cloudwatch(tier, policy, namespace=namespace)
            for tier in policy.mwmbr_tiers
        ]
    }
