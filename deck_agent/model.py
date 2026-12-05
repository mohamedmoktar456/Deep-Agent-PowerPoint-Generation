"""Gemini model setup for live, tool-calling runs."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-3.5-flash-lite"
PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env", override=False)


def create_chat_model() -> Any:
    """Construct Gemini using GOOGLE_API_KEY loaded from the project's .env file."""
    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise ValueError("A Google AI Studio API key is required for live model generation.")

    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=DEFAULT_MODEL, google_api_key=api_key)
