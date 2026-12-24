"""Configuration for the Cloud Cost Optimizer.

All settings come from environment variables, normally loaded from the
``.env`` file in the project root.  Copy ``.env.example`` to ``.env`` and
fill in your Hugging Face token to get started.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# The project root is the folder that contains this package.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load .env once, at import time.  Existing environment variables win.
load_dotenv(PROJECT_ROOT / ".env")

# The Hugging Face router exposes an OpenAI-compatible chat completions API.
DEFAULT_API_URL = "https://router.huggingface.co/v1/chat/completions"

# A small instruction-tuned model that is good at producing JSON.
DEFAULT_MODEL = "meta-llama/Llama-3.1-8B-Instruct"


@dataclass
class Settings:
    """Everything the pipeline needs to talk to the LLM and write files."""

    hf_token: str
    model: str
    api_url: str
    temperature: float
    max_tokens: int
    request_timeout: int
    max_attempts: int
    json_mode: str
    output_dir: Path

    @classmethod
    def from_env(cls) -> "Settings":
        """Build a Settings object from environment variables."""
        output_dir = Path(os.getenv("OUTPUT_DIR", "output")).expanduser()
        if not output_dir.is_absolute():
            output_dir = PROJECT_ROOT / output_dir

        return cls(
            hf_token=os.getenv("HF_TOKEN", "").strip(),
            model=os.getenv("HF_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
            api_url=os.getenv("HF_API_URL", DEFAULT_API_URL).strip() or DEFAULT_API_URL,
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4000")),
            request_timeout=int(os.getenv("LLM_TIMEOUT_SECONDS", "120")),
            max_attempts=int(os.getenv("LLM_MAX_ATTEMPTS", "2")),
            # "json_object" asks the API for JSON output. Set to "off" if your
            # model or provider rejects the response_format field.
            json_mode=os.getenv("LLM_JSON_MODE", "json_object").strip().lower(),
            output_dir=output_dir,
        )

    def output_path(self, filename: str) -> Path:
        """Return the full path of a file inside the output directory."""
        return self.output_dir / filename
