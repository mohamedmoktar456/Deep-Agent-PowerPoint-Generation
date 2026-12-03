"""Generate independent decks through the standalone skill and Deep Agent paths."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from .agent import create_presentation_agent
from .models import DeckSpec
from .renderer import PROJECT_ROOT, render_spec
from .validation import inspect_pptx


def _comparison_report(prompt: str, standalone: dict[str, Any], deep: dict[str, Any]) -> str:
    left = standalone["review"]
    right = deep["review"]
    safe_prompt = prompt.replace("|", "\\|").replace("\n", " ")
    return "\n".join(
        [
            "# Prompt-driven PowerPoint comparison",
            "",
            f"**Brief:** {safe_prompt}",
            "",
            "## Outputs and checks",
            "",
            "| Measure | Standalone skill | LangChain Deep Agent |",
            "| --- | ---: | ---: |",
            f"| PPTX valid | {'PASS' if left['valid'] else 'FAIL'} | {'PASS' if right['valid'] else 'FAIL'} |",
            f"| Slides | {left['slide_count']} | {right['slide_count']} |",
            f"| Native charts | {left['chart_part_count']} | {right['chart_part_count']} |",
            f"| Slides with tables | {left['table_slide_count']} | {right['table_slide_count']} |",
            f"| Speaker notes | {left['notes_slide_count']} | {right['notes_slide_count']} |",
            f"| Bounds warnings | {left['shape_bounds_warnings']} | {right['shape_bounds_warnings']} |",
            "",
            "## How to read this comparison",
            "",
            "Both paths received the same brief, Google model, skill instructions, content contract, "
            "and PPTX renderer. Each path generated its own content independently. The standalone "
            "path asks the model for a structured deck specification using the skill text. The "
            "Deep Agent loads the shared skill directory and selects renderer/review tools itself.",
            "",
            "The same renderer holds visual styling constant. Structural checks are automated; "
            "they do not score writing quality or replace opening and visually reviewing both decks. "
            "Use the same rubric below to score both decks after opening them. Scores are left "
            "blank instead of pretending an automated package check judged visual quality.",
            "",
            "## Human quality scorecard (1 = weak, 5 = strong)",
            "",
            "| Category | Standalone skill | Deep Agent | Review criteria |",
            "| --- | ---: | ---: | --- |",
            "| Narrative | — | — | Clear sequence from opening to decision |",
            "| Evidence | — | — | Brief fidelity, units, and labeled assumptions |",
            "| Visual hierarchy | — | — | Readable titles, exhibits, spacing, and consistency |",
            "| Editability | — | — | Native editable text, charts, and tables |",
            "| Technical integrity | — | — | Valid package, expected slides, sources, and notes |",
            "",
            "## Saved files",
            "",
            f"- Standalone skill: `{standalone['path']}`",
            f"- Deep Agent: `{deep['path']}`",
            "",
        ]
    )


def compare_prompt(
    *, prompt: str, model: Any, project_root: Path = PROJECT_ROOT
) -> dict[str, Any]:
    root = project_root.resolve()
    run_id = uuid.uuid4().hex[:10]
    skill_root = root / ".claude" / "skills"
    skill_text = "\n\n".join(
        (skill_root / name).read_text(encoding="utf-8")
        for name in (
            "powerpoint-generation/SKILL.md",
            "powerpoint-generation/references/content_contract.md",
            "source-research/SKILL.md",
            "visual-review/SKILL.md",
        )
    )
    instructions = (
        f"Follow this shared presentation skill and JSON contract exactly.\n\n{skill_text}\n\n"
        "Use only user-supplied facts and numbers. Leave date blank unless supplied. "
        "Mark recommendations as Proposed. Do not fabricate sources. If no external sources "
        "are supplied, use 'Source: User-provided brief; no external data.'"
    )
    instructions += (
        "\nReturn only one valid JSON object, without markdown fences or commentary. "
        "It must match this JSON schema exactly:\n"
        + json.dumps(DeckSpec.model_json_schema(), ensure_ascii=False)
    )
    response = model.invoke([SystemMessage(content=instructions), HumanMessage(content=prompt)])
    content = response.content
    if isinstance(content, list):
        content = "\n".join(
            item.get("text", "") for item in content if isinstance(item, dict)
        )
    match = re.search(r"\{[\s\S]*\}", str(content))
    if not match:
        raise ValueError("Standalone skill model did not return a JSON deck specification.")
    spec = DeckSpec.model_validate_json(match.group(0))
    standalone_path = Path("output") / f"comparison_{run_id}_standalone.pptx"
    deep_path = Path("output") / f"comparison_{run_id}_deep_agent.pptx"
    standalone_render = render_spec(
        spec.model_dump(mode="json"), standalone_path, project_root=root
    )
    standalone_file = root / standalone_path
    standalone_review = inspect_pptx(standalone_file, expected_slides=len(spec.slides) + 1)
    if not standalone_review["valid"]:
        raise RuntimeError("Standalone skill output failed review: " + "; ".join(standalone_review["errors"]))

    agent = create_presentation_agent(model=model, project_root=root, output_path=deep_path)
    agent_result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Create and review an editable PowerPoint from this brief. Follow the "
                        "shared project skills and evidence limits.\n\n" + prompt
                    ),
                }
            ]
        }
    )
    deep_file = root / deep_path
    deep_review = inspect_pptx(deep_file)
    if not deep_review["valid"]:
        raise RuntimeError("Deep Agent output failed review: " + "; ".join(deep_review["errors"]))

    standalone = {"path": standalone_path.as_posix(), "review": standalone_review}
    deep = {"path": deep_path.as_posix(), "review": deep_review}
    comparison_path = Path("output") / f"comparison_{run_id}.md"
    (root / comparison_path).write_text(
        _comparison_report(prompt, standalone, deep), encoding="utf-8"
    )
    return {
        "standalone": {**standalone, "bytes": standalone_render["bytes"]},
        "deep_agent": {**deep, "message_count": len(agent_result.get("messages", []))},
        "comparison_path": comparison_path.as_posix(),
    }
