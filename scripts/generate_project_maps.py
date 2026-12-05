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
        '<marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#8ca8b3"/></marker>',
        '<marker id="arrow-teal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="9" markerHeight="9" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#53d6bd"/></marker>',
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
    lines = [box(x, y, width, height, CARD, accent, 12, 2)]
    lines.append(f'<circle cx="{x+17}" cy="{y+20}" r="5" fill="{accent}"/>')
    title = full_id
    lines.append(text(x + 32, y + 26, title, 16, INK, 750))
    baseline = y + 51
    max_chars = max(70, int((width - 30) / 7.2))
    for label, value, color in fields:
        wrapped = wrap(f"{label} · {value}", max_chars)
        for wrapped_line in wrapped[:2]:
            lines.append(text(x + 16, baseline, wrapped_line, 12, color, 500))
            baseline += 16
    return lines


def generate_architecture(rows: list[dict[str, object]]) -> str:
    lanes = [
        ("UI · 8 functions", [r for r in rows if r["module"] == "deck_agent/ui"], PALETTE["ui"]),
        ("API · 3 functions", [r for r in rows if r["module"] in {"deck_agent/service", "deck_agent/providers"}], PALETTE["service"]),
        ("COMPARISON · 13 functions", [r for r in rows if r["module"] == "deck_agent/comparison"], PALETTE["comparison"]),
        ("AGENT + SKILLS · 8 functions", [r for r in rows if r["module"] in {"deck_agent/agent", "deck_agent/skill_profiles"}], PALETTE["agent"]),
        ("SPEC + VALIDATION · 8 functions", [r for r in rows if r["module"] in {"deck_agent/models", "deck_agent/renderer", "deck_agent/validation"}], PALETTE["models"]),
        ("CLI + BENCHMARK + PPTX · 22 functions", [r for r in rows if r["module"] in {"deck_agent/cli", "deck_agent/benchmark", "build_deck.mjs"}], PALETTE["renderer"]),
    ]
    width, height = 15900, 5480
    parts = svg_start("Project architecture and function map", "Architecture, two execution paths, skills, host services, and every named runtime function", width, height)
    parts.extend([text(90, 92, "NORTHSTAR  /  POWERPOINT STUDIO", 19, "#53d6bd", 760), text(90, 158, "Project architecture · harness boundaries · named function map", 42, INK, 760)])
    parts.extend([text(90, 208, "62 named runtime functions across the Python application and shared JavaScript renderer · zoom in to inspect contracts and call links", 17, MUTED, 450)])
    # Flow overview with an explicit fork and merge; paths are not drawn as sequential.
    node_h = 164
    overview = [
        (90, 330, 2120, "01  LOCAL UI + API", "Browser brief → do_POST → Google model", PALETTE["ui"]),
        (2520, 330, 2120, "02  COMPARISON RUN", "compare_prompt starts both paths", PALETTE["comparison"]),
        (5070, 276, 2450, "03A  STANDALONE", "Shared skill + fixed renderer/review tools", PALETTE["agent"]),
        (5070, 477, 2450, "03B  DEEP AGENT", "Same skill + harness tools; no custom tools", PALETTE["agent"]),
        (7930, 276, 2750, "04A  STANDALONE OUTPUT", "Agent-rendered PPTX + structural review", PALETTE["renderer"]),
        (7930, 477, 2750, "04B  DEEP OUTPUT", "DeckSpec → host renderer → inspect/retry", PALETTE["renderer"]),
        (11080, 330, 4720, "05  COMPARE + SAVE", "Two PPTX files · comparison report · skills/tools usage report", PALETTE["skills"]),
    ]
    for x, y, w, title, subtitle, accent in overview:
        parts.append(box(x, y, w, node_h, PANEL, accent, 17, 2))
        parts.append(text(x + 20, y + 38, title, 18, accent, 750))
        for j, line in enumerate(wrap(subtitle, max(36, int((w - 40) / 9)))[:2]):
            parts.append(text(x + 20, y + 76 + j * 23, line, 15, INK, 500))
    parts.append(arrow(2225, 412, 2500, 412))
    parts.append(arrow(4650, 400, 5045, 358, color=PALETTE["agent"], marker="arrow-teal"))
    parts.append(arrow(4650, 430, 5045, 558, color=PALETTE["agent"], marker="arrow-teal"))
    parts.append(arrow(7535, 358, 7905, 358, color=PALETTE["renderer"], marker="arrow-teal"))
    parts.append(arrow(7535, 558, 7905, 558, color=PALETTE["renderer"], marker="arrow-teal"))
    parts.append(arrow(10695, 358, 11055, 400, color=PALETTE["skills"], marker="arrow-teal"))
    parts.append(arrow(10695, 558, 11055, 430, color=PALETTE["skills"], marker="arrow-teal"))
    parts.append(text(90, 680, "SKILL RELATIONSHIPS", 16, "#f1c46d", 750))
    parts.append(text(300, 680, "Shared main skill: powerpoint-generation · shared guidance: source-research + visual-review", 16, MUTED, 500))
    parts.append(text(90, 715, "Deep Agent candidate specialists: decision-deck-architect · evidence-auditor · visual-storyteller (agent reads one to three)", 16, MUTED, 500))
    parts.append(text(90, 750, "Security boundary: project-root virtual filesystem · .env reads denied · writes limited to the run DeckSpec · no shell/execute backend", 16, "#f4b9a1", 500))

    lane_x0, lane_gap, lane_w = 90, 48, 2550
    lane_y, card_h, card_gap = 825, 148, 13
    for index, (label, lane_rows, accent) in enumerate(lanes):
        x = lane_x0 + index * (lane_w + lane_gap)
        max_h = max(700, 65 + len(lane_rows) * (card_h + card_gap) + 28)
        parts.append(box(x, lane_y, lane_w, max_h, "#0d1c25", "#263e49", 17, 2))
        parts.append(f'<path d="M{x+18} {lane_y+4} H{x+lane_w-18}" stroke="{accent}" stroke-width="5"/>')
        parts.append(text(x + 18, lane_y + 38, label, 16, accent, 760))
        for j, row in enumerate(lane_rows):
            card_y = lane_y + 55 + j * (card_h + card_gap)
            parts.extend(_function_card(row, x + 15, card_y, lane_w - 30, card_h, accent))
    parts.append(text(90, 5360, "Arrows in the overview are execution hand-offs. Function cards list statically resolved calls and callers; dynamic tool dispatch, decorators, and framework callbacks are identified in the analysis notes.", 14, MUTED, 450))
    parts.append("</svg>")
    return "\n".join(parts)


