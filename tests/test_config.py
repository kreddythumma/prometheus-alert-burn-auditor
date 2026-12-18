"""Property-based unit tests for policy configuration loading and validation."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from prometheus_alert_burn_auditor.config import PolicyError, load_policy, parse_policy

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "config" / "policy.json"


class TestPolicyConfig(unittest.TestCase):
    """Verify boundary validation and immutability of AuditPolicy loading."""

    def setUp(self) -> None:
        self.raw = json.loads(POLICY_PATH.read_text(encoding="utf-8"))

    def test_default_policy_file_loads_successfully(self) -> None:
        policy = load_policy(POLICY_PATH)
        self.assertEqual(policy.service_name, "core-banking-payments-api")
        self.assertEqual(policy.slo.window_minutes, 43200)
        self.assertEqual(len(policy.mwmbr_tiers), 3)

    def test_missing_policy_file_raises_policy_error(self) -> None:
        with self.assertRaises(PolicyError):
            load_policy("/nonexistent/path/policy.json")

    def test_malformed_json_file_raises_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(bad)

    def test_non_dict_root_payload_is_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            parse_policy([])  # type: ignore[arg-type]

    def test_empty_service_name_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["service_name"] = "   "
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_missing_required_root_section_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        del raw["slo"]
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_target_availability_out_of_unit_interval_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["slo"]["target_availability"] = 1.0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_slo_window_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["slo"]["window_minutes"] = 0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_inconsistent_error_budget_rate_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["slo"]["error_budget_rate"] = 0.02
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_trace_rpm_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["trace_generation"]["base_rpm_day"] = 0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_night_rpm_exceeding_day_rpm_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["trace_generation"]["base_rpm_night"] = 9999
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_static_window_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["static_threshold"]["window_minutes"] = 0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_static_threshold_outside_unit_interval_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["static_threshold"]["error_rate_threshold"] = 1.5
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_empty_mwmbr_tiers_list_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["mwmbr_tiers"] = []
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_tier_burn_rate_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["mwmbr_tiers"][0]["burn_rate"] = 0.0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_tier_window_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["mwmbr_tiers"][0]["short_window_minutes"] = 0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_short_window_not_smaller_than_long_window_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["mwmbr_tiers"][0]["short_window_minutes"] = 60
        raw["mwmbr_tiers"][0]["long_window_minutes"] = 60
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_negative_min_resolve_minutes_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["mwmbr_tiers"][0]["min_resolve_minutes"] = -1
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_max_allowed_series_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["cardinality_policy"]["max_allowed_series_per_metric"] = 0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_non_positive_clean_window_minutes_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["resolution_floor"]["clean_window_minutes"] = 0
        with self.assertRaises(PolicyError):
            parse_policy(raw)

    def test_invalid_real_incident_base_rate_is_rejected(self) -> None:
        raw = copy.deepcopy(self.raw)
        raw["resolution_floor"]["real_incident_base_rate"] = 1.0
        with self.assertRaises(PolicyError):
            parse_policy(raw)


if __name__ == "__main__":
    unittest.main()
