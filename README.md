<div align="center">

# Deep Agent PowerPoint Studio

**One brief. Two agent workflows. Two editable PowerPoint decks.**

The same prompt runs through a fixed-tool Standalone LangChain agent and a harness-native LangChain Deep Agent. Each path creates its own `.pptx`; there is no result scoring or comparison step.

[Run locally](#-run-locally) · [Explore the workflow](#-generation-workflow) · [Inspect the architecture](#-project-architecture) · [Skills](#-shared-skill-system) · [LangSmith traces](#-inspect-agent-runs)

[View the repository](https://github.com/mohamedmoktar456/Deep-Agent-PowerPoint-Generation) · [Open the interactive project maps](project_maps.html)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-Agents-1C3C3C?logo=langchain&logoColor=white)
![PowerPoint](https://img.shields.io/badge/Output-Editable%20PPTX-B7472A?logo=microsoftpowerpoint&logoColor=white)

</div>

---

## Contents

- [At a glance](#-at-a-glance)
- [Generation workflow](#-generation-workflow)
- [Project architecture](#-project-architecture)
- [Run locally](#-run-locally)
- [Shared skill system](#-shared-skill-system)
- [Inspect agent runs](#-inspect-agent-runs)
- [Project maps](#-project-maps)
- [Project structure](#-project-structure)
- [Configuration and privacy](#-configuration-and-privacy)
- [Stack](#-stack)

## ✨ At a glance

| | Standalone | Deep Agent |
|---|---|---|
| **Input** | Same user brief | Same user brief |
| **Core skill** | Shared PowerPoint generation skill | The same PowerPoint generation skill |
| **Tools** | Fixed renderer and review tools supplied by the app | Filesystem, planning, and task tools supplied by the Deep Agents harness |
| **Specialist guidance** | Fixed baseline skills | Reads the relevant specialist skills for the brief |
| **Output** | Its own editable `.pptx` | Its own editable `.pptx` |

Both paths use the same configured Gemini model. The app validates each deck separately and presents both file locations. It does not rank, score, or compare their content or quality.

## 🔀 Generation workflow

The diagram below is a vector image. [Open the full interactive workflow](dual_generation.svg).

<p align="center">
  <a href="dual_generation.svg">
    <img src="dual_generation.svg" alt="Workflow: the same prompt is routed to Standalone and Deep Agent, then each path saves and validates its own PowerPoint deck" width="100%">
  </a>
</p>

## 🏗️ Project architecture

This architecture map shows the application modules, agent paths, shared skills, and their connections. [Open the SVG at full size](project_architecture.svg) or [search and zoom in the interactive maps](project_maps.html).

<p align="center">
  <a href="project_architecture.svg">
    <img src="project_architecture.svg" alt="Project architecture map showing the UI, generation service, Standalone and Deep Agent paths, shared skills, renderer, and validation" width="100%">
  </a>
</p>

## 🚀 Run locally

### Requirements

- Python 3.11 or newer
- [`uv`](https://docs.astral.sh/uv/)
- A Google AI Studio API key for live generation

### Install and configure

From the repository root, run in PowerShell:

```powershell
uv sync
Copy-Item .env.example .env
```

Open `.env` and add your key:

```dotenv
GOOGLE_API_KEY=your-google-ai-studio-key
LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=deep-agent-powerpoint
```

### Start the app

```powershell
uv run python -m deck_agent.ui
```

Then open **[http://127.0.0.1:8765](http://127.0.0.1:8765)**, enter a presentation brief, and click **Generate both decks**. The page shows one result card per path. Files are saved under `output/`.

## 🧩 Shared skill system

The primary skill is [`powerpoint-generation`](.claude/skills/powerpoint-generation/SKILL.md). It defines the shared presentation workflow, content rules, renderer handoff, and design guidance.

- **Standalone** reads the shared skill files and passes their instructions to a regular LangChain agent alongside its fixed render/review tools.
- **Deep Agent** uses the project-local skill directory through Deep Agents skill middleware. It reads the required PowerPoint skill and chooses relevant specialist skills for the brief, while its tools come from the Deep Agents harness.
- Both paths use the same content contract and Python renderer; the Deep Agent writes a DeckSpec for the host app to render.

Companion and specialist skills live in [`.claude/skills/`](.claude/skills/):

- [`source-research`](.claude/skills/source-research/SKILL.md)
- [`visual-review`](.claude/skills/visual-review/SKILL.md)
- [`decision-deck-architect`](.claude/skills/decision-deck-architect/SKILL.md)
- [`evidence-auditor`](.claude/skills/evidence-auditor/SKILL.md)
- [`visual-storyteller`](.claude/skills/visual-storyteller/SKILL.md)

The skill directory is the maintained source used by the project; adding a new child `SKILL.md` makes another skill available to Deep Agent discovery.

## 🔎 Inspect agent runs

Optional LangSmith tracing exposes model calls, harness tool activity, and skill-file reads. To enable it, set `LANGSMITH_TRACING=true`, provide `LANGSMITH_API_KEY`, and choose a project name in `.env`, then restart the app. Open the matching project in [LangSmith](https://smith.langchain.com/) to inspect runs.

Tracing can include prompts, model inputs and outputs, and tool activity. Keep it disabled if you do not want run data sent to LangSmith.

## 🗺️ Project maps

Open [`project_maps.html`](project_maps.html) for the interactive vector maps. It includes architecture, execution workflow, and dual-generation views, with search, hover details, zoom, and pan controls.

Standalone diagrams: [Architecture](project_architecture.svg) · [Execution workflow](execution_workflow.svg) · [Dual generation](dual_generation.svg)

Regenerate the diagrams and analysis after code changes:

```powershell
uv run python scripts/generate_project_maps.py
```

## 📁 Project structure

```text
deck_agent/                 Agent setup, generation, model, renderer, UI service
.claude/skills/             Shared PowerPoint and specialist skills
ui/                         Local browser interface
samples/example/            Example brief and DeckSpec
scripts/                    Project-map generator
output/                     Generated PowerPoint decks (git-ignored)
project_maps.html           Searchable, zoomable vector maps
*_*.svg                     Standalone vector maps and workflow diagrams
```

## 🔐 Configuration and privacy

- The UI binds to localhost (`127.0.0.1`) only.
- The Google API key is loaded from the project `.env`; it is not submitted by the browser.
- `.env` is excluded from Git. Never commit API keys.
- Deep Agent filesystem permissions deny access to `.env` and restrict writes to its run-specific DeckSpec.
- LangSmith is optional; when enabled, run data is sent to the configured LangSmith project.

Create or manage a key in [Google AI Studio](https://aistudio.google.com/apikey). The app uses the configured Gemini model; model availability may change.

## 🛠️ Stack

[`LangChain`](https://python.langchain.com/) · [`Deep Agents`](https://docs.langchain.com/oss/python/deepagents/overview) · [`LangSmith`](https://docs.langchain.com/langsmith/home) · [`python-pptx`](https://python-pptx.readthedocs.io/) · [`Pydantic`](https://docs.pydantic.dev/) · [`uv`](https://docs.astral.sh/uv/)

---

<div align="center">

Built to make agent workflows visible: one brief in, two independently generated PowerPoint files out.

</div>
