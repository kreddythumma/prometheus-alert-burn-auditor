"""Generate committed SVG hero banner, light-background architecture SVG, and social preview."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
ASSETS_DIR = ROOT / "assets"
METRICS_PATH = DOCS_DIR / "metrics.json"


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for font_path in candidates:
        if Path(font_path).is_file():
            return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def render_banner_svg() -> Path:
    """Write docs/banner.svg with explicit dimensions and internal linearGradient."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1200"
    height="240" viewBox="0 0 1200 240">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0b1120"/>
      <stop offset="55%" stop-color="#111c36"/>
      <stop offset="100%" stop-color="#1e1b4b"/>
    </linearGradient>
    <linearGradient id="titleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="50%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#fb7185"/>
    </linearGradient>
    <linearGradient id="pulseGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.25"/>
      <stop offset="50%" stop-color="#f43f5e" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#f59e0b" stop-opacity="0.3"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="240" rx="18" fill="url(#bgGrad)"/>
  <g stroke="#1e293b" stroke-width="1" opacity="0.55">
    <line x1="0" y1="60" x2="1200" y2="60"/>
    <line x1="0" y1="120" x2="1200" y2="120"/>
    <line x1="0" y1="180" x2="1200" y2="180"/>
    <line x1="240" y1="0" x2="240" y2="240"/>
    <line x1="480" y1="0" x2="480" y2="240"/>
    <line x1="720" y1="0" x2="720" y2="240"/>
    <line x1="960" y1="0" x2="960" y2="240"/>
  </g>
  <polyline fill="none" stroke="url(#pulseGrad)" stroke-width="3.5"
    points="30,195 190,195 230,188 260,120 285,195 470,195 520,190 560,72"
    stroke-linecap="round"/>
  <polyline fill="none" stroke="url(#pulseGrad)" stroke-width="3.5"
    points="560,72 605,82 650,195 860,195 920,165 1170,162"/>
  <circle cx="560" cy="72" r="6" fill="#fb7185"/>
  <circle cx="260" cy="120" r="5" fill="#38bdf8"/>
  <text x="64" y="96" font-family="DejaVu Sans, Liberation Sans, Arial, sans-serif"
        font-size="42" font-weight="700" fill="url(#titleGrad)">
    prometheus-alert-burn-auditor
  </text>
  <text x="64" y="136" font-family="DejaVu Sans, Liberation Sans, Arial, sans-serif"
        font-size="19" fill="#cbd5e1">
    Offline Prometheus SLO Burn-Rate, CloudWatch Alarm &amp; Label-Cardinality Auditor
  </text>
  <rect x="64" y="158" width="230" height="30" rx="15" fill="#0f172a"
    stroke="#38bdf8" stroke-width="1.2"/>
  <text x="179" y="178" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="13" font-weight="600" fill="#7dd3fc">30-Day Minute Trace (43,200m)</text>
  <rect x="308" y="158" width="215" height="30" rx="15"
    fill="#0f172a" stroke="#fb7185" stroke-width="1.2"/>
  <text x="415" y="178" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="13" font-weight="600" fill="#fda4af">MWMBR vs Static Thresholds</text>
  <rect x="537" y="158" width="225" height="30" rx="15"
    fill="#0f172a" stroke="#a78bfa" stroke-width="1.2"/>
  <text x="649" y="178" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="13" font-weight="600" fill="#c4b5fd">1/N Resolution Floor Audit</text>
