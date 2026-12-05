"""Validate a deck specification and render an editable PPTX with Python."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

from .models import DeckSpec

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FONT = "Arial"
COLORS = {
    "navy": "173448",
    "deep": "102635",
    "ink": "1D2C35",
    "muted": "5D6F78",
    "teal": "33A68B",
    "mint": "B9E4D7",
    "gold": "E4AD53",
    "paper": "F7F9F8",
    "white": "FFFFFF",
    "line": "D8E2E3",
}


def project_path(path: str | Path, root: Path = PROJECT_ROOT) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve()


def _color(hex_value: str) -> RGBColor:
    value = COLORS.get(hex_value, hex_value).removeprefix("#")
    return RGBColor.from_string(value.upper())


def _text(
    slide: Any,
    text: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    color: str = "ink",
    size: float = 12,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
) -> Any:
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    frame.margin_left = frame.margin_right = 0
    frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = valign
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.space_after = Pt(0)
    run = paragraph.add_run()
    run.text = str(text or "")
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = _color(COLORS.get(color, color))
    return shape


def _shape(
    slide: Any,
    kind: MSO_SHAPE,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str | None = None,
    line: str | None = None,
    line_width: float = 1,
) -> Any:
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = _color(COLORS.get(fill, fill))
    else:
        shape.fill.background()
    if line:
        shape.line.color.rgb = _color(COLORS.get(line, line))
        shape.line.width = Pt(line_width)
    else:
        shape.line.fill.background()
    return shape


def _line(slide: Any, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 1) -> None:
    shape = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    shape.line.color.rgb = _color(COLORS.get(color, color))
    shape.line.width = Pt(width)


def _notes(slide: Any, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def _cover(prs: Presentation, spec: DeckSpec) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = _color("deep")
    _text(slide, "FIELD NOTE  /  DECISION BRIEF", 0.72, 0.68, 5.5, 0.3,
          color="mint", size=11, bold=True)
    _text(slide, spec.title, 0.72, 1.55, 6.9, 1.72,
          color="white", size=35, bold=True, valign=MSO_ANCHOR.MIDDLE)
    _text(slide, spec.subtitle, 0.76, 3.48, 6.25, 0.8,
          color="DCE7E6", size=17)
    _line(slide, 0.76, 4.7, 1.76, 4.7, "gold", 2.3)
    _text(slide, f"{spec.audience or 'Prepared for decision makers'}  /  {spec.date or ''}",
          0.76, 4.92, 6.2, 0.3, color="DCE7E6", size=11)
    _shape(slide, MSO_SHAPE.OVAL, 10.2, 0.88, 1.05, 1.05, fill="gold")
    _line(slide, 8.5, 2.35, 12.0, 2.35, "63808A", 1.1)
    _shape(slide, MSO_SHAPE.RECTANGLE, 8.2, 2.85, 3.55, 2.12,
           fill="234B5A", line="77BDA9", line_width=1.1)
    for i in range(1, 4):
        x = 8.2 + i * 0.71
        _line(slide, x, 2.86, x, 4.96, "6A9F97", 0.75)
    for i in range(1, 3):
        y = 2.85 + i * 0.7
        _line(slide, 8.21, y, 11.74, y, "6A9F97", 0.75)
    _shape(slide, MSO_SHAPE.RECTANGLE, 11.65, 4.12, 0.92, 1.65,
           fill="DCEAE5", line="mint", line_width=1.1)
    _shape(slide, MSO_SHAPE.RECTANGLE, 11.96, 3.94, 0.3, 0.18, fill="DCEAE5")
    _shape(slide, MSO_SHAPE.RECTANGLE, 11.88, 4.58, 0.46, 0.78, fill="teal")
    _text(slide, spec.source_note or "Source: User-provided brief; no external data.",
          0.76, 6.95, 8.8, 0.24, color="B9C9CA", size=9)
    _notes(slide, spec.speaker_notes or "Cover. See the project brief and source note for context.")


def _header(slide: Any, spec: DeckSpec, item: Any) -> None:
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = _color("paper")
    _text(slide, item.title, 0.68, 0.76, 12.0, 0.58, color="navy", size=27,
          bold=True, valign=MSO_ANCHOR.MIDDLE)
    if item.takeaway:
        _text(slide, item.takeaway, 0.7, 1.48, 11.85, 0.45, color="muted", size=14.5)
    _line(slide, 0.7, 2.08, 12.62, 2.08, "line", 0.8)
    kicker = item.kicker or spec.section_label or "INVESTMENT CASE"
    _text(slide, kicker, 0.68, 0.31, 5.0, 0.34, color="teal", size=9.5, bold=True)


def _chrome(slide: Any, spec: DeckSpec, item: Any, index: int) -> None:
    source = item.source_note or spec.source_note or "Source: User-provided brief; no external data."
    _text(slide, source, 0.7, 6.95, 11.5, 0.3, color="muted", size=9.5)
    _text(slide, f"{index + 1:02d}", 12.15, 6.95, 0.48, 0.28,
          color="muted", size=9, align=PP_ALIGN.RIGHT)
    _notes(slide, f"Source: {source}\n\n{item.speaker_notes}" if item.speaker_notes else f"Source: {source}")


def _metrics(slide: Any, item: Any) -> None:
    metrics = item.metrics
    gap, left, top = 0.28, 0.82, 2.65
    width = (11.72 - gap * (len(metrics) - 1)) / len(metrics)
    for i, metric in enumerate(metrics):
        x = left + i * (width + gap)
        if i:
            _line(slide, x - gap / 2, top - 0.13, x - gap / 2, top + 2.57, "line", 1)
        _text(slide, metric.value, x, top, width - 0.1, 0.88,
              color="teal", size=34, bold=True)
        _text(slide, metric.label, x, top + 1.07, width - 0.1, 0.48,
              color="navy", size=16, bold=True)
        _text(slide, metric.context, x, top + 1.68, width - 0.1, 0.68,
              color="muted", size=11.5)


def _chart(slide: Any, item: Any) -> None:
    chart_data = CategoryChartData()
    chart_data.categories = item.chart.categories
    for series in item.chart.series:
        chart_data.add_series(series.name, series.values)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.82), Inches(2.52), Inches(7.35), Inches(3.85), chart_data
    ).chart
    chart.has_legend = len(item.chart.series) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.value_axis.minimum_scale = 0
    if item.chart.max_value:
        chart.value_axis.maximum_scale = item.chart.max_value
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.major_gridlines.format.line.color.rgb = _color("line")
    chart.value_axis.major_tick_mark = XL_TICK_MARK.NONE
    chart.category_axis.major_tick_mark = XL_TICK_MARK.NONE
    chart.value_axis.tick_labels.font.name = FONT
    chart.value_axis.tick_labels.font.size = Pt(10)
    chart.category_axis.tick_labels.font.name = FONT
    chart.category_axis.tick_labels.font.size = Pt(12)
    chart.category_axis.tick_labels.font.color.rgb = _color("ink")
    chart.value_axis.tick_labels.font.color.rgb = _color("muted")
    series_colors = ("teal", "gold", "navy", "86BDB0")
    for series, color in zip(chart.series, series_colors, strict=False):
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = _color(color)
    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    plot.data_labels.font.name = FONT
    plot.data_labels.font.size = Pt(9)
    plot.data_labels.font.color.rgb = _color("navy")
    number_format = f'"{item.chart.value_prefix}"0.00"{item.chart.value_suffix}"'
    plot.data_labels.number_format = number_format
    _text(slide, item.chart.title, 0.88, 2.24, 7.1, 0.32, color="muted", size=11, bold=True)
    if item.chart_callout_value or item.chart_callout_label or item.chart_callout:
        _text(slide, item.chart_callout_value, 9.0, 2.88, 2.75, 0.86,
              color="teal", size=36, bold=True, align=PP_ALIGN.CENTER)
        _text(slide, item.chart_callout_label, 8.82, 3.82, 3.15, 0.52,
              color="navy", size=15, bold=True, align=PP_ALIGN.CENTER)
        _text(slide, item.chart_callout, 8.87, 4.5, 3.05, 1.1,
              color="muted", size=12, align=PP_ALIGN.CENTER)


def _table(slide: Any, item: Any) -> None:
    table_data = item.table
    rows = len(table_data.rows) + 1
    columns = len(table_data.columns)
    table = slide.shapes.add_table(
        rows, columns, Inches(0.82), Inches(2.25), Inches(11.72), Inches(3.75)
    ).table
    for c, header in enumerate(table_data.columns):
        cell = table.cell(0, c)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = _color("navy")
    for r, row in enumerate(table_data.rows, start=1):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = _color("white" if r % 2 else "F0F4F2")
    for r in range(rows):
        for c in range(columns):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.16)
            cell.margin_right = Inches(0.16)
            cell.margin_top = cell.margin_bottom = Inches(0.08)
            for paragraph in cell.text_frame.paragraphs:
                paragraph.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT
                for run in paragraph.runs:
                    run.font.name = FONT
                    run.font.size = Pt(12)
                    run.font.bold = r == 0 or c == 0 or r == rows - 1
                    run.font.color.rgb = _color("white" if r == 0 else "ink")
    if item.table_note:
        _text(slide, item.table_note, 0.84, 6.28, 11.6, 0.42, color="muted", size=11)


def _columns(slide: Any, item: Any) -> None:
    items = item.items
    gap, left = 0.34, 0.82
    width = (11.72 - gap * (len(items) - 1)) / len(items)
    for i, entry in enumerate(items):
        x = left + i * (width + gap)
        _line(slide, x, 2.55, x + 0.56, 2.55, "gold" if i == 1 else "teal", 2.8)
        if entry.tag:
            _text(slide, entry.tag, x, 2.76, width - 0.08, 0.24, color="teal", size=9, bold=True)
        _text(slide, entry.title, x, 3.05, width - 0.12, 0.7, color="navy", size=18, bold=True)
        _text(slide, entry.body, x, 3.92, width - 0.15, 1.55, color="muted", size=13)


def _timeline(slide: Any, item: Any) -> None:
    items = item.items
    gap, left, center_y = 0.34, 0.82, 3.1
    width = (11.72 - gap * (len(items) - 1)) / len(items)
    _line(slide, left + 0.1, center_y, left + 11.3, center_y, "line", 2)
    for i, entry in enumerate(items):
        x = left + i * (width + gap)
        _shape(slide, MSO_SHAPE.OVAL, x + 0.12, center_y - 0.13, 0.26, 0.26,
               fill="gold" if i == len(items) - 1 else "teal")
        _text(slide, entry.period, x, 2.38, width - 0.08, 0.32, color="teal", size=10, bold=True)
        _text(slide, entry.title, x, 3.62, width - 0.12, 0.62, color="navy", size=17, bold=True)
        _text(slide, entry.body, x, 4.38, width - 0.16, 1.05, color="muted", size=12.5)


def _insight(slide: Any, item: Any) -> None:
    for i, bullet in enumerate(item.bullets):
        y = 2.35 + i * 0.82
        _shape(slide, MSO_SHAPE.OVAL, 1.0, y + 0.09, 0.2, 0.2,
               fill="gold" if i == 0 else "teal")
        _text(slide, bullet, 1.38, y, 10.8, 0.52, color="ink", size=18,
              valign=MSO_ANCHOR.MIDDLE)


def render_spec(
    spec: dict[str, Any],
    output_path: str | Path,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Render a validated DeckSpec directly to an editable PPTX using python-pptx."""
    validated = DeckSpec.model_validate(spec)
    root = project_root.resolve()
    output_dir = (root / "output").resolve()
    target = project_path(output_path, root)
    if not target.is_relative_to(output_dir):
        raise ValueError("Generated PowerPoint files must be saved under the project output/ directory.")
    if target.suffix.lower() != ".pptx":
        raise ValueError("Output filename must end in .pptx.")

    build_dir = root / ".build" / "specs"
    build_dir.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    spec_file = build_dir / f"{target.stem}.json"
    spec_file.write_text(
        json.dumps(validated.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    prs.core_properties.author = "Deep Agent PowerPoint Studio"
    prs.core_properties.subject = "Presentation generated from a shared skill"
    prs.core_properties.title = validated.title
    _cover(prs, validated)
    for index, item in enumerate(validated.slides):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        _header(slide, validated, item)
        if item.layout == "metrics":
            _metrics(slide, item)
        elif item.layout == "chart":
            _chart(slide, item)
        elif item.layout == "table":
            _table(slide, item)
        elif item.layout == "columns":
            _columns(slide, item)
        elif item.layout == "timeline":
            _timeline(slide, item)
        elif item.layout == "insight":
            _insight(slide, item)
        _chrome(slide, validated, item, index)

    prs.save(target)
    if not target.is_file() or target.stat().st_size < 4096:
        raise RuntimeError("Python PowerPoint renderer did not produce a non-empty PPTX file.")
    return {
        "path": target.relative_to(root).as_posix(),
        "bytes": target.stat().st_size,
        "slides": len(validated.slides) + 1,
        "renderer_output": "Rendered directly with python-pptx.",
    }
