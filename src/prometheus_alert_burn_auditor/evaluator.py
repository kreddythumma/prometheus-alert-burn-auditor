"""Alert policy evaluator for static thresholds, MWMBR tiers, and resolution floors.

Evaluates rolling error-rate windows in O(N) using prefix sums, measures
incident-level precision, recall, false-page counts, detection delays, alert
flapping, and honest 1/N resolution-floor precision at real incident base rates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from prometheus_alert_burn_auditor.config import AuditPolicy, BurnRateTier
from prometheus_alert_burn_auditor.trace_generator import GeneratedTrace, InjectedEvent


@dataclass(frozen=True)
class AlertEpisode:
    """Contiguous interval during which an alert rule stayed firing."""

    tier_name: str
    severity: str
    start_minute: int
    end_minute: int


@dataclass(frozen=True)
class PolicyEvaluationResult:
    """Measured incident-level performance of an alerting policy on a trace."""

    policy_name: str
    total_alerts: int
    page_alerts: int
    ticket_alerts: int
    true_positive_pages: int
    false_positive_pages: int
    missed_page_incidents: int
    page_precision: float
    page_recall: float
    page_f1: float
    flapping_extra_pages: int
    mean_fast_detection_delay_min: float | None
    chronic_leak_detected: bool
    chronic_leak_detection_delay_min: int | None
    episodes: tuple[AlertEpisode, ...]


@dataclass(frozen=True)
class ResolutionFloorReport:
    """Honest 1/N resolution floor and base-rate precision accounting."""

    clean_windows_observed: int
    false_positives_observed: int
    measured_fpr: float
    resolution_floor_fpr: float
    real_incident_base_rate: float
    precision_at_measured_fpr: float
    precision_at_floor_fpr: float
    target_max_fpr: float
    target_min_precision: float
    windows_needed_for_target_fpr: int
    days_needed_for_target_fpr: float
    windows_needed_for_target_precision: int
    days_needed_for_target_precision: float
    claim_supported_by_sample: bool


def _prefix_sums(trace: GeneratedTrace) -> tuple[list[int], list[int]]:
    req_ps = [0] * (len(trace.samples) + 1)
    err_ps = [0] * (len(trace.samples) + 1)
    for idx, sample in enumerate(trace.samples):
        req_ps[idx + 1] = req_ps[idx] + sample.requests
        err_ps[idx + 1] = err_ps[idx] + sample.errors
    return req_ps, err_ps


def _window_error_rate(
    req_ps: list[int],
    err_ps: list[int],
    minute: int,
    window: int,
) -> float:
    end = minute + 1
    start = max(0, end - window)
    req = req_ps[end] - req_ps[start]
    if req <= 0:
        return 0.0
    return (err_ps[end] - err_ps[start]) / req


def _extract_episodes(
    firing_flags: list[bool],
    tier_name: str,
    severity: str,
) -> list[AlertEpisode]:
    episodes: list[AlertEpisode] = []
    start: int | None = None
    for minute, active in enumerate(firing_flags):
        if active and start is None:
            start = minute
        elif not active and start is not None:
            episodes.append(
                AlertEpisode(
                    tier_name=tier_name,
                    severity=severity,
                    start_minute=start,
                    end_minute=minute,
                )
            )
            start = None
    if start is not None:
        episodes.append(
            AlertEpisode(
                tier_name=tier_name,
                severity=severity,
                start_minute=start,
                end_minute=len(firing_flags),
            )
        )
    return episodes


def _episode_matches_event(episode: AlertEpisode, event: InjectedEvent) -> bool:
    """True if an alert episode overlaps or trails an event within 60 minutes."""
    return not (
        episode.end_minute < event.start_minute
        or episode.start_minute > event.end_minute + 60
    )


def _score_episodes(
    policy_name: str,
    episodes: list[AlertEpisode],
    trace: GeneratedTrace,
) -> PolicyEvaluationResult:
    page_episodes = [ep for ep in episodes if ep.severity == "page"]
    ticket_episodes = [ep for ep in episodes if ep.severity == "ticket"]

    page_targets = [ev for ev in trace.events if ev.should_page]
    matched_targets: set[str] = set()
    fp_pages = 0
    tier_hit_counts: dict[tuple[str, str], int] = {}

    for ep in page_episodes:
        matched_any = False
        for ev in page_targets:
            if _episode_matches_event(ep, ev):
                matched_any = True
                key = (ev.event_id, ep.tier_name)
                tier_hit_counts[key] = tier_hit_counts.get(key, 0) + 1
                matched_targets.add(ev.event_id)
        if not matched_any:
            fp_pages += 1

    flapping_extra = sum(count - 1 for count in tier_hit_counts.values() if count > 1)

    unique_tp = len(matched_targets)
    missed_page = len(page_targets) - unique_tp
    precision = unique_tp / (unique_tp + fp_pages) if (unique_tp + fp_pages) > 0 else 0.0
    recall = unique_tp / len(page_targets) if page_targets else 1.0
    f1 = (
        2.0 * precision * recall / (precision + recall)
        if (precision + recall) > 0.0
        else 0.0
    )

    fast_delays: list[int] = []
    for ev in trace.events:
        if ev.kind == "fast_outage":
            matching = [
                ep.start_minute - ev.start_minute
                for ep in page_episodes
                if _episode_matches_event(ep, ev) and ep.start_minute >= ev.start_minute
            ]
            if matching:
                fast_delays.append(min(matching))
    mean_fast_delay = (
        round(sum(fast_delays) / len(fast_delays), 2) if fast_delays else None
    )

    chronic_events = [ev for ev in trace.events if ev.kind == "chronic_slow_leak"]
    chronic_detected = False
    chronic_delay: int | None = None
    if chronic_events:
        leak = chronic_events[0]
        matching_leak = [
            ep.start_minute - leak.start_minute
            for ep in episodes
            if _episode_matches_event(ep, leak) and ep.start_minute >= leak.start_minute
        ]
        if matching_leak:
            chronic_detected = True
            chronic_delay = min(matching_leak)

    return PolicyEvaluationResult(
        policy_name=policy_name,
        total_alerts=len(episodes),
        page_alerts=len(page_episodes),
        ticket_alerts=len(ticket_episodes),
        true_positive_pages=unique_tp,
        false_positive_pages=fp_pages,
        missed_page_incidents=missed_page,
        page_precision=round(precision, 4),
        page_recall=round(recall, 4),
        page_f1=round(f1, 4),
        flapping_extra_pages=flapping_extra,
        mean_fast_detection_delay_min=mean_fast_delay,
        chronic_leak_detected=chronic_detected,
        chronic_leak_detection_delay_min=chronic_delay,
        episodes=tuple(episodes),
    )


def evaluate_static_threshold(
    trace: GeneratedTrace,
    policy: AuditPolicy,
) -> PolicyEvaluationResult:
    """Evaluate a legacy single-window static error-rate threshold alert."""
    st = policy.static_threshold
    req_ps, err_ps = _prefix_sums(trace)
    firing: list[bool] = []
    for minute in range(len(trace.samples)):
        rate = _window_error_rate(req_ps, err_ps, minute, st.window_minutes)
        firing.append(rate >= st.error_rate_threshold)

    episodes = _extract_episodes(firing, "static_5m_threshold", st.severity)
    return _score_episodes("static_threshold", episodes, trace)


def _evaluate_tier_flags(
    req_ps: list[int],
    err_ps: list[int],
    total_minutes: int,
    error_budget_rate: float,
    tier: BurnRateTier,
    use_hysteresis: bool,
) -> list[bool]:
    threshold = tier.burn_rate * error_budget_rate
    hold_down = tier.min_resolve_minutes if use_hysteresis else 0
    firing: list[bool] = []
    active = False
    below_streak = 0

    for minute in range(total_minutes):
        long_rate = _window_error_rate(req_ps, err_ps, minute, tier.long_window_minutes)
        short_rate = _window_error_rate(req_ps, err_ps, minute, tier.short_window_minutes)
        long_hot = long_rate >= threshold
        short_hot = short_rate >= threshold

        if not active:
            if long_hot and short_hot:
                active = True
                below_streak = 0
        else:
            if short_hot:
                below_streak = 0
            elif not long_hot:
                active = False
                below_streak = 0
            else:
                below_streak += 1
                if below_streak > hold_down:
                    active = False
                    below_streak = 0
        firing.append(active)
    return firing


def evaluate_mwmbr(
    trace: GeneratedTrace,
    policy: AuditPolicy,
    use_hysteresis: bool = True,
) -> PolicyEvaluationResult:
    """Evaluate multi-window multi-burn-rate (MWMBR) alerting tiers on a trace."""
    req_ps, err_ps = _prefix_sums(trace)
    total_minutes = len(trace.samples)
    episodes: list[AlertEpisode] = []

    for tier in policy.mwmbr_tiers:
        flags = _evaluate_tier_flags(
            req_ps=req_ps,
            err_ps=err_ps,
            total_minutes=total_minutes,
            error_budget_rate=policy.slo.error_budget_rate,
            tier=tier,
            use_hysteresis=use_hysteresis,
        )
        episodes.extend(_extract_episodes(flags, tier.name, tier.severity))

    episodes.sort(key=lambda ep: (ep.start_minute, ep.tier_name))
    label = "mwmbr_hysteresis" if use_hysteresis else "mwmbr_naive_reset"
    return _score_episodes(label, episodes, trace)


def _bayes_precision(recall: float, fpr: float, base_rate: float) -> float:
    tp_mass = recall * base_rate
    fp_mass = fpr * (1.0 - base_rate)
    denom = tp_mass + fp_mass
    return tp_mass / denom if denom > 0.0 else 0.0


def compute_resolution_floor(
    trace: GeneratedTrace,
    mwmbr_result: PolicyEvaluationResult,
    policy: AuditPolicy,
) -> ResolutionFloorReport:
    """Compute honest 1/N resolution floor over clean non-incident windows."""
    rf = policy.resolution_floor
    win = rf.clean_window_minutes
    num_windows = trace.window_minutes // win

    real_events = [ev for ev in trace.events if ev.should_page or ev.should_ticket]
    clean_windows = 0
    for idx in range(num_windows):
        w_start = idx * win
        w_end = w_start + win
        is_incident = any(
            not (w_end <= ev.start_minute or w_start >= ev.end_minute)
            for ev in real_events
        )
        if not is_incident:
            clean_windows += 1

    if clean_windows <= 0:
        raise ValueError("Trace contains zero clean evaluation windows")

    fp_obs = mwmbr_result.false_positive_pages
    measured_fpr = fp_obs / clean_windows
    floor_fpr = max(measured_fpr, 1.0 / clean_windows)

    recall = mwmbr_result.page_recall
    base_rate = rf.real_incident_base_rate
    prec_measured = _bayes_precision(recall, measured_fpr, base_rate)
    prec_floor = _bayes_precision(recall, floor_fpr, base_rate)

    windows_for_fpr = int(math.ceil(1.0 / rf.target_max_fpr))
    days_for_fpr = round((windows_for_fpr * win) / 1440.0, 1)

    max_fpr_for_prec = (
        recall * base_rate * (1.0 - rf.target_min_precision)
        / (rf.target_min_precision * (1.0 - base_rate))
    )
    windows_for_prec = (
        int(math.ceil(1.0 / max_fpr_for_prec)) if max_fpr_for_prec > 0.0 else 0
    )
    days_for_prec = round((windows_for_prec * win) / 1440.0, 1)

    supported = floor_fpr <= rf.target_max_fpr and prec_floor >= rf.target_min_precision

    return ResolutionFloorReport(
        clean_windows_observed=clean_windows,
        false_positives_observed=fp_obs,
        measured_fpr=round(measured_fpr, 6),
        resolution_floor_fpr=round(floor_fpr, 6),
        real_incident_base_rate=base_rate,
        precision_at_measured_fpr=round(prec_measured, 4),
        precision_at_floor_fpr=round(prec_floor, 4),
        target_max_fpr=rf.target_max_fpr,
        target_min_precision=rf.target_min_precision,
        windows_needed_for_target_fpr=windows_for_fpr,
        days_needed_for_target_fpr=days_for_fpr,
        windows_needed_for_target_precision=windows_for_prec,
        days_needed_for_target_precision=days_for_prec,
        claim_supported_by_sample=supported,
    )
