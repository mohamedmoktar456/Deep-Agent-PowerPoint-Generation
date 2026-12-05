"""Offline parity run for the fixed-tool agent and the harness-native Deep Agent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage

from .agent import STANDALONE_SYSTEM_PROMPT, create_presentation_agent, create_standalone_agent
from .models import parse_deck_spec_json
from .renderer import PROJECT_ROOT, render_spec
from .skill_profiles import DEEP_AGENT_SPECIALISTS, build_deep_agent_skill_sources
from .testing import ToolCallingFakeModel
from .validation import inspect_pptx


def _call(name: str, args: dict[str, Any], call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}],
    )


def _standalone_model(spec: dict[str, Any]) -> ToolCallingFakeModel:
    return ToolCallingFakeModel(
        responses=[
            _call(
                "render_presentation",
                {"deck_spec_json": json.dumps(spec, ensure_ascii=False)},
                "standalone-render",
            ),
            _call("review_presentation", {}, "standalone-review"),
            AIMessage(content="The Standalone benchmark deck was rendered and reviewed."),
        ]
    )


def _deep_agent_model(
    spec: dict[str, Any], skill_source: str, spec_virtual_path: str
) -> ToolCallingFakeModel:
    skill_root = skill_source.rstrip("/")
    return ToolCallingFakeModel(
        responses=[
            _call(
                "read_file",
                {"file_path": f"{skill_root}/powerpoint-generation/SKILL.md"},
                "deep-read-main-skill",
            ),
            _call(
                "read_file",
                {"file_path": f"{skill_root}/visual-storyteller/SKILL.md"},
                "deep-read-specialist",
            ),
            _call(
                "write_file",
                {
                    "file_path": spec_virtual_path,
                    "content": json.dumps(spec, ensure_ascii=False, indent=2),
                },
                "deep-write-spec",
            ),
            AIMessage(
                content=(
                    "Specialist skills chosen: visual-storyteller. It fits because the benchmark "
                    "needs varied layouts and a clear visual sequence. Harness tools used: "
                    "read_file and write_file."
                )
            ),
        ]
    )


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
    standalone_prompt = STANDALONE_SYSTEM_PROMPT + "\n\n" + "\n\n".join(
        (root / ".claude" / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        if (root / ".claude" / "skills" / name).is_dir()
        else (root / ".claude" / "skills" / name).read_text(encoding="utf-8")
        for name in (
            "powerpoint-generation",
            "powerpoint-generation/references/content_contract.md",
            "source-research",
            "visual-review",
        )
    )
    create_standalone_agent(
        model=_standalone_model(spec),
        project_root=root,
        output_path=standalone_path,
        skill_prompt=standalone_prompt,
    ).invoke(
        {"messages": [{"role": "user", "content": "Build the supplied benchmark deck."}]}
    )
    standalone_file = (root / standalone_path).resolve()
    if not standalone_file.exists():
        raise RuntimeError("Standalone agent did not call the renderer tool.")

    spec_relative = Path(".build/deep-agent-runs/benchmark/deck_spec.json")
    spec_file = root / spec_relative
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    skill_source = build_deep_agent_skill_sources(root)[0]
    skill_id = Path(skill_source).as_posix().lstrip("/")
    skill_id = "/" + skill_id
    agent = create_presentation_agent(
        model=_deep_agent_model(
            spec,
            skill_id,
            "/" + spec_relative.as_posix(),
        ),
        project_root=root,
        spec_path=spec_file,
    )
    deep_result = agent.invoke(
        {"messages": [{"role": "user", "content": "Build the supplied benchmark deck."}]}
    )
    if not spec_file.is_file():
        raise RuntimeError("Deep Agent did not write its DeckSpec with the harness filesystem tool.")
    deep_spec = parse_deck_spec_json(spec_file.read_text(encoding="utf-8"))
    deep_render = render_spec(deep_spec.model_dump(mode="json"), deep_agent_path, project_root=root)
    deep_agent_file = root / deep_agent_path

    left = inspect_pptx(standalone_file, expected_slides=len(spec["slides"]) + 1)
    right = inspect_pptx(deep_agent_file, expected_slides=len(spec["slides"]) + 1)
    if not left["valid"] or not right["valid"]:
        raise RuntimeError(f"Benchmark validation failed: standalone={left}; deep_agent={right}")

    return {
        "standalone": {
            "path": standalone_path.as_posix(),
            "bytes": standalone_file.stat().st_size,
            "review": left,
            "tool_calls": ["render_presentation", "review_presentation"],
        },
        "deep_agent": {
            "path": deep_agent_path.as_posix(),
            "bytes": deep_render["bytes"],
            "review": right,
            "tool_calls": ["read_file", "write_file"],
        },
        "deep_agent_skill_selection": {
            "skills": [
                {
                    "id": "visual-storyteller",
                    "label": "Visual Storyteller",
                    "description": DEEP_AGENT_SPECIALISTS["visual-storyteller"]["description"],
                }
            ],
            "rationale": "It fits because the benchmark needs varied layouts and a clear visual sequence.",
        },
        "parity": {
            "same_slide_count": left["slide_count"] == right["slide_count"],
            "same_native_chart_count": left["chart_part_count"] == right["chart_part_count"],
            "same_native_table_slide_count": left["table_slide_count"]
            == right["table_slide_count"],
            "same_shared_skill_baseline": True,
            "same_spec_and_renderer": True,
        },
        "model_evaluation": "Not measured: deterministic tool-calling model used for an offline integration run.",
        "agent_messages": len(deep_result.get("messages", [])),
    }