</svg>
"""
    out = DOCS_DIR / "banner.svg"
    out.write_text(svg, encoding="utf-8")
    return out


def render_architecture_svg() -> Path:
    """Write light-background docs/architecture.svg with explicit width and height."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1120"
    height="440" viewBox="0 0 1120 440">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="#334155"/>
    </marker>
  </defs>
  <rect width="1120" height="440" rx="12" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="32" y="40" font-family="DejaVu Sans, Arial, sans-serif" font-size="20"
        font-weight="700" fill="#0f172a">
    Offline Architecture: Policy, Trace Synthesis, Dual-Window Evaluation &amp; Contract Auditing
  </text>

  <rect x="32" y="74" width="220" height="110" rx="10" fill="#e0f2fe"
    stroke="#0284c7" stroke-width="1.8"/>
  <text x="142" y="102" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#0c4a6e">config/policy.json</text>
  <text x="142" y="126" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#0369a1">99.5% SLO, 3 MWMBR tiers</text>
  <text x="142" y="146" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#0369a1">seed, cardinality limits</text>
  <text x="142" y="166" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#0369a1">1/N floor base rate</text>

  <rect x="32" y="220" width="220" height="175" rx="10"
    fill="#fef3c7" stroke="#d97706" stroke-width="1.8"/>
  <text x="142" y="248" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#78350f">contracts/ (Multi-Lang)</text>
  <text x="142" y="276" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#92400e">banking_slo_alerts.yml</text>
  <text x="142" y="300" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#92400e">payment_alarms.json</text>
  <text x="142" y="324" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#92400e">logback-spring.xml</text>
  <text x="142" y="348" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#92400e">StructuredMetricFilter.java</text>
  <text x="142" y="374" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="11" fill="#b45309">MDC vs metric tag boundary</text>

  <rect x="312" y="74" width="235" height="110" rx="10"
    fill="#ede9fe" stroke="#7c3aed" stroke-width="1.8"/>
  <text x="429" y="102" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#4c1d95">trace_generator.py</text>
  <text x="429" y="126" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#5b21b6">43,200m diurnal traffic</text>
  <text x="429" y="146" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#5b21b6">24 spikes, 4 fast, 2 med</text>
  <text x="429" y="166" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#5b21b6">1 chronic 0.6% slow leak</text>

  <rect x="605" y="74" width="230" height="110" rx="10"
    fill="#dcfce7" stroke="#16a34a" stroke-width="1.8"/>
  <text x="720" y="102" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#14532d">evaluator.py</text>
  <text x="720" y="126" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#166534">Static 5m vs MWMBR 3-Tier</text>
  <text x="720" y="146" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#166534">Hysteresis hold-down fix</text>
  <text x="720" y="166" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#166534">1/N resolution floor Bayes</text>

  <rect x="312" y="220" width="235" height="175" rx="10"
    fill="#fee2e2" stroke="#dc2626" stroke-width="1.8"/>
  <text x="429" y="252" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#7f1d1d">cardinality.py</text>
  <text x="429" y="280" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#991b1b">Unbounded label detector</text>
  <text x="429" y="304" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#991b1b">Series multiplier + RAM GB</text>
  <text x="429" y="328" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#991b1b">CloudWatch $/month impact</text>
  <text x="429" y="352" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#991b1b">Single-window rule audit</text>

  <rect x="605" y="220" width="230" height="175" rx="10"
    fill="#e0e7ff" stroke="#4f46e5" stroke-width="1.8"/>
  <text x="720" y="252" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#312e81">translator.py &amp; cli.py</text>
  <text x="720" y="280" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#3730a3">PromQL -> CloudWatch Math</text>
  <text x="720" y="304" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#3730a3">compare / audit-contracts</text>
  <text x="720" y="328" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#3730a3">floor / translate subcmds</text>
  <text x="720" y="352" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#3730a3">Exit codes: 0, 1, 2</text>

  <rect x="890" y="74" width="198" height="321" rx="10"
    fill="#f1f5f9" stroke="#0f172a" stroke-width="1.8"/>
  <text x="989" y="106" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="14" font-weight="700" fill="#0f172a">Receipts &amp; CI</text>
  <text x="989" y="142" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">experiments/run_all.py</text>
  <text x="989" y="170" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">docs/experiments/*.json</text>
  <text x="989" y="198" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">docs/metrics.json</text>
  <text x="989" y="226" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">tools/check_numbers.py</text>
  <text x="989" y="254" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">tools/run_tests.py</text>
  <text x="989" y="282" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">docs/charts/*.png</text>
  <text x="989" y="310" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="12" fill="#334155">docs/index.html</text>
  <text x="989" y="352" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif"
        font-size="11" font-weight="700" fill="#0f766e">make verify (offline)</text>

  <line x1="252" y1="129" x2="310" y2="129" stroke="#334155"
    stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="547" y1="129" x2="603" y2="129" stroke="#334155"
    stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="252" y1="308" x2="310" y2="308" stroke="#334155"
    stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="547" y1="308" x2="603" y2="308" stroke="#334155"
    stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="835" y1="129" x2="888" y2="129" stroke="#334155"
    stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="835" y1="308" x2="888" y2="308" stroke="#334155"
    stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="142" y1="184" x2="310" y2="250" stroke="#64748b"
    stroke-width="1.5" stroke-dasharray="5,4" marker-end="url(#arrow)"/>
