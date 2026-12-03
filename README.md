# Deep Agent PowerPoint Studio

A reproducible comparison of a skill-driven coding agent and a LangChain Deep Agent that create editable PowerPoint decks from the same brief.

## What is included

- A shared set of project skills in `.claude/skills/`. Claude Code discovers these as project skills; the Deep Agent loads that same directory through LangChain's `skills` setting.
- `powerpoint-generation`, the main skill, with a structured content contract, a reusable JavaScript renderer, and a checklist for a final visual review.
- `source-research` and `visual-review` companion skills for traceable claims and slide-by-slide quality checks.
- A self-hosted LangChain Deep Agent that can invoke the renderer and inspect the resulting PPTX.
- A local browser interface that runs the user's brief through both the standalone skill path and the LangChain Deep Agent, then saves two decks and a comparison report to `output/`.
- A six-slide benchmark brief and two real `.pptx` files built from the same content and renderer, one for each execution path.
- Offline integration tests for the Deep Agent graph, skills configuration, OOXML package, editable chart/table, and output review.

## Comparison design

The offline benchmark holds the brief, content payload, skill files, and renderer constant to test integration and structural parity. The prompt UI also supports a live user-driven comparison: it independently generates each deck from the same prompt and model, using the shared skill and renderer, then writes a side-by-side structural report. This live mode compares each user's own brief instead of only the sample fixture.

The skill files and scripts were drafted and refined in this Codex agentic coding session. Claude Code is installed on the machine but was logged out during this build; the project uses its standard `.claude/skills/` location so Claude Code can use the same maintained skill tree after sign-in.

The local end-to-end comparison uses a deterministic tool-calling model in the Deep Agent integration test, so it tests real agent assembly, skill loading, tool execution, and PPTX generation without pretending to measure model reasoning. The live interface and CLI now use the Google AI Studio key configured in `.env`.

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

Keep `.env` private; it is excluded from Git. The project uses only Google AI Studio.

## Prompt interface

Start the local UI:

```powershell
uv run python -m deck_agent.cli ui
```

Open `http://127.0.0.1:8765` and enter a presentation brief. Click **Use example** to fill in a sample brief, then edit it as needed. Click **Generate both & compare** to create a standalone-skill deck, a Deep Agent deck, and a Markdown report in `output/`. The report compares file structure and clearly states that it does not replace a visual or human writing-quality review. The server binds to localhost only and reads the key from `.env`.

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
```

The Deep Agent points `skills` at `.claude/skills`, so there is one maintained copy of each skill. See `reports/benchmark.md` for the observed comparison and `reports/quality-rubric.md` for the review criteria.
