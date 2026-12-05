---
name: decision-deck-architect
description: Design an executive or stakeholder presentation around its audience, decision, evidence, options, recommendation, and approval request. Use for decision decks, strategy reviews, investment cases, and leadership updates.
---

# Decision Deck Architect

Use this specialist with `powerpoint-generation`. It improves the planning stage by making the presentation's decision logic explicit before the deck specification is written.

## Plan the decision story

1. Name the audience, the decision owner, the decision requested, the deadline if supplied, and the consequences of choosing or delaying. Do not invent missing dates or consequences.
2. Write one sentence that answers: “What should this audience decide, and why now?” If the brief does not support a recommendation, frame the deck as an options review and state what evidence is missing.
3. Build a compact claim map before outlining slides. For each proposed claim, record the supporting user input or source, its status (observed, calculated, target, forecast, assumption, or proposed), and any missing unit, period, or denominator.
4. Arrange the content in a decision sequence suited to the brief. A common sequence is context, evidence, options, recommendation, execution and risks, then the approval requested. Change the sequence when the audience or decision requires it.
5. Give every slide one job. Write its takeaway, evidence, and action title before choosing a layout. Use a chart or table only when the supplied evidence supports it.
6. Keep alternatives and trade-offs visible. Separate user-provided facts from generated recommendations, label assumptions, and do not turn a target into a forecast.
7. Follow `powerpoint-generation` and its content contract. Use `source-research` when external claims need verification and `visual-review` for the final slide-by-slide review.
8. After rendering, check that the opening, recommendation, risks, and approval request tell one consistent story. Revise and rerender when the structural or visual review finds a problem.

## Quality gate

- The recommendation is supported by the evidence shown in the deck.
- Each option is compared on the same measures when the brief provides them.
- Assumptions, proposed actions, and unknowns are labeled.
- No dates, benchmarks, statistics, citations, or savings are invented.
- The final slide makes the requested decision and next step explicit when the brief asks for approval.
