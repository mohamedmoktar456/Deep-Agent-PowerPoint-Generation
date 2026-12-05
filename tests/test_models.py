import json

import pytest
from pydantic import ValidationError

from deck_agent.models import DeckSpec, parse_deck_spec_json
from deck_agent.renderer import PROJECT_ROOT


def benchmark_spec() -> dict:
    path = PROJECT_ROOT / "samples" / "benchmark" / "deck.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_benchmark_deck_matches_content_contract():
    spec = DeckSpec.model_validate(benchmark_spec())
    assert len(spec.slides) == 5
    assert spec.slides[1].layout == "chart"
    assert spec.slides[2].layout == "table"


def test_model_json_with_raw_line_break_and_control_character_is_sanitized():
    spec = benchmark_spec()
    spec["slides"][0]["speaker_notes"] = "First line\nSecond line"
    spec["source_note"] = "Evidence\x00 boundary"
    raw_json = json.dumps(spec, ensure_ascii=False)
    raw_json = raw_json.replace("First line\\nSecond line", "First line\nSecond line")

    parsed = parse_deck_spec_json(raw_json)

    assert parsed.slides[0].speaker_notes == "First line\nSecond line"
    assert parsed.source_note == "Evidence  boundary"


def test_chart_requires_matching_categories_and_values():
    spec = benchmark_spec()
    spec["slides"][1]["chart"]["series"][0]["values"] = [0.42]
    with pytest.raises(ValidationError, match="one value per category"):
        DeckSpec.model_validate(spec)


def test_table_requires_rectangular_rows():
    spec = benchmark_spec()
    spec["slides"][2]["table"]["rows"][0] = ["Fuel", "$0.27"]
    with pytest.raises(ValidationError, match="one cell per column"):
        DeckSpec.model_validate(spec)


def test_cost_components_reconcile_to_headline_values():
    spec = benchmark_spec()
    rows = spec["slides"][2]["table"]["rows"]
    diesel = sum(float(row[1].replace("$", "")) for row in rows[:-1])
    hybrid = sum(float(row[2].replace("$", "")) for row in rows[:-1])
    assert diesel == pytest.approx(0.42)
    assert hybrid == pytest.approx(0.28)


def test_output_path_must_stay_under_output_directory():
    from deck_agent.renderer import render_spec

    with pytest.raises(ValueError, match="under the project output"):
        render_spec(benchmark_spec(), "../outside.pptx", project_root=PROJECT_ROOT)
