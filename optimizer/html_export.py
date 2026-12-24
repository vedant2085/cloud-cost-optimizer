"""Step 4: export the report as a single self-contained HTML file.

The page has no external CSS, fonts or scripts, so it can be emailed or opened
offline and still looks the same.
"""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from .reporting import format_inr

HTML_FILENAME = "cost_optimization_report.html"

STYLE = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body {
  font-family: "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  margin: 0; padding: 32px 20px 60px; background: #f5f6f8; color: #1b1f24;
  line-height: 1.5;
}
.wrap { max-width: 900px; margin: 0 auto; }
h1 { font-size: 26px; margin: 0 0 4px; }
.sub { color: #5b6472; font-size: 13px; margin-bottom: 24px; }
.cards { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 28px; }
.card {
  flex: 1 1 180px; background: #fff; border: 1px solid #e2e5ea;
  border-radius: 8px; padding: 14px 16px;
}
.card .label { font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: #5b6472; }
.card .value { font-size: 20px; font-weight: 600; margin-top: 4px; }
.over { color: #b3261e; }
.under { color: #1b6e3c; }
h2 { font-size: 18px; margin: 32px 0 12px; }
table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #e2e5ea; border-radius: 8px; }
th, td { text-align: left; padding: 9px 12px; border-bottom: 1px solid #eef0f3; font-size: 14px; }
th { background: #fafbfc; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: #5b6472; }
td.num, th.num { text-align: right; }
tr:last-child td { border-bottom: none; }
.rec { background: #fff; border: 1px solid #e2e5ea; border-radius: 8px; padding: 16px 18px; margin-bottom: 12px; }
.rec h3 { margin: 0 0 6px; font-size: 16px; }
.meta { font-size: 13px; color: #5b6472; margin-bottom: 8px; }
.tag { display: inline-block; background: #eef2ff; color: #33415c; border-radius: 4px; padding: 1px 7px; font-size: 12px; margin-right: 6px; }
.rec p { margin: 6px 0 10px; font-size: 14px; }
.rec ol { margin: 0; padding-left: 20px; font-size: 14px; }
.rec li { margin-bottom: 4px; }
footer { margin-top: 40px; font-size: 12px; color: #5b6472; }
"""


def _escape(value) -> str:
    return html.escape(str(value))


def _cards(report: dict) -> str:
    analysis = report.get("analysis", {})
    summary = report.get("summary", {})
    variance = float(analysis.get("budget_variance", 0))
    if variance > 0:
        variance_class, variance_text = "over", f"{format_inr(variance)} over"
    elif variance < 0:
        variance_class, variance_text = "under", f"{format_inr(abs(variance))} under"
    else:
        variance_class, variance_text = "", "on budget"

    cards = [
        ("Total monthly cost", format_inr(analysis.get("total_monthly_cost", 0)), ""),
        ("Budget", format_inr(analysis.get("budget", 0)), ""),
        ("Variance", variance_text, variance_class),
        ("Potential savings", format_inr(summary.get("total_potential_savings", 0)), "under"),
    ]
    return "".join(
        f'<div class="card"><div class="label">{_escape(label)}</div>'
        f'<div class="value {css}">{_escape(value)}</div></div>'
        for label, value, css in cards
    )


def _service_rows(report: dict) -> str:
    analysis = report.get("analysis", {})
    total = float(analysis.get("total_monthly_cost", 0)) or 1.0
    rows = []
    for service, cost in analysis.get("service_costs", {}).items():
        share = float(cost) / total * 100
        rows.append(
            f"<tr><td>{_escape(service)}</td>"
            f'<td class="num">{_escape(format_inr(cost))}</td>'
            f'<td class="num">{share:.1f}%</td></tr>'
        )
    return "".join(rows)


def _recommendations(report: dict) -> str:
    blocks = []
    for index, item in enumerate(report.get("recommendations", []), start=1):
        steps = "".join(f"<li>{_escape(step)}</li>" for step in item.get("steps", []))
        providers = "".join(
            f'<span class="tag">{_escape(provider)}</span>'
            for provider in item.get("cloud_providers", [])
        )
        blocks.append(
            '<div class="rec">'
            f"<h3>{index}. {_escape(item.get('title', 'Untitled'))}</h3>"
            f'<div class="meta">Service: {_escape(item.get("service", "-"))} &middot; '
            f"Type: {_escape(item.get('recommendation_type', '-'))} &middot; "
            f"Cost now: {_escape(format_inr(item.get('current_cost', 0)))} &middot; "
            f"Saves: {_escape(format_inr(item.get('potential_savings', 0)))} &middot; "
            f"Effort: {_escape(item.get('implementation_effort', '-'))} &middot; "
            f"Risk: {_escape(item.get('risk_level', '-'))}</div>"
            f"<p>{_escape(item.get('description', ''))}</p>"
            f"<div class=\"meta\">{providers}</div>"
            f"<ol>{steps}</ol>"
            "</div>"
        )
    return "".join(blocks)


def render_html(report: dict) -> str:
    """Build the HTML page for a report as a string."""
    analysis = report.get("analysis", {})
    summary = report.get("summary", {})
    generated = datetime.now().strftime("%d %b %Y, %H:%M")
    project = report.get("project_name", "Project")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cost Optimization Report - {_escape(project)}</title>
<style>{STYLE}</style>
</head>
<body>
<div class="wrap">
  <h1>{_escape(project)}</h1>
  <div class="sub">AI-powered cloud cost optimization report &middot; generated {_escape(generated)}</div>

  <div class="cards">{_cards(report)}</div>

  <h2>Cost by service</h2>
  <table>
    <tr><th>Service</th><th class="num">Monthly cost</th><th class="num">Share</th></tr>
    {_service_rows(report)}
  </table>

  <h2>Recommendations ({len(report.get("recommendations", []))})</h2>
  {_recommendations(report)}

  <h2>Summary</h2>
  <table>
    <tr><th>Metric</th><th class="num">Value</th></tr>
    <tr><td>Total monthly cost</td><td class="num">{_escape(format_inr(analysis.get("total_monthly_cost", 0)))}</td></tr>
    <tr><td>Budget</td><td class="num">{_escape(format_inr(analysis.get("budget", 0)))}</td></tr>
    <tr><td>Budget variance</td><td class="num">{_escape(format_inr(analysis.get("budget_variance", 0)))}</td></tr>
    <tr><td>Total potential savings</td><td class="num">{_escape(format_inr(summary.get("total_potential_savings", 0)))}</td></tr>
    <tr><td>Savings as a share of the bill</td><td class="num">{summary.get("savings_percentage", 0):.1f}%</td></tr>
  </table>

  <footer>
    The billing data in this report is synthetic and was generated for a cost
    optimization exercise. Figures are illustrative, not vendor quotes.
  </footer>
</div>
</body>
</html>
"""


def export_html(report: dict, path: Path) -> Path:
    """Write the HTML report to `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(report), encoding="utf-8")
    return path
