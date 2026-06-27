"""
Prompt Doctor — Prompt Runner

Executes the user's prompt against the target model via OpenRouter and
returns the model's raw output. This simulates what would happen if the
user deployed their prompt in production.
"""

import logging
from typing import Any, Dict, Optional

from openai import OpenAI

from examiner import load_api_key

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_MODEL = "openai/gpt-4o-mini"
MAX_RETRIES = 1
TEMPERATURE = 0.7

# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


def _build_runner_client() -> OpenAI:
    """Build an OpenAI-compatible client for running user prompts.

    Returns:
        Configured OpenAI client instance.
    """
    api_key = load_api_key()
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        default_headers={
            "HTTP-Referer": "https://promptdoctor.app",
            "X-Title": "Prompt Doctor",
        },
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_prompt(
    user_prompt: str,
    sample_input: str,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Execute the user's prompt against the target model.

    The user's prompt is combined with the sample input and sent to the
    model.  The raw output is returned along with metadata.

    Args:
        user_prompt: The prompt written by the user.
        sample_input: The sample input data to include in the prompt.
        model: The OpenRouter model identifier to use.

    Returns:
        A dictionary with keys:
            - ``output`` (str): The model's raw text response.
            - ``model`` (str): The model identifier used.
            - ``ran_ok`` (bool): Whether execution succeeded.

    Raises:
        EnvironmentError: If the OpenRouter API key is not configured.
        RuntimeError: If the API call fails after exhausting retries.
    """
    client = _build_runner_client()

    # Combine user prompt with sample input
    full_prompt = (
        f"{user_prompt}\n\n"
        f"---INPUT---\n"
        f"{sample_input}\n"
        f"---END INPUT---"
    )

    last_exception: Optional[Exception] = None

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                temperature=TEMPERATURE,
                messages=[
                    {"role": "user", "content": full_prompt},
                ],
            )
            content = response.choices[0].message.content
            if content is None:
                raise RuntimeError("Model returned null content.")
            return {
                "output": content.strip(),
                "model": model,
                "ran_ok": True,
            }
        except Exception as exc:
            last_exception = exc
            logger.warning(
                "Runner attempt %d failed: %s", attempt + 1, exc
            )
            if attempt < MAX_RETRIES:
                continue

    return {
        "output": f"Error: Failed to execute prompt after {MAX_RETRIES + 1} attempts.",
        "model": model,
        "ran_ok": False,
    }