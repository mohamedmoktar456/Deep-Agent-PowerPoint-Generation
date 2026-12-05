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

HARNESS_TOOL_DESCRIPTIONS = {
    "read_file": "Read a skill, reference, brief, or project file.",
    "write_file": "Write the Deep Agent's DeckSpec file.",
    "edit_file": "Repair the DeckSpec after host validation feedback.",
    "ls": "List files through the harness filesystem.",
    "glob": "Find files through the harness filesystem.",
    "grep": "Search project files through the harness filesystem.",
    "task": "Delegate a focused subtask to a harness-managed subagent.",
}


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


def _tool_rows(calls: list[dict[str, Any]], *, standalone: bool) -> list[tuple[str, str, int]]:
    counts: dict[str, int] = {}
    for call in calls:
        name = call["name"]
        counts[name] = counts.get(name, 0) + 1
    descriptions = {
        "render_presentation": "Manually supplied Standalone tool: render an editable PPTX.",
        "review_presentation": "Manually supplied Standalone tool: inspect the saved PPTX.",
        **HARNESS_TOOL_DESCRIPTIONS,
    }
    return [
        (name, descriptions.get(name, "Harness-provided tool called by the Deep Agent."), count)
        for name, count in counts.items()
    ]


def _comparison_report(
    prompt: str,
    standalone: dict[str, Any],
    deep: dict[str, Any],
    selection: dict[str, Any],
    usage_path: str,
) -> str:
    left = standalone["review"]
    right = deep["review"]
    safe_prompt = prompt.replace("|", "\\|").replace("\n", " ")
    safe_summary = selection["rationale"].replace("|", "\\|").replace("\n", " ")
    specialists = ", ".join(f"`{item['id']}`" for item in selection["skills"]) or "none recorded"
    return "\n".join(
        [
            "# Prompt-driven PowerPoint comparison",
            "",
            f"**Brief:** {safe_prompt}",
            "",
            "## Skill and tool setup",
            "",
            "- **Shared skill:** both paths receive the same `powerpoint-generation` skill.",
            "- **Standalone:** a regular LangChain agent receives a fixed, manually supplied renderer and review tool.",
            "- **Deep Agent:** uses LangChain Deep Agents' harness tools and skill middleware; no custom PowerPoint tools are passed to `create_deep_agent`.",
            f"- **Additional Deep Agent skills read:** {specialists}.",
            f"- **Deep Agent's skill/tool summary:** {safe_summary}",
            "",
            "## Structural output comparison",
            "",
            "| Check | Standalone | Deep Agent |",
            "| --- | ---: | ---: |",
            f"| Valid PPTX package | {'PASS' if left['valid'] else 'FAIL'} | {'PASS' if right['valid'] else 'FAIL'} |",
            f"| Slides | {left.get('slide_count', 0)} | {right.get('slide_count', 0)} |",
            f"| Native charts | {left.get('chart_part_count', 0)} | {right.get('chart_part_count', 0)} |",
            f"| Slides with native tables | {left.get('table_slide_count', 0)} | {right.get('table_slide_count', 0)} |",
            f"| Speaker notes parts | {left.get('notes_slide_count', 0)} | {right.get('notes_slide_count', 0)} |",
            f"| Bounds warnings | {left.get('shape_bounds_warnings', 0)} | {right.get('shape_bounds_warnings', 0)} |",
            "",
            "## What this comparison measures",
            "",
            "Both paths receive the same user brief, Google model instance, main PowerPoint skill, and renderer. Each path creates its own DeckSpec. The Standalone agent uses its fixed renderer/review toolset; the Deep Agent relies on its built-in planning, filesystem, skill-loading, and delegation capabilities, while the application renders and inspects its saved DeckSpec.",
            "",
            "These checks establish package and structure parity. They do not score narrative quality or visual appearance. The same renderer holds slide styling constant, and the human scorecard below is intentionally blank until a person inspects both decks.",
            "",
            "## Human quality scorecard (1 = weak, 5 = strong)",
            "",
            "| Category | Standalone | Deep Agent | Review criteria |",
            "| --- | ---: | ---: | --- |",
            "| Narrative | — | — | Clear sequence from opening to decision |",
            "| Evidence | — | — | Brief fidelity, units, and labeled assumptions |",
            "| Visual hierarchy | — | — | Readable titles, exhibits, spacing, and consistency |",
            "| Editability | — | — | Native editable text, charts, and tables |",
            "| Technical integrity | — | — | Valid package, expected slides, sources, and notes |",
            "",
            "## Saved files",
            "",
            f"- Standalone: `{standalone['path']}`",
            f"- Deep Agent: `{deep['path']}`",
            f"- Skills and tools actually used: `{usage_path}`",
            "",
        ]
    )


