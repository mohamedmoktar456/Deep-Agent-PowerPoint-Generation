# Benchmark report

## Setup

Both paths used the same brief, validated JSON content, `.claude/skills` directory, and PptxGenJS renderer.
The standalone path invoked the renderer directly. The Deep Agent path loaded the shared skills and called the renderer and review tools in a real LangGraph agent loop with a deterministic offline model.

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
- Same skill source: yes. The Deep Agent points at the Claude Code project skill directory; the skill content is maintained once.
- Visual quality: reviewed slide by slide after rendering. Both artifacts use the same content and renderer, so this measures output parity, not relative model writing quality.

## What differs

| Area | Standalone skill workflow | Deep Agent workflow |
| --- | --- | --- |
| Setup | Agentic coding tool discovers project-local skills and runs the documented renderer command. | `create_deep_agent` adds LangGraph execution, filesystem context, planning, tool calling, and on-demand skill loading. |
| Skill implementation | `.claude/skills` contains the domain workflow, content contract, and shared renderer. | Reuses that exact `.claude/skills` source through the `skills` argument. |
| Output quality | Same editable slide theme and native evidence objects. | Same editable slide theme and native evidence objects. |
| Live model quality | Not measured in this offline benchmark. | Not measured in this offline benchmark. |

## Limitations

Not measured: deterministic tool-calling model used for an offline integration run.
The figures in the benchmark are synthetic. Structural validation and rendered inspection do not establish that a real project model is accurate or that a live model will follow the skill equally well.

## Outputs

- `output/standalone_skill.pptx`
- `output/deep_agent.pptx`
