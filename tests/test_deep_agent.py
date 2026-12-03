import json

from langchain_core.messages import AIMessage

from deck_agent.agent import create_presentation_agent
from deck_agent.renderer import PROJECT_ROOT
from deck_agent.testing import ToolCallingFakeModel
from deck_agent.validation import inspect_pptx


def test_deep_agent_loads_shared_skills_and_runs_render_and_review_tools():
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    target = PROJECT_ROOT / "output/test_deep_agent.pptx"
    deck_json = json.dumps(spec, ensure_ascii=False)
    model = ToolCallingFakeModel(
        responses=[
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
    try:
        agent = create_presentation_agent(
            model=model,
            project_root=PROJECT_ROOT,
            output_path=target.relative_to(PROJECT_ROOT),
        )
        result = agent.invoke(
            {"messages": [{"role": "user", "content": "Build and review this deck."}]}
        )
        review = inspect_pptx(target, expected_slides=6)
        assert review["valid"], review["errors"]
        assert review["chart_part_count"] == 1
        assert review["table_slide_count"] == 1
        assert any(
            "Rendered and reviewed" in str(message.content) for message in result["messages"]
        )
    finally:
        target.unlink(missing_ok=True)
