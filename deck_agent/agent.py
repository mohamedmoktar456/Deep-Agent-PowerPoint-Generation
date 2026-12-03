"""LangChain Deep Agent assembly with shared project skills."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.tools import tool

from .models import DeckSpec
from .renderer import PROJECT_ROOT, render_spec
from .validation import inspect_pptx

load_dotenv()

SYSTEM_PROMPT = """You create clear, evidence-led, editable PowerPoint presentations.
Load and follow the powerpoint-generation skill for deck tasks. Use source-research when claims
need verification and visual-review before you describe a deck as complete. The project skills
are shared with Claude Code. Treat user-supplied data as the evidence boundary: do not invent
facts, citations, units, or estimates. Never invent a presentation date; leave it blank unless
the user supplies one. Do not invent source names or claim that a proposed milestone came from a
source. Label generated operational suggestions as proposed. Use only user-supplied numbers and
timing unless the user asks for research. When there are no external sources, cite the user brief
as the source and state that no external data was used. Label assumptions. Create a concise narrative, use the
supported JSON contract, call render_presentation, then call review_presentation on the resulting
file. Save generated files under output/. If a structural review fails, repair the specification
and render again. Structural checks do not count as visual inspection."""


def make_render_tool(project_root: Path, output_path: Path):
    @tool
    def render_presentation(deck_spec_json: str) -> str:
        """Build an editable PowerPoint from a JSON deck specification.

        Follow .claude/skills/powerpoint-generation/references/content_contract.md.
        The generated file is written to the requested output path under output/.
        """
        try:
            spec = DeckSpec.model_validate_json(deck_spec_json).model_dump(mode="json")
            result = render_spec(spec, output_path, project_root=project_root)
            return json.dumps({"ok": True, **result})
        except Exception as exc:  # Tool errors are returned to the agent for repair.
            return json.dumps({"ok": False, "error": str(exc)})

    return render_presentation


def make_review_tool(project_root: Path, output_path: Path):
    @tool
    def review_presentation() -> str:
        """Check the generated PowerPoint's OOXML, slide count, chart/table parts, notes, and bounds."""
        target = output_path if output_path.is_absolute() else project_root / output_path
        report = inspect_pptx(target)
        return json.dumps(report, ensure_ascii=False)

    return review_presentation


def create_presentation_agent(
    *,
    model: Any,
    project_root: Path = PROJECT_ROOT,
    output_path: Path = Path("output/deep_agent.pptx"),
):
    """Create a self-hosted Deep Agent with the exact skill tree used by Claude Code."""
    from deepagents import create_deep_agent
    from deepagents.backends.filesystem import FilesystemBackend

    root = project_root.resolve()
    backend = FilesystemBackend(root_dir=str(root))
    return create_deep_agent(
        model=model,
        tools=[make_render_tool(root, output_path), make_review_tool(root, output_path)],
        system_prompt=SYSTEM_PROMPT,
        skills=[".claude/skills"],
        backend=backend,
        name="powerpoint-studio",
    )