def _skills_and_tools_report(
    prompt: str,
    standalone_calls: list[dict[str, Any]],
    deep_calls: list[dict[str, Any]],
    deep_skills: list[str],
    selection_summary: str,
    standalone_path: str,
    deep_path: str,
    skill_catalog: dict[str, dict[str, str]],
) -> str:
    safe_prompt = prompt.replace("|", "\\|").replace("\n", " ")
    standalone_skills = [
        ("powerpoint-generation", ".claude/skills/powerpoint-generation/SKILL.md", "Main generation instructions loaded into the Standalone system prompt."),
        ("content contract", ".claude/skills/powerpoint-generation/references/content_contract.md", "DeckSpec shape and supported slide layouts supplied to the Standalone agent."),
        ("source-research", ".claude/skills/source-research/SKILL.md", "Research and source-handling guidance loaded into the prompt."),
        ("visual-review", ".claude/skills/visual-review/SKILL.md", "Review guidance loaded into the prompt."),
    ]
    paths = {skill_id: item["path"] for skill_id, item in skill_catalog.items()}
    paths["powerpoint-generation/references/content_contract.md"] = (
        ".claude/skills/powerpoint-generation/references/content_contract.md"
    )
    labels = {skill_id: item["label"] for skill_id, item in skill_catalog.items()}
    labels.update({
        "powerpoint-generation": "Main PowerPoint generation skill",
        "source-research": "Research/source skill",
        "visual-review": "Review skill",
        "powerpoint-generation/references/content_contract.md": "DeckSpec content contract",
    })

    def tool_table(calls: list[dict[str, Any]], *, standalone: bool) -> list[str]:
        rows = _tool_rows(calls, standalone=standalone)
        if not rows:
            return ["| — | No tool call was recorded. | 0 |"]
        return [f"| `{name}` | {description} | {count} |" for name, description, count in rows]

    standalone_tool_rows = tool_table(standalone_calls, standalone=True)
    deep_tool_rows = tool_table(deep_calls, standalone=False)
    deep_skill_rows = []
    for skill_id in deep_skills:
        if skill_id == "powerpoint-generation/references/content_contract.md":
            description = "Supporting contract read by the Deep Agent through the harness filesystem."
        elif skill_id in skill_catalog:
            description = skill_catalog[skill_id]["description"]
        else:
            description = "Shared skill instructions read through the harness filesystem."
        deep_skill_rows.append(
            f"| `{skill_id}` | `{paths[skill_id]}` | {labels[skill_id]} {description} |"
        )
    if not deep_skill_rows:
        deep_skill_rows.append("| — | — | No SKILL.md read was observed in the tool-call trace. |")
    specialist_ids = [
        skill_id for skill_id in deep_skills
        if skill_id in skill_catalog and skill_id not in SHARED_DEEP_AGENT_SKILLS
    ]
    safe_summary = selection_summary.replace("|", "\\|").replace("\n", " ")[:1800]
    specialist_lines = [
        f"- `{skill_id}` — {skill_catalog[skill_id]['description']}" for skill_id in specialist_ids
    ]
    if not specialist_lines:
        specialist_lines = ["- No additional specialist skill was read."]

    return "\n".join(
        [
            "# Skills and tools used by each generation path",
            "",
            f"**Brief:** {safe_prompt}",
            "",
            "Tool use below is extracted from each agent's actual tool-call messages. The Deep Agent skill list is based on observed `read_file` calls, so it records which instructions were loaded, not a guarantee that every instruction was followed.",
            "",
            "## Standalone",
            "",
            "### Skills supplied to the agent",
            "",
            "| Skill or reference | Project file | Role |",
            "| --- | --- | --- |",
            *[f"| `{name}` | `{path}` | {role} |" for name, path, role in standalone_skills],
            "",
            "### Fixed tools actually called",
            "",
            "| Tool | Purpose | Calls |",
            "| --- | --- | ---: |",
            *standalone_tool_rows,
            "",
            "## LangChain Deep Agent",
            "",
            "### Skills actually read through the harness",
            "",
            "| Skill | Project file | Purpose |",
            "| --- | --- | --- |",
            *deep_skill_rows,
            "",
            "### Additional specialist skills selected by the Deep Agent",
            "",
            *specialist_lines,
            "",
            f"**Selection explanation from the agent's final message:** {safe_summary or 'No separate rationale was returned.'}",
            "",
            "### Harness tools actually called",
            "",
            "| Built-in tool | Purpose | Calls |",
            "| --- | --- | ---: |",
            *deep_tool_rows,
            "",
            "The Deep Agent receives the harness's default filesystem and subagent/task capabilities. No custom PowerPoint tool or optional planning middleware is passed to `create_deep_agent`. The host application renders the DeckSpec and performs the structural review after the Deep Agent writes it.",
            "",
            f"**Standalone deck:** `{standalone_path}`",
            f"**Deep Agent deck:** `{deep_path}`",
            "",
        ]
    )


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

    usage_path = Path("output") / f"skills_comparison_{run_id}.md"
    comparison_path = Path("output") / f"comparison_{run_id}.md"
    (root / usage_path).write_text(
        _skills_and_tools_report(
            prompt,
            standalone_calls,
            deep_calls,
            deep_skills,
            selection["rationale"],
            standalone_path.as_posix(),
            deep_path.as_posix(),
            skill_catalog,
        ),
        encoding="utf-8",
    )
    (root / comparison_path).write_text(
        _comparison_report(prompt, standalone, deep, selection, usage_path.as_posix()),
        encoding="utf-8",
    )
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
        "comparison_path": comparison_path.as_posix(),
        "skills_comparison_path": usage_path.as_posix(),
    }
