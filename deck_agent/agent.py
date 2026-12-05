"""Standalone fixed-tool agent and harness-native LangChain Deep Agent."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.tools import tool

from .models import parse_deck_spec_json
from .renderer import PROJECT_ROOT, render_spec
from .validation import inspect_pptx

load_dotenv()

STANDALONE_SYSTEM_PROMPT = """You are the Standalone PowerPoint skill agent.
Follow the supplied project skills and content contract. Use only facts and numbers in the
brief or verified user-supplied material. Leave dates blank unless supplied, label assumptions,
and never invent sources. Build a complete DeckSpec JSON object and call render_presentation
with it. Then call review_presentation. If either tool reports an error, repair the specification
and try again. Finish with the saved PPTX path and a concise description of the skills supplied.
"""

DEEP_AGENT_SYSTEM_PROMPT = """Create clear, evidence-led, editable PowerPoint presentations.
Use the built-in Deep Agent harness capabilities; this agent is intentionally created without
custom PowerPoint tools. Read the `powerpoint-generation` skill before drafting. Use
`source-research` when the brief requires external verification and `visual-review` when reviewing
the result. Only use user-supplied facts and numbers; label assumptions, leave dates blank unless
provided, and do not invent sources. The host application will render and structurally inspect the
DeckSpec after you write it to the requested specification path, then send any validation errors
back for repair. Plan the work before drafting, and use the built-in `task` tool when delegation
would materially help. Never read `.env`, credentials, or other secret files.
Creativity is a core requirement for every presentation. Develop a distinctive visual concept and
narrative that fit the audience and purpose. Give each slide one clear takeaway, vary compositions,
and choose the most expressive supported layout, chart, diagram, or visual metaphor for the idea.
Avoid generic, repetitive title-and-bullet or card layouts. Make the deck memorable, polished, and
visually cohesive while keeping every creative choice in service of clarity and the supplied
evidence. Never trade accuracy, legibility, or accessibility for novelty. Before finishing, review
the planned slides for originality, story flow, visual variety, and weak or generic treatments;
revise those slides before writing the final DeckSpec.
Before drafting, inspect the skill catalog exposed by the Deep Agent skills middleware. In
addition to the required PowerPoint skill, choose one to three specialist skills whose descriptions
fit this brief. Read each selected skill's full `SKILL.md` with the built-in `read_file` tool; do
not ask the user to select skills. Treat `source-research` and `visual-review` as shared companion
guidance, not as the additional specialist selection. The final response must list each selected
skill read and why it fit, plus the harness tools actually used.
"""


def make_render_tool(project_root: Path, output_path: Path):
    """Create the fixed renderer tool used only by the Standalone agent."""

    @tool
    def render_presentation(deck_spec_json: str) -> str:
        """Render a complete DeckSpec JSON object to an editable PowerPoint file."""
        try:
            spec = parse_deck_spec_json(deck_spec_json).model_dump(mode="json")
            result = render_spec(spec, output_path, project_root=project_root)
            return json.dumps({"ok": True, **result})
        except Exception as exc:  # Errors go back to the model so it can repair the spec.
            return json.dumps({"ok": False, "error": str(exc)})

    return render_presentation


def make_review_tool(project_root: Path, output_path: Path):
    """Create the fixed structural review tool used only by the Standalone agent."""

    @tool
    def review_presentation() -> str:
        """Check the rendered PPTX package, slides, notes, tables, charts, and bounds."""
        target = output_path if output_path.is_absolute() else project_root / output_path
        return json.dumps(inspect_pptx(target), ensure_ascii=False)

    return review_presentation


def create_standalone_agent(
    *,
    model: Any,
    project_root: Path = PROJECT_ROOT,
    output_path: Path = Path("output/standalone.pptx"),
    skill_prompt: str,
):
    """Create a regular LangChain agent with the manually supplied fixed toolset."""
    return create_agent(
        model=model,
        tools=[
            make_render_tool(project_root, output_path),
            make_review_tool(project_root, output_path),
        ],
        system_prompt=skill_prompt,
        name="standalone-powerpoint-agent",
    )


def create_presentation_agent(
    *,
    model: Any,
    project_root: Path = PROJECT_ROOT,
    spec_path: str | Path,
):
    """Create a Deep Agent with harness-provided filesystem, planning, and delegation tools."""
    from deepagents import FilesystemPermission, create_deep_agent
    from deepagents.backends.filesystem import FilesystemBackend

    root = project_root.resolve()
    spec_file = Path(spec_path)
    if not spec_file.is_absolute():
        spec_file = root / spec_file
    spec_file = spec_file.resolve()
    if not spec_file.is_relative_to(root):
        raise ValueError("The Deep Agent specification file must stay inside the project.")
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    virtual_spec_path = "/" + spec_file.relative_to(root).as_posix()

    skills_dir = (root / ".claude" / "skills").resolve()
    if not skills_dir.is_relative_to(root) or not skills_dir.is_dir():
        raise FileNotFoundError("The project-local .claude/skills directory is missing.")
    skill_source = "/" + skills_dir.relative_to(root).as_posix()
    backend = FilesystemBackend(root_dir=str(root), virtual_mode=True)
    permissions = [
        FilesystemPermission(
            operations=["read", "write"],
            paths=["/.env", "/.env.*"],
            mode="deny",
        ),
        FilesystemPermission(
            operations=["write"],
            paths=[virtual_spec_path],
            mode="allow",
        ),
        FilesystemPermission(
            operations=["write"],
            paths=["/**"],
            mode="deny",
        ),
    ]
    task_prompt = (
        DEEP_AGENT_SYSTEM_PROMPT
        + f"\n\nWrite the complete UTF-8 DeckSpec JSON to `{virtual_spec_path}`. "
        + "The application will render and inspect the saved specification."
    )
    return create_deep_agent(
        model=model,
        system_prompt=task_prompt,
        skills=[skill_source],
        backend=backend,
        permissions=permissions,
        name="powerpoint-studio-deep-agent",
    )
