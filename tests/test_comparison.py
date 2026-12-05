import json
from types import SimpleNamespace

from deck_agent.comparison import _relaxed_deck_schema, _trace_inputs, compare_prompt
from deck_agent.models import DeckSpec
from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.validation import inspect_pptx


def test_trace_inputs_exclude_model_and_project_details():
    assert _trace_inputs(
        {"prompt": "Synthetic brief", "model": object(), "project_root": PROJECT_ROOT}
    ) == {"prompt": "Synthetic brief"}


def test_gemini_output_schema_drops_generation_limits_but_keeps_types():
    schema = _relaxed_deck_schema()
    encoded = json.dumps(schema)
    assert schema["type"] == "object"
    assert "DeckSpec" in schema["title"]
    assert '"type": "string"' in encoded
    for constraint in (
        "maxLength",
        "minLength",
        "maxItems",
        "minItems",
        "maximum",
        "minimum",
    ):
        assert constraint not in encoded


def test_prompt_comparison_writes_two_valid_decks_and_a_report(monkeypatch):
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    spec["slides"][0]["speaker_notes"] = "Synthetic note line one\nSynthetic note line two"
    standalone_json = json.dumps(spec).replace(
        "Synthetic note line one\\nSynthetic note line two",
        "Synthetic note line one\nSynthetic note line two",
    )

    class Model:
        def invoke(self, messages):
            assert "powerpoint-generation" in messages[0].content
            assert messages[1].content == "Create a concise investor update."
            return SimpleNamespace(content=standalone_json)

    class FakeAgent:
        def __init__(self, output_path):
            self.output_path = output_path

        def invoke(self, state):
            target = (PROJECT_ROOT / self.output_path).resolve()
            render_spec(spec, target, project_root=PROJECT_ROOT)
            return {"messages": state["messages"]}

    def fake_create_agent(*, model, project_root, output_path, skill_selection):
        assert isinstance(model, Model)
        skill_selection.update(
            {
                "skills": [
                    {
                        "id": "evidence-auditor",
                        "label": "Evidence Auditor",
                        "description": "Checks numbers and assumptions.",
                    },
                    {
                        "id": "decision-deck-architect",
                        "label": "Decision Deck Architect",
                        "description": "Builds a decision-focused story.",
                    },
                ],
                "rationale": "The brief needs evidence checks and a decision-focused story.",
            }
        )
        return FakeAgent(output_path)

    monkeypatch.setattr("deck_agent.comparison.create_presentation_agent", fake_create_agent)
    result = compare_prompt(
        prompt="Create a concise investor update.",
        model=Model(),
        project_root=PROJECT_ROOT,
    )
    paths = [
        PROJECT_ROOT / result["standalone"]["path"],
        PROJECT_ROOT / result["deep_agent"]["path"],
        PROJECT_ROOT / result["comparison_path"],
        PROJECT_ROOT / result["skills_comparison_path"],
    ]
    try:
        assert all(path.is_file() for path in paths)
        assert inspect_pptx(paths[0])["valid"]
        assert inspect_pptx(paths[1])["valid"]
        report = paths[2].read_text(encoding="utf-8")
        assert "Standalone skill" in report
        assert "LangChain Deep Agent" in report
        assert "same brief" in report
        assert "Deep Agent automatic selection" in report
        assert "`evidence-auditor`" in report
        assert "`decision-deck-architect`" in report
        assert "Why the agent chose them" in report
        assert "evidence checks and a decision-focused story" in report
        assert "Standalone baseline" in report
        assert "`visual-review`" in report
        skills_report = paths[3].read_text(encoding="utf-8")
        assert "# Skills used by each generation path" in skills_report
        assert "## Standalone" in skills_report
        assert "## LangChain Deep Agent" in skills_report
        assert "`powerpoint-generation`" in skills_report
        assert "`evidence-auditor`" in skills_report
        assert "`decision-deck-architect`" in skills_report
        assert "Selection rationale" in skills_report
        assert result["skills_comparison_path"].startswith("output/skills_comparison_")
        assert [
            skill["id"] for skill in result["deep_agent_skill_selection"]["skills"]
        ] == ["evidence-auditor", "decision-deck-architect"]
    finally:
        for path in paths:
            path.unlink(missing_ok=True)


def test_comparison_uses_native_structured_output_when_model_supports_it(monkeypatch):
    spec_data = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    spec = DeckSpec.model_validate(spec_data)

    class StructuredModel:
        def with_structured_output(self, schema, *, method):
            assert schema == _relaxed_deck_schema()
            assert method == "json_schema"
            return self

        def invoke(self, messages):
            assert "powerpoint-generation" in messages[0].content
            assert messages[1].content == "Build a six-slide visual explainer."
            return spec

    class FakeAgent:
        def __init__(self, output_path):
            self.output_path = output_path

        def invoke(self, state):
            render_spec(spec.model_dump(mode="json"), self.output_path, project_root=PROJECT_ROOT)
            return {"messages": state["messages"]}

    def fake_create_agent(*, model, project_root, output_path, skill_selection):
        skill_selection.update(
            {
                "skills": [
                    {
                        "id": "visual-storyteller",
                        "label": "Visual Storyteller",
                        "description": "Improves visual sequence.",
                    }
                ],
                "rationale": "The brief is a visual explainer for a broad audience.",
            }
        )
        return FakeAgent(output_path)

    monkeypatch.setattr("deck_agent.comparison.create_presentation_agent", fake_create_agent)
    result = compare_prompt(
        prompt="Build a six-slide visual explainer.",
        model=StructuredModel(),
        project_root=PROJECT_ROOT,
    )
    paths = [
        PROJECT_ROOT / result["standalone"]["path"],
        PROJECT_ROOT / result["deep_agent"]["path"],
        PROJECT_ROOT / result["comparison_path"],
        PROJECT_ROOT / result["skills_comparison_path"],
    ]
    try:
        assert all(path.is_file() for path in paths)
        assert all(inspect_pptx(path)["valid"] for path in paths[:2])
        assert "Why the agent chose them" in paths[2].read_text(encoding="utf-8")
        assert "Skills used by each generation path" in paths[3].read_text(encoding="utf-8")
    finally:
        for path in paths:
            path.unlink(missing_ok=True)
