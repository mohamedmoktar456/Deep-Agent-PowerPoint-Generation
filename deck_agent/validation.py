"""Dependency-light OOXML and content checks for generated PowerPoint files."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
SLIDE_RE = re.compile(r"^ppt/slides/slide\d+\.xml$")


def inspect_pptx(path: str | Path, expected_slides: int | None = None) -> dict[str, Any]:
    """Inspect ZIP integrity, XML, slide content, bounds, notes, charts, and tables."""
    target = Path(path)
    errors: list[str] = []
    warnings: list[str] = []
    if not target.is_file():
        return {
            "valid": False,
            "path": str(target),
            "errors": ["File does not exist."],
            "warnings": [],
        }

    try:
        with zipfile.ZipFile(target) as archive:
            bad_member = archive.testzip()
            if bad_member:
                errors.append(f"Corrupt ZIP member: {bad_member}")
            names = archive.namelist()
            slide_names = sorted(
                (name for name in names if SLIDE_RE.match(name)),
                key=lambda name: int(re.search(r"slide(\d+)", name).group(1)),
            )
            note_names = [
                name for name in names if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", name)
            ]
            chart_names = [
                name for name in names if re.fullmatch(r"ppt/charts/chart\d+\.xml", name)
            ]
            xml_names = [name for name in names if name.endswith((".xml", ".rels"))]

            for member in xml_names:
                try:
                    ET.fromstring(archive.read(member))
                except ET.ParseError as exc:
                    errors.append(f"Malformed XML in {member}: {exc}")

            if "[Content_Types].xml" not in names or "ppt/presentation.xml" not in names:
                errors.append("Required PowerPoint package parts are missing.")
            if expected_slides is not None and len(slide_names) != expected_slides:
                errors.append(f"Expected {expected_slides} slides, found {len(slide_names)}.")
            if not slide_names:
                errors.append("No slide XML parts were found.")

            presentation = (
                ET.fromstring(archive.read("ppt/presentation.xml"))
                if "ppt/presentation.xml" in names
                else None
            )
            slide_size = presentation.find(".//p:sldSz", NS) if presentation is not None else None
            width_emu = int(slide_size.attrib.get("cx", 0)) if slide_size is not None else 0
            height_emu = int(slide_size.attrib.get("cy", 0)) if slide_size is not None else 0
            chart_slide_count = 0
            table_slide_count = 0
            slide_text: list[list[str]] = []
            out_of_bounds: list[str] = []

            for number, member in enumerate(slide_names, start=1):
                root = ET.fromstring(archive.read(member))
                visible = [node.text or "" for node in root.findall(".//a:t", NS)]
                joined = " ".join(text.strip() for text in visible if text.strip())
                if not joined:
                    errors.append(f"Slide {number} has no visible text.")
                slide_text.append(visible)
                if root.find(".//c:chart", NS) is not None:
                    chart_slide_count += 1
                if root.find(".//a:tbl", NS) is not None:
                    table_slide_count += 1

                tree = root.find(".//p:spTree", NS)
                if tree is None:
                    continue
                for shape in list(tree):
                    tag = shape.tag.rsplit("}", 1)[-1]
                    if tag not in {"sp", "pic", "graphicFrame", "cxnSp"}:
                        continue
                    xfrm = shape.find(".//a:xfrm", NS)
                    if xfrm is None:
                        xfrm = shape.find(".//p:xfrm", NS)
                    if xfrm is None:
                        continue
                    offset = xfrm.find("a:off", NS)
                    if offset is None:
                        offset = xfrm.find("p:off", NS)
                    extent = xfrm.find("a:ext", NS)
                    if extent is None:
                        extent = xfrm.find("p:ext", NS)
                    if offset is None or extent is None:
                        continue
                    x = int(offset.attrib.get("x", 0))
                    y = int(offset.attrib.get("y", 0))
                    w = int(extent.attrib.get("cx", 0))
                    h = int(extent.attrib.get("cy", 0))
                    tolerance = 40000
                    if (
                        x < -tolerance
                        or y < -tolerance
                        or x + w > width_emu + tolerance
                        or y + h > height_emu + tolerance
                    ):
                        out_of_bounds.append(f"Slide {number}: {tag} at ({x}, {y}, {w}, {h})")

            if out_of_bounds:
                warnings.extend(f"Bounds check: {item}" for item in out_of_bounds)
            if not chart_names:
                warnings.append("No native chart was found in the deck.")
            if not note_names:
                warnings.append("No speaker notes parts were found.")
            if len(note_names) < max(0, len(slide_names) - 1):
                warnings.append("Some slides may not have speaker notes.")

            all_text = " ".join(text for slide in slide_text for text in slide).lower()
            if "source:" not in all_text and "illustrative" not in all_text:
                warnings.append("No visible source or assumption note was detected.")

            return {
                "valid": not errors,
                "path": str(target.resolve()),
                "bytes": target.stat().st_size,
                "slide_count": len(slide_names),
                "chart_part_count": len(chart_names),
                "chart_slide_count": chart_slide_count,
                "table_slide_count": table_slide_count,
                "notes_slide_count": len(note_names),
                "shape_bounds_warnings": len(out_of_bounds),
                "slide_size_emu": [width_emu, height_emu],
                "errors": errors,
                "warnings": warnings,
                "visual_review_required": True,
            }
    except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        return {"valid": False, "path": str(target), "errors": [str(exc)], "warnings": []}
