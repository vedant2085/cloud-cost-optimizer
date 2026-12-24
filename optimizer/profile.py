"""Step 1: project description -> project_profile.json (LLM only)."""

from __future__ import annotations

from pathlib import Path

from . import json_utils, prompts
from .llm_client import LLMClient
from .schemas import PROFILE_SCHEMA

DESCRIPTION_FILENAME = "project_description.txt"
PROFILE_FILENAME = "project_profile.json"


def save_description(description: str, path: Path) -> Path:
    """Write the description the user typed to project_description.txt."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(description.strip() + "\n")
    return path


def extract_profile(description: str, client: LLMClient) -> dict:
    """Ask the LLM to turn a free-form description into a structured profile.

    There is no fallback to keyword matching: if the model cannot produce a
    valid profile, this raises and the pipeline stops.
    """
    system_prompt, user_prompt = prompts.profile_prompt(description, PROFILE_SCHEMA)
    profile = client.generate_json(
        task="profile",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=PROFILE_SCHEMA,
        schema_name="project profile",
    )
    # Keep the original text alongside the extracted fields: the brief asks for
    # the description to be part of the profile, and it is useful for reading
    # the report later.
    profile["description"] = profile.get("description") or description.strip()
    return profile


def load_description(path: Path) -> str:
    """Read project_description.txt, raising a clear error if it is missing."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name} not found. Choose option 1 to enter a project description first."
        )
    return path.read_text(encoding="utf-8")


def load_profile(path: Path) -> dict:
    """Read project_profile.json, raising a clear error if it is missing."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name} not found. Choose option 1 to create a project profile first."
        )
    return json_utils.load_json(path)
