"""Property-based unit tests for deterministic 30-day banking trace synthesis."""

from __future__ import annotations

import unittest
from pathlib import Path

from prometheus_alert_burn_auditor.config import load_policy
from prometheus_alert_burn_auditor.trace_generator import (
    generate_banking_trace,
    generate_flapping_outage_trace,
)

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "config" / "policy.json"


class TestTraceGenerator(unittest.TestCase):
    """Verify determinism, diurnal shape, and event labeling of generated traces."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.policy = load_policy(POLICY_PATH)
        cls.trace = generate_banking_trace(cls.policy)

    def test_generated_trace_covers_full_thirty_day_window(self) -> None:
        self.assertEqual(len(self.trace.samples), 43200)
        self.assertEqual(self.trace.window_minutes, 43200)

    def test_trace_generation_is_bitwise_deterministic_for_same_seed(self) -> None:
        second = generate_banking_trace(self.policy)
        self.assertEqual(self.trace.samples, second.samples)
        self.assertEqual(self.trace.events, second.events)

    def test_every_minute_sample_has_non_negative_errors_bounded_by_requests(self) -> None:
        for sample in self.trace.samples:
            self.assertGreater(sample.requests, 0)
            self.assertGreaterEqual(sample.errors, 0)
            self.assertLessEqual(sample.errors, sample.requests)

    def test_minute_indices_are_strictly_contiguous_from_zero(self) -> None:
        self.assertEqual(self.trace.samples[0].minute_index, 0)
        self.assertEqual(self.trace.samples[-1].minute_index, 43199)

    def test_diurnal_traffic_peaks_higher_at_midday_than_overnight(self) -> None:
        midday_rpm = self.trace.samples[720].requests
        night_rpm = self.trace.samples[0].requests
        self.assertGreater(midday_rpm, night_rpm * 2)

    def test_expected_count_of_transient_spikes_is_injected(self) -> None:
        spikes = [ev for ev in self.trace.events if ev.kind == "transient_spike"]
        self.assertEqual(len(spikes), self.policy.trace_generation.transient_spike_count)

    def test_transient_spikes_are_labeled_not_to_page_or_ticket(self) -> None:
        spikes = [ev for ev in self.trace.events if ev.kind == "transient_spike"]
        for ev in spikes:
            self.assertFalse(ev.should_page)
            self.assertFalse(ev.should_ticket)

    def test_expected_count_of_fast_outages_is_injected(self) -> None:
        fast = [ev for ev in self.trace.events if ev.kind == "fast_outage"]
        self.assertEqual(len(fast), self.policy.trace_generation.fast_outage_count)
        self.assertTrue(all(ev.should_page for ev in fast))

    def test_expected_count_of_medium_degradations_is_injected(self) -> None:
        med = [ev for ev in self.trace.events if ev.kind == "medium_degradation"]
        self.assertEqual(len(med), self.policy.trace_generation.medium_degradation_count)
        self.assertTrue(all(ev.should_page for ev in med))

    def test_chronic_slow_leak_is_labeled_ticket_only_not_page(self) -> None:
        leaks = [ev for ev in self.trace.events if ev.kind == "chronic_slow_leak"]
        self.assertEqual(len(leaks), 1)
        self.assertFalse(leaks[0].should_page)
        self.assertTrue(leaks[0].should_ticket)

    def test_events_are_sorted_chronologically_without_overlapping_spikes(self) -> None:
        starts = [ev.start_minute for ev in self.trace.events]
        self.assertEqual(starts, sorted(starts))
        for prev, curr in zip(self.trace.events, self.trace.events[1:]):
            self.assertLessEqual(prev.end_minute, curr.start_minute)

    def test_injected_fast_outage_minutes_reflect_configured_error_rate(self) -> None:
        fast = next(ev for ev in self.trace.events if ev.kind == "fast_outage")
        sample = self.trace.samples[fast.start_minute]
        observed = sample.errors / sample.requests
        self.assertAlmostEqual(
            observed,
            self.policy.trace_generation.fast_outage_error_rate,
            delta=0.002,
        )

    def test_flapping_outage_trace_contains_mid_outage_partial_failover_dip(self) -> None:
        flap = generate_flapping_outage_trace(self.policy)
        self.assertEqual(len(flap.samples), 180)
        self.assertEqual(len(flap.events), 1)
        hot_rate = flap.samples[70].errors / flap.samples[70].requests
        dip_rate = flap.samples[88].errors / flap.samples[88].requests
        resumed_rate = flap.samples[95].errors / flap.samples[95].requests
        self.assertGreater(hot_rate, 0.20)
        self.assertLess(dip_rate, 0.03)
        self.assertGreater(resumed_rate, 0.20)

    def test_service_name_and_seed_are_preserved_on_generated_trace(self) -> None:
        self.assertEqual(self.trace.service_name, self.policy.service_name)
        self.assertEqual(self.trace.seed, self.policy.trace_generation.seed)


if __name__ == "__main__":
    unittest.main()
