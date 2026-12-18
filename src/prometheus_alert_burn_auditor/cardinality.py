"""High-cardinality label auditor and cross-stack contract verifier.

Audits Prometheus YAML rules, Amazon CloudWatch JSON alarms, SLF4J/Logback XML
patterns, and Java metric filters to detect unbounded label explosions
(user_id, trace_id, account_number) and legacy single-window static thresholds.
"""

from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import yaml

from prometheus_alert_burn_auditor.config import AuditPolicy


@dataclass(frozen=True)
class ContractFinding:
    """Single audit finding from a Prometheus, CloudWatch, Logback, or Java file."""

    source_file: str
    rule_or_component: str
    severity: str
    finding_type: str
    detail: str
    estimated_series: int
    estimated_tsdb_ram_mb: float
    estimated_cloudwatch_monthly_usd: float


@dataclass(frozen=True)
class CardinalityAuditReport:
    """Aggregated findings across all observability contract files."""

    base_bounded_series: int
    max_allowed_series: int
    findings: tuple[ContractFinding, ...]
    worst_series_count: int
    worst_series_multiplier: int
    worst_tsdb_ram_gb: float
    worst_cloudwatch_monthly_usd: float
    passed: bool


def compute_base_series(policy: AuditPolicy) -> int:
    """Compute active series count from bounded low-cardinality labels."""
    return math.prod(policy.cardinality_policy.base_bounded_cardinality.values())


def estimate_series_impact(
    labels: list[str],
    policy: AuditPolicy,
) -> tuple[int, float, float]:
    """Compute active series, TSDB RAM (MB), and CloudWatch monthly USD."""
    cp = policy.cardinality_policy
    series = compute_base_series(policy)
    for label in labels:
        if label in cp.forbidden_high_cardinality_labels:
            series *= cp.forbidden_high_cardinality_labels[label]
    ram_mb = round((series * cp.bytes_per_active_series) / (1024 * 1024), 2)
    cw_usd = round(series * cp.cloudwatch_usd_per_metric_month, 2)
    return series, ram_mb, cw_usd


