# Project architecture and execution analysis

## The user-requested design

Both paths use the maintained `.claude/skills/powerpoint-generation/SKILL.md`. The Standalone path is a regular LangChain agent with a fixed renderer/review tool list explicitly supplied by the application. The Deep Agent points LangChain's skill middleware at `.claude/skills`; middleware discovers each child `SKILL.md` directly, and the model chooses and reads one to three relevant specialist skills for each brief. `create_deep_agent` is called without a custom `tools=` argument, so its filesystem, planning, and task tools come from the Deep Agents harness. The application renders the resulting DeckSpec and performs structural inspection.

The harness makes existing tools available; the model chooses and calls tools from that set. It does not synthesize a new executable integration merely because the prompt asks for one. This project deliberately does not configure a shell/`execute` backend. The harness can use `task` to delegate a focused subtask when useful.

## System path

1. The local UI sends a brief to `/api/generate`; the server reads the Google key from local configuration and constructs one model instance for both runs.
2. `generate_both` creates separate paths and invokes Standalone and Deep Agent against the same brief/model.
3. Standalone receives the shared skill text and fixed `render_presentation` / `review_presentation` tools.
4. Deep Agent points its skill middleware at the maintained `.claude/skills` folder, reads the shared PowerPoint skill and any chosen specialists, and writes a DeckSpec using harness filesystem tools.
5. The host app parses, renders, and inspects the Deep Agent's DeckSpec. On validation failure it returns feedback and retries up to three render attempts.
6. The app saves two PPTX files and displays their paths and slide counts. It does not compare the generated results. LangSmith traces show model, tool, and skill activity.

## Skill inventory and selection

| Skill | Standalone | Deep Agent | Why it exists |
| --- | --- | --- | --- |
| `powerpoint-generation` | Loaded in system prompt | Required; read through harness | Shared narrative, DeckSpec, and renderer workflow |
| `content_contract.md` | Supplied in prompt | Available as skill resource | Schema and supported layouts |
| `source-research` | Baseline guidance | Shared candidate skill | Source/claim integrity; browsing is not configured as a tool |
| `visual-review` | Baseline guidance | Shared candidate skill | Review requirements; automated checks are structural |
| `decision-deck-architect` | — | Model selects 1–3 specialists | Decision narrative and audience alignment |
| `evidence-auditor` | — | Model selects 1–3 specialists | Verify claims, values, assumptions, calculations |
| `visual-storyteller` | — | Model selects 1–3 specialists | Improve visual sequence and layout variety |

LangSmith traces distinguish model calls, tool calls, and skill-file reads. A skill read proves the instruction was loaded, not that the model followed every instruction.

## Tool and permission boundary

| Path | Tools available | Rendering/review owner |
| --- | --- | --- |
| Standalone | Explicit `render_presentation`, `review_presentation` | The agent calls the tools; host functions validate arguments and run the renderer/reviewer |
| Deep Agent | Harness default filesystem tools and task/subagent delegation; no application-supplied tools or extra middleware | Host renders and inspects after DeckSpec write |
| Deep Agent shell | Not configured | No host command execution or shell backend |

Deep Agent filesystem access is rooted in the project with virtual paths. `.env` reads and writes are denied, and writes are restricted to the run-specific DeckSpec path. The two generated PPTX files are written by the host into `output/`.

## Separate outputs

Both live paths receive the same user prompt and Gemini model instance. They generate separate DeckSpecs and PowerPoint files. The UI shows the two outputs and checks each file individually; it does not score or compare the decks. LangSmith shows model calls, tool calls, and skill files read.

The renderer standardizes the visual system and native PowerPoint objects. Any later review of narrative, evidence, visual hierarchy, creativity, editability, or technical integrity is left to the user.

## Function-level map

The architecture SVG lists **43 named application functions** across the Python runtime. Anonymous browser callbacks are shown in the UI notes but are not counted as named functions. Calls/callers below are statically resolved from source and therefore omit framework dispatch, decorators, dynamic `tool_calls`, and indirect callback invocation.

