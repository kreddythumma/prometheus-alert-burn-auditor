"""Property-based unit tests for cardinality and cross-stack contract auditing."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from prometheus_alert_burn_auditor.cardinality import (
    audit_all_contracts,
    audit_cloudwatch_alarms,
    audit_java_filter,
    audit_logback_config,
    audit_prometheus_rules,
    compute_base_series,
    estimate_series_impact,
)
from prometheus_alert_burn_auditor.config import load_policy

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "config" / "policy.json"


class TestCardinalityAuditor(unittest.TestCase):
    """Verify Prometheus, CloudWatch, Logback, and Java contract auditing."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.policy = load_policy(POLICY_PATH)

    def test_base_bounded_series_equals_product_of_bounded_dimensions(self) -> None:
        self.assertEqual(compute_base_series(self.policy), 96)

    def test_adding_user_id_multiplies_series_by_configured_cardinality(self) -> None:
        series, ram_mb, cw_usd = estimate_series_impact(["user_id"], self.policy)
        self.assertEqual(series, 96 * 250000)
        self.assertGreater(ram_mb, 70000.0)
        self.assertEqual(cw_usd, 7200000.0)

    def test_unknown_bounded_label_does_not_multiply_series(self) -> None:
        series, _, _ = estimate_series_impact(["region"], self.policy)
        self.assertEqual(series, 96)

    def test_prometheus_audit_passes_multiline_mwmbr_rules_and_flags_legacy_rule(self) -> None:
        findings = audit_prometheus_rules(
            ROOT / "contracts" / "prometheus" / "banking_slo_alerts.yml",
            self.policy,
        )
        rules_flagged = {f.rule_or_component for f in findings}
        self.assertEqual(rules_flagged, {"LegacyPaymentHighErrorRateStatic"})
        types_flagged = {f.finding_type for f in findings}
        self.assertIn("high_cardinality_label", types_flagged)
        self.assertIn("static_single_window_alert", types_flagged)

    def test_prometheus_audit_rejects_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            audit_prometheus_rules("/missing/alerts.yml", self.policy)

    def test_prometheus_audit_rejects_invalid_yaml_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.yml"
            bad.write_text("not_groups: []\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit_prometheus_rules(bad, self.policy)

    def test_cloudwatch_audit_passes_mwmbr_alarm_and_flags_legacy_static_alarm(self) -> None:
        findings = audit_cloudwatch_alarms(
            ROOT / "contracts" / "cloudwatch" / "payment_alarms.json",
            self.policy,
        )
        alarms_flagged = {f.rule_or_component for f in findings}
        self.assertEqual(alarms_flagged, {"LegacyPayments-Static5m-1Pct"})
        types_flagged = {f.finding_type for f in findings}
        self.assertIn("high_cardinality_dimension", types_flagged)
        self.assertIn("static_single_period_alarm", types_flagged)

    def test_cloudwatch_audit_rejects_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            audit_cloudwatch_alarms("/missing/alarms.json", self.policy)

    def test_cloudwatch_audit_rejects_invalid_alarms_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"Alarms": "not-a-list"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                audit_cloudwatch_alarms(bad, self.policy)

    def test_logback_audit_passes_compliant_structured_json_config(self) -> None:
        findings = audit_logback_config(
            ROOT / "contracts" / "logback" / "logback-spring.xml",
            self.policy,
        )
        self.assertEqual(findings, [])

    def test_logback_audit_flags_missing_mdc_correlation_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "logback.xml"
            xml.write_text(
                "<configuration><pattern>%msg%n</pattern></configuration>",
                encoding="utf-8",
            )
            findings = audit_logback_config(xml, self.policy)
            self.assertEqual(len(findings), 4)

    def test_logback_audit_rejects_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            audit_logback_config("/missing/logback.xml", self.policy)

    def test_java_filter_audit_passes_compliant_structured_metric_filter(self) -> None:
        findings = audit_java_filter(
            ROOT / "contracts" / "java" / "StructuredMetricFilter.java",
            self.policy,
        )
        self.assertEqual(findings, [])

    def test_java_filter_audit_flags_missing_tag_allowlist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            java = Path(tmp) / "BadFilter.java"
            java.write_text("public class BadFilter {}", encoding="utf-8")
            findings = audit_java_filter(java, self.policy)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].finding_type, "missing_tag_allowlist")

    def test_java_filter_audit_rejects_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            audit_java_filter("/missing/Filter.java", self.policy)

    def test_audit_all_contracts_aggregates_findings_and_worst_case_multiplier(self) -> None:
        report = audit_all_contracts(
            self.policy,
            prometheus_path=ROOT / "contracts" / "prometheus" / "banking_slo_alerts.yml",
            cloudwatch_path=ROOT / "contracts" / "cloudwatch" / "payment_alarms.json",
            logback_path=ROOT / "contracts" / "logback" / "logback-spring.xml",
            java_path=ROOT / "contracts" / "java" / "StructuredMetricFilter.java",
        )
        self.assertFalse(report.passed)
        self.assertEqual(len(report.findings), 4)
        self.assertEqual(report.worst_series_multiplier, 300_000_000_000)


if __name__ == "__main__":
    unittest.main()
