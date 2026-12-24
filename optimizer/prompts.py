"""Prompt templates.

Each builder returns a (system_prompt, user_prompt) pair.  The schema is
included in the prompt so the model knows the exact field names, and the
client validates the reply against that same schema afterwards.
"""

from __future__ import annotations

import json

PROFILE_SYSTEM = """You are a cloud cost analyst. You read a plain-English
project description and turn it into a structured project profile.

Rules:
- Extract only what the description says or clearly implies. Never invent a budget.
- budget_inr_per_month must be a number in Indian rupees, without commas or symbols.
- tech_stack maps each layer to the technology named, e.g. {"frontend": "react"}.
- non_functional_requirements is a list of short phrases, e.g. "high availability".
  Use an empty list if the description mentions none.
- Reply with JSON only."""

BILLING_SYSTEM = """You are a cloud billing data generator for a cost
optimization exercise. You produce realistic, synthetic cloud bills.

Rules:
- Every record describes one resource for one month.
- Costs are in Indian rupees and must be realistic for the resource described.
- The total of all cost_inr values must land within 20% of the project budget,
  either slightly under or slightly over it. Never wildly exceed the budget.
- Use cloud-agnostic service names (Compute, Managed Database, Object Storage,
  Load Balancer, CDN, Monitoring, Serverless Function) rather than vendor names.
- Spread the records across compute, database, storage, networking and monitoring.
- resource_id must be unique and readable, e.g. "vm-web-01".
- Reply with JSON only."""

ANALYSIS_SYSTEM = """You are a cloud cost optimization consultant. You
analyse a synthetic cloud bill against a budget and write recommendations.

Rules:
- Write between 6 and 10 recommendations.
- Every recommendation must name the service it applies to and state what that
  service currently costs and how much could realistically be saved. Potential
  savings can never exceed the current cost of that service.
- Recommendations must be multi-cloud: include AWS, Azure, GCP, or a free /
  open-source option in cloud_providers.
- Mix the recommendation types: right-sizing, reserved capacity or savings
  plans, free tier, open-source alternatives, storage tiering, architecture
  changes. Do not repeat the same type for every item.
- Be concrete. Steps must be things a developer could actually do.
- Use the totals you are given. Do not recalculate them.
- Reply with JSON only."""


def profile_prompt(description: str, schema: dict) -> tuple[str, str]:
    """Prompt that turns project_description.txt into project_profile.json."""
    user = f"""Read this project description and extract the project profile.

PROJECT DESCRIPTION
---
{description.strip()}
---

JSON schema to follow:
{json.dumps(schema, indent=2)}
"""
    return PROFILE_SYSTEM, user


def billing_prompt(profile: dict, month: str, schema: dict) -> tuple[str, str]:
    """Prompt that turns a project profile into mock_billing.json."""
    user = f"""Generate a synthetic monthly cloud bill for this project.

PROJECT PROFILE
---
{json.dumps(profile, indent=2, ensure_ascii=False)}
---

Use the month "{month}" for every record.
Return between 12 and 20 records as a JSON array.

JSON schema to follow:
{json.dumps(schema, indent=2)}
"""
    return BILLING_SYSTEM, user


def analysis_prompt(profile: dict, billing: list[dict], totals: dict, schema: dict) -> tuple[str, str]:
    """Prompt that turns profile + billing into cost_optimization_report.json."""
    user = f"""Analyse this cloud bill and write the optimization report.

PROJECT PROFILE
---
{json.dumps(profile, indent=2, ensure_ascii=False)}
---

MONTHLY BILLING RECORDS
---
{json.dumps(billing, indent=2, ensure_ascii=False)}
---

TOTALS ALREADY CALCULATED FROM THE RECORDS (use these numbers as given)
{json.dumps(totals, indent=2, ensure_ascii=False)}

JSON schema to follow:
{json.dumps(schema, indent=2)}
"""
    return ANALYSIS_SYSTEM, user
