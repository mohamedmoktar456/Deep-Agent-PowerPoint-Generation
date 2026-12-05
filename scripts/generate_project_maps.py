"""Build the project architecture maps as pure, editable SVG and Markdown."""

from __future__ import annotations

import ast
import html
import re
import textwrap
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT
BG = "#08141c"
PANEL = "#10212b"
CARD = "#132834"
INK = "#eef6f7"
MUTED = "#a4b8c2"
PALETTE = {
    "ui": "#53d6bd",
    "service": "#72b5ff",
    "comparison": "#5dd5e8",
    "agent": "#c0a0ff",
    "skills": "#f1c46d",
    "models": "#86c8ff",
    "renderer": "#8de3a8",
    "operations": "#60d9ca",
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: str, size: int = 18, color: str = INK, weight: int = 500) -> str:
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
        f'font-weight="{weight}" font-family="Inter, Segoe UI, Arial, sans-serif">'
        f"{esc(value)}</text>"
    )


def wrap(value: str, columns: int) -> list[str]:
    return textwrap.wrap(value, width=columns, break_long_words=True, break_on_hyphens=False) or [""]


def svg_start(title: str, description: str, width: int, height: int) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f"<title id=\"title\">{esc(title)}</title>",
        f"<desc id=\"desc\">{esc(description)}</desc>",
        "<defs>",
        '<marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker>',
        '<marker id="arrow-teal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="9" markerHeight="9" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker>',
        "</defs>",
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        '<path d="M0 0H' + str(width) + 'V14H0Z" fill="#53d6bd"/>',
    ]


