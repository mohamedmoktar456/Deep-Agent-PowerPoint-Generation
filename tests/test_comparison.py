import json
from types import SimpleNamespace

from deck_agent.comparison import compare_prompt
from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.validation import inspect_pptx


def test_prompt_comparison_writes_two_valid_decks_and_a_report(monkeypatch):
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))

    class Model:
        def invoke(self, messages):
            assert "powerpoint-generation" in messages[0].content
            assert messages[1].content == "Create a concise investor update."
            return SimpleNamespace(content=json.dumps(spec))

    class FakeAgent:
        def __init__(self, output_path):
            self.output_path = output_path

        def invoke(self, state):
            target = (PROJECT_ROOT / self.output_path).resolve()
            render_spec(spec, target, project_root=PROJECT_ROOT)
            return {"messages": state["messages"]}

    def fake_create_agent(*, model, project_root, output_path):
        assert isinstance(model, Model)
        return FakeAgent(output_path)

    monkeypatch.setattr("deck_agent.comparison.create_presentation_agent", fake_create_agent)
    result = compare_prompt(
        prompt="Create a concise investor update.", model=Model(), project_root=PROJECT_ROOT
    )
    paths = [
        PROJECT_ROOT / result["standalone"]["path"],
        PROJECT_ROOT / result["deep_agent"]["path"],
        PROJECT_ROOT / result["comparison_path"],
    ]
    try:
        assert all(path.is_file() for path in paths)
        assert inspect_pptx(paths[0])["valid"]
        assert inspect_pptx(paths[1])["valid"]
        report = paths[2].read_text(encoding="utf-8")
        assert "Standalone skill" in report
        assert "LangChain Deep Agent" in report
        assert "same brief" in report
    finally:
        for path in paths:
            path.unlink(missing_ok=True)
