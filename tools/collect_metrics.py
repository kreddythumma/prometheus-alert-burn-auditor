"""Collect measured metrics from junit.xml, coverage.json, and experiment JSONs.

Writes docs/metrics.json with machine-checked anchor phrases guarded directly
against README.md by tools/check_numbers.py.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP_DIR = ROOT / "docs" / "experiments"
METRICS_PATH = ROOT / "docs" / "metrics.json"


def _run_step(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, cwd=ROOT, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}")


def collect(skip_tests: bool = False) -> dict:
    """Gather test, coverage, and experiment metrics into docs/metrics.json."""
    if not skip_tests:
        _run_step([sys.executable, "tools/run_tests.py"])
    _run_step([sys.executable, "experiments/run_all.py"])

    junit_root = ET.parse(ROOT / "junit.xml").getroot()
    tests_total = int(junit_root.attrib["tests"])

    cov_data = json.loads((ROOT / "coverage.json").read_text(encoding="utf-8"))
    coverage_pct = float(cov_data["totals"]["percent_covered"])

    exp1 = json.loads((EXP_DIR / "exp1_static_vs_mwmbr.json").read_text(encoding="utf-8"))
    exp2 = json.loads(
        (EXP_DIR / "exp2_slow_burn_and_cardinality.json").read_text(encoding="utf-8")
    )
    exp3 = json.loads((EXP_DIR / "exp3_resolution_floor.json").read_text(encoding="utf-8"))

    metrics = {
        "tests_total": tests_total,
        "coverage_line_pct": coverage_pct,
        "trace_window_minutes": exp1["window_minutes"],
        "transient_spikes_injected": exp1["transient_spikes_injected"],
        "static_page_alerts": exp1["static_threshold"]["page_alerts"],
        "static_false_positive_pages": exp1["static_threshold"]["false_positive_pages"],
        "static_page_precision_pct": exp1["static_threshold"]["page_precision_pct"],
        "mwmbr_page_alerts": exp1["mwmbr_3_tier"]["page_alerts"],
        "mwmbr_false_positive_pages": exp1["mwmbr_3_tier"]["false_positive_pages"],
        "mwmbr_page_precision_pct": exp1["mwmbr_3_tier"]["page_precision_pct"],
        "mwmbr_fast_delay_min": exp1["mwmbr_3_tier"]["mean_fast_detection_delay_min"],
        "naive_flapping_extra_pages": exp1["flapping_war_story"][
            "naive_short_window_reset_extra_pages"
        ],
        "hysteresis_flapping_extra_pages": exp1["flapping_war_story"][
            "hysteresis_hold_down_extra_pages"
        ],
        "chronic_leak_delay_min": exp2["mwmbr_chronic_leak_delay_min"],
        "chronic_leak_delay_hours": exp2["mwmbr_chronic_leak_delay_hours"],
        "base_bounded_series": exp2["base_bounded_series"],
        "contract_findings_count": exp2["contract_findings_count"],
        "user_id_cloudwatch_series": exp2["user_id_cloudwatch_series"],
        "user_id_cloudwatch_monthly_usd": exp2["user_id_cloudwatch_monthly_usd"],
        "clean_windows_observed": exp3["clean_windows_observed"],
        "floor_precision_pct": exp3["precision_at_floor_fpr_pct"],
        "windows_needed_for_90pct_precision": exp3["windows_needed_for_target_precision"],
        "days_needed_for_90pct_precision": exp3["days_needed_for_target_precision"],
        "windows_needed_for_target_fpr": exp3["windows_needed_for_target_fpr"],
        "days_needed_for_target_fpr": exp3["days_needed_for_target_fpr"],
    }

    anchors = {
        "tests_total": ["{} tests"],
        "coverage_line_pct": ["{}% line coverage"],
        "trace_window_minutes": ["{:,} minutes", "{} minutes"],
        "transient_spikes_injected": ["{} harmless 2-minute", "{} transient spikes"],
        "static_page_alerts": ["{} page alerts"],
        "static_false_positive_pages": ["{} false-positive pages", "{} false positive pages"],
        "static_page_precision_pct": ["{}% precision"],
        "mwmbr_page_alerts": ["{} pages on"],
        "mwmbr_false_positive_pages": ["{} false-positive pages", "{} false positive pages"],
        "mwmbr_page_precision_pct": ["{}% observed precision"],
        "mwmbr_fast_delay_min": ["{} minutes on fast"],
        "naive_flapping_extra_pages": ["{} duplicate page"],
        "hysteresis_flapping_extra_pages": ["{} duplicate pages"],
        "chronic_leak_delay_min": ["{:,} minutes", "{} minutes"],
        "chronic_leak_delay_hours": ["{} hours"],
        "base_bounded_series": ["{} bounded series", "{} active series"],
        "contract_findings_count": ["{} contract violations", "{} findings"],
        "user_id_cloudwatch_series": ["{:,} custom metrics", "{:,} series"],
        "user_id_cloudwatch_monthly_usd": ["${:,.2f}/month", "${:,.0f}/month"],
        "clean_windows_observed": ["{} clean hourly windows"],
        "floor_precision_pct": ["{}% under the 1/N"],
        "windows_needed_for_90pct_precision": ["{} clean windows"],
        "days_needed_for_90pct_precision": ["{} days"],
        "windows_needed_for_target_fpr": ["{:,} clean windows", "{} clean windows"],
        "days_needed_for_target_fpr": ["{} days"],
    }

    payload = {
        "metrics": metrics,
        "anchors": anchors,
        "checked_documents": [
            "README.md",
            "CHANGELOG.md",
            "docs/adr/ADR-001-multi-window-slo-burn-rate-over-static-thresholds.md",
            "docs/adr/ADR-002-deterministic-30-day-trace-over-live-stack.md",
            "docs/adr/ADR-003-offline-trace-measurement-boundary.md",
        ],
        "note": "Every value is produced by running the test suite and deterministic experiments.",
    }
    METRICS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {METRICS_PATH.relative_to(ROOT)} with {len(metrics)} measured metrics.")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect measured metrics into docs/metrics.json")
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Read existing junit.xml and coverage.json instead of re-running tests.",
    )
    args = parser.parse_args()
    collect(skip_tests=args.skip_tests)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
