"""Provider setup for live, tool-calling model runs."""

from __future__ import annotations

import os
from typing import Any

DEFAULT_MODELS = {
    "google": "gemini-3.5-flash-lite",
}

ENV_KEYS = {
    "google": "GOOGLE_API_KEY",
}


def resolve_api_key(provider: str, submitted_key: str | None) -> str:
    provider = provider.lower().strip()
    if provider not in ENV_KEYS:
        raise ValueError("This project is configured for Google AI Studio only.")
    key = (submitted_key or "").strip() or os.getenv(ENV_KEYS[provider], "").strip()
    if not key:
        raise ValueError(f"A {provider.title()} API key is required for live model generation.")
    return key


def create_chat_model(provider: str, model_name: str, api_key: str) -> Any:
    """Construct a LangChain chat model with the request-scoped key."""
    provider = provider.lower().strip()
    model_name = model_name.strip()
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model_name, google_api_key=api_key)
    raise ValueError("This project is configured for Google AI Studio only.")
