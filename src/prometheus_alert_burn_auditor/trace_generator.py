"""Deterministic 30-day minute-resolution banking traffic and fault trace generator.

Synthesizes realistic diurnal payment-API request volumes alongside labeled
harmless transient spikes, fast SLO-burning outages, medium degradations,
and chronic sub-1% slow-burn leaks for reproducible offline alert auditing.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from prometheus_alert_burn_auditor.config import AuditPolicy


@dataclass(frozen=True)
class MinuteSample:
    """Single minute of aggregated banking API traffic and 5xx errors."""

    minute_index: int
    requests: int
    errors: int


@dataclass(frozen=True)
class InjectedEvent:
    """Ground-truth fault or transient spike injected into the 30-day trace."""

    event_id: str
    kind: str
    start_minute: int
    end_minute: int
    error_rate: float
    should_page: bool
    should_ticket: bool


@dataclass(frozen=True)
class GeneratedTrace:
    """Complete deterministic 30-day trace with labeled ground-truth events."""

    service_name: str
    seed: int
    window_minutes: int
    samples: tuple[MinuteSample, ...]
    events: tuple[InjectedEvent, ...]


def _diurnal_rpm(minute_index: int, rpm_day: int, rpm_night: int) -> float:
    """Smooth 24-hour sinusoidal traffic curve peaking mid-afternoon."""
    minute_of_day = minute_index % 1440
    phase = (minute_of_day - 360) * (2.0 * math.pi / 1440.0)
    weight = 0.5 * (1.0 + math.sin(phase))
    return rpm_night + weight * (rpm_day - rpm_night)


def _schedule_events(policy: AuditPolicy) -> list[InjectedEvent]:
    """Place non-overlapping spikes, outages, degradations, and chronic leak."""
    cfg = policy.trace_generation
    total_minutes = policy.slo.window_minutes
    events: list[InjectedEvent] = []

    # Fast outages placed in business hours on days 3, 9, 15, 21.
    fast_starts = [
        day * 1440 + 660
        for day in (3, 9, 15, 21)[: cfg.fast_outage_count]
    ]
    for idx, start in enumerate(fast_starts):
        end = min(total_minutes, start + cfg.fast_outage_duration_minutes)
        events.append(
            InjectedEvent(
                event_id=f"fast_outage_{idx + 1}",
                kind="fast_outage",
                start_minute=start,
                end_minute=end,
                error_rate=cfg.fast_outage_error_rate,
                should_page=True,
                should_ticket=True,
            )
        )

    # Medium degradations placed on days 6 and 18.
    medium_starts = [
        day * 1440 + 720
        for day in (6, 18)[: cfg.medium_degradation_count]
    ]
    for idx, start in enumerate(medium_starts):
        end = min(total_minutes, start + cfg.medium_degradation_duration_minutes)
        events.append(
            InjectedEvent(
                event_id=f"medium_degradation_{idx + 1}",
                kind="medium_degradation",
                start_minute=start,
                end_minute=end,
                error_rate=cfg.medium_degradation_error_rate,
                should_page=True,
                should_ticket=True,
            )
        )

    # Chronic sub-1% slow-burn leak placed in the final 4 days (days 25 to 28).
    if cfg.chronic_slow_leak_duration_minutes > 0:
        leak_start = 25 * 1440
        leak_end = min(total_minutes, leak_start + cfg.chronic_slow_leak_duration_minutes)
        events.append(
            InjectedEvent(
                event_id="chronic_slow_leak_1",
                kind="chronic_slow_leak",
                start_minute=leak_start,
                end_minute=leak_end,
                error_rate=cfg.chronic_slow_leak_error_rate,
                should_page=False,
                should_ticket=True,
            )
        )

    # Harmless 2-minute transient spikes distributed across days 1 to 24,
    # strictly avoiding overlap with real outages or degradations.
    occupied = [(ev.start_minute - 120, ev.end_minute + 120) for ev in events]
    spike_idx = 0
    candidate = 480
    step = max(180, (24 * 1440) // max(1, cfg.transient_spike_count + 2))
    while spike_idx < cfg.transient_spike_count and candidate + 10 < 24 * 1440:
        end = candidate + cfg.transient_spike_duration_minutes
        overlaps = any(not (end < s or candidate > e) for s, e in occupied)
        if not overlaps:
            events.append(
                InjectedEvent(
                    event_id=f"transient_spike_{spike_idx + 1}",
                    kind="transient_spike",
                    start_minute=candidate,
                    end_minute=end,
                    error_rate=cfg.transient_spike_error_rate,
                    should_page=False,
                    should_ticket=False,
                )
            )
            occupied.append((candidate - 60, end + 60))
            spike_idx += 1
        candidate += step

    events.sort(key=lambda ev: ev.start_minute)
    return events


def generate_banking_trace(policy: AuditPolicy) -> GeneratedTrace:
    """Generate the full seeded 30-day minute-resolution banking traffic trace."""
    cfg = policy.trace_generation
    rng = random.Random(cfg.seed)
    total_minutes = policy.slo.window_minutes
    events = _schedule_events(policy)

    override_rate: list[float] = [cfg.baseline_error_rate] * total_minutes
    for ev in events:
        for minute in range(ev.start_minute, ev.end_minute):
            if ev.error_rate > override_rate[minute]:
                override_rate[minute] = ev.error_rate

    samples: list[MinuteSample] = []
    for minute in range(total_minutes):
        mean_rpm = _diurnal_rpm(minute, cfg.base_rpm_day, cfg.base_rpm_night)
        jitter = rng.uniform(0.95, 1.05)
        requests = max(100, int(round(mean_rpm * jitter)))
        rate = override_rate[minute]
        errors = int(round(requests * rate))
        samples.append(MinuteSample(minute_index=minute, requests=requests, errors=errors))

    return GeneratedTrace(
        service_name=policy.service_name,
        seed=cfg.seed,
        window_minutes=total_minutes,
        samples=tuple(samples),
        events=tuple(events),
    )


def generate_flapping_outage_trace(policy: AuditPolicy) -> GeneratedTrace:
    """Generate a focused 180-minute trace with a mid-outage short-window dip.

    Reproduces the war-story bug where a 6-minute partial failover dip during a
    sustained fast-burn outage causes a naive MWMBR evaluator (without hold-down
    hysteresis) to prematurely resolve and re-page on the same incident.
    """
    cfg = policy.trace_generation
    window_minutes = 180
    samples: list[MinuteSample] = []
    for minute in range(window_minutes):
        requests = cfg.base_rpm_day
        if 60 <= minute < 85:
            rate = cfg.fast_outage_error_rate
        elif 85 <= minute < 91:
            # Partial failover dip: below 7.2% short-window gate, while 60m
            # long-window average remains above 7.2%.
            rate = 0.02
        elif 91 <= minute < 105:
            rate = cfg.fast_outage_error_rate
        else:
            rate = cfg.baseline_error_rate
        errors = int(round(requests * rate))
        samples.append(MinuteSample(minute_index=minute, requests=requests, errors=errors))

    event = InjectedEvent(
        event_id="flapping_fast_outage_1",
        kind="fast_outage",
        start_minute=60,
        end_minute=105,
        error_rate=cfg.fast_outage_error_rate,
        should_page=True,
        should_ticket=True,
    )
    return GeneratedTrace(
        service_name=policy.service_name,
        seed=cfg.seed,
        window_minutes=window_minutes,
        samples=tuple(samples),
        events=(event,),
    )
