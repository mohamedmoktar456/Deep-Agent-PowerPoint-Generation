---
name: powerpoint-generation
description: Create or revise an editable PowerPoint from a brief. Use for slide outlines, narrative flow, source-backed claims, native charts and tables, PPTX generation, and deck repair.
metadata:
  include_tools: read_file write_file edit_file
---

# PowerPoint generation

Turn the brief into a concise, evidence-led presentation. Use the same workflow whether you are Claude Code or the LangChain Deep Agent.

## Workflow

1. Read the brief and any supplied files. Identify audience, purpose, decision, constraints, requested slide count, and source material.
2. Resolve factual claims from user material or traceable sources. Keep assumptions visibly labeled. If a missing fact would change the recommendation or chart, ask before presenting it as fact.
   - Never invent a presentation date, numeric target, milestone, benchmark, or source name. Leave the date blank unless the user supplied it.
   - Mark any added operational recommendation as `Proposed`; do not describe it as user-provided or sourced. Do not add numeric thresholds or dates unless the brief provides them or research supports them.
   - When the brief is the only source, use `Source: User-provided brief; no external data.` Do not create generic source names such as “planning assumptions” or “risk assessment.”
3. Write a one-sentence takeaway for the deck and an evidence-backed action title for each content slide. Use a cover for a new deck unless the brief asks to omit it or requests a one- or two-slide one-off.
4. Plan a varied sequence. Prefer editable text, PowerPoint shapes, tables, and charts. A chart needs units, period, labeled categories, and a source. Keep data and claims consistent.
5. Create a JSON deck specification that follows `references/content_contract.md`. Keep sources and assumptions in `source_note` and slide `speaker_notes`.
6. Complete the handoff supported by the current agent. If a fixed `render_presentation` tool is available, call it with the complete JSON object serialized as `deck_spec_json`. If a shell or `execute` tool is available, save the JSON and run:

   ```powershell
   uv run python -m deck_agent.cli build --spec <spec.json> --output <output.pptx>
   ```

   If the agent has harness filesystem tools but no shell or renderer tool, write the complete JSON to the specification path supplied in the task with `write_file`. The host application will render and validate it, then return any errors for repair.

7. Run the structural review tool if available. Read `../visual-review/SKILL.md`, render or open the final deck, and inspect every slide at presentation size. Repair clipping, crowded titles, overlaps, tiny labels, missing sources, weak contrast, and chart/data mismatches; regenerate and inspect again.
8. Report the final path and any material caveat. Do not claim that a deck was visually inspected unless you actually inspected rendered slides.

## Design rules

- Use a clear conclusion first, then evidence, implications, and action.
- Use a restrained palette, one font family, consistent title and footer positions, generous margins, and varied layouts that fit the content.
- Keep body copy short and concrete. Avoid unsupported precision, filler, vague labels, slogans, and repeated three-part phrasing.
- Use a native chart for a comparison or trend when the values support it. Use a native table when readers need exact values. Keep axis labels, units, source notes, and denominators clear.
- Use one source line on each content slide. Put fuller citations and calculation notes in speaker notes.
- Use the project's benchmark only as an example. It contains explicitly illustrative assumptions, not operational evidence.

## Shared renderer

The host application's Python renderer uses `python-pptx` to produce a cover plus one slide per content item, with editable PowerPoint shapes, text, tables, native charts, and speaker notes. The structured input contract is documented in `references/content_contract.md`. Do not invent extra fields and assume the renderer supports them.