def _node(x: int, y: int, w: int, h: int, title: str, lines: list[str], accent: str, badge: str = "") -> list[str]:
    result = [box(x, y, w, h, PANEL, accent, 20, 3)]
    result.append(f'<rect x="{x}" y="{y}" width="9" height="{h}" rx="4" fill="{accent}"/>')
    if badge:
        result.append(text(x + 26, y + 32, badge.upper(), 12, accent, 760))
    result.append(text(x + 26, y + 66, title, 22, INK, 750))
    for i, line in enumerate(lines):
        for j, chunk in enumerate(wrap(line, max(28, int((w - 58) / 9)))[:3]):
            result.append(text(x + 26, y + 96 + (i * 3 + j) * 21, chunk, 15, MUTED, 500))
    return result


def generate_workflow() -> str:
    width, height = 9800, 4180
    parts = svg_start("Execution workflow", "End-to-end user prompt flow through Standalone and Deep Agent, host rendering, review, and reports", width, height)
    parts.extend([text(90, 92, "EXECUTION TRACE", 19, "#53d6bd", 760), text(90, 158, "One prompt · two agent setups · one shared PowerPoint skill", 42, INK, 760)])
    parts.append(text(90, 208, "Solid arrows = executed hand-offs  ·  dashed arrows = skill/configuration relationship  ·  dotted arrows = conditional repair path", 16, MUTED, 500))
    # Common request.
    parts.extend(_node(90, 270, 2140, 245, "Prompt interface + API", ["index.html → do_POST → compare_from_prompt", "Read Google key from local environment; key stays server-side"], PALETTE["ui"], "Input"))
    parts.extend(_node(2780, 270, 2140, 245, "One model instance", ["Google AI Studio chat model", "Same user brief and model passed to both paths"], PALETTE["service"], "Shared"))
    parts.extend(_node(5470, 270, 2140, 245, "compare_prompt", ["Creates separate output paths", "Starts Standalone and Deep Agent runs"], PALETTE["comparison"], "Orchestrator"))
    parts.append(arrow(2245, 390, 2760, 390))
    parts.append(arrow(4935, 390, 5450, 390))

    # Standalone swimlane.
    left, lane_w = 90, 4650
    parts.append(box(left, 660, lane_w, 1400, "#0b1b25", "#493c62", 24, 2))
    parts.append(text(left + 28, 710, "PATH A  ·  STANDALONE / FIXED TOOLSET", 20, PALETTE["agent"], 760))
    xs = [left + 30, left + 1190, left + 2350, left + 3510]
    ys = 795
    nodes_a = [
        ("Skill text", ["Main PowerPoint skill", "Content contract + research", "Visual review guidance"], PALETTE["skills"], "Baseline"),
        ("create_agent", ["Regular LangChain agent", "Fixed tools passed explicitly", "No harness skill discovery"], PALETTE["agent"], "Assembly"),
        ("Fixed PowerPoint tools", ["render_presentation", "review_presentation", "Model may repair and call again"], PALETTE["service"], "Tool calls"),
        ("Saved Standalone deck", ["Editable PPTX in output/", "Host rechecks package", "Tool calls recorded in report"], PALETTE["renderer"], "Artifact"),
    ]
    for i, (title, lines, accent, badge) in enumerate(nodes_a):
        parts.extend(_node(xs[i], ys, 1080, 430, title, lines, accent, badge))
        if i:
            parts.append(arrow(xs[i - 1] + 1090, ys + 215, xs[i] - 12, ys + 215, marker="arrow-teal"))
    parts.append(arrow(6600, 515, xs[1] + 520, 780, color=PALETTE["agent"], dash="10 10", marker="arrow-teal"))

    # Deep Agent swimlane.
    right = 5060
    parts.append(box(right, 660, 4650, 1400, "#0b1b25", "#36566b", 24, 2))
    parts.append(text(right + 28, 710, "PATH B  ·  LANGCHAIN DEEP AGENT / HARNESS-NATIVE TOOLS", 20, PALETTE["comparison"], 760))
    dxs = [right + 26, right + 1170, right + 2314, right + 3458]
    nodes_b = [
        ("Skill middleware", ["Same PowerPoint skill", "Stages shared + specialist catalog", "Loads full skills on demand"], PALETTE["skills"], "Skills"),
        ("create_deep_agent", ["No custom tools= passed", "Filesystem + TodoList middleware", "No shell / execute backend"], PALETTE["agent"], "Harness"),
        ("Agent chooses + writes", ["Reads main skill", "Reads one to three specialists", "write_todos / task if useful", "Writes run DeckSpec via write_file"], PALETTE["service"], "Autonomous"),
        ("Host renders + reviews", ["Reads and parses DeckSpec", "Shared renderer + inspect_pptx", "Validation feedback can retry ×3"], PALETTE["renderer"], "Host"),
    ]
    for i, (title, lines, accent, badge) in enumerate(nodes_b):
        parts.extend(_node(dxs[i], 795, 1070, 430, title, lines, accent, badge))
        if i:
            parts.append(arrow(dxs[i - 1] + 1080, 1010, dxs[i] - 12, 1010, marker="arrow-teal"))
    parts.append(arrow(6600, 515, dxs[1] + 520, 780, color=PALETTE["agent"], dash="10 10", marker="arrow-teal"))

    # Detailed feedback and shared outputs.
    parts.append(box(90, 2215, 9620, 690, "#101e26", "#314550", 22, 2))
    parts.append(text(125, 2270, "TWO REVIEW PATHS → ONE COMPARISON", 17, "#f1c46d", 760))
    parts.extend(_node(150, 2320, 2700, 440, "Standalone checks", ["Agent calls review_presentation", "Host confirms PPTX package and bounds", "Tool calls return to the agent"], PALETTE["agent"], "Path A"))
    parts.extend(_node(3600, 2320, 2650, 440, "Structural comparison", ["Pass/fail, slide count, notes", "Native charts/tables, bounds", "Human quality scores stay blank"], PALETTE["service"], "Report"))
    parts.extend(_node(7150, 2320, 2500, 440, "Deep Agent checks", ["Host inspects after DeckSpec render", "Validation feedback can re-invoke agent", "Up to three render attempts"], PALETTE["comparison"], "Path B"))
    # Orthogonal routes keep each review tied to its generating path.
    parts.append('<path d="M4140 1230 V2145 H1500 V2305" fill="none" stroke="#8ca8b3" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append('<path d="M9050 1230 V2145 H8400 V2305" fill="none" stroke="#8ca8b3" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append(arrow(2870, 2540, 3570, 2540, color="#f1c46d", marker="arrow-teal"))
    parts.append(arrow(7130, 2540, 6270, 2540, color="#f1c46d", marker="arrow-teal"))

    parts.append(box(90, 3040, 9620, 820, "#0b1a22", "#29404b", 22, 2))
    parts.append(text(125, 3100, "RUN OUTPUTS · SAVED UNDER output/", 17, PALETTE["renderer"], 760))
    output_nodes = [
        ("standalone.pptx", "Deck from fixed-tool path", PALETTE["agent"]),
        ("deep_agent.pptx", "Deck from harness path", PALETTE["comparison"]),
        ("comparison_<id>.md", "Structural results + honest scorecard", PALETTE["service"]),
        ("skills_comparison_<id>.md", "Skills supplied/read + actual tool calls", PALETTE["skills"]),
    ]
    for i, (title, subtitle, accent) in enumerate(output_nodes):
        x = 150 + i * 2385
        parts.append(box(x, 3160, 2250, 450, CARD, accent, 15, 2))
        parts.append(text(x + 22, 3210, title, 18, accent, 750))
        for j, line in enumerate(wrap(subtitle, 43)):
            parts.append(text(x + 22, 3260 + j * 24, line, 15, MUTED, 500))
    parts.append(text(90, 3970, "Deep Agent skill report distinguishes `powerpoint-generation` (shared) from the additional specialist SKILL.md files it actually read. Harness tool names are counted from the agent's recorded tool calls.", 15, MUTED, 450))
    parts.append("</svg>")
    return "\n".join(parts)


def generate_comparison() -> str:
    width, height = 10400, 4000
    parts = svg_start("Standalone and Deep Agent comparison", "Side-by-side comparison of shared skill, setup, tool sets, skill selection, host rendering, and measurable quality", width, height)
    parts.extend([text(90, 92, "APPROACH COMPARISON", 19, "#53d6bd", 760), text(90, 158, "Same PowerPoint skill · different agent harness", 42, INK, 760)])
    parts.append(text(90, 208, "Controlled inputs: same brief · same Google model instance · same main skill · same renderer · independently generated DeckSpecs", 16, MUTED, 500))
    # Shared controls.
    parts.append(box(90, 270, 10220, 430, "#10212b", "#45616d", 22, 2))
    for i, label in enumerate(["SAME BRIEF", "SAME MODEL", "SAME `powerpoint-generation`", "SAME PPTX RENDERER"]):
        x = 155 + i * 2500
        parts.append(f'<circle cx="{x}" cy="{385}" r="8" fill="#53d6bd"/>')
        parts.append(text(x + 22, 392, label, 17, INK, 720))
    # Main paired lanes.
    left_x, right_x, lane_y, lane_w = 90, 5260, 790, 5050
    parts.append(box(left_x, lane_y, lane_w, 2360, "#0d1b26", "#8d75bd", 24, 3))
    parts.append(box(right_x, lane_y, lane_w, 2360, "#0d1b26", "#4eafbb", 24, 3))
    parts.append(text(left_x + 34, lane_y + 58, "A  ·  STANDALONE", 23, PALETTE["agent"], 760))
    parts.append(text(right_x + 34, lane_y + 58, "B  ·  LANGCHAIN DEEP AGENT", 23, PALETTE["comparison"], 760))
    columns = [
        ("AGENT SETUP", ["langchain.agents.create_agent", "Regular tool-calling loop", "Fixed tool list passed by application"]),
        ("SKILLS", ["Same PowerPoint skill text", "Content contract + source research", "Visual review baseline", "No auto-selected specialists"]),
        ("TOOLS", ["render_presentation", "review_presentation", "Application directly supplies both"]),
        ("GENERATION", ["Model returns DeckSpec through render tool", "Tool reports render/review errors", "Agent can repair and retry"]),
        ("OUTPUT / RECORD", ["Editable PPTX", "Actual tools logged", "Skills accurately labeled ‘supplied’"]),
    ]
    for col_index, (title, lines) in enumerate(columns):
        x = left_x + 35 + col_index * 990
        y = lane_y + 110
        parts.append(box(x, y, 950, 1910, "#142731", "#3c4c57", 16, 2))
        parts.append(text(x + 20, y + 43, title, 15, PALETTE["agent"], 750))
        for i, line in enumerate(lines):
            for j, chunk in enumerate(wrap("• " + line, 31)):
                parts.append(text(x + 20, y + 95 + i * 120 + j * 21, chunk, 14, INK, 500))
    columns_b = [
        ("AGENT SETUP", ["deepagents.create_deep_agent", "Harness-managed state + middleware", "No custom PowerPoint tools passed"]),
        ("SKILLS", ["Same PowerPoint skill", "Shared research/review guidance", "Agent reads 1–3 chosen specialists", "Choice + reason included in report"]),
        ("TOOLS", ["Harness filesystem tools", "write_todos planning middleware", "task delegation when useful", "No shell/execute backend"]),
        ("GENERATION", ["Reads skills through read_file", "Writes DeckSpec through write_file", "Host renders, inspects, returns errors"]),
        ("OUTPUT / RECORD", ["Editable PPTX", "Observed tool calls counted", "Skills marked ‘actually read’"]),
    ]
    for col_index, (title, lines) in enumerate(columns_b):
        x = right_x + 35 + col_index * 990
        y = lane_y + 110
        parts.append(box(x, y, 950, 1910, "#142731", "#3c4c57", 16, 2))
        parts.append(text(x + 20, y + 43, title, 15, PALETTE["comparison"], 750))
        for i, line in enumerate(lines):
            for j, chunk in enumerate(wrap("• " + line, 31)):
                parts.append(text(x + 20, y + 95 + i * 120 + j * 21, chunk, 14, INK, 500))
    # Comparison conclusion, with limits.
    parts.append(box(90, 3240, 10220, 620, "#101e27", "#d3a95b", 21, 2))
    parts.append(text(125, 3292, "WHAT THE CURRENT COMPARISON CAN CLAIM", 17, "#f1c46d", 760))
    summary = [
        "The Deep Agent has a wider harness workflow and autonomously reads brief-specific specialist skills; this can improve planning and review coverage.",
        "The fixed renderer makes the visual system comparable, while each agent still creates its own content specification.",
        "Automated checks cover PPTX structure, slides, notes, charts/tables, and bounds. They do not score visual appeal or prove the Deep Agent is always better.",
        "The Markdown scorecard leaves human ratings blank until both saved decks are reviewed side by side with the same rubric.",
    ]
    for i, line in enumerate(summary):
        parts.append(text(135, 3350 + i * 31, f"{i+1}.  {line}", 15, INK, 500))
    parts.append(text(90, 3940, "The harness exposes existing capabilities; the model selects and calls them. It does not invent new executable tools from a prompt. `task` can delegate work to a harness-managed subagent.", 15, MUTED, 450))
    parts.append("</svg>")
    return "\n".join(parts)


def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def generate_analysis(rows: list[dict[str, object]]) -> str:
    lines = [
        "# Project architecture and execution analysis",
        "",
        "## The user-requested design",
        "",
        "Both paths use the maintained `.claude/skills/powerpoint-generation/SKILL.md`. The Standalone path is a regular LangChain agent with a fixed renderer/review tool list explicitly supplied by the application. The Deep Agent receives the same main skill plus the available specialist catalog through LangChain's skill middleware; it chooses and reads one to three specialist skills for each brief. `create_deep_agent` is called without a custom `tools=` argument, so its filesystem, planning, and task tools come from the Deep Agents harness. The application renders the resulting DeckSpec and performs structural inspection.",
        "",
        "The harness makes existing tools available; the model chooses and calls tools from that set. It does not synthesize a new executable integration merely because the prompt asks for one. This project deliberately does not configure a shell/`execute` backend. The harness can use `task` to delegate a focused subtask when useful.",
        "",
        "## System path",
        "",
        "1. The local UI sends a brief to `/api/generate`; the server reads the Google key from local configuration and constructs one model instance for both runs.",
        "2. `compare_prompt` creates separate paths and invokes Standalone and Deep Agent against the same brief/model.",
        "3. Standalone receives the shared skill text and fixed `render_presentation` / `review_presentation` tools.",
        "4. Deep Agent stages the shared skills and specialist catalog in a virtual filesystem, reads the shared PowerPoint skill and chosen specialists, and writes a DeckSpec using harness filesystem tools.",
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
        "| Deep Agent | Harness filesystem tools (`ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep`), `task`, and `write_todos` middleware | Host renders and inspects after DeckSpec write |",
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
        "- `project_architecture.svg` — system overview, skill/tool boundaries, and all named function nodes.",
        "- `execution_workflow.svg` — the request-to-report runtime for both agent paths, including the Deep Agent host repair loop.",
        "- `agent_comparison.svg` — setup, skill, tool, rendering, and quality-claim comparison.",
        "",
        "All three files are self-contained XML SVG with text and vector shapes; they do not embed raster images.",
        "",
        "## Repository evidence",
        "",
        "Primary implementation: `deck_agent/ui.py`, `deck_agent/service.py`, `deck_agent/providers.py`, `deck_agent/comparison.py`, `deck_agent/agent.py`, `deck_agent/skill_profiles.py`, `deck_agent/renderer.py`, `deck_agent/validation.py`, and `.claude/skills/powerpoint-generation/scripts/build_deck.mjs`.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    rows = inventory()
    OUT.joinpath("project_architecture.svg").write_text(generate_architecture(rows), encoding="utf-8")
    OUT.joinpath("execution_workflow.svg").write_text(generate_workflow(), encoding="utf-8")
    OUT.joinpath("agent_comparison.svg").write_text(generate_comparison(), encoding="utf-8")
    OUT.joinpath("project_analysis.md").write_text(generate_analysis(rows), encoding="utf-8")
    print(f"Generated 3 vector maps and analysis for {len(rows)} named application functions.")


if __name__ == "__main__":
    main()
