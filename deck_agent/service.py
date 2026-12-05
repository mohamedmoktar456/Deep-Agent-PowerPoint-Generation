"""Live request handling for the web UI."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .comparison import compare_prompt
from .providers import create_chat_model, resolve_api_key
from .renderer import PROJECT_ROOT

MODEL_RE = re.compile(r"^[A-Za-z0-9._:/-]{2,120}$")


def compare_from_prompt(
    *,
    prompt: str,
    provider: str,
    model_name: str,
    api_key: str,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    prompt = prompt.strip()
    provider = provider.strip().lower()
    model_name = model_name.strip()
    if provider != "google":
        raise ValueError("This project is configured for Google AI Studio only.")
    if len(prompt) < 12:
        raise ValueError("Add a little more detail to the presentation prompt.")
    if len(prompt) > 30_000:
        raise ValueError("The prompt is too long. Keep it under 30,000 characters.")
    if not MODEL_RE.fullmatch(model_name):
        raise ValueError("Model name may contain letters, numbers, dots, underscores, slashes, and hyphens.")
    secret = resolve_api_key(provider, api_key)
    model = create_chat_model(provider, model_name, secret)
    try:
        result = compare_prompt(prompt=prompt, model=model, project_root=project_root)
    except Exception as exc:
        safe_message = str(exc).replace(secret, "[redacted API key]")
        langsmith_key = os.getenv("LANGSMITH_API_KEY", "").strip()
        if langsmith_key:
            safe_message = safe_message.replace(langsmith_key, "[redacted LangSmith key]")
        raise RuntimeError(safe_message) from None
    return {
        **result,
        "provider": provider,
        "model": model_name,
    }
