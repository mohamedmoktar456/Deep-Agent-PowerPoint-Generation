# Project architecture and execution analysis

## The user-requested design

Both paths use the maintained `.claude/skills/powerpoint-generation/SKILL.md`. The Standalone path is a regular LangChain agent with a fixed renderer/review tool list explicitly supplied by the application. The Deep Agent points LangChain's skill middleware at `.claude/skills`; middleware discovers each child `SKILL.md` directly, and the model chooses and reads one to three relevant specialist skills for each brief. `create_deep_agent` is called without a custom `tools=` argument, so its filesystem, planning, and task tools come from the Deep Agents harness. The application renders the resulting DeckSpec and performs structural inspection.

The harness makes existing tools available; the model chooses and calls tools from that set. It does not synthesize a new executable integration merely because the prompt asks for one. This project deliberately does not configure a shell/`execute` backend. The harness can use `task` to delegate a focused subtask when useful.

## System path

1. The local UI sends a brief to `/api/generate`; the server reads the Google key from local configuration and constructs one model instance for both runs.
2. `compare_prompt` creates separate paths and invokes Standalone and Deep Agent against the same brief/model.
3. Standalone receives the shared skill text and fixed `render_presentation` / `review_presentation` tools.
4. Deep Agent points its skill middleware at the maintained `.claude/skills` folder, reads the shared PowerPoint skill and any chosen specialists, and writes a DeckSpec using harness filesystem tools.
5. The host app parses, renders, and inspects the Deep Agent's DeckSpec. On validation failure it returns feedback and retries up to three render attempts.
6. The app saves two PPTX files; the interface displays paths, slide counts, tools used, and the Deep Agent skill-selection summary.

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

The interface distinguishes skills supplied to Standalone from skill files actually read by Deep Agent. A read proves the instruction was loaded, not that the model followed every instruction.

## Tool and permission boundary

| Path | Tools available | Rendering/review owner |
| --- | --- | --- |
| Standalone | Explicit `render_presentation`, `review_presentation` | The agent calls the tools; host functions validate arguments and run the renderer/reviewer |
| Deep Agent | Harness default filesystem tools and task/subagent delegation; no application-supplied tools or extra middleware | Host renders and inspects after DeckSpec write |
| Deep Agent shell | Not configured | No host command execution or shell backend |

Deep Agent filesystem access is rooted in the project with virtual paths. `.env` reads and writes are denied, and writes are restricted to the run-specific DeckSpec path. The two generated PPTX files are written by the host into `output/`.

## Comparison and quality limits

Both live paths share the user prompt, model instance, main skill, content contract, renderer, and PPTX inspector. Their DeckSpecs are generated independently. The UI summary records actual tool-call names and specialist skill reads; the quality rubric compares narrative, evidence, visual hierarchy, creativity, editability, and technical integrity.

The renderer standardizes the visual system and native PowerPoint objects, but it cannot establish that the Deep Agent produces better reasoning or prettier slides. Use the human 1–5 quality rubric to compare narrative, evidence, visual hierarchy, creativity, editability, and technical integrity after opening both decks.

## Function-level map

The architecture SVG lists **53 named application functions**: Python runtime functions and named functions in the shared PptxGenJS renderer. Anonymous browser callbacks are shown in the UI notes but are not counted as named functions. Calls/callers below are statically resolved from source and therefore omit framework dispatch, decorators, dynamic `tool_calls`, and indirect callback invocation.

