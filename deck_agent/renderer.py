"""Validate a deck specification and invoke the portable PPTX renderer."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from .models import DeckSpec

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RENDERER = (
    PROJECT_ROOT / ".claude" / "skills" / "powerpoint-generation" / "scripts" / "build_deck.mjs"
)


def project_path(path: str | Path, root: Path = PROJECT_ROOT) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve()


def render_spec(
    spec: dict[str, Any],
    output_path: str | Path,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Render a validated spec to a PPTX under the project output directory."""
    validated = DeckSpec.model_validate(spec)
    root = project_root.resolve()
    output_dir = (root / "output").resolve()
    target = project_path(output_path, root)
    if not target.is_relative_to(output_dir):
        raise ValueError(
            "Generated PowerPoint files must be saved under the project output/ directory."
        )
    if target.suffix.lower() != ".pptx":
        raise ValueError("Output filename must end in .pptx.")

    build_dir = root / ".build" / "specs"
    build_dir.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    spec_file = build_dir / f"{target.stem}.json"
    spec_file.write_text(
        json.dumps(validated.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    node = os.environ.get("NODE_BIN", "node")
    command = [node, str(RENDERER), "--spec", str(spec_file), "--output", str(target)]
    completed = subprocess.run(command, cwd=root, text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"PowerPoint renderer failed:\n{completed.stderr.strip()}")
    if not target.is_file() or target.stat().st_size < 4096:
        raise RuntimeError("PowerPoint renderer did not produce a non-empty PPTX file.")
    return {
        "path": target.relative_to(root).as_posix(),
        "bytes": target.stat().st_size,
        "slides": len(validated.slides) + 1,
        "renderer_output": completed.stdout.strip(),
    }
