# Deep Agent PowerPoint Studio

A reproducible comparison of a fixed-tool Standalone LangChain agent and a LangChain Deep Agent harness that create editable PowerPoint decks from the same brief.

## What is included

- A shared skill tree in `.claude/skills/`. Claude Code and the Deep Agent skills middleware read the maintained files directly; no Python specialist registry or staging copy is used.
- `powerpoint-generation`, the main skill, with a structured content contract, a reusable JavaScript renderer, and a checklist for a final visual review.
- `source-research` and `visual-review` companion skills for traceable claims and slide-by-slide quality checks.
- The current additional specialist skills are `decision-deck-architect`, `evidence-auditor`, and `visual-storyteller`. The Deep Agent discovers skill folders from `.claude/skills`, chooses one to three based on the brief, reads the full instructions, and reports its choices and reasons. Add another `SKILL.md` folder there to make a new skill available; no Python registry change is needed.
- A Standalone LangChain agent with a fixed, manually supplied renderer and structural-review toolset.
- A self-hosted Deep Agent that receives no custom PowerPoint tools. It uses the harness filesystem, progressive skill loading, task planning, and subagent tools; the host application renders and structurally inspects the DeckSpec it writes.
- A local browser interface that runs the user's brief through both paths, then saves two decks plus comparison and skills/tools usage reports to `output/`.
- A six-slide benchmark brief and two real `.pptx` files built from the same content and renderer, one for each execution path.
- Offline integration tests for the Deep Agent graph, skills configuration, OOXML package, editable chart/table, and output review.

## Comparison design

The offline benchmark holds the brief, content payload, shared skills, and renderer constant to test integration and structural parity. In the live prompt UI, the Standalone path gets the shared PowerPoint skill and its fixed renderer/review tools. The Deep Agent reuses that skill, reads additional specialist skills that it selects for the brief, and uses tools supplied by the Deep Agents harness. The final usage report records the skill files each path received or read, the actual tool calls observed in each run, and the Deep Agent's skill-selection explanation.

The Deep Agent's virtual filesystem is rooted in the project and has write permission only for its run-specific DeckSpec file; reads of `.env` are denied. The host application then runs the shared renderer and structural review. No shell-execution backend or additional sandbox API key is configured.

The skill files and scripts were drafted and refined in this Codex agentic coding session. Claude Code is installed on the machine but was logged out during this build; the project uses its standard `.claude/skills/` location so Claude Code can use the same maintained skill tree after sign-in.

The local end-to-end comparison uses a deterministic tool-calling model in integration tests, so it exercises real agent assembly, skill loading, harness filesystem calls, the fixed Standalone tools, and PPTX rendering without pretending to measure model reasoning. The live interface and CLI use the Google AI Studio key configured in `.env`.

The app uses `gemini-3.5-flash-lite` through Google AI Studio. The API key is read from the local `.env` file and never sent through the browser. Model availability and pricing can change; check [Google AI Studio](https://aistudio.google.com/) before use.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer
- `uv` and `npm`
- A Google AI Studio API key for live model runs

## Install

```powershell
uv sync --extra dev
npm install
Copy-Item .env.example .env
```

Set `GOOGLE_API_KEY` in `.env`. The project already has a local `.env` configured from the key you supplied:

```dotenv
DEEP_AGENT_MODEL=google:gemini-3.5-flash-lite
GOOGLE_API_KEY=your-key
```

Keep `.env` private; it is excluded from Git. Optional LangSmith tracing is configured with `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT=deep-agent-powerpoint`. When tracing is enabled, prompts, model inputs and outputs, and agent tool activity are sent to that LangSmith project. Turn tracing off with `LANGSMITH_TRACING=false` when you do not want those run details uploaded.

## Prompt interface

Start the local UI:

```powershell
uv run python -m deck_agent.cli ui
```

Open `http://127.0.0.1:8765` and enter a presentation brief. Click **Use example** to fill in a sample brief, then edit it as needed. The Standalone path stays on the fixed shared-skill baseline. Before drafting, the Deep Agent autonomously selects the most relevant additional specialist skills from the brief, using its decision, evidence, and visual-storytelling skill catalog. It does not ask the user to choose. Click **Generate both & compare** to create both decks, a technical comparison report, and a separate `skills_comparison_<run-id>.md` file in `output/`. The skills file lists the skills assigned to Standalone and Deep Agent and records the agent's skill-selection reason. The report does not replace opening and visually reviewing both decks with the same quality rubric. The server binds to localhost only and reads the key from `.env`.

If you need to replace the key, create one in [Google AI Studio](https://aistudio.google.com/apikey) and update the `GOOGLE_API_KEY` value in `.env`. No key is needed to run the offline benchmark and test suite.

## Build and compare the benchmark

```powershell
uv run python -m deck_agent.cli build --spec samples/benchmark/deck.json --output output/standalone_skill.pptx
uv run python -m deck_agent.cli benchmark --spec samples/benchmark/deck.json
```

`benchmark` builds the standalone deck, invokes the configured Deep Agent graph with a deterministic fake model that calls the same rendering tool, validates both files, and writes `reports/benchmark.md`. This exercises the full local pipeline without a paid model call.

For a live model run after setting `.env`:

```powershell
uv run python -m deck_agent.cli run --prompt "Create a board-ready deck from samples/benchmark/brief.md" --output output/live_agent.pptx
```

For the standalone Claude Code path, open this repository with Claude Code and invoke `/powerpoint-generation` with the brief. The project skill uses the Python validation wrapper and the same JavaScript renderer.

The agent loads skill instructions on demand and writes generated files only under `output/`.

## Interactive project maps

Open `project_maps.html` in a browser for the self-contained interactive diagrams. Search function names, skills, tools, and workflow steps; hover for details; use the zoom controls or drag to pan. The three standalone SVG files are available beside the HTML page. Regenerate all four artifacts with:

```powershell
uv run python scripts/generate_project_maps.py
```

## Run checks

```powershell
uv run pytest -q
npm test
```

The tests check real generated PowerPoint packages. They do not replace opening the deck in PowerPoint or visually reviewing every rendered slide. The benchmark report separates automated checks from the visual inspection. See `reports/live-google-check.md` for the real Google AI Studio and UI integration run.

## Skill locations

```text
.claude/skills/
  powerpoint-generation/SKILL.md
  source-research/SKILL.md
  visual-review/SKILL.md
  decision-deck-architect/SKILL.md
  evidence-auditor/SKILL.md
  visual-storyteller/SKILL.md
```

The `.claude/skills/` files are the single maintained copies. The Deep Agent skills middleware reads this directory directly and discovers each child `SKILL.md`. See `reports/benchmark.md` for the observed comparison and `reports/quality-rubric.md` for the review criteria.