def box(x: float, y: float, w: float, h: float, fill: str = PANEL, stroke: str = "#29414d", radius: int = 18, sw: int = 2) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def arrow(x1: float, y1: float, x2: float, y2: float, color: str = "#8ca8b3", dash: str | None = None, marker: str = "arrow") -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{color}" stroke-width="3"{dash_attr} marker-end="url(#{marker})"/>'


def _qualified_functions() -> list[dict[str, object]]:
    records: list[dict[str, object]] = []

    class Collector(ast.NodeVisitor):
        def __init__(self, module: str):
            self.module = module
            self.scopes: list[str] = []

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            self.scopes.append(node.name)
            self.generic_visit(node)
            self.scopes.pop()

        def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            path = ".".join([self.module, *self.scopes, node.name])
            records.append({
                "id": path,
                "module": self.module,
                "name": node.name,
                "line": node.lineno,
                "node": node,
                "scope": list(self.scopes),
                "calls": [],
                "callers": [],
            })
            self.scopes.append(node.name)
            self.generic_visit(node)
            self.scopes.pop()

        visit_FunctionDef = _function
        visit_AsyncFunctionDef = _function

    for source in sorted((ROOT / "deck_agent").glob("*.py")):
        if source.name in {"__init__.py", "testing.py"}:
            continue
        Collector(f"deck_agent/{source.stem}").visit(ast.parse(source.read_text(encoding="utf-8")))
    return records


def _direct_python_calls(record: dict[str, object]) -> list[str]:
    root_node = record["node"]
    found: list[str] = []

    class Calls(ast.NodeVisitor):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            if node is root_node:
                for child in node.body:
                    self.visit(child)

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Lambda(self, node: ast.Lambda) -> None:
            return

        def visit_Call(self, node: ast.Call) -> None:
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
            if name:
                found.append(name)
            self.generic_visit(node)

    Calls().visit(root_node)
    return found


def _js_functions() -> list[dict[str, object]]:
    source = ROOT / ".claude/skills/powerpoint-generation/scripts/build_deck.mjs"
    content = source.read_text(encoding="utf-8")
    pattern = re.compile(r"^(?:export\s+)?(?:async\s+)?function\s+([\w$]+)\s*\(([^)]*)\)", re.M)
    matches = list(pattern.finditer(content))
    names = [match.group(1) for match in matches]
    rows = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        body = content[match.start():end]
        calls = [name for name in names if name != match.group(1) and re.search(rf"\b{re.escape(name)}\s*\(", body)]
        args = [arg.strip().split("=")[0].strip() for arg in match.group(2).split(",") if arg.strip()]
        rows.append({
            "id": f"build_deck.mjs.{match.group(1)}",
            "module": "build_deck.mjs",
            "name": match.group(1),
            "line": content.count("\n", 0, match.start()) + 1,
            "args": args,
            "calls": calls,
            "callers": [],
            "is_js": True,
        })
    return rows


def _return_summary(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    if node.returns is not None:
        return f"returns {ast.unparse(node.returns)}"
    values = []
    for child in ast.walk(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child is not node:
            continue
        if isinstance(child, ast.Return) and child.value is not None:
            value = ast.unparse(child.value).replace("\n", " ")
            if value not in values:
                values.append(value)
    if values:
        preview = ", ".join(values[:2])
        return "returns " + (preview[:100] + "…" if len(preview) > 100 else preview)
    return "side effects / completion"


def _signature(record: dict[str, object]) -> str:
    if record.get("is_js"):
        return ", ".join(record.get("args", [])) or "none"
    node = record["node"]
    args = node.args
    rows = []
    positional = [*args.posonlyargs, *args.args]
    for arg in positional:
        suffix = f": {ast.unparse(arg.annotation)}" if arg.annotation else ""
        rows.append(arg.arg + suffix)
    if args.vararg:
        rows.append("*" + args.vararg.arg)
    for arg in args.kwonlyargs:
        suffix = f": {ast.unparse(arg.annotation)}" if arg.annotation else ""
        rows.append(arg.arg + suffix)
    if args.kwarg:
        rows.append("**" + args.kwarg.arg)
    return ", ".join(rows) or "none"


def inventory() -> list[dict[str, object]]:
    python_rows = _qualified_functions()
    js_rows = _js_functions()
    rows = [*python_rows, *js_rows]
    by_name: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        by_name[str(row["name"])].append(row)
    for row in python_rows:
        module = str(row["module"])
        calls = []
        for name in _direct_python_calls(row):
            candidates = by_name.get(name, [])
            local = [item for item in candidates if item["module"] == module]
            target = local[0] if len(local) == 1 else candidates[0] if len(candidates) == 1 else None
            if target and target["id"] != row["id"] and target["id"] not in calls:
                calls.append(str(target["id"]))
        row["calls"] = calls
    for row in js_rows:
        module = str(row["module"])
        row["calls"] = [f"{module}.{name}" for name in row["calls"]]
    by_id = {str(row["id"]): row for row in rows}
    for row in rows:
        for target in row["calls"]:
            if target in by_id:
                by_id[target]["callers"].append(str(row["id"]))
    for row in rows:
        if not row.get("is_js"):
            row["signature"] = _signature(row)
            row["output"] = _return_summary(row["node"])
        else:
            row["signature"] = _signature(row)
            row["output"] = "writes editable PPTX via PptxGenJS" if row["name"] == "main" else "slide element / render helper"
    return rows


def _short_ids(values: list[str], max_chars: int = 150) -> str:
    labels = [value.split(".")[-1] for value in values]
    result = ", ".join(labels) or "—"
    return result if len(result) <= max_chars else result[: max_chars - 1] + "…"


def _function_card(row: dict[str, object], x: int, y: int, width: int, height: int, accent: str) -> list[str]:
    full_id = str(row["id"])
    calls = row["calls"]
    callers = row["callers"]
    in_text = str(row["signature"]).replace("|", "/")
    out_text = str(row["output"]).replace("|", "/")
    fields = [
        ("IN", in_text, "#b8cad1"),
        ("OUT", out_text, "#b8cad1"),
        ("CALLS", _short_ids(calls), "#a9d8cb"),
        ("CALLED BY", _short_ids(callers), "#a9d8cb"),
    ]
    searchable = " ".join([full_id, in_text, out_text, _short_ids(calls), _short_ids(callers)])
    lines = [f'<g class="function-node hover-node" tabindex="0" data-search="{esc(searchable.lower())}">']
    lines.append(f"<title>{esc(full_id)} | IN: {esc(in_text)} | OUT: {esc(out_text)} | CALLS: {esc(_short_ids(calls))} | CALLED BY: {esc(_short_ids(callers))}</title>")
    lines.append(box(x, y, width, height, CARD, accent, 12, 2))
    lines.append(f'<circle cx="{x+17}" cy="{y+20}" r="5" fill="{accent}"/>')
    title = full_id
    lines.append(text(x + 32, y + 27, title, 17, INK, 750))
    baseline = y + 55
    max_chars = max(70, int((width - 30) / 8.1))
    for label, value, color in fields:
        wrapped = wrap(f"{label} · {value}", max_chars)
        for wrapped_line in wrapped[:2]:
            lines.append(text(x + 16, baseline, wrapped_line, 14, color, 500))
            baseline += 19
    lines.append("</g>")
    return lines


def generate_architecture(rows: list[dict[str, object]]) -> str:
    lanes = [
        ("REQUEST + COMPARISON  ·  24 functions", [r for r in rows if r["module"] in {"deck_agent/ui", "deck_agent/service", "deck_agent/providers", "deck_agent/comparison"}]),
        ("AGENT SETUP  ·  6 functions", [r for r in rows if r["module"] == "deck_agent/agent"]),
        ("DECK SPEC + RENDER + OPERATIONS  ·  30 functions", [r for r in rows if r["module"] in {"deck_agent/models", "deck_agent/renderer", "deck_agent/validation", "deck_agent/cli", "deck_agent/benchmark", "build_deck.mjs"}]),
    ]
    width, height = 10000, 6400
    parts = svg_start("Project architecture and function map", "Architecture, two execution paths, skills, host services, and every named runtime function", width, height)
    parts.extend([text(80, 85, "NORTHSTAR  /  POWERPOINT STUDIO", 19, "#53d6bd", 760), text(80, 150, "Project architecture · harness boundaries · function map", 42, INK, 760)])
    parts.extend([text(80, 195, "62 named runtime functions · larger labels · compact canvas · hover any function for its full call summary", 18, MUTED, 450)])
    # Flow overview with an explicit fork and merge; paths are not drawn as sequential.
    overview = [
        (80, 325, 2380, 170, "01  REQUEST + ORCHESTRATOR", "UI → Google model → compare_prompt", PALETTE["ui"]),
        (2740, 280, 2980, 170, "02A  STANDALONE", "Shared PowerPoint skill + fixed render/review tools", PALETTE["agent"]),
        (2740, 490, 2980, 170, "02B  DEEP AGENT", "Same skill + harness tools + agent-picked specialists", PALETTE["comparison"]),
        (6020, 325, 3880, 380, "03  COMPARE + SAVE", "Standalone PPTX + Deep Agent PPTX\nStructural comparison + skills/tools report", PALETTE["skills"]),
    ]
    for x, y, w, h, title, subtitle, accent in overview:
        parts.append(box(x, y, w, h, PANEL, accent, 17, 2))
        parts.append(text(x + 20, y + 39, title, 18, accent, 750))
        for j, line in enumerate(subtitle.split("\n")):
            parts.append(text(x + 20, y + 82 + j * 26, line, 16, INK, 500))
    parts.append(arrow(2470, 410, 2710, 355, marker="arrow-teal"))
    parts.append(arrow(2470, 430, 2710, 575, marker="arrow-teal"))
    parts.append(arrow(5740, 355, 5990, 410, marker="arrow-teal"))
    parts.append(arrow(5740, 575, 5990, 490, marker="arrow-teal"))
    parts.append(text(80, 720, "SHARED SKILL", 16, "#f1c46d", 750))
    parts.append(text(240, 720, "powerpoint-generation in both paths · Standalone also receives contract/research/review guidance", 17, MUTED, 500))
    parts.append(text(80, 755, "Deep Agent chooses 1–3 specialists: decision-deck-architect · evidence-auditor · visual-storyteller", 17, MUTED, 500))
    parts.append(text(80, 790, "BOUNDARY  ·  project-root virtual filesystem · .env reads denied · writes limited to run DeckSpec · no shell/execute backend", 16, "#f4b9a1", 500))
    for i, (label, color) in enumerate([("request + comparison", "#53d6bd"), ("agents + skills", "#c0a0ff"), ("spec + renderer + operations", "#8de3a8")]):
        lx = 90 + i * 2550
        parts.append(f'<circle cx="{lx}" cy="835" r="6" fill="{color}"/>')
        parts.append(text(lx + 16, 840, label, 13, MUTED, 600))

    lane_x0, lane_gap, lane_w = 80, 55, 3230
    lane_y, card_h, card_gap = 865, 154, 10
    module_colors = {
        "deck_agent/ui": PALETTE["ui"], "deck_agent/service": PALETTE["service"],
        "deck_agent/providers": PALETTE["service"], "deck_agent/comparison": PALETTE["comparison"],
        "deck_agent/agent": PALETTE["agent"],
        "deck_agent/models": PALETTE["models"], "deck_agent/renderer": PALETTE["renderer"],
        "deck_agent/validation": PALETTE["renderer"], "deck_agent/cli": PALETTE["operations"],
        "deck_agent/benchmark": PALETTE["operations"], "build_deck.mjs": PALETTE["renderer"],
    }
    for index, (label, lane_rows) in enumerate(lanes):
        x = lane_x0 + index * (lane_w + lane_gap)
        max_h = max(700, 65 + len(lane_rows) * (card_h + card_gap) + 28)
        parts.append(box(x, lane_y, lane_w, max_h, "#0d1c25", "#263e49", 17, 2))
        parts.append(f'<path d="M{x+18} {lane_y+4} H{x+lane_w-18}" stroke="#53d6bd" stroke-width="5"/>')
        parts.append(text(x + 18, lane_y + 38, label, 17, "#53d6bd", 760))
        for j, row in enumerate(lane_rows):
            card_y = lane_y + 55 + j * (card_h + card_gap)
            parts.extend(_function_card(row, x + 15, card_y, lane_w - 30, card_h, module_colors[str(row["module"])]))
    parts.append(text(80, 6320, "Solid arrows are execution hand-offs. Function cards show source-resolved calls/callers; see the HTML viewer to search, zoom, hover, and highlight function names.", 15, MUTED, 450))
    parts.append("</svg>")
    return "\n".join(parts)


def _node(x: int, y: int, w: int, h: int, title: str, lines: list[str], accent: str, badge: str = "") -> list[str]:
    searchable = " ".join([title, *lines, badge]).lower()
    result = [f'<g class="hover-node" tabindex="0" data-search="{esc(searchable)}">']
    result.append(f"<title>{esc(title)} — {'; '.join(esc(line) for line in lines)}</title>")
    result.append(box(x, y, w, h, PANEL, accent, 20, 3))
    result.append(f'<rect x="{x}" y="{y}" width="9" height="{h}" rx="4" fill="{accent}"/>')
    if badge:
        result.append(text(x + 26, y + 32, badge.upper(), 12, accent, 760))
    result.append(text(x + 26, y + 66, title, 22, INK, 750))
    for i, line in enumerate(lines):
        for j, chunk in enumerate(wrap(line, max(28, int((w - 58) / 9)))[:3]):
            result.append(text(x + 26, y + 96 + (i * 3 + j) * 21, chunk, 15, MUTED, 500))
    result.append("</g>")
    return result


def generate_workflow() -> str:
    width, height = 9800, 4450
    parts = svg_start("Execution workflow", "End-to-end user prompt flow through Standalone and Deep Agent, host rendering, review, and reports", width, height)
    parts.extend([text(90, 92, "EXECUTION TRACE", 19, "#53d6bd", 760), text(90, 158, "One prompt · two agent setups · one shared PowerPoint skill", 42, INK, 760)])
    # Legend: every arrow uses the encoding stated here.
    parts.append('<path d="M95 230 H190" stroke="#b9cbd3" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append(text(205, 236, "solid: executed hand-off", 14, MUTED, 500))
    parts.append('<path d="M470 230 H565" stroke="#c0a0ff" stroke-width="3" stroke-dasharray="10 10" marker-end="url(#arrow-teal)"/>')
    parts.append(text(580, 236, "dashed: skill/config association", 14, MUTED, 500))
    parts.append('<path d="M980 230 H1075" stroke="#f1c46d" stroke-width="3" stroke-dasharray="2 8" marker-end="url(#arrow-teal)"/>')
    parts.append(text(1090, 236, "dotted: conditional retry", 14, MUTED, 500))
    parts.append(text(90, 292, "COMMON INPUT", 15, PALETTE["ui"], 760))
    parts.extend(_node(90, 315, 2600, 240, "Prompt interface + API", ["index.html → do_POST → compare_from_prompt", "Google key stays server-side"], PALETTE["ui"], "Input"))
    parts.extend(_node(3520, 315, 2600, 240, "One Google model instance", ["Same brief and model for both paths", "Provider: Google AI Studio"], PALETTE["service"], "Shared"))
    parts.extend(_node(6950, 315, 2760, 240, "compare_prompt", ["Runs both independently", "Writes separate artifacts and reports"], PALETTE["comparison"], "Orchestrator"))
    parts.append(arrow(2705, 435, 3500, 435))
    parts.append(arrow(6135, 435, 6930, 435))

    # Standalone row: setup inputs are dashed; agent/tool execution is solid.
    parts.append(box(90, 650, 9620, 1020, "#0b1b25", "#493c62", 24, 2))
    parts.append(text(125, 700, "PATH A  ·  STANDALONE / FIXED TOOLSET", 20, PALETTE["agent"], 760))
    ax = [150, 2540, 4930, 7320]
    aw = 2220
    nodes_a = [
        ("Supplied skill set", ["powerpoint-generation", "Contract + research + review"], PALETTE["skills"], "Same main skill"),
        ("create_agent", ["Regular LangChain agent", "App passes two fixed tools"], PALETTE["agent"], "Agent"),
        ("Agent calls tools", ["render_presentation → review_presentation", "Errors can return for repair"], PALETTE["service"], "Tool calls"),
        ("Standalone output", ["Editable PPTX saved under output/", "Host inspector records structure"], PALETTE["renderer"], "Saved file"),
    ]
    for i, (title, detail, accent, badge) in enumerate(nodes_a):
        parts.extend(_node(ax[i], 785, aw, 430, title, detail, accent, badge))
        if i >= 2:
            parts.append(arrow(ax[i - 1] + aw + 12, 1000, ax[i] - 14, 1000))
    parts.append(arrow(ax[0] + aw + 12, 1000, ax[1] - 14, 1000, color=PALETTE["agent"], dash="10 10", marker="arrow-teal"))
    parts.append('<path d="M8330 555 V610 H3650 V770" fill="none" stroke="#8ca8b3" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append('<path d="M8330 555 V1710 H3650 V1885" fill="none" stroke="#8ca8b3" stroke-width="3" marker-end="url(#arrow)"/>')
    # Standalone tool feedback returns to its agent when an error is reported.
    parts.append('<path d="M6040 1225 V1500 H3650 V1225" fill="none" stroke="#f1c46d" stroke-width="3" stroke-dasharray="2 8" marker-end="url(#arrow-teal)"/>')
    parts.append(text(4080, 1483, "tool error → repair → retry", 14, "#f1c46d", 650))

    # Deep Agent row: harness tools are supplied by the framework, not custom PPTX tools.
    parts.append(box(90, 1760, 9620, 1090, "#0b1b25", "#36566b", 24, 2))
    parts.append(text(125, 1810, "PATH B  ·  LANGCHAIN DEEP AGENT / HARNESS-NATIVE TOOLS", 20, PALETTE["comparison"], 760))
    bx = [150, 2540, 4930, 7320]
    nodes_b = [
        ("Shared skill folder", ["Same PowerPoint skill", "SkillsMiddleware discovers SKILL.md files"], PALETTE["skills"], "Skill middleware"),
        ("create_deep_agent", ["No custom tools= argument", "Harness default middleware only"], PALETTE["agent"], "Harness"),
        ("Model chooses + writes", ["Reads 1–3 specialist skills", "Filesystem + task delegation", "Writes DeckSpec; no shell"], PALETTE["service"], "Agent calls"),
        ("Host render + review", ["Renderer + inspect_pptx", "Validation feedback can retry ×3"], PALETTE["renderer"], "Application"),
    ]
    for i, (title, detail, accent, badge) in enumerate(nodes_b):
        parts.extend(_node(bx[i], 1900, aw, 430, title, detail, accent, badge))
        if i >= 2:
            parts.append(arrow(bx[i - 1] + aw + 12, 2115, bx[i] - 14, 2115))
    parts.append(arrow(bx[0] + aw + 12, 2115, bx[1] - 14, 2115, color=PALETTE["agent"], dash="10 10", marker="arrow-teal"))
    # Explicit retry loop: failed host inspection is sent back to the Deep Agent for DeckSpec repair.
    parts.append('<path d="M8430 2335 V2710 H6040 V2335" fill="none" stroke="#f1c46d" stroke-width="4" stroke-dasharray="2 8" marker-end="url(#arrow-teal)"/>')
    parts.append(text(6460, 2693, "invalid DeckSpec / PPTX → repair → render again (max 3 attempts)", 15, "#f1c46d", 700))

    # Review and outputs.
    parts.append(box(90, 2940, 9620, 900, "#101e26", "#314550", 22, 2))
    parts.append(text(125, 2990, "COMPARE + SAVE", 17, "#f1c46d", 760))
    output_nodes = [
        ("Two PPTX files", "One independently generated deck per path", PALETTE["renderer"]),
        ("comparison_<id>.md", "Structure metrics + human scorecard left blank", PALETTE["service"]),
        ("skills_comparison_<id>.md", "Skills supplied/read + actual tools called", PALETTE["skills"]),
    ]
    for i, (title, subtitle, accent) in enumerate(output_nodes):
        x = 150 + i * 3180
        parts.append(box(x, 3060, 3000, 500, CARD, accent, 15, 2))
        parts.append(text(x + 22, 3115, title, 19, accent, 750))
        for j, line in enumerate(wrap(subtitle, 58)):
            parts.append(text(x + 22, 3165 + j * 25, line, 15, MUTED, 500))
    parts.append(arrow(4900, 2845, 4900, 2920))
    parts.append(text(90, 3910, "Automated review checks the PPTX package and structure. A person still needs to inspect both rendered decks side by side to score narrative and visual quality.", 15, MUTED, 450))
    parts.append("</svg>")
    return "\n".join(parts)


def generate_comparison() -> str:
    width, height = 10200, 2000
    parts = svg_start("Standalone and Deep Agent comparison", "Side-by-side comparison of shared skill, setup, tool sets, skill selection, host rendering, and measurable quality", width, height)
    parts.extend([text(80, 90, "APPROACH COMPARISON", 19, "#53d6bd", 760), text(80, 154, "Standalone vs LangChain Deep Agent", 42, INK, 760)])
    parts.append(text(80, 202, "Controlled inputs for both: same brief · same model instance · same `powerpoint-generation` skill · same renderer", 17, MUTED, 500))
    table_x, table_y = 80, 255
    widths = [1750, 4080, 4080]
    headers = ["COMPARISON", "A  ·  STANDALONE", "B  ·  DEEP AGENT"]
    x = table_x
    for i, label in enumerate(headers):
        accent = "#c0a0ff" if i == 1 else "#5dd5e8" if i == 2 else "#a4b8c2"
        parts.append(box(x, table_y, widths[i], 72, "#18303b", accent, 10, 2))
        parts.append(text(x + 18, table_y + 45, label, 18, accent, 760))
        x += widths[i] + 12
    rows = [
        ("Agent setup", "Regular LangChain `create_agent`; the application fixes the agent tool list.", "LangChain `create_deep_agent`; harness middleware and built-in tools; no custom `tools=` passed."),
        ("Main skill", "Same maintained `powerpoint-generation` SKILL.md, loaded into the system prompt.", "Same maintained skill, exposed through the Deep Agent skills middleware and read with harness tools."),
        ("Extra skills", "Fixed baseline: content contract, source-research, and visual-review guidance.", "Agent chooses and reads one to three skills from the discovered SKILL.md files; reason is reported."),
        ("Tools", "Two fixed tools: `render_presentation` and `review_presentation`.", "Harness filesystem tools and task/subagent delegation. No custom tools or extra middleware; no shell/execute backend."),
        ("DeckSpec flow", "Model calls the supplied renderer with the complete DeckSpec JSON.", "Agent writes DeckSpec via `write_file`; the host app parses the saved specification."),
        ("Render + review", "Agent calls render/review tools; host also checks the resulting PPTX.", "Host calls the shared renderer and `inspect_pptx`, then can return validation errors for repair."),
        ("Usage report", "Lists skills supplied to the prompt and the fixed tools actually called.", "Lists skill files actually read, selected specialists and rationale, and harness tools actually called."),
        ("Quality evidence", "Automated PPTX structure plus the same human review rubric.", "Same automated checks and human rubric; shared renderer keeps visual styling controlled."),
        ("Current limit", "Tool calls do not prove the model followed every skill instruction.", "Harness offers existing tools; the model selects them but does not create new executable tools."),
    ]
    y = table_y + 84
    for index, (category, a_text, b_text) in enumerate(rows):
        wrapped_a, wrapped_b = wrap(a_text, 57), wrap(b_text, 57)
        line_count = max(len(wrapped_a), len(wrapped_b))
        row_h = max(84, 26 + line_count * 21)
        fill = "#10232d" if index % 2 == 0 else "#0d1d26"
        searchable = esc((category + " " + a_text + " " + b_text).lower())
        parts.append(f'<g class="comparison-row hover-node" tabindex="0" data-search="{searchable}">')
        parts.append(f"<title>{esc(category)} | A: {esc(a_text)} | B: {esc(b_text)}</title>")
        x = table_x
        cells = [(category, "#b8cad1", 17, 700), ("\n".join(wrapped_a), INK, 16, 500), ("\n".join(wrapped_b), INK, 16, 500)]
        for col, (value, color, font_size, weight) in enumerate(cells):
            parts.append(box(x, y, widths[col], row_h, fill, "#29414d", 8, 1))
            for line_index, line in enumerate(value.split("\n")):
                parts.append(text(x + 18, y + 29 + line_index * 21, line, font_size, color, weight))
            x += widths[col] + 12
        parts.append("</g>")
        y += row_h + 8
    y += 22
    parts.append(box(80, y, 10040, 470, "#101e27", "#d3a95b", 18, 2))
    parts.append(text(108, y + 42, "WHAT THIS COMPARISON CAN CLAIM", 17, "#f1c46d", 760))
    summary = [
        "Deep Agent has autonomous specialist-skill selection and more harness capabilities; these create room for stronger planning and review, not a guarantee of better output.",
        "Both paths independently create content specifications; the same renderer controls the visual system for a fairer comparison.",
        "Automated tests establish package/structure validity, not visual appeal. Human ratings remain blank until both rendered decks are reviewed side by side.",
    ]
    for i, line in enumerate(summary):
        parts.append(text(115, y + 92 + i * 29, f"{i+1}.  {line}", 15, INK, 500))
    parts.append(text(80, height - 25, "Harness tools are built in by LangChain; the model chooses and calls them. It does not invent executable tools from the prompt.", 15, MUTED, 450))
    parts.append("</svg>")
    return "\n".join(parts)


def _prefixed_svg_ids(source: str, prefix: str) -> str:
    source = source.replace('aria-labelledby="title desc"', f'aria-labelledby="{prefix}-title {prefix}-desc"')
    for identifier in ("title", "desc", "arrow", "arrow-teal"):
        source = source.replace(f'id="{identifier}"', f'id="{prefix}-{identifier}"')
        source = source.replace(f'#{identifier}', f'#{prefix}-{identifier}')
    return source


def generate_html(diagrams: dict[str, str]) -> str:
    embedded = {
        key: _prefixed_svg_ids(value, key)
        for key, value in diagrams.items()
    }
    page = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Deep Agent PowerPoint · Interactive Project Maps</title>
<style>
:root{color-scheme:dark;--bg:#07131a;--panel:#10212b;--line:#29414d;--ink:#eef6f7;--muted:#a4b8c2;--teal:#53d6bd;--gold:#f1c46d}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 18% 0,#14313a 0,transparent 42rem),var(--bg);color:var(--ink);font:15px/1.5 Inter,"Segoe UI",Arial,sans-serif}
.page{max-width:1720px;margin:auto;padding:26px 28px 56px}.head{display:flex;justify-content:space-between;align-items:end;gap:20px;margin-bottom:20px}.eyebrow{color:var(--teal);font-size:12px;letter-spacing:.16em;font-weight:800;text-transform:uppercase}h1{font-size:clamp(28px,4vw,46px);letter-spacing:-.04em;line-height:1.05;margin:8px 0}.sub{color:var(--muted);max-width:950px}.badge{border:1px solid #36515e;border-radius:99px;padding:8px 12px;color:#b9cbd3;white-space:nowrap;background:#10212b}
.toolbar{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;align-items:center;gap:9px;padding:12px;border:1px solid #29414d;border-radius:15px;background:rgba(9,24,32,.94);backdrop-filter:blur(12px);box-shadow:0 12px 34px #0005}
.tabs{display:flex;gap:6px;flex-wrap:wrap}.tabs button,.control{border:1px solid #35515d;border-radius:9px;background:#122731;color:var(--ink);padding:9px 13px;font:inherit;cursor:pointer}.tabs button[aria-selected=true]{background:#dff2ea;color:#12352f;border-color:#75b39f;font-weight:750}.tabs button:hover,.control:hover{border-color:var(--teal)}
.search{flex:1 1 280px;min-width:220px;height:40px;border:1px solid #35515d;border-radius:9px;background:#07161e;color:var(--ink);padding:0 13px;font:inherit;outline:none}.search:focus{border-color:var(--teal);box-shadow:0 0 0 3px #53d6bd22}.count{min-width:110px;color:var(--muted);font-size:13px}.zoom{display:flex;gap:6px}.zoom .control{min-width:42px;padding-inline:11px}.downloads{display:flex;gap:8px}.downloads a{color:var(--teal);font-size:12px;text-decoration:none}.downloads a:hover{text-decoration:underline}
.viewer{margin-top:14px;border:1px solid #29414d;border-radius:16px;background:#08141c;overflow:auto;max-height:calc(100vh - 220px);min-height:440px;touch-action:none}.diagram{display:none;min-width:760px}.diagram.active{display:block}.diagram svg{display:block;width:100%;height:auto;max-height:none}.function-node,.hover-node,.comparison-row{transition:opacity .15s,filter .15s}.function-node:hover rect,.function-node:focus rect,.hover-node:hover rect,.hover-node:focus rect,.comparison-row:hover rect,.comparison-row:focus rect{stroke:#fff!important;stroke-width:4!important;filter:drop-shadow(0 0 10px #53d6bd66)}.dim{opacity:.13!important}.search-hit rect{stroke:var(--gold)!important;stroke-width:5!important;filter:drop-shadow(0 0 11px #f1c46d77)}.search-hit text{fill:#fff!important}.foot{margin-top:11px;color:var(--muted);font-size:12px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.hint{color:#87a0aa}
@media(max-width:720px){.page{padding:16px 12px 32px}.head{display:block}.badge{display:inline-block;margin-top:6px}.toolbar{top:0}.viewer{max-height:calc(100vh - 280px);min-height:340px}.diagram{min-width:700px}}
</style>
</head>
<body><main class="page">
<header class="head"><div><div class="eyebrow">Deep Agent PowerPoint Studio</div><h1>Interactive project maps</h1><div class="sub">Search functions and workflow steps, hover for details, zoom in or out, and drag to pan. The full diagrams are embedded here as editable vector SVG.</div></div><div class="badge">62 named functions · 3 maps</div></header>
<nav class="toolbar" aria-label="Diagram controls">
<div class="tabs" role="tablist"><button role="tab" aria-selected="true" data-target="architecture">Architecture</button><button role="tab" aria-selected="false" data-target="workflow">Execution workflow</button><button role="tab" aria-selected="false" data-target="comparison">A vs B comparison</button></div>
<input class="search" id="search" type="search" placeholder="Search functions, tools, skills, or steps…" aria-label="Search active diagram"><span class="count" id="count" aria-live="polite">62 functions</span>
<div class="zoom"><button class="control" id="zoom-out" title="Zoom out">−</button><button class="control" id="zoom-in" title="Zoom in">+</button><button class="control" id="fit" title="Fit diagram">Fit</button><button class="control" id="reset" title="Reset search and zoom">Reset</button></div>
</nav>
<section class="viewer" id="viewer" aria-label="Interactive diagram viewport">
<div class="diagram active" id="architecture">@@ARCHITECTURE@@</div>
<div class="diagram" id="workflow">@@WORKFLOW@@</div>
<div class="diagram" id="comparison">@@COMPARISON@@</div>
</section>
<div class="foot"><span id="help">Hover a function card for its full input, output, caller, and callee details. Use Ctrl+wheel to zoom.</span><span class="downloads"><a href="project_architecture.svg" download>Architecture SVG</a><a href="execution_workflow.svg" download>Workflow SVG</a><a href="agent_comparison.svg" download>Comparison SVG</a></span></div>
</main>
<script>
const tabs=[...document.querySelectorAll('[role=tab]')],panes=[...document.querySelectorAll('.diagram')],viewer=document.querySelector('#viewer'),search=document.querySelector('#search'),count=document.querySelector('#count');
const current=()=>document.querySelector('.diagram.active svg');
const original=new WeakMap();
function remember(svg){if(svg&&!original.has(svg))original.set(svg,svg.getAttribute('viewBox').split(/[ ,]+/).map(Number));}
function setViewBox(svg,x,y,w,h){svg.setAttribute('viewBox',[x,y,w,h].join(' '));}
function zoom(factor){const svg=current();if(!svg)return;remember(svg);const [x,y,w,h]=svg.getAttribute('viewBox').split(/[ ,]+/).map(Number);const nw=w/factor,nh=h/factor;setViewBox(svg,x+(w-nw)/2,y+(h-nh)/2,nw,nh);}
function fit(){const svg=current();if(svg){const v=original.get(svg);if(v)setViewBox(svg,...v);}}
function applySearch(){const svg=current();if(!svg)return;const q=search.value.trim().toLowerCase();const nodes=[...svg.querySelectorAll('[data-search]')];let matched=0,first=null;for(const node of nodes){const hit=!q||node.dataset.search.includes(q);node.classList.toggle('dim',!!q&&!hit);node.classList.toggle('search-hit',!!q&&hit);if(q&&hit){matched++;first??=node;}}for(const t of svg.querySelectorAll('text')){const inNode=t.closest('[data-search]');if(inNode)continue;const hit=!!q&&t.textContent.toLowerCase().includes(q);t.classList.toggle('search-hit',hit);}count.textContent=q?(matched?`${matched} matching nodes`:'No matches'):(svg.closest('#architecture')?'62 functions':'Search ready');if(q&&first){const b=first.getBBox(),pad=Math.max(30,Math.min(b.width,b.height)*.16);setViewBox(svg,b.x-pad,b.y-pad,b.width+2*pad,b.height+2*pad);first.scrollIntoView({behavior:'smooth',block:'center',inline:'center'});}}
for(const pane of panes)remember(pane.querySelector('svg'));
tabs.forEach(tab=>tab.addEventListener('click',()=>{tabs.forEach(t=>t.setAttribute('aria-selected',String(t===tab)));panes.forEach(p=>p.classList.toggle('active',p.id===tab.dataset.target));applySearch();}));
search.addEventListener('input',applySearch);document.querySelector('#zoom-in').addEventListener('click',()=>zoom(1.25));document.querySelector('#zoom-out').addEventListener('click',()=>zoom(.8));document.querySelector('#fit').addEventListener('click',fit);document.querySelector('#reset').addEventListener('click',()=>{search.value='';applySearch();fit();});
let drag=null;viewer.addEventListener('pointerdown',e=>{if(e.target.closest('button,a'))return;const svg=current();if(!svg)return;remember(svg);drag={svg,x:e.clientX,y:e.clientY,v:svg.getAttribute('viewBox').split(/[ ,]+/).map(Number)};viewer.setPointerCapture(e.pointerId);});viewer.addEventListener('pointermove',e=>{if(!drag)return;const r=drag.svg.getBoundingClientRect(),[x,y,w,h]=drag.v;setViewBox(drag.svg,x-(e.clientX-drag.x)*w/r.width,y-(e.clientY-drag.y)*h/r.height,w,h);});viewer.addEventListener('pointerup',()=>drag=null);viewer.addEventListener('pointercancel',()=>drag=null);
viewer.addEventListener('wheel',e=>{if(!e.ctrlKey&&!e.altKey)return;e.preventDefault();zoom(e.deltaY<0?1.1:.9);},{passive:false});applySearch();
</script></body></html>'''
    return (page.replace("@@ARCHITECTURE@@", embedded["architecture"])
            .replace("@@WORKFLOW@@", embedded["workflow"])
            .replace("@@COMPARISON@@", embedded["comparison"]))


def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def generate_analysis(rows: list[dict[str, object]]) -> str:
    lines = [
        "# Project architecture and execution analysis",
        "",
        "## The user-requested design",
        "",
        "Both paths use the maintained `.claude/skills/powerpoint-generation/SKILL.md`. The Standalone path is a regular LangChain agent with a fixed renderer/review tool list explicitly supplied by the application. The Deep Agent points LangChain's skill middleware at `.claude/skills`; middleware discovers each child `SKILL.md` directly, and the model chooses and reads one to three relevant specialist skills for each brief. `create_deep_agent` is called without a custom `tools=` argument, so its filesystem, planning, and task tools come from the Deep Agents harness. The application renders the resulting DeckSpec and performs structural inspection.",
        "",
        "The harness makes existing tools available; the model chooses and calls tools from that set. It does not synthesize a new executable integration merely because the prompt asks for one. This project deliberately does not configure a shell/`execute` backend. The harness can use `task` to delegate a focused subtask when useful.",
        "",
        "## System path",
        "",
        "1. The local UI sends a brief to `/api/generate`; the server reads the Google key from local configuration and constructs one model instance for both runs.",
        "2. `compare_prompt` creates separate paths and invokes Standalone and Deep Agent against the same brief/model.",
        "3. Standalone receives the shared skill text and fixed `render_presentation` / `review_presentation` tools.",
        "4. Deep Agent points its skill middleware at the maintained `.claude/skills` folder, reads the shared PowerPoint skill and any chosen specialists, and writes a DeckSpec using harness filesystem tools.",
        "5. The host app parses, renders, and inspects the Deep Agent's DeckSpec. On validation failure it returns feedback and retries up to three render attempts.",
        "6. The app writes two PPTX files, a structural comparison, and a separate skills/tools usage report in `output/`.",
        "",
        "## Skill inventory and selection",
        "",
        "| Skill | Standalone | Deep Agent | Why it exists |",
        "| --- | --- | --- | --- |",
        "| `powerpoint-generation` | Loaded in system prompt | Required; read through harness | Shared narrative, DeckSpec, and renderer workflow |",
        "| `content_contract.md` | Supplied in prompt | Available as skill resource | Schema and supported layouts |",
        "| `source-research` | Baseline guidance | Shared candidate skill | Source/claim integrity; browsing is not configured as a tool |",
        "| `visual-review` | Baseline guidance | Shared candidate skill | Review requirements; automated checks are structural |",
        "| `decision-deck-architect` | — | Model selects 1–3 specialists | Decision narrative and audience alignment |",
        "| `evidence-auditor` | — | Model selects 1–3 specialists | Verify claims, values, assumptions, calculations |",
        "| `visual-storyteller` | — | Model selects 1–3 specialists | Improve visual sequence and layout variety |",
        "",
        "The usage report intentionally distinguishes skills supplied to Standalone from skill files actually read by Deep Agent. A read proves the instruction was loaded, not that the model followed every instruction.",
        "",
        "## Tool and permission boundary",
        "",
        "| Path | Tools available | Rendering/review owner |",
        "| --- | --- | --- |",
        "| Standalone | Explicit `render_presentation`, `review_presentation` | The agent calls the tools; host functions validate arguments and run the renderer/reviewer |",
        "| Deep Agent | Harness default filesystem tools and task/subagent delegation; no application-supplied tools or extra middleware | Host renders and inspects after DeckSpec write |",
        "| Deep Agent shell | Not configured | No host command execution or shell backend |",
        "",
        "Deep Agent filesystem access is rooted in the project with virtual paths. `.env` reads and writes are denied, and writes are restricted to the run-specific DeckSpec path. The generated PPTX and reports are written by the host into `output/`.",
        "",
        "## Comparison and quality limits",
        "",
        "Both paths share the user prompt, model instance, main skill, content contract, renderer, and PPTX inspector. Their DeckSpecs are generated independently. The live report records actual tool-call names and specialist skill reads. The deterministic benchmark tests graph assembly, tool loops, skill loading, rendering, and structural parity; it does not score language-model reasoning.",
        "",
        "The renderer standardizes the visual system and native PowerPoint objects, but it cannot establish that the Deep Agent produces better reasoning or prettier slides. The comparison report leaves a human 1–5 scorecard for narrative, evidence, visual hierarchy, editability, and technical integrity. Do not mark visual review complete unless both decks were opened/rendered and checked slide by slide.",
        "",
        "## Function-level map",
        "",
        f"The architecture SVG lists **{len(rows)} named application functions**: Python runtime functions (excluding the test-only fake model helper) and named functions in the shared PptxGenJS renderer. Anonymous browser callbacks are shown in the UI notes but are not counted as named functions. Calls/callers below are statically resolved from source and therefore omit framework dispatch, decorators, dynamic `tool_calls`, and indirect callback invocation.",
        "",
        "| Function | Source | Inputs | Output | Direct calls | Direct callers |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        source = f"`{row['module']}`:{row['line']}"
        lines.append(
            f"| `{_md(row['id'])}` | {source} | `{_md(row['signature'])}` | `{_md(row['output'])}` | `{_md(_short_ids(row['calls'], 210))}` | `{_md(_short_ids(row['callers'], 210))}` |"
        )
    lines.extend([
        "",
        "## Visual files",
        "",
        "- `project_maps.html` — self-contained interactive viewer with search, hover details, zoom controls, and drag-to-pan.",
        "- `project_architecture.svg` — system overview, skill/tool boundaries, and all named function nodes.",
        "- `execution_workflow.svg` — corrected solid/dashed/dotted legend and explicit Standalone/Deep Agent retry loops.",
        "- `agent_comparison.svg` — A vs B comparison table covering setup, skills, tools, rendering, reports, and quality limits.",
        "",
        "All three SVG files are self-contained XML with text and vector shapes; they do not embed raster images.",
        "",
        "## Repository evidence",
        "",
        "Primary implementation: `deck_agent/ui.py`, `deck_agent/service.py`, `deck_agent/providers.py`, `deck_agent/comparison.py`, `deck_agent/agent.py`, `deck_agent/renderer.py`, `deck_agent/validation.py`, and `.claude/skills/powerpoint-generation/scripts/build_deck.mjs`.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    rows = inventory()
    diagrams = {
        "architecture": generate_architecture(rows),
        "workflow": generate_workflow(),
        "comparison": generate_comparison(),
    }
    OUT.joinpath("project_architecture.svg").write_text(diagrams["architecture"], encoding="utf-8")
    OUT.joinpath("execution_workflow.svg").write_text(diagrams["workflow"], encoding="utf-8")
    OUT.joinpath("agent_comparison.svg").write_text(diagrams["comparison"], encoding="utf-8")
    OUT.joinpath("project_maps.html").write_text(generate_html(diagrams), encoding="utf-8")
    OUT.joinpath("project_analysis.md").write_text(generate_analysis(rows), encoding="utf-8")
    print(f"Generated 3 vector maps and analysis for {len(rows)} named application functions.")


if __name__ == "__main__":
    main()
