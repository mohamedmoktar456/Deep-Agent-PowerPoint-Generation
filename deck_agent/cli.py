"""Command line entry points for building, reviewing, and running the agent."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .agent import create_presentation_agent
from .models import parse_deck_spec_json
from .providers import create_chat_model, resolve_api_key
from .renderer import PROJECT_ROOT, render_spec
from .validation import inspect_pptx


def _read_spec(path: str, root: Path) -> tuple[Path, dict[str, Any]]:
    spec_path = Path(path)
    if not spec_path.is_absolute():
        spec_path = root / spec_path
    parsed = parse_deck_spec_json(spec_path.read_text(encoding="utf-8"))
    return spec_path, parsed.model_dump(mode="json")


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(
        prog="deck-agent", description="Build editable PowerPoint decks with shared skills."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build", help="Render a JSON deck specification directly.")
    build_parser.add_argument("--spec", required=True)
    build_parser.add_argument("--output", required=True)

    run_parser = subparsers.add_parser("run", help="Run the live LangChain Deep Agent.")
    run_parser.add_argument("--prompt", required=True)
    run_parser.add_argument("--output", default="output/live_agent.pptx")
    run_parser.add_argument(
        "--model", default=os.environ.get("DEEP_AGENT_MODEL", "google:gemini-3.5-flash-lite")
    )

    review_parser = subparsers.add_parser(
        "review", help="Run structural checks on an existing PPTX."
    )
    review_parser.add_argument("--file", required=True)

    ui_parser = subparsers.add_parser("ui", help="Start the local presentation prompt interface.")
    ui_parser.add_argument("--host", default="127.0.0.1")
    ui_parser.add_argument("--port", default=8765, type=int)

    args = parser.parse_args()
    root = PROJECT_ROOT.resolve()

    if args.command == "build":
        _, spec = _read_spec(args.spec, root)
        result = render_spec(spec, args.output, project_root=root)
        report = inspect_pptx(root / result["path"], expected_slides=result["slides"])
        if not report["valid"]:
            raise SystemExit(json.dumps(report, indent=2))
        print(json.dumps({**result, "review": report}, indent=2))
        return

    if args.command == "run":
        model_spec = args.model.strip()
        provider, separator, model_name = model_spec.partition(":")
        if separator and provider != "google":
            raise SystemExit("This project is configured for Google AI Studio only.")
        if not separator:
            model_name = model_spec
        live_model = create_chat_model(
            "google", model_name, resolve_api_key("google", submitted_key=None)
        )
        output_path = Path(args.output)
        spec_path = root / ".build" / "deep-agent-runs" / "cli" / "deck_spec.json"
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        agent = create_presentation_agent(
            model=live_model, project_root=root, spec_path=spec_path
        )
        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "Create a PowerPoint from this brief. Use the harness filesystem "
                            f"to save the DeckSpec at `/{spec_path.relative_to(root).as_posix()}`.\n\n"
                            + args.prompt
                        ),
                    }
                ]
            }
        )
        if not spec_path.is_file():
            raise SystemExit("The agent finished without writing its DeckSpec file.")
        deck_spec = parse_deck_spec_json(spec_path.read_text(encoding="utf-8")).model_dump(mode="json")
        rendered_result = render_spec(deck_spec, output_path, project_root=root)
        rendered = root / rendered_result["path"]
        report = inspect_pptx(rendered)
        print(
            json.dumps(
                {
                    "path": rendered_result["path"],
                    "specification": spec_path.relative_to(root).as_posix(),
                    "review": report,
                    "messages": len(result["messages"]),
                },
                indent=2,
            )
        )
        if not report["valid"]:
            raise SystemExit(1)
        return

    if args.command == "ui":
        from .ui import serve

        serve(args.host, args.port)
        return

    file_path = Path(args.file)
    if not file_path.is_absolute():
        file_path = root / file_path
    report = inspect_pptx(file_path)
    print(json.dumps(report, indent=2))
    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
