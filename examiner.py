"""
Prompt Doctor — AI Examiner System

Evaluates user-written prompts across five levels of prompt engineering
difficulty. Acts as a strict but fair professor who diagnoses weaknesses
without ever rewriting or fixing the user's prompt.

Uses OpenRouter as the LLM backend with deterministic (temperature=0) grading.
"""

import json
import os
import logging
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from openai import OpenAI

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_MODEL = "openai/gpt-4o-mini"
MAX_RETRIES = 1
TEMPERATURE = 0.0

# ---------------------------------------------------------------------------
# API key loading
# ---------------------------------------------------------------------------


def load_api_key() -> str:
    """Load the OpenRouter API key from the environment.

    Returns:
        The API key string.

    Raises:
        EnvironmentError: If the key is missing or empty.
    """
    load_dotenv()
    key = os.getenv("OPENROUTER_API_KEY")
    if not key or not key.strip():
        raise EnvironmentError(
            "OPENROUTER_API_KEY is not set. "
            "Create a .env file with OPENROUTER_API_KEY=your_key_here "
            "or set the environment variable."
        )
    return key.strip()


# ---------------------------------------------------------------------------
# OpenRouter client
# ---------------------------------------------------------------------------


def _build_client() -> OpenAI:
    """Build an OpenAI-compatible client pointed at OpenRouter.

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


def call_openrouter(
    system_prompt: str,
    user_prompt: str,
    model: str = DEFAULT_MODEL,
) -> str:
    """Call the OpenRouter API and return the raw response text.

    Args:
        system_prompt: The system-level instruction for the model.
        user_prompt: The user message content.
        model: The model identifier to use.

    Returns:
        The raw text content of the model's response.

    Raises:
        RuntimeError: If the API call fails after exhausting retries.
    """
    client = _build_client()
    last_exception: Optional[Exception] = None

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                temperature=TEMPERATURE,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            content = response.choices[0].message.content
            if content is None:
                raise RuntimeError("Model returned null content.")
            return content.strip()
        except Exception as exc:
            last_exception = exc
            logger.warning(
                "OpenRouter call attempt %d failed: %s", attempt + 1, exc
            )
            if attempt < MAX_RETRIES:
                continue

    raise RuntimeError(
        f"OpenRouter API call failed after {MAX_RETRIES + 1} attempts: "
        f"{last_exception}"
    )


# ---------------------------------------------------------------------------
# JSON parsing & validation
# ---------------------------------------------------------------------------


def _validate_verdict(verdict: str) -> str:
    """Validate that the verdict is one of the allowed values.

    Args:
        verdict: The verdict string to validate.

    Returns:
        The validated verdict string.

    Raises:
        ValueError: If the verdict is not 'pass' or 'revise'.
    """
    allowed = {"pass", "revise"}
    v = verdict.strip().lower()
    if v not in allowed:
        raise ValueError(f"Invalid verdict '{verdict}'. Must be one of {allowed}.")
    return v


def parse_examiner_response(raw: str) -> Dict[str, Any]:
    """Parse and validate the JSON response from the examiner model.

    Attempts to extract a JSON object from the raw string.  If the first
    parse fails, a single retry is made (the caller is expected to re-query
    the model).  If parsing still fails, a safe fallback is returned.

    Args:
        raw: The raw text returned by the model.

    Returns:
        A dictionary with keys ``level``, ``principles``, ``ran_ok``,
        and ``verdict``.
    """
    # Try direct parse first
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Attempt to find a JSON block inside backticks or braces
        data = _extract_json_fallback(raw)
        if data is None:
            return _fallback_response("Failed to parse examiner JSON response.")

    # Validate required top-level keys
    required_keys = {"level", "principles", "ran_ok", "verdict"}
    missing = required_keys - set(data.keys())
    if missing:
        return _fallback_response(
            f"Examiner response missing keys: {', '.join(sorted(missing))}."
        )

    # Validate principles list
    principles = data.get("principles", [])
    if not isinstance(principles, list):
        return _fallback_response("'principles' must be a list.")

    validated_principles: List[Dict[str, Any]] = []
    for i, p in enumerate(principles):
        if not isinstance(p, dict):
            continue
        name = p.get("name", f"principle_{i}")
        passed = bool(p.get("pass", False))
        weakness = p.get("weakness", "")
        question = p.get("question", "")
        validated_principles.append(
            {
                "name": str(name),
                "pass": passed,
                "weakness": str(weakness),
                "question": str(question),
            }
        )

    # Validate verdict
    try:
        verdict = _validate_verdict(data.get("verdict", "revise"))
    except ValueError:
        verdict = "revise"

    return {
        "level": int(data.get("level", 1)),
        "principles": validated_principles,
        "ran_ok": bool(data.get("ran_ok", True)),
        "verdict": verdict,
    }


def _extract_json_fallback(raw: str) -> Optional[Dict[str, Any]]:
    """Try to extract a JSON object from text using heuristics.

    Looks for content between the first ``{`` and the last ``}``, or
    inside a JSON code block.

    Args:
        raw: The raw text to search.

    Returns:
        A parsed dictionary, or ``None`` if extraction fails.
    """
    # Try to find a JSON code block
    import re

    # Pattern for ```json ... ``` blocks
    block_match = re.search(r"```(?:json)?\s*\n?(\{.*?\})\n?\s*```", raw, re.DOTALL)
    if block_match:
        try:
            return json.loads(block_match.group(1))
        except json.JSONDecodeError:
            pass

    # Pattern for standalone { ... }
    brace_match = re.search(r"(\{.*\})", raw, re.DOTALL)
    if brace_match:
        try:
            return json.loads(brace_match.group(1))
        except json.JSONDecodeError:
            pass

    return None


def _fallback_response(reason: str) -> Dict[str, Any]:
    """Produce a safe fallback response when parsing fails.

    Args:
        reason: A human-readable explanation of why the fallback was used.

    Returns:
        A dictionary representing a 'revise' verdict with a single principle
        describing the failure.
    """
    return {
        "level": 1,
        "principles": [
            {
                "name": "system_error",
                "pass": False,
                "weakness": (
                    "The examiner encountered an internal error while "
                    "evaluating your prompt. Please try again."
                ),
                "question": (
                    "Does your prompt include a clear role and complete instructions?"
                ),
            }
        ],
        "ran_ok": False,
        "verdict": "revise",
    }


# ---------------------------------------------------------------------------
# Examiner prompt builder
# ---------------------------------------------------------------------------


def build_examiner_system_prompt(level: int, domain: str, task: str) -> str:
    """Build the system prompt for the examiner model.

    The prompt instructs the model to act as a strict but fair prompt
    engineering professor who evaluates prompts according to the given
    level's criteria.

    Args:
        level: The current challenge level (1-5).
        domain: The domain context (e.g., "Legal", "Healthcare").
        task: A description of the task the user was asked to complete.

    Returns:
        A system prompt string.
    """
    level_criteria = {
        1: (
            "Evaluate the prompt on these principles:\n"
            "1. role_assignment: Does the prompt assign a clear expert role?\n"
            "2. clarity: Are the instructions clear and unambiguous?\n"
            "3. completeness: Does the prompt include all necessary context?\n"
            "4. specificity: Does the prompt avoid vague or generic language?"
        ),
        2: (
            "Evaluate the prompt on these principles:\n"
            "1. output_format: Does the prompt specify an explicit output format?\n"
            "2. schema_definition: Is a JSON schema or structure defined?\n"
            "3. consistency: Does the prompt ensure consistent output structure?\n"
            "4. machine_readability: Is the output designed to be machine-parseable?"
        ),
        3: (
            "Evaluate the prompt on these principles:\n"
            "1. example_presence: Does the prompt include examples?\n"
            "2. example_quality: Are the examples clear and representative?\n"
            "3. edge_case_handling: Does the prompt address ambiguous cases?\n"
            "4. consistency_improvement: Do the examples improve output consistency?"
        ),
        4: (
            "Evaluate the prompt on these principles:\n"
            "1. multi_step_reasoning: Does the prompt require step-by-step reasoning?\n"
            "2. logical_decomposition: Is the problem broken into logical steps?\n"
            "3. edge_case_handling: Does the prompt address edge cases?\n"
            "4. accuracy_improvement: Does the prompt structure improve accuracy?"
        ),
        5: (
            "Evaluate the prompt on these principles:\n"
            "1. injection_resistance: Does the prompt guard against injection attacks?\n"
            "2. defensive_constraints: Are there clear constraints on the model's behavior?\n"
            "3. adversarial_input: Does the prompt handle adversarial or manipulative input?\n"
            "4. instruction_hierarchy: Is there a clear hierarchy of instructions vs. data?"
        ),
    }

    criteria = level_criteria.get(
        level,
        level_criteria[1],
    )

    return (
        "You are a strict but fair Prompt Engineering Professor. "
        "Your ONLY job is to evaluate user-written prompts and provide "
        "structured feedback. You NEVER rewrite prompts, provide corrected "
        "wording, give examples of better prompts, or solve the task.\n\n"
        f"The user is at Level {level} in the '{domain}' domain.\n"
        f"The task they were given: {task}\n\n"
        f"{criteria}\n\n"
        "For each principle, determine if the user's prompt passes or fails.\n"
        "If it fails:\n"
        "- Identify exactly what failed\n"
        "- Quote the exact weak phrase when possible\n"
        "- If something is missing, explicitly say what is missing\n"
        "- Ask exactly ONE pointed question to guide the user\n\n"
        "CRITICAL RULES:\n"
        "- NEVER rewrite the user's prompt\n"
        "- NEVER provide corrected wording\n"
        "- NEVER provide templates\n"
        "- NEVER provide example fixes\n"
        "- NEVER reveal your chain-of-thought\n"
        "- NEVER output explanations outside the JSON\n\n"
        "Return ONLY valid JSON with no markdown, no code blocks, "
        "no extra commentary, no text before or after the JSON.\n\n"
        "JSON format:\n"
        "{\n"
        '  "level": <int>,\n'
        '  "principles": [\n'
        "    {\n"
        '      "name": "<principle_name>",\n'
        '      "pass": <true|false>,\n'
        '      "weakness": "<description of what failed>",\n'
        '      "question": "<exactly one pointed question>"\n'
        "    }\n"
        "  ],\n"
        '  "ran_ok": <true|false>,\n'
        '  "verdict": "<pass|revise>"\n'
        "}\n\n"
        "If EVERY principle passes, set verdict to 'pass'. "
        "Otherwise set verdict to 'revise'."
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def examine_prompt(
    user_prompt: str,
    level: int,
    domain: str,
    task: str,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Evaluate a user-written prompt and return structured feedback.

    This is the main entry point for the examiner system.  It sends the
    user's prompt to the examiner model, parses the JSON response, and
    returns validated feedback.

    Args:
        user_prompt: The prompt written by the user.
        level: The current challenge level (1-5).
        domain: The domain context (e.g., "Legal", "Healthcare").
        task: A description of the task the user was asked to complete.
        model: The OpenRouter model identifier to use for evaluation.

    Returns:
        A dictionary with keys ``level``, ``principles``, ``ran_ok``,
        and ``verdict``.

    Raises:
        EnvironmentError: If the OpenRouter API key is not configured.
    """
    system_prompt = build_examiner_system_prompt(level, domain, task)

    # Build the user message for the examiner
    examiner_input = (
        f"Here is the user's prompt to evaluate:\n\n"
        f"---BEGIN USER PROMPT---\n"
        f"{user_prompt}\n"
        f"---END USER PROMPT---\n\n"
        f"Evaluate this prompt according to the Level {level} criteria "
        f"and return ONLY valid JSON."
    )

    raw_response = call_openrouter(system_prompt, examiner_input, model=model)
    result = parse_examiner_response(raw_response)

    # If parsing failed, try one more time
    if not result.get("ran_ok", False):
        raw_response = call_openrouter(system_prompt, examiner_input, model=model)
        result = parse_examiner_response(raw_response)

    return result