| Function | Source | Inputs | Output | Direct calls | Direct callers |
| --- | --- | --- | --- | --- | --- |
| `deck_agent/agent.make_render_tool` | `deck_agent/agent`:53 | `project_root: Path, output_path: Path` | `returns render_presentation, json.dumps({'ok': True, **result})` | `—` | `create_standalone_agent` |
| `deck_agent/agent.make_render_tool.render_presentation` | `deck_agent/agent`:57 | `deck_spec_json: str` | `returns str` | `parse_deck_spec_json, render_spec` | `—` |
| `deck_agent/agent.make_review_tool` | `deck_agent/agent`:69 | `project_root: Path, output_path: Path` | `returns review_presentation, json.dumps(inspect_pptx(target), ensure_ascii=False)` | `—` | `create_standalone_agent` |
| `deck_agent/agent.make_review_tool.review_presentation` | `deck_agent/agent`:73 | `none` | `returns str` | `inspect_pptx` | `—` |
| `deck_agent/agent.create_standalone_agent` | `deck_agent/agent`:81 | `model: Any, project_root: Path, output_path: Path, skill_prompt: str` | `returns create_agent(model=model, tools=[make_render_tool(project_root, output_path), make_review_tool(proje…` | `make_render_tool, make_review_tool` | `generate_both` |
| `deck_agent/agent.create_presentation_agent` | `deck_agent/agent`:100 | `model: Any, project_root: Path, spec_path: str \| Path` | `returns create_deep_agent(model=model, system_prompt=task_prompt, skills=[skill_source], backend=backend, pe…` | `—` | `generate_both` |
| `deck_agent/generation._named_run` | `deck_agent/generation`:25 | `runnable: Any, name: str, tags: list[str]` | `returns Any` | `—` | `generate_both` |
| `deck_agent/generation._trace_inputs` | `deck_agent/generation`:32 | `inputs: dict[str, Any]` | `returns dict[str, str]` | `—` | `—` |
| `deck_agent/generation._run_deep_agent` | `deck_agent/generation`:37 | `agent: Any, prompt: str, root: Path, spec_path: Path, output_path: Path` | `returns dict[str, Any]` | `parse_deck_spec_json, render_spec, inspect_pptx` | `generate_both` |
| `deck_agent/generation.generate_both` | `deck_agent/generation`:82 | `prompt: str, model: Any, project_root: Path` | `returns dict[str, Any]` | `create_standalone_agent, _named_run, inspect_pptx, create_presentation_agent, _run_deep_agent` | `generate_both_from_prompt` |
| `deck_agent/model.resolve_google_api_key` | `deck_agent/model`:11 | `none` | `returns str` | `—` | `generate_both_from_prompt` |
| `deck_agent/model.create_chat_model` | `deck_agent/model`:18 | `api_key: str` | `returns Any` | `—` | `generate_both_from_prompt` |
| `deck_agent/models.ChartData.validate_series` | `deck_agent/models`:36 | `self` | `returns ChartData` | `—` | `—` |
| `deck_agent/models.TableData.validate_rows` | `deck_agent/models`:50 | `self` | `returns TableData` | `—` | `—` |
| `deck_agent/models.ContentSlide.validate_layout_content` | `deck_agent/models`:81 | `self` | `returns ContentSlide` | `—` | `—` |
| `deck_agent/models._sanitize_json_text` | `deck_agent/models`:108 | `value: Any` | `returns Any` | `—` | `parse_deck_spec_json` |
| `deck_agent/models.parse_deck_spec_json` | `deck_agent/models`:128 | `raw_json: str` | `returns DeckSpec` | `_sanitize_json_text` | `render_presentation, _run_deep_agent` |
| `deck_agent/renderer.project_path` | `deck_agent/renderer`:35 | `path: str \| Path, root: Path` | `returns Path` | `—` | `render_spec` |
| `deck_agent/renderer._color` | `deck_agent/renderer`:42 | `hex_value: str` | `returns RGBColor` | `—` | `_text, _shape, _line, _cover, _header, _chart, _table` |
| `deck_agent/renderer._text` | `deck_agent/renderer`:47 | `slide: Any, text: Any, x: float, y: float, w: float, h: float, color: str, size: float, bold: bool, align: PP_ALIGN, valign: MSO_ANCHOR` | `returns Any` | `_color` | `_cover, _header, _chrome, _metrics, _chart, _table, _columns, _timeline, _insight` |
| `deck_agent/renderer._shape` | `deck_agent/renderer`:81 | `slide: Any, kind: MSO_SHAPE, x: float, y: float, w: float, h: float, fill: str \| None, line: str \| None, line_width: float` | `returns Any` | `_color` | `_cover, _timeline, _insight` |
| `deck_agent/renderer._line` | `deck_agent/renderer`:107 | `slide: Any, x1: float, y1: float, x2: float, y2: float, color: str, width: float` | `returns None` | `_color` | `_cover, _header, _metrics, _columns, _timeline` |
| `deck_agent/renderer._notes` | `deck_agent/renderer`:115 | `slide: Any, text: str` | `returns None` | `—` | `_cover, _chrome` |
| `deck_agent/renderer._cover` | `deck_agent/renderer`:119 | `prs: Presentation, spec: DeckSpec` | `returns None` | `_color, _text, _line, _shape, _notes` | `render_spec` |
| `deck_agent/renderer._header` | `deck_agent/renderer`:151 | `slide: Any, spec: DeckSpec, item: Any` | `returns None` | `_color, _text, _line` | `render_spec` |
| `deck_agent/renderer._chrome` | `deck_agent/renderer`:163 | `slide: Any, spec: DeckSpec, item: Any, index: int` | `returns None` | `_text, _notes` | `render_spec` |
| `deck_agent/renderer._metrics` | `deck_agent/renderer`:171 | `slide: Any, item: Any` | `returns None` | `_line, _text` | `render_spec` |
| `deck_agent/renderer._chart` | `deck_agent/renderer`:187 | `slide: Any, item: Any` | `returns None` | `_color, _text` | `render_spec` |
| `deck_agent/renderer._table` | `deck_agent/renderer`:233 | `slide: Any, item: Any` | `returns None` | `_color, _text` | `render_spec` |
| `deck_agent/renderer._columns` | `deck_agent/renderer`:268 | `slide: Any, item: Any` | `returns None` | `_line, _text` | `render_spec` |
| `deck_agent/renderer._timeline` | `deck_agent/renderer`:281 | `slide: Any, item: Any` | `returns None` | `_line, _shape, _text` | `render_spec` |
| `deck_agent/renderer._insight` | `deck_agent/renderer`:295 | `slide: Any, item: Any` | `returns None` | `_shape, _text` | `render_spec` |
| `deck_agent/renderer.render_spec` | `deck_agent/renderer`:304 | `spec: dict[str, Any], output_path: str \| Path, project_root: Path` | `returns dict[str, Any]` | `project_path, _cover, _header, _metrics, _chart, _table, _columns, _timeline, _insight, _chrome` | `render_presentation, _run_deep_agent` |
| `deck_agent/service.generate_both_from_prompt` | `deck_agent/service`:14 | `prompt: str, project_root: Path` | `returns dict[str, Any]` | `resolve_google_api_key, create_chat_model, generate_both` | `do_POST` |
| `deck_agent/ui.make_handler` | `deck_agent/ui`:21 | `project_root: Path` | `returns Handler` | `—` | `serve` |
| `deck_agent/ui.make_handler.Handler.log_message` | `deck_agent/ui`:25 | `self, format_string, *args` | `side effects / completion` | `—` | `—` |
| `deck_agent/ui.make_handler.Handler._send` | `deck_agent/ui`:29 | `self, status: int, body: bytes, content_type: str, extra_headers` | `side effects / completion` | `—` | `_send_json, do_GET` |
| `deck_agent/ui.make_handler.Handler._send_json` | `deck_agent/ui`:40 | `self, status: int, data: dict` | `side effects / completion` | `_send` | `do_GET, do_POST` |
| `deck_agent/ui.make_handler.Handler.do_GET` | `deck_agent/ui`:44 | `self` | `side effects / completion` | `_send, _send_json` | `—` |
| `deck_agent/ui.make_handler.Handler.do_POST` | `deck_agent/ui`:66 | `self` | `side effects / completion` | `_send_json, generate_both_from_prompt` | `—` |
| `deck_agent/ui.serve` | `deck_agent/ui`:101 | `host: str, port: int` | `side effects / completion` | `make_handler` | `main` |
| `deck_agent/ui.main` | `deck_agent/ui`:115 | `none` | `side effects / completion` | `serve` | `—` |
| `deck_agent/validation.inspect_pptx` | `deck_agent/validation`:19 | `path: str \| Path, expected_slides: int \| None` | `returns dict[str, Any]` | `—` | `review_presentation, _run_deep_agent, generate_both` |

## Visual files

- `project_maps.html` — self-contained interactive viewer with search, hover details, zoom controls, and drag-to-pan.
- `project_architecture.svg` — system overview, skill/tool boundaries, and all named function nodes.
- `execution_workflow.svg` — corrected solid/dashed/dotted legend and explicit Standalone/Deep Agent retry loops.
- `dual_generation.svg` — one user brief branching into two independent deck-generation paths.

All three SVG files are self-contained XML with text and vector shapes; they do not embed raster images.

## Repository evidence

Primary implementation: `deck_agent/ui.py`, `deck_agent/service.py`, `deck_agent/model.py`, `deck_agent/generation.py`, `deck_agent/agent.py`, `deck_agent/renderer.py`, and `deck_agent/validation.py`.
