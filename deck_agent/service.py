"""Live request handling for the web UI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .generation import generate_both
from .model import DEFAULT_MODEL, create_chat_model
from .renderer import PROJECT_ROOT


def generate_both_from_prompt(
    *,
    prompt: str,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    prompt = prompt.strip()
    if len(prompt) < 12:
        raise ValueError("Add a little more detail to the presentation prompt.")
    if len(prompt) > 30_000:
        raise ValueError("The prompt is too long. Keep it under 30,000 characters.")
    secret = os.getenv("GOOGLE_API_KEY", "").strip()
    model = create_chat_model()
    try:
        result = generate_both(prompt=prompt, model=model, project_root=project_root)
    except Exception as exc:
        safe_message = str(exc).replace(secret, "[redacted API key]")
        langsmith_key = os.getenv("LANGSMITH_API_KEY", "").strip()
        if langsmith_key:
            safe_message = safe_message.replace(langsmith_key, "[redacted LangSmith key]")
        raise RuntimeError(safe_message) from None
    return {
        **result,
        "model": DEFAULT_MODEL,
    }
