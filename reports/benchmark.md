# Benchmark report

## Setup

Both paths used the same brief, validated JSON content, shared skill baseline, and PptxGenJS renderer.

## Deep Agent skill selection

- `visual-storyteller` — Visual Storyteller: Plan visual storytelling for editable PowerPoint decks by assigning each slide one job, varying layouts, and choosing the clearest chart, table, diagram, or text treatment. Use for design-led, data-heavy, or audience-facing presentations.
- Agent rationale: It fits because the benchmark needs varied layouts and a clear visual sequence.
The Standalone path was a regular LangChain agent with fixed renderer/review tools. The Deep Agent used the Deep Agents harness filesystem, skill middleware, and a deterministic offline model; the host rendered and inspected its DeckSpec after the agent wrote it.

## Tools used

- Standalone fixed tools: `render_presentation`, `review_presentation`.
- Deep Agent harness tools: `read_file`, `write_file`.
- No custom PowerPoint tools were passed to the Deep Agent.

## Artifact checks

| Check | Standalone skill path | LangChain Deep Agent path |
| --- | ---: | ---: |
| Valid PPTX package | PASS | PASS |
| Slides | 6 | 6 |
| Native charts | 1 | 1 |
| Slides with native tables | 1 | 1 |
| Speaker notes parts | 6 | 6 |
| Bounds warnings | 0 | 0 |

## Result

- Same slide count: yes.
- Same chart and table structure: yes.
- Shared skill baseline: yes. The Deep Agent selects one or more additional specialists from the same maintained project skill tree.
- Visual quality: both decks share a content spec and renderer, so this measures integration parity, not relative model writing quality.

## What differs

| Area | Standalone skill workflow | Deep Agent workflow |
| --- | --- | --- |
| Setup | Agentic coding tool discovers project-local skills and runs the documented renderer command. | `create_deep_agent` adds LangGraph execution, filesystem context, planning, tool calling, and on-demand skill loading. |
| Skill implementation | `.claude/skills` contains the domain workflow, content contract, and shared renderer. | Reuses the shared skills and autonomously selects additional specialist skills from that tree. |
| Output quality | Same editable slide theme and native evidence objects. | Same editable slide theme and native evidence objects. |
| Live model quality | Not measured in this offline benchmark. | Not measured in this offline benchmark. |

## Limitations

Not measured: deterministic tool-calling model used for an offline integration run.
The figures in the benchmark are synthetic. Structural validation and rendered inspection do not establish that a real project model is accurate or that a live model will follow the skill equally well.

## Outputs

- `output/standalone_skill.pptx`
- `output/deep_agent.pptx`
