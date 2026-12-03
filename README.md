# Deep Agent PowerPoint Studio

A reproducible comparison of a skill-driven coding agent and a LangChain Deep Agent that create editable PowerPoint decks from the same brief.

## What is included

- A shared set of project skills in `.claude/skills/`. Claude Code discovers these as project skills; the Deep Agent loads that same directory through LangChain's `skills` setting.
- `powerpoint-generation`, the main skill, with a structured content contract, a reusable JavaScript renderer, and a checklist for a final visual review.
- `source-research` and `visual-review` companion skills for traceable claims and slide-by-slide quality checks.
- A self-hosted LangChain Deep Agent that can invoke the renderer and inspect the resulting PPTX.
- A local browser interface for entering a brief, choosing Gemini/OpenAI/Anthropic, supplying a key, and downloading the generated deck.
- A six-slide benchmark brief and two real `.pptx` files built from the same content and renderer, one for each execution path.
- Offline integration tests for the Deep Agent graph, skills configuration, OOXML package, editable chart/table, and output review.

## Comparison design

The benchmark holds the brief, content payload, skill files, renderer, and visual rubric constant. That isolates how the agent is assembled and how the shared skill is loaded. The two sample decks should therefore have the same slide content and visual system. The comparison report records that parity and calls out architecture differences.

The skill files and scripts were drafted and refined in this Codex agentic coding session. Claude Code is installed on the machine but was logged out during this build; the project uses its standard `.claude/skills/` location so Claude Code can use the same maintained skill tree after sign-in.

This workspace had no logged-in Claude Code session or provider API key during the build. The local end-to-end comparison uses a deterministic tool-calling model in the Deep Agent integration test, so it tests real agent assembly, skill loading, tool execution, and PPTX generation without pretending to measure model reasoning. To compare live model output, configure a provider key and run the optional live command below.

The UI supports live provider API calls. Gemini is the default and uses `gemini-4-carbon`; you can get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). OpenAI and Anthropic providers are also available. The key is passed to the local server for one request, held in memory, and not written to `.env` or browser storage. A provider may charge for model usage.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer
- `uv` and `npm`
- An LLM provider key only for live model runs

## Install

```powershell
uv sync --extra dev
npm install
Copy-Item .env.example .env
```

Edit `.env` and set a model supported by LangChain plus its provider key. For example:

```dotenv
DEEP_AGENT_MODEL=google:gemini-4-carbon
GOOGLE_API_KEY=your-key
```

Use the model identifier and credentials for your chosen LangChain provider. `DEEP_AGENT_MODEL` accepts the documented `provider:model` format.

## Prompt interface

Start the local UI:

```powershell
uv run python -m deck_agent.cli ui
```

Open `http://127.0.0.1:8765`. Enter a presentation brief, select Gemini, OpenAI, or Anthropic, choose a model, and provide the matching API key. The server binds to localhost only. Keys are not saved; generated files are written to `output/`.

For Gemini, create a key in [Google AI Studio](https://aistudio.google.com/apikey), then paste it into the UI. No key is needed to run the offline benchmark and test suite, but live prompt generation requires a provider API key.

## Build and compare the benchmark

```powershell
uv run python -m deck_agent.cli build --spec samples/benchmark/deck.json --output output/standalone_skill.pptx
uv run python -m deck_agent.cli benchmark --spec samples/benchmark/deck.json
```

`benchmark` builds the standalone deck, invokes the configured Deep Agent graph with a deterministic fake model that calls the same rendering tool, validates both files, and writes `reports/benchmark.md`. This exercises the full local pipeline without a paid model call.

For a live model run after setting `.env`:

```powershell
uv run python -m deck_agent.cli run --model google:gemini-4-carbon --prompt "Create a board-ready deck from samples/benchmark/brief.md" --output output/live_agent.pptx
```

For the standalone Claude Code path, open this repository with Claude Code and invoke `/powerpoint-generation` with the brief. The project skill uses the Python validation wrapper and the same JavaScript renderer.

The agent loads skill instructions on demand and writes generated files only under `output/`.

## Run checks

```powershell
uv run pytest -q
npm test
```

The tests check real generated PowerPoint packages. They do not replace opening the deck in PowerPoint or visually reviewing every rendered slide. The benchmark report separates automated checks from the visual inspection. A live model API call remains untested until you provide or enter a provider key.

## Skill locations

```text
.claude/skills/
  powerpoint-generation/SKILL.md
  source-research/SKILL.md
  visual-review/SKILL.md
```

The Deep Agent points `skills` at `.claude/skills`, so there is one maintained copy of each skill. See `reports/benchmark.md` for the observed comparison and `reports/quality-rubric.md` for the review criteria.
