"""Build zero-CDN, self-contained interactive GitHub Pages explorer at docs/index.html."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
EXP_DIR = DOCS_DIR / "experiments"


def build_pages() -> Path:
    """Embed measured metrics and experiment JSONs into docs/index.html."""
    metrics = json.loads((DOCS_DIR / "metrics.json").read_text(encoding="utf-8"))["metrics"]
    exp1 = json.loads((EXP_DIR / "exp1_static_vs_mwmbr.json").read_text(encoding="utf-8"))
    exp2 = json.loads(
        (EXP_DIR / "exp2_slow_burn_and_cardinality.json").read_text(encoding="utf-8")
    )
    exp3 = json.loads((EXP_DIR / "exp3_resolution_floor.json").read_text(encoding="utf-8"))

    embedded = json.dumps(
        {"metrics": metrics, "exp1": exp1, "exp2": exp2, "exp3": exp3},
        indent=2,
    )

    html = f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>prometheus-alert-burn-auditor | Interactive Report Explorer</title>
  <style>
    :root {{
      --bg: #070b14;
      --surface: rgba(15, 23, 42, 0.72);
      --surface-solid: #0f172a;
      --border: rgba(148, 163, 184, 0.18);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #818cf8;
      --danger: #fb7185;
      --warn: #fbbf24;
      --ok: #34d399;
      --shadow: 0 20px 50px rgba(2, 6, 23, 0.55);
    }}
    [data-theme="light"] {{
      --bg: #f1f5f9;
      --surface: rgba(255, 255, 255, 0.82);
      --surface-solid: #ffffff;
      --border: rgba(15, 23, 42, 0.12);
      --text: #0f172a;
      --muted: #475569;
      --accent: #0284c7;
      --accent-2: #4f46e5;
      --danger: #e11d48;
      --warn: #d97706;
      --ok: #059669;
      --shadow: 0 18px 40px rgba(15, 23, 42, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
      transition: background 0.25s ease, color 0.25s ease;
    }}
    .hero {{
      position: relative;
      overflow: hidden;
      padding: 3.5rem 1.5rem 2.75rem;
      border-bottom: 1px solid var(--border);
      background:
        radial-gradient(60% 80% at 15% 20%, rgba(56, 189, 248, 0.22), transparent 65%),
        radial-gradient(55% 75% at 85% 25%, rgba(244, 63, 94, 0.20), transparent 65%),
        radial-gradient(50% 70% at 50% 95%, rgba(129, 140, 248, 0.22), transparent 70%);
      animation: meshPulse 14s ease-in-out infinite alternate;
    }}
    @keyframes meshPulse {{
      0% {{ background-position: 0% 50%; }}
      100% {{ background-position: 100% 50%; }}
    }}
    .container {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 0 1.25rem;
    }}
    .topbar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-bottom: 1.5rem;
    }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      padding: 0.35rem 0.85rem;
      border-radius: 999px;
      font-size: 0.82rem;
      font-weight: 600;
      background: var(--surface);
      border: 1px solid var(--border);
      backdrop-filter: blur(12px);
    }}
    .theme-btn {{
      cursor: pointer;
      color: var(--text);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 0.42rem 0.95rem;
      font-weight: 600;
      font-size: 0.84rem;
      backdrop-filter: blur(12px);
    }}
    .theme-btn:hover {{ border-color: var(--accent); }}
    h1 {{
      margin: 0 0 0.75rem;
      font-size: clamp(1.9rem, 4vw, 2.85rem);
      letter-spacing: -0.02em;
      background: linear-gradient(95deg, var(--accent), var(--accent-2), var(--danger));
      -webkit-background-clip: text;
      background-clip: text;
      color: transparent;
    }}
    .impossibility {{
      max-width: 820px;
      font-size: 1.05rem;
      color: var(--muted);
      margin: 0;
    }}
    .bento {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 1rem;
      margin: 2rem 0;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.25rem 1.35rem;
      box-shadow: var(--shadow);
      backdrop-filter: blur(14px);
    }}
    .kpi-label {{
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      font-weight: 700;
    }}
    .kpi-val {{
      font-size: 2rem;
      font-weight: 800;
      margin: 0.35rem 0;
      letter-spacing: -0.02em;
    }}
    .kpi-sub {{ font-size: 0.86rem; color: var(--muted); }}
    .c-accent {{ color: var(--accent); }}
    .c-danger {{ color: var(--danger); }}
    .c-warn {{ color: var(--warn); }}
    .c-ok {{ color: var(--ok); }}
    .tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin: 1.75rem 0 1.25rem;
    }}
    .tab-btn {{
      cursor: pointer;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 0.6rem 1.1rem;
      border-radius: 10px;
      font-weight: 600;
      font-size: 0.9rem;
    }}
    .tab-btn.active {{
      background: linear-gradient(95deg, var(--accent), var(--accent-2));
      color: #ffffff;
      border-color: transparent;
    }}
    .panel {{ display: none; }}
    .panel.active {{ display: block; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 0.75rem;
      font-size: 0.92rem;
    }}
    th, td {{
      text-align: left;
      padding: 0.72rem 0.85rem;
      border-bottom: 1px solid var(--border);
    }}
    th {{
      color: var(--muted);
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}
    .chart-wrap {{
      margin-top: 1.25rem;
      text-align: center;
    }}
    .chart-wrap img {{
      max-width: 100%;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: #ffffff;
    }}
    .badge {{
      display: inline-block;
      padding: 0.2rem 0.6rem;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 700;
    }}
    .badge-fail {{ background: rgba(244, 63, 94, 0.16); color: var(--danger); }}
    .badge-pass {{ background: rgba(52, 211, 153, 0.16); color: var(--ok); }}
    footer {{
      margin: 3rem 0 2rem;
      padding-top: 1.25rem;
      border-top: 1px solid var(--border);
      font-size: 0.85rem;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 0.75rem;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <header class="hero">
    <div class="container">
      <div class="topbar">
        <span class="pill">kreddythumma / prometheus-alert-burn-auditor</span>
        <button class="theme-btn" id="themeToggle" type="button">Switch to Light Theme</button>
      </div>
      <h1>Prometheus Alert Burn Auditor</h1>
      <p class="impossibility">
        Static threshold alerts on averaged error rates cannot separate a fast SLO-burning outage
        from a harmless 2-minute transient spike without paging too late or causing alert fatigue,
        because point thresholds discard cumulative error-budget burn rate and label cardinality.
      </p>
    </div>
  </header>

  <main class="container">
    <section class="bento" id="kpiGrid"></section>

    <nav class="tabs" role="tablist">
      <button class="tab-btn active" data-tab="exp1">1. Static vs MWMBR</button>
      <button class="tab-btn" data-tab="exp2">2. Slow Burn &amp; Cardinality</button>
      <button class="tab-btn" data-tab="exp3">3. 1/N Resolution Floor</button>
      <button class="tab-btn" data-tab="adrs">4. Architecture &amp; ADRs</button>
    </nav>

    <section class="card panel active" id="panel-exp1">
      <h2>Experiment 1: Static 5-Minute Threshold vs 3-Tier MWMBR</h2>
      <p style="color:var(--muted)">
        Evaluated on a deterministic 30-day (43,200-minute) banking payments trace containing
        24 harmless 2-minute transient spikes, 4 fast 24% outages, 2 medium 6.8% degradations,
        and 1 chronic 0.6% slow-burn leak.
      </p>
      <div id="table-exp1"></div>
      <div class="chart-wrap">
        <img src="charts/burn_vs_static.png" alt="Static vs MWMBR alert comparison chart" />
      </div>
    </section>

    <section class="card panel" id="panel-exp2">
      <h2>Experiment 2: Uncomfortable Truth (Slow-Burn Delay &amp; Cardinality Explosion)</h2>
      <p style="color:var(--muted)">
        MWMBR is not free: a chronic 0.6% error leak (1.2x burn on a 99.5% SLO) takes 3,565 minutes
        (59.42 hours) before the 72-hour ticket tier fires. Meanwhile, grouping metrics by user_id
        or trace_id explodes active series and CloudWatch custom metric bills.
      </p>
      <div id="table-exp2"></div>
      <div class="chart-wrap">
        <img src="charts/slow_burn_and_cardinality.png" alt="Slow burn delay and cardinality
      chart" />
      </div>
    </section>

    <section class="card panel" id="panel-exp3">
      <h2>Experiment 3: Honest 1/N Resolution Floor at 1.0% Incident Base Rate</h2>
      <p style="color:var(--muted)">
        Zero false positives over 630 clean hourly windows does not prove 100% precision. At the
        honest 1/630 resolution floor and a 1.0% incident base rate, worst-case precision drops to
        86.42%, below the 90% policy threshold.
      </p>
      <div id="table-exp3"></div>
      <div class="chart-wrap">
        <img src="charts/resolution_floor.png" alt="1/N resolution floor Bayes precision curve" />
      </div>
    </section>

    <section class="card panel" id="panel-adrs">
      <h2>Architecture Decision Records &amp; Measurement Boundary</h2>
      <table>
        <thead><tr><th>ADR</th><th>Decision</th><th>Key Trade-off</th></tr></thead>
        <tbody>
          <tr>
            <td><strong>ADR-001</strong></td>
            <td>Multi-window SLO burn-rate alerts with hold-down hysteresis</td>
            <td>Cuts false pages from 24 to 0,
      but adds 17.0 min fast-outage delay and 59.42 h chronic leak delay.</td>
          </tr>
          <tr>
            <td><strong>ADR-002</strong></td>
            <td>Deterministic 30-day minute trace over live Prometheus stack</td>
            <td>Zero-network offline reproducibility in seconds vs real Prometheus
      scrape/Alertmanager execution.</td>
          </tr>
          <tr>
            <td><strong>ADR-003</strong></td>
            <td>Offline trace measurement boundary</td>
            <td>Cannot measure scrape jitter, WAL compaction spikes,
      or CloudWatch Metric Math ingestion lag.</td>
          </tr>
        </tbody>
      </table>
      <div class="chart-wrap">
        <img src="architecture.svg" alt="Offline burn-rate auditor architecture diagram" />
      </div>
    </section>

    <footer>
      <span>Built by Keerthi Reddy Thumma (zero-CDN offline static bundle)</span>
      <span><a href="https://github.com/kreddythumma/prometheus-alert-burn-auditor">View
      Repository on GitHub</a></span>
    </footer>
  </main>

  <script id="audit-data" type="application/json">{embedded}</script>
  <script>
    const DATA = JSON.parse(document.getElementById("audit-data").textContent);
    const m = DATA.metrics;

    const kpis = [
      {{ label: "False-Positive Pages (30d)",
      val: m.static_false_positive_pages + " -> " + m.mwmbr_false_positive_pages,
      sub: "Static 5m > 1% vs MWMBR", cls: "c-ok" }},
      {{ label: "Chronic 0.6% Leak Delay", val: m.chronic_leak_delay_hours + " h",
      sub: m.chronic_leak_delay_min.toLocaleString() + " min (static misses it)",
      cls: "c-danger" }},
      {{ label: "Precision at 1/630 Floor", val: m.floor_precision_pct + "%",
      sub: "Needs " + m.days_needed_for_90pct_precision + "d for 90% claim", cls: "c-warn" }},
      {{ label: "Verified Test Suite", val: m.tests_total + " tests",
      sub: m.coverage_line_pct + "% AST line coverage", cls: "c-accent" }}
    ];

    document.getElementById("kpiGrid").innerHTML = kpis.map(k => `
      <div class="card">
        <div class="kpi-label">${{k.label}}</div>
        <div class="kpi-val ${{k.cls}}">${{k.val}}</div>
        <div class="kpi-sub">${{k.sub}}</div>
      </div>
    `).join("");

    const e1s = DATA.exp1.static_threshold;
    const e1m = DATA.exp1.mwmbr_3_tier;
    document.getElementById("table-exp1").innerHTML = `
      <table>
        <thead><tr><th>Metric</th><th>Static 5m &gt; 1%</th><th>MWMBR (3-Tier)</th></tr></thead>
        <tbody>
          <tr><td>Total page alerts fired</td><td>${{e1s.page_alerts}}</td>
      <td>${{e1m.page_alerts}}</td></tr>
          <tr><td>False-positive pages</td>
      <td><span class="badge badge-fail">${{e1s.false_positive_pages}}</span></td>
      <td><span class="badge badge-pass">${{e1m.false_positive_pages}}</span></td></tr>
          <tr><td>Observed page precision</td><td>${{e1s.page_precision_pct}}%</td>
      <td>${{e1m.page_precision_pct}}%</td></tr>
          <tr><td>Page recall</td><td>${{e1s.page_recall_pct}}%</td>
      <td>${{e1m.page_recall_pct}}%</td></tr>
          <tr><td>Mean fast outage delay</td><td>${{e1s.mean_fast_detection_delay_min}} min</td>
      <td>${{e1m.mean_fast_detection_delay_min}} min</td></tr>
          <tr><td>Chronic 0.6% leak detected</td><td>No</td>
      <td>Yes (${{e1m.chronic_leak_detection_delay_min}} min)</td></tr>
          <tr><td>Flapping extra pages (dip test)</td><td>n/a</td>
      <td>${{DATA.exp1.flapping_war_story.hysteresis_hold_down_extra_pages}}
      (naive=${{DATA.exp1.flapping_war_story.naive_short_window_reset_extra_pages}})</td></tr>
        </tbody>
      </table>
    `;

    document.getElementById("table-exp2").innerHTML = `
      <table>
        <thead><tr><th>Scenario</th><th>Active Series</th><th>Multiplier</th><th>Est. TSDB
      RAM</th><th>CloudWatch / Month</th></tr></thead>
        <tbody>
          ${{DATA.exp2.cardinality_scenarios.map(r => `
            <tr>
              <td><strong>${{r.scenario}}</strong></td>
              <td>${{r.active_series.toLocaleString()}}</td>
              <td>${{r.multiplier.toLocaleString()}}x</td>
              <td>${{r.tsdb_ram_gb.toLocaleString()}} GB</td>
              <td>$${{r.cloudwatch_monthly_usd.toLocaleString(undefined,
      {{minimumFractionDigits: 2}})}}</td>
            </tr>
          `).join("")}}
        </tbody>
      </table>
    `;

    const e3 = DATA.exp3;
    document.getElementById("table-exp3").innerHTML = `
      <table>
        <thead><tr><th>Resolution Floor Audit Item</th><th>Measured Value</th></tr></thead>
        <tbody>
          <tr><td>Clean hourly windows observed (N)</td><td>${{e3.clean_windows_observed}}</td></tr>
          <tr><td>Observed false-positive pages</td><td>${{e3.false_positives_observed}}</td></tr>
          <tr><td>Honest 1/N resolution floor FPR</td><td>${{e3.resolution_floor_fpr}}</td></tr>
          <tr><td>Precision at 1.0% base rate (measured vs floor)</td>
      <td>${{e3.precision_at_measured_fpr_pct}}% vs
      <strong>${{e3.precision_at_floor_fpr_pct}}%</strong></td></tr>
          <tr><td>Clean windows required for &gt;= 90% precision</td>
      <td>${{e3.windows_needed_for_target_precision}} (${{e3.days_needed_for_target_precision}}
      days)</td></tr>
          <tr><td>Clean windows required for &lt;= 0.1% FPR</td>
      <td>${{e3.windows_needed_for_target_fpr}} (${{e3.days_needed_for_target_fpr}} days)</td></tr>
          <tr><td>30-day sample supports 90% precision claim?</td>
      <td><span class="badge badge-fail">No</span></td></tr>
        </tbody>
      </table>
    `;

    document.querySelectorAll(".tab-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById("panel-" + btn.dataset.tab).classList.add("active");
      }});
    }});

    const toggle = document.getElementById("themeToggle");
    toggle.addEventListener("click", () => {{
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      toggle.textContent = next === "dark" ? "Switch to Light Theme" : "Switch to Dark Theme";
    }});
  </script>
</body>
</html>
"""
    out = DOCS_DIR / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Generated {out.relative_to(ROOT)} ({len(html)} bytes)")
    return out


if __name__ == "__main__":
    build_pages()
