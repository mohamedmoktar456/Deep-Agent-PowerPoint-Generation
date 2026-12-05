# Deep Agent PowerPoint Studio

A reproducible comparison of a fixed-tool Standalone LangChain agent and a LangChain Deep Agent harness that create editable PowerPoint decks from the same brief.

## What is included

- A shared skill tree in `.claude/skills/`. Claude Code and the Deep Agent skills middleware read the maintained files directly; no Python specialist registry or staging copy is used.
- `powerpoint-generation`, the main skill, with a structured content contract, a reusable JavaScript renderer, and a checklist for a final visual review.
- `source-research` and `visual-review` companion skills for traceable claims and slide-by-slide quality checks.
- The current additional specialist skills are `decision-deck-architect`, `evidence-auditor`, and `visual-storyteller`. The Deep Agent discovers skill folders from `.claude/skills`, chooses one to three based on the brief, reads the full instructions, and reports its choices and reasons. Add another `SKILL.md` folder there to make a new skill available; no Python registry change is needed.
- A Standalone LangChain agent with a fixed, manually supplied renderer and structural-review toolset.
- A self-hosted Deep Agent that receives no custom PowerPoint tools. It uses the harness filesystem, progressive skill loading, task planning, and subagent tools; the host application renders and structurally inspects the DeckSpec it writes.
- A local browser interface that runs the user's brief through both paths and saves the two generated PowerPoint decks to `output/`.
- A sample brief and DeckSpec for trying the renderer or the live agent.

## Comparison design

The live prompt UI sends the same user brief to both paths. The Standalone path gets the shared PowerPoint skill and its fixed renderer/review tools. The Deep Agent reuses that skill, emphasizes original visual storytelling, selects additional specialist skills for the brief, and uses tools supplied by the Deep Agents harness. After generation, the interface summarizes the saved deck paths, actual tool calls, skills read by the Deep Agent, and its selection explanation.

The Deep Agent's virtual filesystem is rooted in the project and has write permission only for its run-specific DeckSpec file; reads of `.env` are denied. The host application then runs the shared renderer and structural review. No shell-execution backend or additional sandbox API key is configured.

The skill files and scripts were drafted and refined in this Codex agentic coding session. Claude Code is installed on the machine but was logged out during this build; the project uses its standard `.claude/skills/` location so Claude Code can use the same maintained skill tree after sign-in.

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

Open `http://127.0.0.1:8765` and enter a presentation brief. Click **Use example** to fill in a sample brief, then edit it as needed. The Standalone path stays on the fixed shared-skill baseline. Before drafting, the Deep Agent autonomously selects the most relevant additional specialist skills from the brief, using its decision, evidence, and visual-storytelling skill catalog. It does not ask the user to choose. Click **Generate both & compare** to generate one deck through each path. The interface shows both saved PowerPoint paths, slide counts, tools used, and the Deep Agent's selected skills and reason. Only the two `.pptx` files are saved for each run. The server binds to localhost only and reads the key from `.env`.

If you need to replace the key, create one in [Google AI Studio](https://aistudio.google.com/apikey) and update the `GOOGLE_API_KEY` value in `.env`. A key is required for live generation and comparison.

## Build a sample deck

```powershell
uv run python -m deck_agent.cli build --spec samples/example/deck.json --output output/sample.pptx
```

This command renders the included sample DeckSpec. Use the local prompt interface to compare the two live agent paths on a brief of your choice.

For a live model run after setting `.env`:

```powershell
uv run python -m deck_agent.cli run --prompt "Create a board-ready deck from samples/example/brief.md" --output output/live_agent.pptx
```

For the standalone Claude Code path, open this repository with Claude Code and invoke `/powerpoint-generation` with the brief. The project skill uses the Python validation wrapper and the same JavaScript renderer.

The agent loads skill instructions on demand and writes generated files only under `output/`.

## Interactive project maps

Open `project_maps.html` in a browser for the self-contained interactive diagrams. Search function names, skills, tools, and workflow steps; hover for details; use the zoom controls or drag to pan. The three standalone SVG files are available beside the HTML page. Regenerate all four artifacts with:

```powershell
uv run python scripts/generate_project_maps.py
```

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

The `.claude/skills/` files are the single maintained copies. The Deep Agent skills middleware reads this directory directly and discovers each child `SKILL.md`. Each live comparison saves only the two generated `.pptx` files in `output/`; the interface shows the run summary. See `reports/quality-rubric.md` for the presentation review criteria.
