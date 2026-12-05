"""Generate one PowerPoint through Standalone and Deep Agent from the same brief."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage

from .agent import STANDALONE_SYSTEM_PROMPT, create_presentation_agent, create_standalone_agent
from .models import parse_deck_spec_json
from .renderer import PROJECT_ROOT, render_spec
from .validation import inspect_pptx

STANDALONE_SKILLS = (
    "powerpoint-generation",
    "powerpoint-generation/references/content_contract.md",
    "source-research",
    "visual-review",
)


def _run_deep_agent(
    *, agent: Any, prompt: str, root: Path, spec_path: Path, output_path: Path
) -> dict[str, Any]:
    relative_spec = spec_path.relative_to(root).as_posix()
    request = (
        "Create and review an editable PowerPoint from this brief. Read the PowerPoint skill and "
        "choose suitable specialist skills before drafting. Save the DeckSpec JSON at "
        f"`/{relative_spec}`.\n\nBrief:\n{prompt}"
    )
    result = agent.invoke({"messages": [HumanMessage(content=request)]})
    spec_path.parent.mkdir(parents=True, exist_ok=True)

    for attempt in range(3):
        try:
            spec = parse_deck_spec_json(spec_path.read_text(encoding="utf-8"))
            render_result = render_spec(
                spec.model_dump(mode="json"), output_path, project_root=root
            )
            review = inspect_pptx(
                root / output_path,
                expected_slides=len(spec.slides) + 1,
            )
            if review["valid"]:
                return {**render_result, "review": review}
            issue = "; ".join(review["errors"])
        except Exception as exc:
            issue = str(exc)
        if attempt == 2:
            raise RuntimeError(f"Deep Agent DeckSpec did not pass host rendering/review: {issue}")
        repair_request = (
            "The host application could not validate the DeckSpec. Use the built-in filesystem "
            f"tools to repair `/{relative_spec}`. Error: {issue}. Then return a brief completion note."
        )
        result = agent.invoke(
            {"messages": [*result.get("messages", []), HumanMessage(content=repair_request)]}
        )
    raise RuntimeError("Deep Agent DeckSpec repair loop ended unexpectedly.")


def generate_both(
    *, prompt: str, model: Any, project_root: Path = PROJECT_ROOT
) -> dict[str, Any]:
    root = project_root.resolve()
    run_id = uuid.uuid4().hex[:10]
    skill_root = root / ".claude" / "skills"
    standalone_skill_text = []
    for name in STANDALONE_SKILLS:
        skill_path = skill_root / name
        if skill_path.is_dir():
            skill_path /= "SKILL.md"
        standalone_skill_text.append(skill_path.read_text(encoding="utf-8"))
    standalone_prompt = (
        STANDALONE_SYSTEM_PROMPT
        + "\n\nProject skills and contract:\n\n"
        + "\n\n---\n\n".join(standalone_skill_text)
        + "\n\nUse the supplied render and review tools. Do not invent dates, sources, benchmarks, "
        "statistics, or other details not supported by the brief."
    )

    standalone_path = Path("output") / f"run_{run_id}_standalone.pptx"
    deep_path = Path("output") / f"run_{run_id}_deep_agent.pptx"
    work_path = root / ".build" / "deep-agent-runs" / run_id / "deck_spec.json"
    work_path.parent.mkdir(parents=True, exist_ok=True)
    (root / "output").mkdir(parents=True, exist_ok=True)

    standalone_agent = create_standalone_agent(
        model=model,
        project_root=root,
        output_path=standalone_path,
        skill_prompt=standalone_prompt,
    )
    standalone_agent.invoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Create a PowerPoint from this brief. Save it at "
                        f"`{standalone_path.as_posix()}` and review it.\n\n{prompt}"
                    )
                )
            ]
        }
    )
    if not standalone_path.is_file():
        raise RuntimeError("Standalone agent finished without producing its PowerPoint file.")
    standalone_review = inspect_pptx(
        root / standalone_path,
        expected_slides=None,
    )
    if not standalone_review["valid"]:
        raise RuntimeError("Standalone skill output failed review: " + "; ".join(standalone_review["errors"]))
    deep_agent = create_presentation_agent(
        model=model,
        project_root=root,
        spec_path=work_path,
    )
    deep_render = _run_deep_agent(
        agent=deep_agent,
        prompt=prompt,
        root=root,
        spec_path=work_path,
        output_path=deep_path,
    )
    deep_review = deep_render["review"]

    return {
        "standalone": {
            "path": standalone_path.as_posix(),
            "review": standalone_review,
            "bytes": standalone_path.stat().st_size,
        },
        "deep_agent": {
            "path": deep_path.as_posix(),
            "review": deep_review,
            "bytes": deep_path.stat().st_size,
        },
    }
