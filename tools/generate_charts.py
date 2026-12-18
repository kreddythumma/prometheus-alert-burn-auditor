"""Generate matplotlib charts in docs/charts/ directly from docs/experiments/*.json."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
EXP_DIR = ROOT / "docs" / "experiments"
CHART_DIR = ROOT / "docs" / "charts"


def _chart_exp1(exp1: dict) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=150)
    fig.patch.set_facecolor("#ffffff")

    st = exp1["static_threshold"]
    mw = exp1["mwmbr_3_tier"]

    ax0 = axes[0]
    labels = ["Total Pages", "True Positives", "False Positives"]
    st_vals = [st["page_alerts"], st["true_positive_pages"], st["false_positive_pages"]]
    mw_vals = [mw["page_alerts"], mw["true_positive_pages"], mw["false_positive_pages"]]
    x = [0, 1, 2]
    w = 0.35
    b1 = ax0.bar([i - w / 2 for i in x], st_vals, width=w, label="Static 5m > 1%", color="#ef4444")
    b2 = ax0.bar([i + w / 2 for i in x], mw_vals, width=w, label="MWMBR (3-Tier)", color="#2563eb")
    ax0.set_xticks(x)
    ax0.set_xticklabels(labels)
    ax0.set_ylabel("Alert Episodes (30-day trace)")
    ax0.set_title("Alert Volume: False-Page Storm vs MWMBR")
    ax0.legend(frameon=False)
    ax0.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax0.text(bar.get_x() + bar.get_width() / 2, h + 0.6, f"{int(h)}", ha="center", fontsize=9)

    ax1 = axes[1]
    metrics_lbl = ["Page Precision (%)", "Page Recall (%)"]
    st_p = [st["page_precision_pct"], st["page_recall_pct"]]
    mw_p = [mw["page_precision_pct"], mw["page_recall_pct"]]
    x2 = [0, 1]
    b3 = ax1.bar([i - w / 2 for i in x2], st_p, width=w, label="Static 5m > 1%", color="#ef4444")
    b4 = ax1.bar([i + w / 2 for i in x2], mw_p, width=w, label="MWMBR (3-Tier)", color="#2563eb")
    ax1.set_xticks(x2)
    ax1.set_xticklabels(metrics_lbl)
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("Percent (%)")
    ax1.set_title("Precision vs Recall (Fast Delay Trade-off: 0m vs 17m)")
    ax1.legend(frameon=False)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in list(b3) + list(b4):
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 2.0, f"{h:.0f}%", ha="center", fontsize=9)

    plt.tight_layout()
    out = CHART_DIR / "burn_vs_static.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def _chart_exp2(exp1: dict, exp2: dict) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=150)
    fig.patch.set_facecolor("#ffffff")

    ax0 = axes[0]
    fast_h = round(exp1["mwmbr_3_tier"]["mean_fast_detection_delay_min"] / 60.0, 2)
    slow_h = exp2["mwmbr_chronic_leak_delay_hours"]
    bars = ax0.bar(
        ["Fast Outage\n(24% 5xx, 14.4x)", "Chronic Leak\n(0.6% 5xx, 1.2x)"],
        [fast_h, slow_h],
        color=["#2563eb", "#f97316"],
        width=0.5,
    )
    ax0.set_ylabel("Time to First Alert (hours)")
    ax0.set_title("Detection Delay: Fast Outage vs Chronic 0.6% Leak")
    ax0.set_ylim(0, slow_h * 1.18)
    ax0.grid(axis="y", linestyle="--", alpha=0.35)
    for bar, txt in zip(bars, [f"{fast_h:.2f} h (17m)", f"{slow_h:.2f} h (3,565m)"]):
        ax0.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.5,
            txt,
            ha="center",
            fontsize=9,
            fontweight="bold",
        )

    ax1 = axes[1]
    sc = exp2["cardinality_scenarios"]
    names = ["Bounded\n(Base)", "+account\n_number", "+user_id", "+trace_id", "+user_id\n+trace_id"]
    vals = [row["active_series"] for row in sc]
    colors = ["#16a34a", "#f59e0b", "#ea580c", "#dc2626", "#7f1d1d"]
    b2 = ax1.bar(names, vals, color=colors, width=0.55)
    ax1.set_yscale("log")
    ax1.set_ylabel("Active Time Series (log scale)")
    ax1.set_title("High-Cardinality Label Explosion (Base = 96 Series)")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    for bar, val in zip(b2, vals):
        label = f"{val:,}" if val < 1_000_000 else f"{val:.1e}"
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val * 1.6,
            label,
            ha="center",
            fontsize=8,
        )
    ax1.set_ylim(10, max(vals) * 30)

    plt.tight_layout()
    out = CHART_DIR / "slow_burn_and_cardinality.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def _chart_exp3(exp3: dict) -> Path:
    fig, ax = plt.subplots(figsize=(8.6, 4.3), dpi=150)
    fig.patch.set_facecolor("#ffffff")

    base = exp3["real_incident_base_rate"]
    fprs = [i / 20000.0 for i in range(0, 81)]
    precs = [(1.0 * base) / (1.0 * base + f * (1.0 - base)) * 100.0 for f in fprs]

    ax.plot(
        [f * 100.0 for f in fprs], precs,
        color="#2563eb", linewidth=2.4, label="Precision curve",
    )
    ax.axhline(90.0, color="#16a34a", linestyle="--", linewidth=1.4, label="90% target precision")

    floor_fpr_pct = exp3["resolution_floor_fpr"] * 100.0
    floor_prec = exp3["precision_at_floor_fpr_pct"]
    ax.scatter([0.0], [100.0], color="#64748b", s=70, zorder=5, label="Naive 0 FP claim (100%)")
    ax.scatter(
        [floor_fpr_pct],
        [floor_prec],
        color="#dc2626",
        s=90,
        zorder=6,
        label=f"1/630 Floor ({floor_prec:.2f}%)",
    )
    ax.annotate(
        f"1/630 floor: {floor_prec:.2f}%\n(needs 892 windows / 37.2d)",
        xy=(floor_fpr_pct, floor_prec),
        xytext=(floor_fpr_pct + 0.05, floor_prec - 12.0),
        arrowprops={"arrowstyle": "->", "color": "#dc2626"},
        fontsize=9,
        fontweight="bold",
        color="#991b1b",
    )

    ax.set_xlabel("False Positive Rate per Clean Hour (%)")
    ax.set_ylabel("Alert Precision at 1.0% Incident Base Rate (%)")
    ax.set_title(
        "Honest 1/N Resolution Floor: Why 0/630 False Positives Cannot Prove 90% Precision"
    )
    ax.set_ylim(65, 104)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(frameon=False, loc="lower left")

    plt.tight_layout()
    out = CHART_DIR / "resolution_floor.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> int:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    exp1 = json.loads((EXP_DIR / "exp1_static_vs_mwmbr.json").read_text(encoding="utf-8"))
    exp2 = json.loads(
        (EXP_DIR / "exp2_slow_burn_and_cardinality.json").read_text(encoding="utf-8")
    )
    exp3 = json.loads((EXP_DIR / "exp3_resolution_floor.json").read_text(encoding="utf-8"))

    p1 = _chart_exp1(exp1)
    p2 = _chart_exp2(exp1, exp2)
    p3 = _chart_exp3(exp3)
    print(f"Generated {p1.name}, {p2.name}, {p3.name} in docs/charts/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
