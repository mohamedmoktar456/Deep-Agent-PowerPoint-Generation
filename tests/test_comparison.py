import json

from langchain_core.messages import AIMessage

from deck_agent.comparison import (
    _message_tool_calls,
    _trace_inputs,
    compare_prompt,
    discover_skill_catalog,
)
from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.validation import inspect_pptx


def _call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}],
    )


def test_trace_inputs_exclude_model_and_project_details():
    assert _trace_inputs(
        {"prompt": "Synthetic brief", "model": object(), "project_root": PROJECT_ROOT}
    ) == {"prompt": "Synthetic brief"}


def test_tool_call_extractor_reads_real_agent_messages():
    result = {"messages": [_call("read_file", {"file_path": "/skills/evidence-auditor/SKILL.md"}, "read")]}
    calls = _message_tool_calls(result)
    assert calls == [{"name": "read_file", "args": {"file_path": "/skills/evidence-auditor/SKILL.md"}}]


def test_skill_catalog_discovers_new_skill_from_its_file(tmp_path):
    skill_file = tmp_path / ".claude/skills/new-specialist/SKILL.md"
    skill_file.parent.mkdir(parents=True)
    skill_file.write_text(
        "---\nname: new-specialist\ndescription: Handles a new project-specific review.\n---\n",
        encoding="utf-8",
    )
    catalog = discover_skill_catalog(tmp_path)
    assert catalog["new-specialist"]["description"] == "Handles a new project-specific review."
    assert catalog["new-specialist"]["path"] == ".claude/skills/new-specialist/SKILL.md"


def test_prompt_comparison_writes_decks_and_usage_report(monkeypatch):
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))

    class FakeStandalone:
        def __init__(self, output_path):
            self.output_path = output_path

        def invoke(self, state):
            assert "Create a concise investor update." in state["messages"][0].content
            render_spec(spec, self.output_path, project_root=PROJECT_ROOT)
            return {
                "messages": [
                    _call(
                        "render_presentation",
                        {"deck_spec_json": "[omitted in trace]"},
                        "render",
                    ),
                    _call("review_presentation", {}, "review"),
                    AIMessage(content="Standalone output rendered and reviewed."),
                ]
            }

    class FakeDeepAgent:
        def __init__(self, spec_path, skills_path):
            self.spec_path = spec_path
            self.skills_path = skills_path

        def invoke(self, state):
            assert "Create a concise investor update." in state["messages"][0].content
            self.spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            return {
                "messages": [
                    _call(
                        "read_file",
                        {"file_path": f"{self.skills_path}/powerpoint-generation/SKILL.md"},
                        "read-main",
                    ),
                    _call(
                        "read_file",
                        {"file_path": f"{self.skills_path}/evidence-auditor/SKILL.md"},
                        "read-specialist",
                    ),
                    _call(
                        "write_file",
                        {"file_path": str(self.spec_path), "content": "[DeckSpec omitted]"},
                        "write-spec",
                    ),
                    AIMessage(
                        content=(
                            "Specialist selected: evidence-auditor, because this brief needs "
                            "claim and assumption checks. Harness tools used: read_file, write_file."
                        )
                    ),
                ]
            }

    def fake_create_standalone(*, model, project_root, output_path, skill_prompt):
        assert model is not None
        assert project_root == PROJECT_ROOT
        assert "powerpoint-generation" in skill_prompt
        assert "content_contract.md" in skill_prompt
        return FakeStandalone(output_path)

    def fake_create_deep_agent(*, model, project_root, spec_path):
        assert model is not None
        assert project_root == PROJECT_ROOT
        return FakeDeepAgent(spec_path, "/.claude/skills")

    monkeypatch.setattr("deck_agent.comparison.create_standalone_agent", fake_create_standalone)
    monkeypatch.setattr("deck_agent.comparison.create_presentation_agent", fake_create_deep_agent)
    result = compare_prompt(
        prompt="Create a concise investor update.",
        model=object(),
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
        assert "Standalone" in report
        assert "LangChain Deep Agent" in report
        assert "same user brief" in report
        assert "regular LangChain agent" in report
        assert "no custom PowerPoint tools" in report
        assert "evidence-auditor" in report
        usage_report = paths[3].read_text(encoding="utf-8")
        assert "# Skills and tools used by each generation path" in usage_report
        assert "## Standalone" in usage_report
        assert "## LangChain Deep Agent" in usage_report
        assert "`powerpoint-generation`" in usage_report
        assert "`evidence-auditor`" in usage_report
        assert "`render_presentation`" in usage_report
        assert "`review_presentation`" in usage_report
        assert "`read_file`" in usage_report
        assert "`write_file`" in usage_report
        assert "Selection explanation" in usage_report
        assert result["skills_comparison_path"].startswith("output/skills_comparison_")
        assert [skill["id"] for skill in result["deep_agent_skill_selection"]["skills"]] == [
            "evidence-auditor"
        ]
    finally:
        for path in paths:
            path.unlink(missing_ok=True)
        work_spec = PROJECT_ROOT / ".build/deep-agent-runs"
        for path in work_spec.glob("*/deck_spec.json"):
            path.unlink(missing_ok=True)

