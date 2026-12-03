import pytest
from langchain_core.tools import tool

from deck_agent.providers import create_chat_model, resolve_api_key


def test_google_model_can_be_constructed_without_sending_a_request():
    model = create_chat_model("google", "gemini-3.5-flash-lite", "placeholder-test-key")
    assert model.model == "gemini-3.5-flash-lite"


def test_google_model_accepts_the_deep_agent_tool_interface():
    @tool
    def sample_tool() -> str:
        """A test tool for checking provider tool binding."""
        return "ok"

    model = create_chat_model("google", "gemini-3.5-flash-lite", "placeholder-test-key")
    assert model.bind_tools([sample_tool]) is not None


def test_google_ai_studio_key_is_required_for_live_generation(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="Google API key is required"):
        resolve_api_key("google", "")


def test_provider_key_is_request_scoped_and_not_saved(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    assert resolve_api_key("google", "temporary-test-key") == "temporary-test-key"
    assert not __import__("os").getenv("GOOGLE_API_KEY")


def test_provider_alias_must_be_supported():
    with pytest.raises(ValueError, match="Google AI Studio only"):
        resolve_api_key("unsupported", "key")
