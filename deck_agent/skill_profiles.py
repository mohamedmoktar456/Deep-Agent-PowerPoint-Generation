"""Catalog and validate specialist skills available to the Deep Agent."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from shutil import copytree, rmtree
from threading import RLock

DEEP_AGENT_SPECIALISTS: dict[str, dict[str, str]] = {
    "decision-deck-architect": {
        "label": "Decision Deck Architect",
        "description": "Builds an audience-specific narrative that leads to a clear decision.",
    },
    "evidence-auditor": {
        "label": "Evidence Auditor",
        "description": "Checks claims, numbers, assumptions, sources, and calculations slide by slide.",
    },
    "visual-storyteller": {
        "label": "Visual Storyteller",
        "description": "Plans varied visual layouts and improves clarity, hierarchy, and readability.",
    },
}

SHARED_DEEP_AGENT_SKILLS = (
    "powerpoint-generation",
    "source-research",
    "visual-review",
)
STANDALONE_SKILLS = (
    "powerpoint-generation",
    "powerpoint-generation/references/content_contract.md",
    "source-research",
    "visual-review",
)


def get_deep_agent_specialist(skill_id: str) -> dict[str, str]:
    """Return a known specialist or reject an unknown skill identifier."""
    try:
        return {"id": skill_id, **DEEP_AGENT_SPECIALISTS[skill_id]}
    except KeyError as exc:
        raise ValueError("Choose one of the available Deep Agent specialist skills.") from exc


_SKILL_STAGE_LOCK = RLock()


def build_deep_agent_skill_sources(project_root: Path) -> list[str]:
    """Stage shared skills plus the full specialist catalog for autonomous selection."""
    root = project_root.resolve()
    skill_names = (*SHARED_DEEP_AGENT_SKILLS, *DEEP_AGENT_SPECIALISTS)
    canonical_root = root / ".claude" / "skills"
    source_dirs = {name: canonical_root / name for name in skill_names}

    fingerprint = sha256()
    for name, source_dir in source_dirs.items():
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Required skill directory is missing: {name}")
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                fingerprint.update(path.relative_to(source_dir).as_posix().encode("utf-8"))
                fingerprint.update(path.read_bytes())

    version = fingerprint.hexdigest()[:12]
    cache_root = (root / ".build" / "deep-agent-skills").resolve()
    staged_root = (cache_root / f"catalog-{version}").resolve()
    if not cache_root.is_relative_to(root) or not staged_root.is_relative_to(cache_root):
        raise ValueError("The staged Deep Agent skills path must stay inside the project cache.")
    staged_skills = staged_root / "skills"

    with _SKILL_STAGE_LOCK:
        required_files = [staged_skills / name / "SKILL.md" for name in skill_names]
        if not all(path.is_file() for path in required_files):
            if staged_root.exists():
                rmtree(staged_root)
            staged_root.mkdir(parents=True, exist_ok=True)
            try:
                for name, source_dir in source_dirs.items():
                    copytree(source_dir, staged_skills / name)
            except Exception:
                if staged_root.exists():
                    rmtree(staged_root)
                raise

    source_path = "/" + staged_skills.relative_to(root).as_posix()
    return [source_path]
