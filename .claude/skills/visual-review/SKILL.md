---
name: visual-review
description: Review a generated PowerPoint for narrative clarity, visual hierarchy, readable text, source traceability, editability, and slide-level defects.
---

# Visual review

Review the final saved PPTX, not only the JSON or builder output.

1. Confirm slide count, order, audience, and decision against the brief.
2. Inspect every slide at presentation size. Check title fit, body readability, contrast, whitespace, alignment, page numbers, footers, and source notes.
3. For each chart, compare labels, units, scale, direction, and values against its data. For each table, check row/column labels, totals, and legibility.
4. Confirm the content remains editable where the brief calls for charts, tables, or diagrams. Check speaker notes contain the requested source or calculation details.
5. Fix any clipping, overlaps, unexplained abbreviations, unsupported claims, inconsistent styling, and omitted caveats. Rebuild and inspect the repaired deck.

The automated `review_presentation` tool checks package integrity, content, slide count, native chart/table presence, and basic bounds. It cannot prove that a slide reads well. Record visual judgments separately from automated results, and do not mark a visual check complete unless rendered slides were actually inspected.
