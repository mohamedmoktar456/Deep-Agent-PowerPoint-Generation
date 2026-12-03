"""Offline chat model used to exercise real Deep Agent tool loops in tests."""

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel


class ToolCallingFakeModel(FakeMessagesListChatModel):
    """Replay deterministic tool-call messages while accepting LangChain tool binding."""

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        del tools, tool_choice, kwargs
        return self
