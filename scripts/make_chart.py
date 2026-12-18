"""Draw reports/figures/cost_per_mwh.svg from the committed decision report.

    python scripts/make_chart.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "decision_analysis_2026-12-18.md"
OUT = ROOT / "reports" / "figures" / "cost_per_mwh.svg"

BARS = [  # (label, start of the report row)
    ("Same hour last week", "Naive:"),
    ("Calendar + history", "Repo model, calendar+history"),
    ("Grid operators", "Grid operators' published forecast"),
    ("Free weather model", "Repo model + day-ahead weather"),
    ("Blend", "Blend:"),
]
FONT = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def main():
    report = REPORT.read_text(encoding="utf-8")
    values = []
    for label, row in BARS:
        match = re.search(rf"^\| {re.escape(row)}[^|]*\|[^|]*\|[^|]*\| EUR ([\d.]+) \|", report, re.M)
        values.append((label, float(match.group(1))))

    costs = dict(values)
    left, full, step, top = 200, 460, 46, 74
    height = top + step * len(values) + 8
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" role="img" '
        f'aria-label="Cost of forecast errors, EUR per MWh" font-family="{FONT}">',
        f'<rect width="760" height="{height}" rx="12" fill="#ffffff"/>',
        '<text x="24" y="36" font-size="20" font-weight="600" fill="#111">'
        f"{1 - costs['Blend'] / costs['Grid operators']:.1%} less money at risk than the grid operators' forecast</text>",
        '<text x="24" y="59" font-size="15" fill="#666">EUR at risk per MWh scheduled, '
        "8,759 test hours, lower is better</text>",
    ]
    for i, (label, value) in enumerate(values):
        y = top + i * step
        width = full * value / values[0][1]
        blend = label == "Blend"
        weight = "600" if blend else "400"
        parts += [
            f'<text x="24" y="{y + 25}" font-size="17" font-weight="{weight}" fill="#111">{label}</text>',
            f'<rect x="{left}" y="{y + 6}" width="{width:.1f}" height="28" rx="4" fill="{"#111" if blend else "#c9c9ce"}"/>',
            f'<text x="{left + width + 12:.1f}" y="{y + 26}" font-size="17" font-weight="{weight}" fill="#111">{value:.2f}</text>',
        ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(parts + ["</svg>"]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
