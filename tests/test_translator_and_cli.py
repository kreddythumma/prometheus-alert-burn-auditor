"""Property-based unit tests for CloudWatch translation and CLI commands."""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from prometheus_alert_burn_auditor.cardinality import audit_cloudwatch_alarms
from prometheus_alert_burn_auditor.cli import main as cli_main
from prometheus_alert_burn_auditor.config import load_policy
from prometheus_alert_burn_auditor.translator import (
    translate_prometheus_to_cloudwatch,
    translate_tier_to_cloudwatch,
)

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "config" / "policy.json"


class TestTranslatorAndCli(unittest.TestCase):
    """Verify Prometheus-to-CloudWatch translation and CLI exit codes/outputs."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.policy = load_policy(POLICY_PATH)

    def test_translation_emits_one_cloudwatch_alarm_per_mwmbr_tier(self) -> None:
        bundle = translate_prometheus_to_cloudwatch(self.policy)
        self.assertEqual(len(bundle["Alarms"]), len(self.policy.mwmbr_tiers))

    def test_translated_alarms_pass_cloudwatch_auditor_with_zero_findings(self) -> None:
        bundle = translate_prometheus_to_cloudwatch(self.policy)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "translated.json"
            out.write_text(json.dumps(bundle), encoding="utf-8")
            findings = audit_cloudwatch_alarms(out, self.policy)
            self.assertEqual(findings, [])

    def test_translated_fast_tier_uses_dual_period_and_gate_expression(self) -> None:
        alarm = translate_tier_to_cloudwatch(self.policy.mwmbr_tiers[0], self.policy)
        gate = next(m for m in alarm["Metrics"] if m["Id"] == "burn_gate")
        self.assertIn("AND", gate["Expression"])
        self.assertIn("0.072", gate["Expression"])
        self.assertEqual(alarm["EvaluationPeriods"], 2)

    def test_translated_slow_ticket_tier_uses_three_evaluation_periods(self) -> None:
        alarm = translate_tier_to_cloudwatch(self.policy.mwmbr_tiers[2], self.policy)
        self.assertEqual(alarm["EvaluationPeriods"], 3)

    def test_translated_alarm_uses_only_bounded_service_dimension(self) -> None:
        alarm = translate_tier_to_cloudwatch(self.policy.mwmbr_tiers[0], self.policy)
        for metric in alarm["Metrics"]:
            if "MetricStat" in metric:
                dims = metric["MetricStat"]["Metric"]["Dimensions"]
                self.assertEqual(
                    dims, [{"Name": "Service", "Value": self.policy.service_name}]
                )

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        prev_cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                code = cli_main(argv)
        finally:
            os.chdir(prev_cwd)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def test_cli_compare_exits_zero_and_prints_comparison_table(self) -> None:
        code, out, err = self._run_cli(["compare"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("Static 5m > 1%", out)
        self.assertIn("MWMBR (3-Tier)", out)
        self.assertIn("3565", out)

    def test_cli_audit_contracts_non_strict_exits_zero_and_reports_findings(self) -> None:
        code, out, _ = self._run_cli(["audit-contracts"])
        self.assertEqual(code, 0)
        self.assertIn("Findings: 4", out)

    def test_cli_audit_contracts_strict_exits_two_on_legacy_violations(self) -> None:
        code, out, _ = self._run_cli(["audit-contracts", "--strict"])
        self.assertEqual(code, 2)
        self.assertIn("LegacyPaymentHighErrorRateStatic", out)

    def test_cli_floor_exits_zero_and_prints_resolution_floor_accounting(self) -> None:
        code, out, _ = self._run_cli(["floor"])
        self.assertEqual(code, 0)
        self.assertIn("1/N floor FPR", out)
        self.assertIn("Claim supported by 30-day sample: no", out)

    def test_cli_translate_exits_zero_and_outputs_valid_json(self) -> None:
        code, out, _ = self._run_cli(["translate"])
        self.assertEqual(code, 0)
        parsed = json.loads(out)
        self.assertEqual(len(parsed["Alarms"]), 3)

    def test_cli_missing_policy_exits_one_with_stderr_message(self) -> None:
        code, _, err = self._run_cli(["--policy", "missing.json", "compare"])
        self.assertEqual(code, 1)
        self.assertIn("ERROR:", err)

    def test_cli_invalid_policy_json_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            code, _, err = self._run_cli(["--policy", str(bad), "compare"])
            self.assertEqual(code, 1)
            self.assertIn("ERROR:", err)

    def test_package_exports_expected_public_symbols(self) -> None:
        import prometheus_alert_burn_auditor as pkg

        self.assertEqual(pkg.__version__, "1.0.0")
        self.assertTrue(callable(pkg.evaluate_mwmbr))
        self.assertTrue(callable(pkg.audit_all_contracts))

    def test_translated_bundle_custom_namespace_is_applied(self) -> None:
        bundle = translate_prometheus_to_cloudwatch(self.policy, namespace="Custom/NS")
        ns = bundle["Alarms"][0]["Metrics"][0]["MetricStat"]["Metric"]["Namespace"]
        self.assertEqual(ns, "Custom/NS")

    def test_cli_compare_accepts_explicit_policy_flag(self) -> None:
        code, out, _ = self._run_cli(["--policy", str(POLICY_PATH), "compare"])
        self.assertEqual(code, 0)
        self.assertIn("core-banking-payments-api", out)


if __name__ == "__main__":
    unittest.main()