| Function | Source | Inputs | Output | Direct calls | Direct callers |
| --- | --- | --- | --- | --- | --- |
| `deck_agent/agent.make_render_tool` | `deck_agent/agent`:55 | `project_root: Path, output_path: Path` | `returns render_presentation, json.dumps({'ok': True, **result})` | `—` | `create_standalone_agent` |
| `deck_agent/agent.make_render_tool.render_presentation` | `deck_agent/agent`:59 | `deck_spec_json: str` | `returns str` | `parse_deck_spec_json, render_spec` | `—` |
| `deck_agent/agent.make_review_tool` | `deck_agent/agent`:71 | `project_root: Path, output_path: Path` | `returns review_presentation, json.dumps(inspect_pptx(target), ensure_ascii=False)` | `—` | `create_standalone_agent` |
| `deck_agent/agent.make_review_tool.review_presentation` | `deck_agent/agent`:75 | `none` | `returns str` | `inspect_pptx` | `—` |
| `deck_agent/agent.create_standalone_agent` | `deck_agent/agent`:83 | `model: Any, project_root: Path, output_path: Path, skill_prompt: str` | `returns create_agent(model=model, tools=[make_render_tool(project_root, output_path), make_review_tool(proje…` | `make_render_tool, make_review_tool` | `compare_prompt` |
| `deck_agent/agent.create_presentation_agent` | `deck_agent/agent`:102 | `model: Any, project_root: Path, spec_path: str \| Path` | `returns create_deep_agent(model=model, system_prompt=task_prompt, skills=[skill_source], backend=backend, pe…` | `—` | `main, compare_prompt` |
| `deck_agent/cli._read_spec` | `deck_agent/cli`:20 | `path: str, root: Path` | `returns tuple[Path, dict[str, Any]]` | `parse_deck_spec_json` | `main` |
| `deck_agent/cli.main` | `deck_agent/cli`:28 | `none` | `returns None` | `_read_spec, render_spec, inspect_pptx, create_chat_model, resolve_api_key, create_presentation_agent, parse_deck_spec_json, serve` | `—` |
| `deck_agent/comparison.discover_skill_catalog` | `deck_agent/comparison`:28 | `project_root: Path` | `returns dict[str, dict[str, str]]` | `metadata_value` | `compare_prompt` |
| `deck_agent/comparison.discover_skill_catalog.metadata_value` | `deck_agent/comparison`:36 | `key: str, source: str` | `returns str` | `—` | `discover_skill_catalog` |
| `deck_agent/comparison._named_run` | `deck_agent/comparison`:51 | `runnable: Any, name: str, tags: list[str]` | `returns Any` | `—` | `compare_prompt` |
| `deck_agent/comparison._trace_inputs` | `deck_agent/comparison`:58 | `inputs: dict[str, Any]` | `returns dict[str, str]` | `—` | `—` |
| `deck_agent/comparison._message_tool_calls` | `deck_agent/comparison`:63 | `result: dict[str, Any]` | `returns list[dict[str, Any]]` | `—` | `_run_deep_agent, compare_prompt` |
| `deck_agent/comparison._read_paths` | `deck_agent/comparison`:87 | `calls: list[dict[str, Any]]` | `returns list[str]` | `—` | `_skills_read_by_agent` |
| `deck_agent/comparison._skills_read_by_agent` | `deck_agent/comparison`:99 | `calls: list[dict[str, Any]]` | `returns list[str]` | `_read_paths` | `_run_deep_agent` |
| `deck_agent/comparison._final_response` | `deck_agent/comparison`:112 | `result: dict[str, Any]` | `returns str` | `—` | `compare_prompt` |
| `deck_agent/comparison._specialist_skill_records` | `deck_agent/comparison`:131 | `skills_read: list[str], skill_catalog: dict[str, dict[str, str]]` | `returns list[dict[str, str]]` | `—` | `compare_prompt` |
| `deck_agent/comparison._run_deep_agent` | `deck_agent/comparison`:141 | `agent: Any, prompt: str, root: Path, spec_path: Path, output_path: Path` | `returns tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], list[str]]` | `parse_deck_spec_json, render_spec, inspect_pptx, _message_tool_calls, _skills_read_by_agent` | `compare_prompt` |
| `deck_agent/comparison.compare_prompt` | `deck_agent/comparison`:191 | `prompt: str, model: Any, project_root: Path` | `returns dict[str, Any]` | `discover_skill_catalog, create_standalone_agent, _named_run, _message_tool_calls, inspect_pptx, create_presentation_agent, _run_deep_agent, _final_response, _specialist_skill_records` | `compare_from_prompt` |
| `deck_agent/models.ChartData.validate_series` | `deck_agent/models`:36 | `self` | `returns ChartData` | `—` | `—` |
| `deck_agent/models.TableData.validate_rows` | `deck_agent/models`:50 | `self` | `returns TableData` | `—` | `—` |
| `deck_agent/models.ContentSlide.validate_layout_content` | `deck_agent/models`:81 | `self` | `returns ContentSlide` | `—` | `—` |
| `deck_agent/models._sanitize_json_text` | `deck_agent/models`:108 | `value: Any` | `returns Any` | `—` | `parse_deck_spec_json` |
| `deck_agent/models.parse_deck_spec_json` | `deck_agent/models`:128 | `raw_json: str` | `returns DeckSpec` | `_sanitize_json_text` | `render_presentation, _read_spec, main, _run_deep_agent` |
| `deck_agent/providers.resolve_api_key` | `deck_agent/providers`:17 | `provider: str, submitted_key: str \| None` | `returns str` | `—` | `main, compare_from_prompt` |
| `deck_agent/providers.create_chat_model` | `deck_agent/providers`:27 | `provider: str, model_name: str, api_key: str` | `returns Any` | `—` | `main, compare_from_prompt` |
| `deck_agent/renderer.project_path` | `deck_agent/renderer`:19 | `path: str \| Path, root: Path` | `returns Path` | `—` | `render_spec` |
| `deck_agent/renderer.render_spec` | `deck_agent/renderer`:26 | `spec: dict[str, Any], output_path: str \| Path, project_root: Path` | `returns dict[str, Any]` | `project_path` | `render_presentation, main, _run_deep_agent` |
| `deck_agent/service.compare_from_prompt` | `deck_agent/service`:17 | `prompt: str, provider: str, model_name: str, api_key: str, project_root: Path` | `returns dict[str, Any]` | `resolve_api_key, create_chat_model, compare_prompt` | `do_POST` |
| `deck_agent/ui.make_handler` | `deck_agent/ui`:21 | `project_root: Path` | `returns Handler` | `—` | `serve` |
| `deck_agent/ui.make_handler.Handler.log_message` | `deck_agent/ui`:25 | `self, format_string, *args` | `side effects / completion` | `—` | `—` |
| `deck_agent/ui.make_handler.Handler._send` | `deck_agent/ui`:29 | `self, status: int, body: bytes, content_type: str, extra_headers` | `side effects / completion` | `—` | `_send_json, do_GET` |
| `deck_agent/ui.make_handler.Handler._send_json` | `deck_agent/ui`:40 | `self, status: int, data: dict` | `side effects / completion` | `_send` | `do_GET, do_POST` |
| `deck_agent/ui.make_handler.Handler.do_GET` | `deck_agent/ui`:44 | `self` | `side effects / completion` | `_send, _send_json` | `—` |
| `deck_agent/ui.make_handler.Handler.do_POST` | `deck_agent/ui`:67 | `self` | `side effects / completion` | `_send_json, compare_from_prompt` | `—` |
| `deck_agent/ui.serve` | `deck_agent/ui`:105 | `host: str, port: int` | `side effects / completion` | `make_handler` | `main, main` |
| `deck_agent/ui.main` | `deck_agent/ui`:119 | `none` | `side effects / completion` | `serve` | `—` |
| `deck_agent/validation.inspect_pptx` | `deck_agent/validation`:19 | `path: str \| Path, expected_slides: int \| None` | `returns dict[str, Any]` | `—` | `review_presentation, main, _run_deep_agent, compare_prompt` |
| `build_deck.mjs.argsFrom` | `build_deck.mjs`:21 | `argv` | `slide element / render helper` | `—` | `main` |
| `build_deck.mjs.addText` | `build_deck.mjs`:32 | `slide, text, options` | `slide element / render helper` | `—` | `addCover, addHeader, addChrome, addMetrics, addChart, addTable, addColumns, addTimeline, addInsight` |
| `build_deck.mjs.addShape` | `build_deck.mjs`:42 | `slide, pptx, type, options` | `slide element / render helper` | `—` | `addCover, addHeader, addMetrics, addColumns, addTimeline, addInsight` |
| `build_deck.mjs.addCover` | `build_deck.mjs`:46 | `pptx, spec` | `slide element / render helper` | `addText, addShape` | `main` |
| `build_deck.mjs.addHeader` | `build_deck.mjs`:119 | `slide, pptx, spec, item, index` | `slide element / render helper` | `addText, addShape` | `addBodySlide` |
| `build_deck.mjs.addChrome` | `build_deck.mjs`:137 | `slide, spec, item, index` | `slide element / render helper` | `addText` | `addBodySlide` |
| `build_deck.mjs.addMetrics` | `build_deck.mjs`:155 | `slide, pptx, item` | `slide element / render helper` | `addText, addShape` | `addBodySlide` |
| `build_deck.mjs.addChart` | `build_deck.mjs`:184 | `slide, pptx, item` | `slide element / render helper` | `addText` | `addBodySlide` |
| `build_deck.mjs.addTable` | `build_deck.mjs`:242 | `slide, pptx, item` | `slide element / render helper` | `addText` | `addBodySlide` |
| `build_deck.mjs.addColumns` | `build_deck.mjs`:281 | `slide, pptx, item` | `slide element / render helper` | `addText, addShape` | `addBodySlide` |
| `build_deck.mjs.addTimeline` | `build_deck.mjs`:309 | `slide, pptx, item` | `slide element / render helper` | `addText, addShape` | `addBodySlide` |
| `build_deck.mjs.addInsight` | `build_deck.mjs`:341 | `slide, pptx, item` | `slide element / render helper` | `addText, addShape` | `addBodySlide` |
| `build_deck.mjs.addBodySlide` | `build_deck.mjs`:356 | `pptx, spec, item, index` | `slide element / render helper` | `addHeader, addChrome, addMetrics, addChart, addTable, addColumns, addTimeline, addInsight` | `main` |
| `build_deck.mjs.assertSpec` | `build_deck.mjs`:372 | `spec` | `slide element / render helper` | `—` | `main` |
| `build_deck.mjs.main` | `build_deck.mjs`:384 | `none` | `writes editable PPTX via PptxGenJS` | `argsFrom, addCover, addBodySlide, assertSpec` | `—` |

## Visual files

- `project_maps.html` — self-contained interactive viewer with search, hover details, zoom controls, and drag-to-pan.
- `project_architecture.svg` — system overview, skill/tool boundaries, and all named function nodes.
- `execution_workflow.svg` — corrected solid/dashed/dotted legend and explicit Standalone/Deep Agent retry loops.
- `agent_comparison.svg` — A vs B comparison table covering setup, skills, tools, rendering, outputs, and quality limits.

All three SVG files are self-contained XML with text and vector shapes; they do not embed raster images.

## Repository evidence

Primary implementation: `deck_agent/ui.py`, `deck_agent/service.py`, `deck_agent/providers.py`, `deck_agent/comparison.py`, `deck_agent/agent.py`, `deck_agent/renderer.py`, `deck_agent/validation.py`, and `.claude/skills/powerpoint-generation/scripts/build_deck.mjs`.
