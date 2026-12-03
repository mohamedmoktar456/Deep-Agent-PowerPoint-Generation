"""Live request handling for the web UI."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

from .agent import create_presentation_agent
from .providers import create_chat_model, resolve_api_key
from .renderer import PROJECT_ROOT
from .validation import inspect_pptx

MODEL_RE = re.compile(r"^[A-Za-z0-9._:/-]{2,120}$")


def generate_from_prompt(
    *,
    prompt: str,
    provider: str,
    model_name: str,
    api_key: str,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    prompt = prompt.strip()
    provider = provider.strip().lower()
    model_name = model_name.strip()
    if len(prompt) < 12:
        raise ValueError("Add a little more detail to the presentation prompt.")
    if len(prompt) > 30_000:
        raise ValueError("The prompt is too long. Keep it under 30,000 characters.")
    if not MODEL_RE.fullmatch(model_name):
        raise ValueError("Model name may contain letters, numbers, dots, underscores, slashes, and hyphens.")

    secret = resolve_api_key(provider, api_key)
    model = create_chat_model(provider, model_name, secret)
    filename = f"presentation_{uuid.uuid4().hex[:10]}.pptx"
    output_path = Path("output") / filename
    agent = create_presentation_agent(
        model=model,
        project_root=project_root,
        output_path=output_path,
    )
    user_message = (
        "Create an editable PowerPoint from this user brief. Follow the project skills, "
        "preserve the evidence boundary, build the deck with render_presentation, and call "
        "review_presentation before finishing.\n\n"
        f"USER BRIEF\n{prompt}"
    )
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": user_message}]})
    except Exception as exc:
        safe_message = str(exc).replace(secret, "[redacted API key]")
        raise RuntimeError(safe_message) from None

    target = project_root / output_path
    if not target.is_file():
        raise RuntimeError("The model finished without creating a PowerPoint. Try a more specific brief.")
    review = inspect_pptx(target)
    if not review["valid"]:
        raise RuntimeError("The generated PowerPoint failed structural review: " + "; ".join(review["errors"]))
    return {
        "filename": filename,
        "download_url": f"/output/{filename}",
        "review": review,
        "message_count": len(result.get("messages", [])),
        "provider": provider,
        "model": model_name,
    }
