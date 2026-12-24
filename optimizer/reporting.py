"""Console output: profiles, cost summaries and recommendations.

Plain ASCII and simple column alignment only, so the output looks the same in
Windows Terminal, cmd.exe and a Linux shell.
"""

from __future__ import annotations

import textwrap

WIDTH = 78


def format_inr(amount: float) -> str:
    """Format a number the Indian way: 1,23,456 instead of 123,456."""
    amount = round(float(amount))
    sign = "-" if amount < 0 else ""
    digits = str(abs(amount))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    return f"{sign}INR {digits}"


def rule(title: str = "") -> None:
    """Print a horizontal rule with an optional title."""
    if title:
        print()
        print(title)
        print("-" * WIDTH)
    else:
        print("-" * WIDTH)


def print_profile(profile: dict) -> None:
    """Show the extracted project profile."""
    rule("Project profile")
    print(f"Name   : {profile.get('name', '-')}")
    print(f"Budget : {format_inr(profile.get('budget_inr_per_month', 0))} per month")
    print("Stack  :")
    for layer, technology in profile.get("tech_stack", {}).items():
        print(f"  - {layer}: {technology}")
    requirements = profile.get("non_functional_requirements") or []
    if requirements:
        print("Requirements:")
        for item in requirements:
            print(f"  - {item}")


def print_cost_summary(report: dict) -> None:
    """Show total cost, budget position and the cost of each service."""
    analysis = report.get("analysis", {})
    total = analysis.get("total_monthly_cost", 0)
    budget = analysis.get("budget", 0)
    variance = analysis.get("budget_variance", 0)

    rule("Cost summary")
    print(f"Project    : {report.get('project_name', '-')}")
    print(f"Total cost : {format_inr(total)} per month")
    print(f"Budget     : {format_inr(budget)} per month")
    if variance > 0:
        print(f"Variance   : {format_inr(variance)} over budget")
    elif variance < 0:
        print(f"Variance   : {format_inr(abs(variance))} under budget")
    else:
        print("Variance   : exactly on budget")

    print()
    print(f"{'Service':<28}{'Cost':>16}{'Share':>10}")
    print("-" * WIDTH)
    for service, cost in analysis.get("service_costs", {}).items():
        share = (cost / total * 100) if total else 0
        print(f"{service[:27]:<28}{format_inr(cost):>16}{share:>9.1f}%")


def print_summary(report: dict) -> None:
    """Show the headline savings figures."""
    summary = report.get("summary", {})
    rule("Savings potential")
    print(f"Recommendations        : {summary.get('recommendations_count', 0)}")
    print(f"Total potential savings: {format_inr(summary.get('total_potential_savings', 0))} per month")
    print(f"Share of current bill  : {summary.get('savings_percentage', 0):.1f}%")
    print(f"High impact items      : {summary.get('high_impact_recommendations', 0)}")
    print()
    print("Savings are per recommendation and can overlap (for example right-sizing")
    print("and a committed-use plan on the same servers), so treat the total as an")
    print("upper bound rather than a promise.")


def print_recommendations(report: dict, detailed: bool = True) -> None:
    """List the recommendations, one block each."""
    recommendations = report.get("recommendations", [])
    if not recommendations:
        print("No recommendations found in the report.")
        return

    rule(f"Recommendations ({len(recommendations)})")
    for index, item in enumerate(recommendations, start=1):
        print(f"{index}. {item.get('title', 'Untitled')}")
        print(
            f"   service: {item.get('service', '-')}   "
            f"type: {item.get('recommendation_type', '-')}"
        )
        print(
            f"   cost now: {format_inr(item.get('current_cost', 0))}   "
            f"saves: {format_inr(item.get('potential_savings', 0))}   "
            f"effort: {item.get('implementation_effort', '-')}   "
            f"risk: {item.get('risk_level', '-')}"
        )
        print(f"   providers: {', '.join(item.get('cloud_providers', []))}")
        if detailed:
            for line in textwrap.wrap(item.get("description", ""), WIDTH - 3):
                print(f"   {line}")
            for step_number, step in enumerate(item.get("steps", []), start=1):
                wrapped = textwrap.wrap(step, WIDTH - 8)
                if wrapped:
                    print(f"     {step_number}. {wrapped[0]}")
                    for extra in wrapped[1:]:
                        print(f"        {extra}")
        print()
