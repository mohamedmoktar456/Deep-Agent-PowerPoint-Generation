import json
from pathlib import PurePosixPath

import deepagents
from deepagents.middleware.skills import _list_skills_with_errors
from langchain_core.messages import AIMessage

from deck_agent.agent import create_presentation_agent, make_render_tool
from deck_agent.renderer import PROJECT_ROOT
from deck_agent.skill_profiles import build_deep_agent_skill_sources
from deck_agent.testing import ToolCallingFakeModel
from deck_agent.validation import inspect_pptx


def test_deep_agent_loads_shared_skills_and_runs_render_and_review_tools():
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    spec["slides"][0]["speaker_notes"] = "Synthetic note line one\nSynthetic note line two"
    target = PROJECT_ROOT / "output/test_deep_agent.pptx"
    deck_json = json.dumps(spec, ensure_ascii=False)
    deck_json = deck_json.replace(
        "Synthetic note line one\\nSynthetic note line two",
        "Synthetic note line one\nSynthetic note line two",
    )
    model = ToolCallingFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "select_specialist_skills",
                        "args": {
                            "skill_ids": ["evidence-auditor"],
                            "rationale": "The brief depends on accurate numbers and assumptions.",
                        },
                        "id": "select-1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "render_presentation",
                        "args": {"deck_spec_json": deck_json},
                        "id": "render-1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "review_presentation",
                        "args": {},
                        "id": "review-1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="Rendered and reviewed the benchmark deck."),
        ]
    )
    skill_selection = {}
    try:
        agent = create_presentation_agent(
            model=model,
            project_root=PROJECT_ROOT,
            output_path=target.relative_to(PROJECT_ROOT),
            skill_selection=skill_selection,
        )
        result = agent.invoke(
            {"messages": [{"role": "user", "content": "Build and review this deck."}]}
        )
        review = inspect_pptx(target, expected_slides=6)
        assert review["valid"], review["errors"]
        assert review["chart_part_count"] == 1
        assert review["table_slide_count"] == 1
        assert [skill["id"] for skill in skill_selection["skills"]] == ["evidence-auditor"]
        assert "accurate numbers" in skill_selection["rationale"]
        assert any(
            "Rendered and reviewed" in str(message.content) for message in result["messages"]
        )
    finally:
        target.unlink(missing_ok=True)


def test_deep_agent_can_autonomously_select_additional_specialists(monkeypatch):
    captured = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(deepagents, "create_deep_agent", fake_create_deep_agent)
    selection_state = {}
    create_presentation_agent(model=object(), project_root=PROJECT_ROOT, skill_selection=selection_state)

    source = PurePosixPath(build_deep_agent_skill_sources(PROJECT_ROOT)[0])
    assert captured["skills"] == ["/skills"]
    assert captured["backend"].cwd == PROJECT_ROOT.joinpath(*source.parts[1:-1]).resolve()
    skills, error = _list_skills_with_errors(
        captured["backend"], captured["skills"][0]
    )
    assert error is None
    assert {skill["name"] for skill in skills} == {
        "powerpoint-generation",
        "source-research",
        "visual-review",
        "decision-deck-architect",
        "evidence-auditor",
        "visual-storyteller",
    }
    assert "Before drafting, use select_specialist_skills exactly once" in captured["system_prompt"]
    select_tool = next(tool for tool in captured["tools"] if tool.name == "select_specialist_skills")
    tool_result = select_tool.invoke(
        {
            "skill_ids": ["evidence-auditor", "decision-deck-architect"],
            "rationale": "The brief needs evidence checks and a decision-focused story.",
        }
    )
    assert [skill["id"] for skill in selection_state["skills"]] == [
        "evidence-auditor",
        "decision-deck-architect",
    ]
    assert "## Quality gate" in tool_result
    assert "evidence checks" in selection_state["rationale"]


def test_render_tool_requires_specialist_selection_before_drafting():
    target = PROJECT_ROOT / "output/test_selection_required.pptx"
    render_tool = make_render_tool(PROJECT_ROOT, target.relative_to(PROJECT_ROOT), {})

    result = json.loads(render_tool.invoke({"deck_spec_json": "{}"}))

    assert result["ok"] is False
    assert "Select and read the specialist skills" in result["error"]
    assert not target.exists()
