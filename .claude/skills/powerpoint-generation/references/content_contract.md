# Deck specification contract

The renderer accepts one UTF-8 JSON object with this shape:

```json
{
  "title": "Decision-focused deck title",
  "subtitle": "Short context for the audience",
  "audience": "Decision makers",
  "date": "",
  "source_note": "Source: User-provided brief; no external data.",
  "slides": [
    {
      "title": "Evidence-backed action title",
      "layout": "metrics",
      "takeaway": "What the evidence means",
      "metrics": [
        { "label": "Annual savings", "value": "$2.0M", "context": "Illustrative model" }
      ],
      "speaker_notes": "Calculation and source details for the presenter."
    }
  ]
}
```

Required deck fields: `title`, `subtitle`, and `slides`. The renderer always creates a cover. Provide 1–12 content slides. Leave `date` blank unless the user supplied a date. Never invent citation names or numeric assumptions. Supported layouts are:

- `metrics`: `metrics` array of 1–4 `{label, value, context?}` objects.
- `chart`: `chart` object with `title`, `categories`, and `series` (each series has `name` and numeric `values`). Optional fields: `value_prefix`, `value_suffix`, `max_value`; use the `bar` chart type for comparisons. Optional slide fields `chart_callout_value` and `chart_callout_label` add a quantified takeaway when the data supports it.
- `table`: `table` object with `columns` and `rows`; every row must have one cell per column.
- `columns`: `items` array of 2–4 `{title, body, tag?}` objects.
- `timeline`: `items` array of 2–4 `{period, title, body}` objects.
- `insight`: `bullets` array of 2–5 short strings.

Every content slide needs a `title`. `takeaway`, `source_note`, `speaker_notes`, and chart callout fields are optional. Use strings for visible values and never rely on a JSON number to communicate units. Calculate callouts only from supported data. Do not put citations only in speaker notes when the audience needs them to interpret a visible claim.
