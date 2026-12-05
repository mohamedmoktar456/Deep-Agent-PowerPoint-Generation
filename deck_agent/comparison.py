"""Run the fixed-tool Standalone path and the harness-native Deep Agent on one brief."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage
from langsmith import traceable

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
SHARED_DEEP_AGENT_SKILLS = {"powerpoint-generation", "source-research", "visual-review"}


def discover_skill_catalog(project_root: Path) -> dict[str, dict[str, str]]:
    """Read skill names and descriptions from project-local SKILL.md frontmatter."""
    root = project_root.resolve() / ".claude" / "skills"
    catalog: dict[str, dict[str, str]] = {}
    for skill_file in sorted(root.glob("*/SKILL.md")):
        content = skill_file.read_text(encoding="utf-8")
        frontmatter = content.split("---", 2)[1] if content.startswith("---") else ""

        def metadata_value(key: str, source: str = frontmatter) -> str:
            match = re.search(rf"(?m)^{re.escape(key)}:\s*(.*?)\s*$", source)
            return match.group(1).strip().strip("\"'") if match else ""

        skill_id = metadata_value("name") or skill_file.parent.name
        description = metadata_value("description")
        catalog[skill_id] = {
            "id": skill_id,
            "label": skill_id.replace("-", " ").title(),
            "description": description or f"Instructions from {skill_id}/SKILL.md.",
            "path": skill_file.relative_to(project_root.resolve()).as_posix(),
        }
    return catalog


def _named_run(runnable: Any, *, name: str, tags: list[str]) -> Any:
    configure = getattr(runnable, "with_config", None)
    if not callable(configure):
        return runnable
    return configure({"run_name": name, "tags": tags})


def _trace_inputs(inputs: dict[str, Any]) -> dict[str, str]:
    prompt = inputs.get("prompt")
    return {"prompt": prompt} if isinstance(prompt, str) else {}


def _message_tool_calls(result: dict[str, Any]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for message in result.get("messages", []):
        if isinstance(message, dict):
            message_calls = message.get("tool_calls", [])
        else:
            message_calls = getattr(message, "tool_calls", []) or []
        for call in message_calls:
            if isinstance(call, dict):
                name = call.get("name") or call.get("function", {}).get("name")
                args = call.get("args") or call.get("function", {}).get("arguments") or {}
            else:
                name = getattr(call, "name", None)
                args = getattr(call, "args", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            if name:
                calls.append({"name": str(name), "args": args if isinstance(args, dict) else {}})
    return calls


def _read_paths(calls: list[dict[str, Any]]) -> list[str]:
    paths = []
    for call in calls:
        if call["name"] != "read_file":
            continue
        args = call["args"]
        path = args.get("file_path") or args.get("path")
        if isinstance(path, str):
            paths.append(path.replace("\\", "/"))
    return paths


def _skills_read_by_agent(calls: list[dict[str, Any]]) -> list[str]:
    result: list[str] = []
    for path in _read_paths(calls):
        match = re.search(r"(?:^|/)skills/([^/]+)/SKILL\.md$", path, re.IGNORECASE)
        if match and match.group(1) not in result:
            result.append(match.group(1))
        if path.lower().endswith("/powerpoint-generation/references/content_contract.md"):
            resource = "powerpoint-generation/references/content_contract.md"
            if resource not in result:
                result.append(resource)
    return result


def _final_response(result: dict[str, Any]) -> str:
    for message in reversed(result.get("messages", [])):
        if isinstance(message, dict):
            content = message.get("content", "")
            has_tools = bool(message.get("tool_calls"))
        else:
            content = getattr(message, "content", "")
            has_tools = bool(getattr(message, "tool_calls", None))
        if has_tools or not content:
            continue
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            return "\n".join(
                item.get("text", "") for item in content if isinstance(item, dict)
            ).strip()
    return ""


def _specialist_skill_records(
    skills_read: list[str], skill_catalog: dict[str, dict[str, str]]
) -> list[dict[str, str]]:
    return [
        skill_catalog[skill_id]
        for skill_id in skills_read
        if skill_id in skill_catalog and skill_id not in SHARED_DEEP_AGENT_SKILLS
    ]


def _run_deep_agent(
    *, agent: Any, prompt: str, root: Path, spec_path: Path, output_path: Path
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], list[str]]:
    relative_spec = spec_path.relative_to(root).as_posix()
    request = (
        "Create and review an editable PowerPoint from this brief. Read the PowerPoint skill and "
        "choose suitable specialist skills before drafting. Save the DeckSpec JSON at "
        f"`/{relative_spec}`.\n\nBrief:\n{prompt}"
    )
    result = agent.invoke({"messages": [HumanMessage(content=request)]})
    spec_path.parent.mkdir(parents=True, exist_ok=True)

    render_result: dict[str, Any] | None = None
    review: dict[str, Any] | None = None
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
                break
            issue = "; ".join(review["errors"])
        except Exception as exc:
            issue = str(exc)
        if attempt == 2:
            raise RuntimeError(f"Deep Agent DeckSpec did not pass host rendering/review: {issue}")
        repair_request = (
            "The host application could not validate the DeckSpec. Use the built-in filesystem "
            f"tools to repair `/{relative_spec}`. Error: {issue}. Then return the selected "
            "specialist skills and a brief-specific reason in your final message."
        )
        result = agent.invoke(
            {"messages": [*result.get("messages", []), HumanMessage(content=repair_request)]}
        )

    assert render_result is not None and review is not None
    return result, {**render_result, "review": review}, _message_tool_calls(result), _skills_read_by_agent(_message_tool_calls(result))


@traceable(
    name="PowerPoint comparison",
    run_type="chain",
    tags=["powerpoint", "comparison"],
    process_inputs=_trace_inputs,
)
def compare_prompt(
    *, prompt: str, model: Any, project_root: Path = PROJECT_ROOT
) -> dict[str, Any]:
    root = project_root.resolve()
    skill_catalog = discover_skill_catalog(root)
    missing_skills = SHARED_DEEP_AGENT_SKILLS - skill_catalog.keys()
    if missing_skills:
        raise FileNotFoundError("Missing shared skills: " + ", ".join(sorted(missing_skills)))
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

    standalone_path = Path("output") / f"comparison_{run_id}_standalone.pptx"
    deep_path = Path("output") / f"comparison_{run_id}_deep_agent.pptx"
    work_path = root / ".build" / "deep-agent-runs" / run_id / "deck_spec.json"
    work_path.parent.mkdir(parents=True, exist_ok=True)
    (root / "output").mkdir(parents=True, exist_ok=True)

    standalone_agent = create_standalone_agent(
        model=model,
        project_root=root,
        output_path=standalone_path,
        skill_prompt=standalone_prompt,
    )
    standalone_run = _named_run(
        standalone_agent,
        name="Standalone skill generation",
        tags=["standalone", "powerpoint", "fixed-tools"],
    )
    standalone_result = standalone_run.invoke(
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
    standalone_calls = _message_tool_calls(standalone_result)
    if not standalone_path.is_file():
        raise RuntimeError("Standalone agent finished without calling render_presentation successfully.")
    if not any(call["name"] == "render_presentation" for call in standalone_calls):
        raise RuntimeError("Standalone agent did not call its supplied render_presentation tool.")
    standalone_review = inspect_pptx(
        root / standalone_path,
        expected_slides=None,
    )
    if not standalone_review["valid"]:
        raise RuntimeError("Standalone skill output failed review: " + "; ".join(standalone_review["errors"]))
    if not any(call["name"] == "review_presentation" for call in standalone_calls):
        raise RuntimeError("Standalone agent did not call its supplied review_presentation tool.")

    deep_agent = create_presentation_agent(
        model=model,
        project_root=root,
        spec_path=work_path,
    )
    traced_agent = _named_run(
        deep_agent,
        name="LangChain Deep Agent generation",
        tags=["deep-agent", "powerpoint", "harness-native-tools"],
    )
    deep_result, deep_render, deep_calls, deep_skills = _run_deep_agent(
        agent=traced_agent,
        prompt=prompt,
        root=root,
        spec_path=work_path,
        output_path=deep_path,
    )
    if "powerpoint-generation" not in deep_skills:
        raise RuntimeError("Deep Agent did not read the shared powerpoint-generation skill.")
    specialist_ids = [
        skill_id for skill_id in deep_skills
        if skill_id in skill_catalog and skill_id not in SHARED_DEEP_AGENT_SKILLS
    ]
    if not specialist_ids:
        raise RuntimeError("Deep Agent did not read an additional specialist skill.")

    final_text = _final_response(deep_result)
    selection = {
        "skills": _specialist_skill_records(deep_skills, skill_catalog),
        "rationale": final_text or "The agent did not return a separate skill-selection explanation.",
    }
    standalone = {
        "path": standalone_path.as_posix(),
        "review": standalone_review,
    }
    deep = {
        "path": deep_path.as_posix(),
        "review": deep_render["review"],
        "skills_read": deep_skills,
        "message_count": len(deep_result.get("messages", [])),
    }

    return {
        "standalone": {
            **standalone,
            "bytes": standalone_path.stat().st_size,
            "tools_used": list(dict.fromkeys(call["name"] for call in standalone_calls)),
        },
        "deep_agent": {
            **deep,
            "bytes": deep_path.stat().st_size,
            "tools_used": list(dict.fromkeys(call["name"] for call in deep_calls)),
        },
        "deep_agent_skill_selection": selection,
    }
