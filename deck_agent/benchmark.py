"""Same-brief comparison of the standalone renderer and Deep Agent tool path."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage

from .agent import create_presentation_agent
from .models import parse_deck_spec_json
from .renderer import PROJECT_ROOT, render_spec
from .testing import ToolCallingFakeModel
from .validation import inspect_pptx


def _tool_call_model(spec: dict[str, Any]) -> ToolCallingFakeModel:
    select = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "select_specialist_skills",
                "args": {
                    "skill_ids": ["visual-storyteller"],
                    "rationale": "The benchmark benefits from varied layouts and a clear visual sequence.",
                },
                "id": "benchmark-select-1",
                "type": "tool_call",
            }
        ],
    )
    call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "render_presentation",
                "args": {"deck_spec_json": json.dumps(spec, ensure_ascii=False)},
                "id": "benchmark-render-1",
                "type": "tool_call",
            }
        ],
    )
    review = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "review_presentation",
                "args": {},
                "id": "benchmark-review-1",
                "type": "tool_call",
            }
        ],
    )
    final = AIMessage(content="The benchmark deck was rendered and reviewed.")
    return ToolCallingFakeModel(responses=[select, call, review, final])


def run_benchmark(
    spec_path: str | Path,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    root = project_root.resolve()
    source = Path(spec_path)
    if not source.is_absolute():
        source = root / source
    spec = parse_deck_spec_json(source.read_text(encoding="utf-8")).model_dump(mode="json")

    standalone_path = Path("output/standalone_skill.pptx")
    deep_agent_path = Path("output/deep_agent.pptx")
    standalone = render_spec(spec, standalone_path, project_root=root)

    skill_selection: dict[str, Any] = {}
    agent = create_presentation_agent(
        model=_tool_call_model(spec),
        project_root=root,
        output_path=deep_agent_path,
        skill_selection=skill_selection,
    )
    result = agent.invoke(
        {
            "messages": [
                {"role": "user", "content": "Build and review the supplied benchmark brief."}
            ]
        }
    )
    deep_agent_file = (root / deep_agent_path).resolve()
    if not deep_agent_file.exists():
        raise RuntimeError(f"Deep Agent did not call the renderer. Final state: {result!r}")
    if not skill_selection.get("skills"):
        raise RuntimeError("Deep Agent did not select an additional specialist skill.")

    left = inspect_pptx(root / standalone_path, expected_slides=len(spec["slides"]) + 1)
    right = inspect_pptx(deep_agent_file, expected_slides=len(spec["slides"]) + 1)
    if not left["valid"] or not right["valid"]:
        raise RuntimeError(f"Benchmark validation failed: standalone={left}; deep_agent={right}")

    return {
        "standalone": {**standalone, "review": left},
        "deep_agent": {"path": deep_agent_path.as_posix(), "review": right},
        "deep_agent_skill_selection": skill_selection,
        "parity": {
            "same_slide_count": left["slide_count"] == right["slide_count"],
            "same_native_chart_count": left["chart_part_count"] == right["chart_part_count"],
            "same_native_table_slide_count": left["table_slide_count"]
            == right["table_slide_count"],
            "same_shared_skill_baseline": True,
            "same_spec_and_renderer": True,
        },
        "model_evaluation": "Not measured: deterministic tool-calling model used for an offline integration run.",
    }