def audit_prometheus_rules(
    rules_path: str | Path,
    policy: AuditPolicy,
) -> list[ContractFinding]:
    """Audit Prometheus alert YAML for unbounded labels and single-window rules."""
    path = Path(rules_path)
    if not path.is_file():
        raise FileNotFoundError(f"Prometheus rules file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "groups" not in data:
        raise ValueError(f"Invalid Prometheus rules structure in {path}")

    forbidden = set(policy.cardinality_policy.forbidden_high_cardinality_labels)
    findings: list[ContractFinding] = []
    base_series = compute_base_series(policy)

    for group in data.get("groups", []):
        for rule in group.get("rules", []):
            alert_name = str(rule.get("alert", "unnamed_alert"))
            expr = str(rule.get("expr", ""))
            found_labels = sorted(
                label for label in forbidden if re.search(rf"\b{re.escape(label)}\b", expr)
            )
            if found_labels:
                series, ram_mb, cw_usd = estimate_series_impact(found_labels, policy)
                findings.append(
                    ContractFinding(
                        source_file=str(path),
                        rule_or_component=alert_name,
                        severity="critical",
                        finding_type="high_cardinality_label",
                        detail=(
                            f"Unbounded labels {found_labels} multiply series "
                            f"from {base_series} to {series}"
                        ),
                        estimated_series=series,
                        estimated_tsdb_ram_mb=ram_mb,
                        estimated_cloudwatch_monthly_usd=cw_usd,
                    )
                )

            # Check for multi-window confirmation ('and' combining two rate windows).
            rate_windows = re.findall(r"\[(\d+[mhd])\]", expr)
            unique_windows = sorted(set(rate_windows))
            if not re.search(r"\band\b", expr, re.IGNORECASE) or len(unique_windows) < 2:
                findings.append(
                    ContractFinding(
                        source_file=str(path),
                        rule_or_component=alert_name,
                        severity="high",
                        finding_type="static_single_window_alert",
                        detail=(
                            f"Single-window rule ({unique_windows}) lacks dual-window "
                            "burn-rate confirmation"
                        ),
                        estimated_series=base_series,
                        estimated_tsdb_ram_mb=0.0,
                        estimated_cloudwatch_monthly_usd=0.0,
                    )
                )

    return findings


def audit_cloudwatch_alarms(
    alarms_path: str | Path,
    policy: AuditPolicy,
) -> list[ContractFinding]:
    """Audit Amazon CloudWatch alarm JSON for unbounded dimensions and static rules."""
    path = Path(alarms_path)
    if not path.is_file():
        raise FileNotFoundError(f"CloudWatch alarms file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    alarms = data.get("Alarms")
    if not isinstance(alarms, list):
        raise ValueError(f"Invalid CloudWatch alarms payload in {path}")

    forbidden = set(policy.cardinality_policy.forbidden_high_cardinality_labels)
    findings: list[ContractFinding] = []
    base_series = compute_base_series(policy)

    for alarm in alarms:
        name = str(alarm.get("AlarmName", "unnamed_alarm"))
        metrics = alarm.get("Metrics", [])
        periods: set[int] = set()
        found_dims: set[str] = set()
        has_math_and = False

        for metric in metrics:
            expr = str(metric.get("Expression", ""))
            if "AND" in expr.upper():
                has_math_and = True
            stat = metric.get("MetricStat", {})
            if isinstance(stat, dict) and "Period" in stat:
                periods.add(int(stat["Period"]))
                for dim in stat.get("Metric", {}).get("Dimensions", []):
                    dim_name = str(dim.get("Name", ""))
                    if dim_name in forbidden:
                        found_dims.add(dim_name)

        if found_dims:
            dims_list = sorted(found_dims)
            series, ram_mb, cw_usd = estimate_series_impact(dims_list, policy)
            findings.append(
                ContractFinding(
                    source_file=str(path),
                    rule_or_component=name,
                    severity="critical",
                    finding_type="high_cardinality_dimension",
                    detail=(
                        f"Unbounded CloudWatch dimensions {dims_list} multiply "
                        f"custom metrics to {series}"
                    ),
                    estimated_series=series,
                    estimated_tsdb_ram_mb=ram_mb,
                    estimated_cloudwatch_monthly_usd=cw_usd,
                )
            )

        if not has_math_and or len(periods) < 2:
            findings.append(
                ContractFinding(
                    source_file=str(path),
                    rule_or_component=name,
                    severity="high",
                    finding_type="static_single_period_alarm",
                    detail=(
                        f"CloudWatch alarm uses single period {sorted(periods)}s "
                        "without dual-window Metric Math AND gate"
                    ),
                    estimated_series=base_series,
                    estimated_tsdb_ram_mb=0.0,
                    estimated_cloudwatch_monthly_usd=0.0,
                )
            )

    return findings


def audit_logback_config(
    logback_path: str | Path,
    policy: AuditPolicy,
) -> list[ContractFinding]:
    """Verify SLF4J/Logback XML carries trace_id and user_id in MDC log patterns."""
    path = Path(logback_path)
    if not path.is_file():
        raise FileNotFoundError(f"Logback config not found: {path}")
    tree = ET.parse(path)
    root = tree.getroot()
    patterns = [elem.text or "" for elem in root.findall(".//pattern")]
    combined = "\n".join(patterns)
    findings: list[ContractFinding] = []
    base_series = compute_base_series(policy)

    for required_mdc in ("trace_id", "user_id", "endpoint", "status_class"):
        if f"%X{{{required_mdc}" not in combined:
            findings.append(
                ContractFinding(
                    source_file=str(path),
                    rule_or_component="JSON_STDOUT",
                    severity="medium",
                    finding_type="missing_mdc_correlation_key",
                    detail=f"Logback encoder pattern missing MDC key '{required_mdc}'",
                    estimated_series=base_series,
                    estimated_tsdb_ram_mb=0.0,
                    estimated_cloudwatch_monthly_usd=0.0,
                )
            )
    return findings


def audit_java_filter(
    java_path: str | Path,
    policy: AuditPolicy,
) -> list[ContractFinding]:
    """Verify Java filter restricts metric tags and routes IDs to MDC."""
    path = Path(java_path)
    if not path.is_file():
        raise FileNotFoundError(f"Java filter file not found: {path}")
    source = path.read_text(encoding="utf-8")
    findings: list[ContractFinding] = []
    base_series = compute_base_series(policy)

    if "ALLOWED_METRIC_TAGS" not in source or "MDC_ONLY_KEYS" not in source:
        findings.append(
            ContractFinding(
                source_file=str(path),
                rule_or_component="StructuredMetricFilter",
                severity="high",
                finding_type="missing_tag_allowlist",
                detail="Java filter must define ALLOWED_METRIC_TAGS and MDC_ONLY_KEYS",
                estimated_series=base_series,
                estimated_tsdb_ram_mb=0.0,
                estimated_cloudwatch_monthly_usd=0.0,
            )
        )
    return findings


def audit_all_contracts(
    policy: AuditPolicy,
    prometheus_path: str | Path = "contracts/prometheus/banking_slo_alerts.yml",
    cloudwatch_path: str | Path = "contracts/cloudwatch/payment_alarms.json",
    logback_path: str | Path = "contracts/logback/logback-spring.xml",
    java_path: str | Path = "contracts/java/StructuredMetricFilter.java",
) -> CardinalityAuditReport:
    """Run all four contract audits and summarize worst-case cardinality impact."""
    findings: list[ContractFinding] = []
    findings.extend(audit_prometheus_rules(prometheus_path, policy))
    findings.extend(audit_cloudwatch_alarms(cloudwatch_path, policy))
    findings.extend(audit_logback_config(logback_path, policy))
    findings.extend(audit_java_filter(java_path, policy))

    base_series = compute_base_series(policy)
    worst_series = max((f.estimated_series for f in findings), default=base_series)
    worst_multiplier = worst_series // base_series if base_series > 0 else 1
    worst_ram_mb = max((f.estimated_tsdb_ram_mb for f in findings), default=0.0)
    worst_cw = max((f.estimated_cloudwatch_monthly_usd for f in findings), default=0.0)

    return CardinalityAuditReport(
        base_bounded_series=base_series,
        max_allowed_series=policy.cardinality_policy.max_allowed_series_per_metric,
        findings=tuple(findings),
        worst_series_count=worst_series,
        worst_series_multiplier=worst_multiplier,
        worst_tsdb_ram_gb=round(worst_ram_mb / 1024.0, 2),
        worst_cloudwatch_monthly_usd=round(worst_cw, 2),
        passed=len(findings) == 0,
    )
