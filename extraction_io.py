"""
Load BuildingExtraction from JSON — supports current `exterior_edges` format
and legacy `length_chain` / `width_chain` rectangle format.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from schema import (
    BuildingExtraction,
    ExtractedOpening,
    PerimeterEdge,
)


def _legacy_rect_edges(length_mm: float, width_mm: float) -> list[PerimeterEdge]:
    """Same winding as the old N–E–S–W four-wall model."""
    return [
        PerimeterEdge(length_mm=length_mm, outward="N"),
        PerimeterEdge(length_mm=width_mm, outward="E"),
        PerimeterEdge(length_mm=length_mm, outward="S"),
        PerimeterEdge(length_mm=width_mm, outward="W"),
    ]


def _opening_from_dict(o: dict[str, Any]) -> ExtractedOpening:
    """Normalize legacy keys → ExtractedOpening."""
    side = str(o.get("wall_side") or "").upper().strip()
    idx = int(o.get("segment_index", -1))
    if idx < 0 and side in ("N", "E", "S", "W"):
        idx = {"N": 0, "E": 1, "S": 2, "W": 3}[side]
    if idx < 0:
        idx = 0
    return ExtractedOpening(
        code=str(o.get("code", "")),
        width_mm=float(o["width_mm"]),
        height_mm=float(o["height_mm"]),
        type=o["type"],
        segment_index=idx,
        wall_side=side,
    )


def parse_building_extraction_dict(d: dict[str, Any]) -> BuildingExtraction:
    """Parse dict from JSON; migrate legacy rectangle schema if needed."""
    if d.get("exterior_edges"):
        return BuildingExtraction.model_validate(d)

    # Legacy: two orthogonal chains → rectangle perimeter
    lc = d.get("length_chain") or {}
    wc = d.get("width_chain") or {}
    segs_l = lc.get("segments_mm") or []
    segs_w = wc.get("segments_mm") or []
    if not segs_l or not segs_w:
        raise ValueError(
            "JSON must contain either 'exterior_edges' or legacy 'length_chain' + 'width_chain'."
        )
    length_mm = float(sum(float(x) for x in segs_l))
    width_mm = float(sum(float(x) for x in segs_w))
    edges = _legacy_rect_edges(length_mm, width_mm)

    openings_raw = d.get("openings") or []
    openings = [_opening_from_dict(dict(o)) for o in openings_raw]

    return BuildingExtraction(
        exterior_edges=edges,
        eave_height_mm=float(d["eave_height_mm"]),
        openings=openings,
        assumptions=list(d.get("assumptions") or []),
        confidence_notes=list(d.get("confidence_notes") or []),
    )


def load_building_extraction(path: str | Path) -> BuildingExtraction:
    p = Path(path)
    d = json.loads(p.read_text(encoding="utf-8"))
    return parse_building_extraction_dict(d)
