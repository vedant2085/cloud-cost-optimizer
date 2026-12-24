"""Deterministic cost arithmetic.

The LLM writes the narrative parts of the report, but every number that can be
added up is calculated here instead.  An LLM occasionally gets arithmetic
wrong, and a report whose service costs do not add up to its total is useless.
"""

from __future__ import annotations

# A service counts as "high cost" when it is at least this share of the bill.
HIGH_COST_SHARE = 0.15

# A recommendation counts as "high impact" when it saves this share of the bill.
HIGH_IMPACT_SHARE = 0.10


def money(value: float) -> float | int:
    """Round to paise and drop the decimal part when it is zero.

    Reports read better with 39000 than with 39000.0, and the values stay
    numeric so they can still be summed.
    """
    rounded = round(float(value), 2)
    return int(rounded) if rounded == int(rounded) else rounded


def summarize_billing(records: list[dict]) -> dict:
    """Total cost, cost per service and cost per category."""
    service_costs: dict[str, float] = {}
    category_costs: dict[str, float] = {}

    for record in records:
        cost = float(record["cost_inr"])
        service = record["service"]
        category = record.get("category", "other")
        service_costs[service] = service_costs.get(service, 0.0) + cost
        category_costs[category] = category_costs.get(category, 0.0) + cost

    total = money(sum(service_costs.values()))
    return {
        "total_monthly_cost": total,
        "service_costs": {name: money(value) for name, value in sorted(
            service_costs.items(), key=lambda item: item[1], reverse=True)},
        "category_costs": {name: money(value) for name, value in sorted(
            category_costs.items(), key=lambda item: item[1], reverse=True)},
    }


def build_analysis_block(profile: dict, records: list[dict]) -> dict:
    """The `analysis` section of the report, calculated from the billing."""
    totals = summarize_billing(records)
    total = totals["total_monthly_cost"]
    budget = money(float(profile["budget_inr_per_month"]))
    variance = money(total - budget)

    high_cost = {
        service: cost
        for service, cost in totals["service_costs"].items()
        if total > 0 and cost / total >= HIGH_COST_SHARE
    }

    return {
        "total_monthly_cost": total,
        "budget": budget,
        "budget_variance": variance,
        "service_costs": totals["service_costs"],
        "high_cost_services": high_cost,
        "is_over_budget": variance > 0,
    }


def build_summary_block(recommendations: list[dict], total_monthly_cost: float) -> dict:
    """The `summary` section of the report, calculated from the recommendations."""
    total_savings = money(sum(float(item["potential_savings"]) for item in recommendations))
    percentage = round((total_savings / total_monthly_cost) * 100, 2) if total_monthly_cost else 0.0
    high_impact = sum(
        1
        for item in recommendations
        if total_monthly_cost and float(item["potential_savings"]) >= HIGH_IMPACT_SHARE * total_monthly_cost
    )

    return {
        "total_potential_savings": total_savings,
        "savings_percentage": percentage,
        "recommendations_count": len(recommendations),
        "high_impact_recommendations": high_impact,
    }