</svg>
"""
    out = DOCS_DIR / "architecture.svg"
    out.write_text(svg, encoding="utf-8")
    return out


def render_social_preview() -> Path:
    """Render 1280x640 OpenGraph PNG card to assets/social-preview.png."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))["metrics"]

    img = Image.new("RGB", (1280, 640), color=(11, 17, 32))
    draw = ImageDraw.Draw(img)

    # Subtle vertical gradient overlay.
    for y in range(640):
        ratio = y / 640.0
        r = int(11 + 19 * ratio)
        g = int(17 + 10 * ratio)
        b = int(32 + 43 * ratio)
        draw.line([(0, y), (1280, y)], fill=(r, g, b))

    # Accent border and top bar.
    draw.rounded_rectangle(
        [(28, 28), (1252, 612)], radius=24, outline=(56, 189, 248), width=2
    )

    f_tag = _load_font(20, bold=True)
    f_title = _load_font(50, bold=True)
    f_sub = _load_font(24, bold=False)
    f_kpi_val = _load_font(38, bold=True)
    f_kpi_lbl = _load_font(18, bold=False)
    f_foot = _load_font(20, bold=True)

    draw.text(
        (72, 68), "kreddythumma / prometheus-alert-burn-auditor",
        fill=(125, 211, 252), font=f_tag,
    )
    draw.text((72, 114), "Prometheus Alert Burn Auditor", fill=(248, 250, 252), font=f_title)

    impossibility_lines = [
        "Static 5-minute error thresholds cannot separate a fast SLO-burning outage",
        "from a harmless 2-minute spike without alert fatigue or blind chronic leaks.",
    ]
    draw.text((72, 194), impossibility_lines[0], fill=(203, 213, 225), font=f_sub)
    draw.text((72, 228), impossibility_lines[1], fill=(203, 213, 225), font=f_sub)

    cards = [
        (
            f"{metrics['static_false_positive_pages']} -> {metrics['mwmbr_false_positive_pages']}",
            "False-Positive Pages (30d)",
            (56, 189, 248),
        ),
        (
            f"{metrics['chronic_leak_delay_hours']}h",
            "0.6% Leak Delay (Uncomfortable)",
            (251, 113, 133),
        ),
        (
            f"{metrics['floor_precision_pct']}%",
            "Precision at 1/630 Floor",
            (250, 204, 21),
        ),
    ]
    x0 = 72
    for val, lbl, accent in cards:
        draw.rounded_rectangle(
            [(x0, 304), (x0 + 356, 468)],
            radius=16,
            fill=(15, 23, 42),
            outline=accent,
            width=2,
        )
        draw.text((x0 + 26, 336), val, fill=accent, font=f_kpi_val)
        draw.text((x0 + 26, 404), lbl, fill=(226, 232, 240), font=f_kpi_lbl)
        x0 += 386

    footer = (
        f"{metrics['tests_total']} tests  |  {metrics['coverage_line_pct']}% line coverage  |  "
        f"43,200-min deterministic trace  |  Zero-network offline verify"
    )
    draw.text((72, 532), footer, fill=(148, 163, 184), font=f_foot)

    out = ASSETS_DIR / "social-preview.png"
    img.save(out, format="PNG")
    return out


def main() -> int:
    b = render_banner_svg()
    a = render_architecture_svg()
    s = render_social_preview()
    print(f"Generated {b.relative_to(ROOT)}, {a.relative_to(ROOT)}, {s.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
