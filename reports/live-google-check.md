# Live Google AI Studio check

Date: 2026-12-05

## Setup

- Provider: Google AI Studio
- Model: `gemini-3.5-flash-lite`
- Credential: loaded from the ignored project `.env`; only `GOOGLE_API_KEY` was copied from the supplied environment file. No credential value is recorded here.

The first test against `gemini-3.8-flash` returned a temporary HTTP 503 for high demand. A short request to `gemini-3.5-flash-lite` succeeded, so that model is the configured default.

## Results

- A real `generateContent` request to Google AI Studio succeeded.
- A real LangChain Deep Agent CLI run created `output/live_google_verified.pptx`. Structural review passed with 6 slides, 6 notes pages, 1 native table, and 0 bounds warnings. The deck was rendered and each slide was visually inspected.
- A separate live request through the local UI completed the UI → Gemini → Deep Agent → PPTX generation path. The local status and generation endpoints returned HTTP 200, and the generated file passed PPTX package inspection. The temporary UI-generated file was removed after the check.
- After the UI stopped offering downloads, another live request returned a saved `output/` path with no `download_url`; the generated 7-slide file passed review, and the download route returned HTTP 404 as intended. The temporary file was removed.
- The user-driven comparison path was exercised live: one prompt produced two independent 7-slide decks, both passed structural review, and the comparison Markdown was generated. Temporary comparison files were removed after verification.
- The Python suite passed (14 tests), Ruff passed, and both JavaScript tests passed, including the example-prompt behavior check.
- The comparison UI now leaves skill choice to the Deep Agent. On a live donor-portal board brief, `gemini-3.5-flash-lite` selected `decision-deck-architect`, `evidence-auditor`, and `visual-storyteller` because the brief asked for a board decision, strict evidence handling, and varied layouts. It recorded its rationale in `output/comparison_e95f12f1d1.md`; both independently generated 7-slide decks passed structural review.
- Each comparison now also writes a dedicated `skills_comparison_<run-id>.md` file that lists the Standalone baseline, the Deep Agent shared skills, and its automatically selected specialists with the selection rationale. The live example is `output/skills_comparison_e95f12f1d1.md`.
- After the automatic specialist-selection change, all 21 Python tests, both JavaScript tests, Ruff, and the deterministic Deep Agent benchmark passed.

## Limits

This confirms the supplied key, Google model, automatic specialist selection, Deep Agent tool loop, renderer, and local UI work together. The UI saves decks to `output/` without a download control. It does not compare live Claude Code reasoning with live Deep Agent reasoning. The benchmark holds the content and renderer constant and tests output parity offline; it is not a live model quality comparison.

The sample deck uses a text and table format, so the validator reports that it contains no native chart. This is an informational warning, not a package or layout failure.
