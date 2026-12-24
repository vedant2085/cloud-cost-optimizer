"""Helpers for turning raw LLM text into validated JSON.

Models sometimes wrap JSON in markdown fences or add a sentence before it,
so we clean the text up before parsing.  We never try to repair broken JSON:
an unparseable answer is an error the caller has to deal with.
"""

from __future__ import annotations

import json
import re
from typing import Any

import jsonschema


class InvalidJSONError(Exception):
    """Raised when the model's reply is not valid JSON."""


def strip_code_fences(text: str) -> str:
    """Remove ```json ... ``` fences if the model added them."""
    text = text.strip()
    fence = re.match(r"^```[a-zA-Z0-9_-]*\s*(.*?)\s*```$", text, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    return text


def _slice_between(text: str, opening: str, closing: str) -> str | None:
    """Return the text from the first `opening` to the last `closing`."""
    start = text.find(opening)
    end = text.rfind(closing)
    if start == -1 or end == -1 or end < start:
        return None
    return text[start : end + 1]


def parse_json_response(raw: str) -> Any:
    """Parse the model's reply into Python data.

    Tries the whole reply first, then the outermost object or array inside it.
    Raises InvalidJSONError if nothing parses.
    """
    if raw is None or not raw.strip():
        raise InvalidJSONError("the model returned an empty response")

    cleaned = strip_code_fences(raw)

    for candidate in (cleaned, _slice_between(cleaned, "{", "}"), _slice_between(cleaned, "[", "]")):
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    preview = cleaned[:300].replace("\n", " ")
    raise InvalidJSONError(f"the response is not valid JSON. First 300 characters: {preview}")


def validate_json(data: Any, schema: dict, context: str) -> None:
    """Check `data` against a JSON Schema.

    Raises jsonschema.ValidationError with a readable message when it fails.
    """
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as error:
        path = "/".join(str(part) for part in error.absolute_path) or "(root)"
        raise jsonschema.ValidationError(
            f"{context}: {error.message} [at {path}]"
        ) from error


def save_json(data: Any, path, indent: int = 2) -> None:
    """Write `data` to `path` as readable UTF-8 JSON (₹ stays readable)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=indent, ensure_ascii=False)
        handle.write("\n")


def load_json(path):
    """Read a JSON file and return the parsed data."""
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)
