import json
from pathlib import Path, PurePosixPath

import deepagents
from deepagents.middleware.skills import _list_skills_with_errors
from langchain.agents.middleware import TodoListMiddleware
from langchain_core.messages import AIMessage

from deck_agent.agent import create_presentation_agent, create_standalone_agent
from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.skill_profiles import build_deep_agent_skill_sources
from deck_agent.testing import ToolCallingFakeModel
from deck_agent.validation import inspect_pptx


def _tool_call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}],
    )


def test_deep_agent_uses_harness_filesystem_and_skill_tools(tmp_path):
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    relative_spec = Path(".build/deep-agent-runs/test-harness/deck_spec.json")
    spec_path = PROJECT_ROOT / relative_spec
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    skills = build_deep_agent_skill_sources(PROJECT_ROOT)[0]
    virtual_skills = "/" + PurePosixPath(skills).as_posix().lstrip("/")
    model = ToolCallingFakeModel(
        responses=[
            _tool_call(
                "read_file",
                {"file_path": f"{virtual_skills}/powerpoint-generation/SKILL.md"},
                "read-main-skill",
            ),
            _tool_call(
                "read_file",
                {"file_path": f"{virtual_skills}/evidence-auditor/SKILL.md"},
                "read-specialist",
            ),
            _tool_call(
                "write_file",
                {
                    "file_path": "/" + relative_spec.as_posix(),
                    "content": json.dumps(spec, ensure_ascii=False, indent=2),
                },
                "write-spec",
            ),
            AIMessage(
                content=(
                    "Specialist skill: evidence-auditor. It fits because this brief has claims "
                    "and assumptions. Harness tools used: read_file and write_file."
                )
            ),
        ]
    )
    target = PROJECT_ROOT / "output/test_harness_native_agent.pptx"
    try:
        agent = create_presentation_agent(
            model=model,
            project_root=PROJECT_ROOT,
            spec_path=spec_path,
        )
        result = agent.invoke(
            {"messages": [{"role": "user", "content": "Create the benchmark deck."}]}
        )
        assert spec_path.is_file()
        rendered = render_spec(
            json.loads(spec_path.read_text(encoding="utf-8")),
            target,
            project_root=PROJECT_ROOT,
        )
        review = inspect_pptx(target, expected_slides=6)
        names = [
            call["name"]
            for message in result["messages"]
            for call in getattr(message, "tool_calls", []) or []
        ]
        assert review["valid"], review["errors"]
        assert rendered["slides"] == 6
        assert "read_file" in names
        assert "write_file" in names
        assert "render_presentation" not in names
        assert "review_presentation" not in names
        assert any("evidence-auditor" in message.content for message in result["messages"] if isinstance(message.content, str))
    finally:
        spec_path.unlink(missing_ok=True)
        target.unlink(missing_ok=True)


def test_deep_agent_uses_harness_defaults_without_custom_tools(monkeypatch):
    captured = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(deepagents, "create_deep_agent", fake_create_deep_agent)
    spec_path = PROJECT_ROOT / ".build/deep-agent-runs/test-config/deck_spec.json"
    create_presentation_agent(model=object(), project_root=PROJECT_ROOT, spec_path=spec_path)

    source = PurePosixPath(build_deep_agent_skill_sources(PROJECT_ROOT)[0])
    assert captured["skills"] == [source.as_posix()]
    assert captured["backend"].cwd == PROJECT_ROOT.resolve()
    assert "tools" not in captured
    skills, error = _list_skills_with_errors(captured["backend"], captured["skills"][0])
    assert error is None
    assert {skill["name"] for skill in skills} == {
        "powerpoint-generation",
        "source-research",
        "visual-review",
        "decision-deck-architect",
        "evidence-auditor",
        "visual-storyteller",
    }
    assert "read_file" in captured["system_prompt"]
    assert "choose one to three additional specialist skills" in captured["system_prompt"]
    assert any(isinstance(item, TodoListMiddleware) for item in captured["middleware"])
    assert len(captured["permissions"]) == 3


def test_standalone_agent_receives_fixed_renderer_and_review_tools():
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    target = PROJECT_ROOT / "output/test_standalone_agent.pptx"
    model = ToolCallingFakeModel(
        responses=[
            _tool_call(
                "render_presentation",
                {"deck_spec_json": json.dumps(spec, ensure_ascii=False)},
                "standalone-render",
            ),
            _tool_call("review_presentation", {}, "standalone-review"),
            AIMessage(content="The deck was rendered and reviewed."),
        ]
    )
    try:
        agent = create_standalone_agent(
            model=model,
            project_root=PROJECT_ROOT,
            output_path=target,
            skill_prompt="Use the PowerPoint skill and the tools provided.",
        )
        result = agent.invoke({"messages": [{"role": "user", "content": "Build a deck."}]})
        names = [
            call["name"]
            for message in result["messages"]
            for call in getattr(message, "tool_calls", []) or []
        ]
        assert names == ["render_presentation", "review_presentation"]
        assert inspect_pptx(target, expected_slides=6)["valid"]
    finally:
        target.unlink(missing_ok=True)
