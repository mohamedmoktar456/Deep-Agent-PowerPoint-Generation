"""Pydantic contract shared by the Deep Agent tools and CLI."""

from __future__ import annotations

import json
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Metric(StrictModel):
    label: str = Field(min_length=1, max_length=80)
    value: str = Field(min_length=1, max_length=40)
    context: str = Field(default="", max_length=180)


class ChartSeries(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    values: list[float] = Field(min_length=1, max_length=20)


class ChartData(StrictModel):
    title: str = Field(min_length=1, max_length=100)
    categories: list[str] = Field(min_length=2, max_length=20)
    series: list[ChartSeries] = Field(min_length=1, max_length=4)
    value_prefix: str = Field(default="", max_length=8)
    value_suffix: str = Field(default="", max_length=12)
    max_value: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_series(self) -> ChartData:
        for series in self.series:
            if len(series.values) != len(self.categories):
                raise ValueError(f"Chart series '{series.name}' needs one value per category.")
            if not all(math.isfinite(value) for value in series.values):
                raise ValueError(f"Chart series '{series.name}' contains a non-finite value.")
        return self


class TableData(StrictModel):
    columns: list[str] = Field(min_length=2, max_length=6)
    rows: list[list[str]] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_rows(self) -> TableData:
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("Every table row must have one cell per column.")
        return self


class SlideItem(StrictModel):
    period: str = Field(default="", max_length=32)
    title: str = Field(min_length=1, max_length=130)
    body: str = Field(default="", max_length=380)
    tag: str = Field(default="", max_length=60)


class ContentSlide(StrictModel):
    title: str = Field(min_length=1, max_length=130)
    layout: Literal["metrics", "chart", "table", "columns", "timeline", "insight"]
    takeaway: str = Field(default="", max_length=240)
    kicker: str = Field(default="", max_length=60)
    source_note: str = Field(default="", max_length=220)
    speaker_notes: str = Field(default="", max_length=1600)
    metrics: list[Metric] = Field(default_factory=list, max_length=4)
    chart: ChartData | None = None
    chart_callout_value: str = Field(default="", max_length=40)
    chart_callout_label: str = Field(default="", max_length=100)
    chart_callout: str = Field(default="", max_length=260)
    table: TableData | None = None
    table_note: str = Field(default="", max_length=220)
    items: list[SlideItem] = Field(default_factory=list, max_length=4)
    bullets: list[str] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def validate_layout_content(self) -> ContentSlide:
        requirements = {
            "metrics": bool(self.metrics),
            "chart": self.chart is not None,
            "table": self.table is not None,
            "columns": 2 <= len(self.items) <= 4,
            "timeline": 2 <= len(self.items) <= 4,
            "insight": 2 <= len(self.bullets) <= 5,
        }
        if not requirements[self.layout]:
            raise ValueError(f"Layout '{self.layout}' does not have its required content.")
        if self.layout == "timeline" and any(not item.period for item in self.items):
            raise ValueError("Every timeline item needs a period.")
        return self


class DeckSpec(StrictModel):
    title: str = Field(min_length=1, max_length=120)
    subtitle: str = Field(min_length=1, max_length=180)
    audience: str = Field(default="Decision makers", max_length=100)
    date: str = Field(default="", max_length=50)
    section_label: str = Field(default="", max_length=80)
    source_note: str = Field(default="", max_length=220)
    speaker_notes: str = Field(default="", max_length=1600)
    slides: list[ContentSlide] = Field(min_length=1, max_length=12)


def _sanitize_json_text(value: Any) -> Any:
    if isinstance(value, str):
        return "".join(
            character
            if character in "\t\n\r"
            or (
                ord(character) >= 0x20
                and not 0xD800 <= ord(character) <= 0xDFFF
                and ord(character) not in {0xFFFE, 0xFFFF}
            )
            else " "
            for character in value
        )
    if isinstance(value, list):
        return [_sanitize_json_text(item) for item in value]
    if isinstance(value, dict):
        return {key: _sanitize_json_text(item) for key, item in value.items()}
    return value


def parse_deck_spec_json(raw_json: str) -> DeckSpec:
    """Parse model JSON while tolerating and safely removing literal text controls."""
    try:
        payload = json.loads(raw_json, strict=False)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"Invalid JSON deck specification: {exc}") from exc
    return DeckSpec.model_validate(_sanitize_json_text(payload))
