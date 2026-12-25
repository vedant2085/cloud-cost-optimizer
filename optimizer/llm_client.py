"""LLM access.

Two clients share one interface:

* ``OpenAICompatClient`` calls any OpenAI-compatible chat completions
  endpoint.  Hugging Face is the default; Google Gemini works by changing
  LLM_API_URL and LLM_MODEL in .env.
* ``MockClient`` replays canned responses from ``optimizer/fixtures``.  It is
  only used for offline demos and tests, so the whole pipeline can be run
  without an API key.

``LLMClient.generate_json`` owns the retry logic: if the model returns
something that is not valid JSON, or JSON that does not match the schema, the
same question is asked again with a stricter instruction.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import requests

from . import json_utils
from .config import Settings

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

# Appended to the user prompt on the second attempt.
STRICTER_INSTRUCTION = """

Your previous reply was rejected: {error}

Reply again and follow these rules exactly:
1. Output a single JSON value and nothing else.
2. No markdown, no ``` fences, no commentary before or after the JSON.
3. Use double quotes for every key and string.
4. Include every required field, spelled exactly as in the schema.
5. Do not add extra top-level fields.
"""


class LLMError(Exception):
    """A problem talking to the LLM (network, auth, quota)."""


class LLMResponseError(LLMError):
    """The model replied, but the reply was unusable after all attempts."""

    def __init__(self, task: str, reason: str, raw_reply: str = ""):
        self.task = task
        self.reason = reason
        self.raw_reply = raw_reply
        super().__init__(f"{task}: {reason}")


class LLMClient(ABC):
    """Base class: prompt in, validated JSON out."""

    def __init__(self, settings: Settings):
        self.settings = settings

    @abstractmethod
    def _call_model(self, system_prompt: str, user_prompt: str, task: str) -> str:
        """Send one request and return the raw text of the reply.

        `task` names the pipeline step ("profile", "billing" or "analysis").
        The HTTP client ignores it; the mock client uses it to pick a fixture.
        """

    def generate_json(
        self,
        task: str,
        system_prompt: str,
        user_prompt: str,
        schema: dict,
        schema_name: str,
    ):
        """Ask the model for JSON that matches `schema`.

        Retries up to ``settings.max_attempts`` times, each retry adding
        stricter instructions.  Raises LLMResponseError when all attempts fail.
        """
        prompt = user_prompt
        last_error = "unknown error"
        raw_reply = ""

        for attempt in range(1, self.settings.max_attempts + 1):
            if attempt > 1:
                print(f"  Retrying ({attempt}/{self.settings.max_attempts}) with stricter instructions...")
                prompt = user_prompt + STRICTER_INSTRUCTION.format(error=last_error)

            raw_reply = self._call_model(system_prompt, prompt, task)

            try:
                data = json_utils.parse_json_response(raw_reply)
                json_utils.validate_json(data, schema, schema_name)
                return data
            except json_utils.InvalidJSONError as error:
                last_error = str(error)
            except json_utils.jsonschema.ValidationError as error:
                last_error = str(error.message)

            print(f"  Invalid response: {last_error}")

        raise LLMResponseError(
            task,
            f"the model did not return valid {schema_name} JSON after "
            f"{self.settings.max_attempts} attempt(s). Last problem: {last_error}",
            raw_reply,
        )


class OpenAICompatClient(LLMClient):
    """Client for any OpenAI-compatible chat completions endpoint."""

    def _build_payload(self, system_prompt: str, user_prompt: str, json_mode: bool) -> dict:
        payload = {
            "model": self.settings.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.settings.temperature,
            "max_tokens": self.settings.max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _call_model(self, system_prompt: str, user_prompt: str, task: str) -> str:
        if not self.settings.api_key:
            raise LLMError(
                "No API key found. Put LLM_API_KEY=... in your .env file "
                "(see .env.example), or run with --provider mock to try the tool "
                "offline."
            )

        json_mode = self.settings.json_mode != "off"
        response = self._post(system_prompt, user_prompt, json_mode)

        # Some providers do not accept the response_format field. If that is
        # the only problem, retry once with plain prompting.
        if response.status_code == 400 and json_mode and "response_format" in response.text:
            print("  This model/provider rejected JSON mode. Retrying without response_format.")
            print("  Tip: set LLM_JSON_MODE=off in .env to skip this retry next time.")
            response = self._post(system_prompt, user_prompt, json_mode=False)

        self._raise_for_status(response)
        return self._extract_content(response)

    def _post(self, system_prompt: str, user_prompt: str, json_mode: bool) -> requests.Response:
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        payload = self._build_payload(system_prompt, user_prompt, json_mode)
        try:
            return requests.post(
                self.settings.api_url,
                headers=headers,
                json=payload,
                timeout=self.settings.request_timeout,
            )
        except requests.Timeout as error:
            raise LLMError(
                f"The request timed out after {self.settings.request_timeout}s. "
                "Try a smaller model or raise LLM_TIMEOUT_SECONDS in .env."
            ) from error
        except requests.RequestException as error:
            raise LLMError(f"Could not reach the LLM API at {self.settings.api_url}: {error}") from error

    @staticmethod
    def _raise_for_status(response: requests.Response) -> None:
        if response.status_code == 200:
            return
        body = response.text[:500]
        if response.status_code in (401, 403):
            raise LLMError(
                "Hugging Face rejected the token (HTTP "
                f"{response.status_code}). Check HF_TOKEN in .env and make sure the "
                "token has the 'Make calls to Inference Providers' permission. "
                f"Server said: {body}"
            )
        if response.status_code == 404:
            raise LLMError(
                f"Model '{response.text[:120]}' is not available to your account. "
                "Check HF_MODEL in .env against the model's Inference Providers tab."
            )
        if response.status_code == 429:
            raise LLMError(
                "Rate limit or monthly credits reached on Hugging Face (HTTP 429). "
                f"Wait a moment or check your usage. Server said: {body}"
            )
        raise LLMError(f"Hugging Face API error (HTTP {response.status_code}): {body}")

    @staticmethod
    def _extract_content(response: requests.Response) -> str:
        try:
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMError(
                f"Unexpected response shape from the API: {response.text[:300]}"
            ) from error


# Backwards-compatible alias: older code imported HuggingFaceClient.
HuggingFaceClient = OpenAICompatClient


class MockClient(LLMClient):
    """Offline client that replays saved model responses.

    Used for tests and for demo runs without an API key.  It does not read the
    project description at all: each scenario has one canned answer per task.
    """

    def __init__(self, settings: Settings, scenario: str = "food_delivery"):
        super().__init__(settings)
        self.scenario = scenario

    def _call_model(self, system_prompt: str, user_prompt: str, task: str) -> str:
        path = FIXTURES_DIR / f"{self.scenario}__{task}.json"
        if not path.exists():
            raise LLMError(f"No mock fixture for task '{task}' in scenario '{self.scenario}'.")
        return path.read_text(encoding="utf-8")
