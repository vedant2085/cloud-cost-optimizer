"""Step 3: profile + billing -> cost_optimization_report.json.

The LLM writes the analysis narrative and the recommendations.  The totals,
per-service costs, budget variance and summary figures are then replaced with
values calculated from the billing records, so the numbers in the report always
add up. See optimizer/costs.py for why.
"""

from __future__ import annotations

from pathlib import Path

from . import costs, json_utils, prompts
from .llm_client import LLMClient
from .schemas import ANALYSIS_SCHEMA

REPORT_FILENAME = "cost_optimization_report.json"


def build_report(profile: dict, billing: list[dict], client: LLMClient) -> dict:
    """Produce the full cost optimization report."""
    analysis_block = costs.build_analysis_block(profile, billing)
    totals = dict(analysis_block)
    totals["category_costs"] = costs.summarize_billing(billing)["category_costs"]

    system_prompt, user_prompt = prompts.analysis_prompt(
        profile, billing, totals, ANALYSIS_SCHEMA
    )
    report = client.generate_json(
        task="analysis",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=ANALYSIS_SCHEMA,
        schema_name="cost optimization report",
    )

    # Keep the model's project name, but take every figure from our own maths.
    report["project_name"] = profile.get("name") or report.get("project_name", "")
    report["analysis"] = analysis_block
    report["summary"] = costs.build_summary_block(
        report["recommendations"], analysis_block["total_monthly_cost"]
    )
    _warn_about_impossible_savings(report["recommendations"])
    return report


def _warn_about_impossible_savings(recommendations: list[dict]) -> None:
    """A recommendation cannot save more than the service costs."""
    for item in recommendations:
        if float(item["potential_savings"]) > float(item["current_cost"]):
            print(
                f"  Warning: '{item['title']}' claims savings of "
                f"{item['potential_savings']} on a cost of {item['current_cost']}."
            )


def save_report(report: dict, path: Path) -> Path:
    """Write cost_optimization_report.json."""
    json_utils.save_json(report, path)
    return path


def load_report(path: Path) -> dict:
    """Read cost_optimization_report.json, raising a clear error if missing."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name} not found. Choose option 2 to run the cost analysis first."
        )
    return json_utils.load_json(path)
