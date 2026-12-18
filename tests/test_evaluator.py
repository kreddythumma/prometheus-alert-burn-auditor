"""Property-based unit tests for static threshold, MWMBR, flapping, and 1/N floor."""

from __future__ import annotations

import unittest
from pathlib import Path

from prometheus_alert_burn_auditor.config import load_policy
from prometheus_alert_burn_auditor.evaluator import (
    compute_resolution_floor,
    evaluate_mwmbr,
    evaluate_static_threshold,
)
from prometheus_alert_burn_auditor.trace_generator import (
    GeneratedTrace,
    InjectedEvent,
    MinuteSample,
    generate_banking_trace,
    generate_flapping_outage_trace,
)

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "config" / "policy.json"


class TestAlertEvaluator(unittest.TestCase):
    """Verify static vs MWMBR evaluation, war-story flapping fix, and 1/N floor."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.policy = load_policy(POLICY_PATH)
        cls.trace = generate_banking_trace(cls.policy)
        cls.static_res = evaluate_static_threshold(cls.trace, cls.policy)
        cls.mwmbr_res = evaluate_mwmbr(cls.trace, cls.policy, use_hysteresis=True)

    def test_static_threshold_suffers_false_page_storm_on_transient_spikes(self) -> None:
        self.assertEqual(
            self.static_res.false_positive_pages,
            self.policy.trace_generation.transient_spike_count,
        )
        self.assertLess(self.static_res.page_precision, 0.25)

    def test_static_threshold_misses_sub_one_percent_chronic_slow_burn_leak(self) -> None:
        self.assertFalse(self.static_res.chronic_leak_detected)
        self.assertIsNone(self.static_res.chronic_leak_detection_delay_min)

    def test_mwmbr_eliminates_all_false_positive_pages_on_two_minute_spikes(self) -> None:
        self.assertEqual(self.mwmbr_res.false_positive_pages, 0)
        self.assertEqual(self.mwmbr_res.page_precision, 1.0)

    def test_mwmbr_achieves_full_recall_on_real_page_incidents(self) -> None:
        expected_real = (
            self.policy.trace_generation.fast_outage_count
            + self.policy.trace_generation.medium_degradation_count
        )
        self.assertEqual(self.mwmbr_res.true_positive_pages, expected_real)
        self.assertEqual(self.mwmbr_res.missed_page_incidents, 0)
        self.assertEqual(self.mwmbr_res.page_recall, 1.0)
        self.assertEqual(self.mwmbr_res.page_f1, 1.0)

    def test_mwmbr_pays_measurable_detection_delay_on_fast_outages_vs_static(self) -> None:
        self.assertIsNotNone(self.static_res.mean_fast_detection_delay_min)
        self.assertIsNotNone(self.mwmbr_res.mean_fast_detection_delay_min)
        assert self.static_res.mean_fast_detection_delay_min is not None
        assert self.mwmbr_res.mean_fast_detection_delay_min is not None
        self.assertGreater(
            self.mwmbr_res.mean_fast_detection_delay_min,
            self.static_res.mean_fast_detection_delay_min,
        )

    def test_mwmbr_catches_chronic_slow_leak_only_via_ticket_tier_with_long_delay(self) -> None:
        self.assertTrue(self.mwmbr_res.chronic_leak_detected)
        self.assertGreaterEqual(self.mwmbr_res.ticket_alerts, 1)
        assert self.mwmbr_res.chronic_leak_detection_delay_min is not None
        # Uncomfortable truth: a 0.6% leak takes > 48 hours to cross 72h 1x burn.
        self.assertGreater(self.mwmbr_res.chronic_leak_detection_delay_min, 2880)

    def test_war_story_regression_naive_short_window_reset_flaps_during_dip(self) -> None:
        """Pinned regression test for premature alert clearing on a 6-minute dip."""
        flap_trace = generate_flapping_outage_trace(self.policy)
        naive = evaluate_mwmbr(flap_trace, self.policy, use_hysteresis=False)
        fast_eps = [ep for ep in naive.episodes if ep.tier_name == "fast_burn_page"]
        self.assertEqual(len(fast_eps), 2)
        self.assertEqual(naive.flapping_extra_pages, 1)

    def test_war_story_fix_hysteresis_hold_down_prevents_premature_page_clear(self) -> None:
        """Pinned regression test proving min_resolve_minutes holds page across dip."""
        flap_trace = generate_flapping_outage_trace(self.policy)
        fixed = evaluate_mwmbr(flap_trace, self.policy, use_hysteresis=True)
        fast_eps = [ep for ep in fixed.episodes if ep.tier_name == "fast_burn_page"]
        self.assertEqual(len(fast_eps), 1)
        self.assertEqual(fixed.flapping_extra_pages, 0)

    def test_resolution_floor_never_reports_zero_fpr_on_finite_clean_sample(self) -> None:
        floor = compute_resolution_floor(self.trace, self.mwmbr_res, self.policy)
        self.assertEqual(floor.false_positives_observed, 0)
        self.assertEqual(floor.measured_fpr, 0.0)
        self.assertGreater(floor.resolution_floor_fpr, 0.0)
        self.assertAlmostEqual(
            floor.resolution_floor_fpr,
            1.0 / floor.clean_windows_observed,
            places=6,
        )

    def test_resolution_floor_exposes_precision_drop_at_one_percent_base_rate(self) -> None:
        floor = compute_resolution_floor(self.trace, self.mwmbr_res, self.policy)
        self.assertEqual(floor.precision_at_measured_fpr, 1.0)
        self.assertLess(floor.precision_at_floor_fpr, 0.90)
        self.assertFalse(floor.claim_supported_by_sample)

    def test_resolution_floor_computes_required_sample_days_beyond_thirty_days(self) -> None:
        floor = compute_resolution_floor(self.trace, self.mwmbr_res, self.policy)
        self.assertGreater(floor.days_needed_for_target_fpr, 30.0)
        self.assertGreater(floor.days_needed_for_target_precision, 30.0)

    def test_resolution_floor_rejects_trace_with_zero_clean_windows(self) -> None:
        short_samples = tuple(MinuteSample(i, 1000, 100) for i in range(60))
        all_incident = InjectedEvent("e1", "fast_outage", 0, 60, 0.1, True, True)
        tiny = GeneratedTrace("svc", 1, 60, short_samples, (all_incident,))
        res = evaluate_mwmbr(tiny, self.policy)
        with self.assertRaises(ValueError):
            compute_resolution_floor(tiny, res, self.policy)

    def test_zero_request_minutes_evaluate_cleanly_without_division_by_zero(self) -> None:
        samples = tuple(MinuteSample(i, 0, 0) for i in range(120))
        empty_trace = GeneratedTrace("svc", 1, 120, samples, ())
        res = evaluate_static_threshold(empty_trace, self.policy)
        self.assertEqual(res.page_alerts, 0)
        self.assertEqual(res.page_precision, 0.0)
        self.assertEqual(res.page_recall, 1.0)

    def test_active_episode_reaching_end_of_trace_is_closed_at_trace_boundary(self) -> None:
        samples = tuple(MinuteSample(i, 1000, 100) for i in range(30))
        ev = InjectedEvent("end_outage", "fast_outage", 0, 30, 0.10, True, True)
        trace = GeneratedTrace("svc", 1, 30, samples, (ev,))
        res = evaluate_static_threshold(trace, self.policy)
        self.assertEqual(len(res.episodes), 1)
        self.assertEqual(res.episodes[0].end_minute, 30)

    def test_evaluation_is_deterministic_across_repeated_calls(self) -> None:
        repeat = evaluate_mwmbr(self.trace, self.policy, use_hysteresis=True)
        self.assertEqual(self.mwmbr_res, repeat)

    def test_mwmbr_has_zero_flapping_on_standard_thirty_day_trace(self) -> None:
        self.assertEqual(self.mwmbr_res.flapping_extra_pages, 0)

    def test_hysteresis_clears_alert_once_long_window_recovers_below_threshold(self) -> None:
        samples = [MinuteSample(i, 1000, 240 if 60 <= i < 85 else 0) for i in range(200)]
        ev = InjectedEvent("rec", "fast_outage", 60, 85, 0.24, True, True)
        trace = GeneratedTrace("svc", 1, 200, tuple(samples), (ev,))
        res = evaluate_mwmbr(trace, self.policy, use_hysteresis=True)
        fast_eps = [ep for ep in res.episodes if ep.tier_name == "fast_burn_page"]
        self.assertEqual(len(fast_eps), 1)
        self.assertLess(fast_eps[0].end_minute, 200)

    def test_hysteresis_clears_alert_when_short_window_stays_below_longer_than_hold_down(
        self,
    ) -> None:
        # 25 min hot, then 20 min at 0% (exceeds 10m hold-down while 60m is still hot).
        samples = [
            MinuteSample(i, 1000, 300 if 60 <= i < 85 else 0)
            for i in range(150)
        ]
        ev = InjectedEvent("hold", "fast_outage", 60, 85, 0.30, True, True)
        trace = GeneratedTrace("svc", 1, 150, tuple(samples), (ev,))
        res = evaluate_mwmbr(trace, self.policy, use_hysteresis=True)
        fast_eps = [ep for ep in res.episodes if ep.tier_name == "fast_burn_page"]
        self.assertEqual(len(fast_eps), 1)
        self.assertLessEqual(fast_eps[0].end_minute, 105)


if __name__ == "__main__":
    unittest.main()
