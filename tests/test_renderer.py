import json

from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.validation import inspect_pptx


def test_renderer_builds_valid_editable_benchmark_deck():
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))
    target = PROJECT_ROOT / "output/test_renderer.pptx"
    try:
        result = render_spec(spec, target, project_root=PROJECT_ROOT)
        review = inspect_pptx(target, expected_slides=6)
        assert result["slides"] == 6
        assert review["valid"], review["errors"]
        assert review["chart_part_count"] == 1
        assert review["table_slide_count"] == 1
        assert review["notes_slide_count"] >= 5
        assert review["shape_bounds_warnings"] == 0, review["warnings"]
    finally:
        target.unlink(missing_ok=True)
