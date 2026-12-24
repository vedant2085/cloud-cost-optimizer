"""Step 2: project_profile.json -> mock_billing.json (LLM only)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import json_utils, prompts, schemas
from .costs import summarize_billing
from .llm_client import LLMClient, LLMResponseError

BILLING_FILENAME = "mock_billing.json"

# If the bill drifts further than this from the budget, we say so. Overspending
# matters more than coming in under, so the over-budget threshold is tighter.
OVER_BUDGET_TOLERANCE = 0.25
UNDER_BUDGET_TOLERANCE = 0.50


def current_month() -> str:
    """The month the synthetic bill describes, e.g. "2026-12"."""
    return datetime.now().strftime("%Y-%m")


def _ask_for_billing(profile: dict, client: LLMClient, month: str, extra_note: str = "") -> list[dict]:
    system_prompt, user_prompt = prompts.billing_prompt(profile, month, schemas.BILLING_SCHEMA)
    if extra_note:
        user_prompt += "\n\n" + extra_note
    return client.generate_json(
        task="billing",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=schemas.BILLING_SCHEMA,
        schema_name="billing records",
    )


def generate_billing(profile: dict, client: LLMClient, month: str | None = None) -> list[dict]:
    """Ask the LLM for 12-20 synthetic billing records for this project."""
    month = month or current_month()
    records = _ask_for_billing(profile, client, month)

    # The brief asks for a spread across compute, database, storage,
    # networking and monitoring. If a category is missing, ask once more.
    missing = schemas.missing_billing_categories(records)
    if missing:
        print(f"  The bill has no records for: {', '.join(missing)}. Asking the model again.")
        note = (
            "Your previous list had no records in these categories: "
            f"{', '.join(missing)}. Include at least one record for each of them."
        )
        records = _ask_for_billing(profile, client, month, extra_note=note)
        missing = schemas.missing_billing_categories(records)
        if missing:
            print(
                "  Warning: still missing categories: "
                f"{', '.join(missing)}. The report will be less representative."
            )

    _warn_if_far_from_budget(profile, records)
    return records


def _warn_if_far_from_budget(profile: dict, records: list[dict]) -> None:
    """Point out a bill that is nowhere near the stated budget."""
    budget = float(profile["budget_inr_per_month"])
    total = summarize_billing(records)["total_monthly_cost"]
    if budget <= 0:
        return
    if total > budget * (1 + OVER_BUDGET_TOLERANCE):
        drift = (total - budget) / budget
        print(
            f"  Warning: the bill totals {total:.0f} INR against a budget of "
            f"{budget:.0f} INR ({drift * 100:.0f}% over). Rerun step 2 if you "
            "want a bill closer to the budget."
        )
    elif total < budget * (1 - UNDER_BUDGET_TOLERANCE):
        drift = (budget - total) / budget
        print(
            f"  Warning: the bill totals {total:.0f} INR against a budget of "
            f"{budget:.0f} INR ({drift * 100:.0f}% under). Rerun step 2 if you "
            "want a bill closer to the budget."
        )


def save_billing(records: list[dict], path: Path) -> Path:
    """Write mock_billing.json."""
    json_utils.save_json(records, path)
    return path


def load_billing(path: Path) -> list[dict]:
    """Read mock_billing.json, raising a clear error if it is missing."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name} not found. Choose option 2 to generate billing data first."
        )
    return json_utils.load_json(path)


def ensure_billing_records(records) -> None:
    """Guard against a billing file that is not a non-empty list."""
    if not isinstance(records, list) or not records:
        raise LLMResponseError("billing", "mock_billing.json does not contain a list of records")
