"""
SpatialKit Data Contract
========================
1. BuildingExtraction — LLM output: ordered exterior edges + openings (no math).
2. Building — Python-resolved walls + optional bbox for reporting.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ── LLM output schema ────────────────────────────────────────────────────────


class PerimeterEdge(BaseModel):
    """
    One straight segment of the OUTERMOST building outline (footprint), in
    plan view.  Edges must be listed in order walking around the building
    (clockwise or counter-clockwise) without gaps — one full closed loop.
    """

    length_mm: float = Field(..., gt=0, description="Segment length as printed on plan (mm)")
    outward: Literal["N", "E", "S", "W"] = Field(
        ...,
        description=(
            "Compass direction this façade faces outward (into the yard). "
            "N = north-facing wall, etc."
        ),
    )


class ExtractedOpening(BaseModel):
    """A single window or door on an exterior wall."""

    code: str = Field(
        ...,
        description="Finnish code as printed, e.g. 'O 9x16', 'UO 10x21'",
    )
    width_mm: float = Field(..., gt=0)
    height_mm: float = Field(..., gt=0)
    type: Literal["window", "door"] = Field(...)
    segment_index: int = Field(
        0,
        ge=0,
        description=(
            "0-based index into `exterior_edges` for the wall this opening sits on. "
            "Use legacy `wall_side` (N/E/S/W) only if you cannot map to an edge index."
        ),
    )
    wall_side: str = Field(
        "",
        description="Deprecated hint: N, E, S, W — used when segment_index unknown.",
    )


class BuildingExtraction(BaseModel):
    """
    Raw extraction.  For complex buildings, `exterior_edges` is the full
    outer perimeter as a closed polygon (rectilinear).  Sum of edge lengths
    = true perimeter; no bounding-box shortcut.
    """

    exterior_edges: list[PerimeterEdge] = Field(
        ...,
        min_length=3,
        description=(
            "Ordered list of outer footprint edges.  Simple rectangle = 4 edges; "
            "L-shape = 6+ edges.  Each length read from the plan; outward = façade direction."
        ),
    )
    eave_height_mm: float = Field(
        ...,
        gt=0,
        description="±0.000 to räystäs (eave), mm — from section, not ceiling.",
    )
    openings: list[ExtractedOpening] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    confidence_notes: list[str] = Field(default_factory=list)


# ── Computed schema (Python-side) ─────────────────────────────────────────────


class Opening(BaseModel):
    width_mm: float = Field(..., gt=0)
    height_mm: float = Field(..., gt=0)
    type: Literal["window", "door"]
    sill_height_mm: float = Field(0.0, ge=0)

    @property
    def area_mm2(self) -> float:
        return self.width_mm * self.height_mm

    @property
    def area_m2(self) -> float:
        return self.area_mm2 / 1_000_000


class ExteriorWall(BaseModel):
    id: str
    orientation: str
    length_mm: float = Field(..., gt=0)
    height_mm: float = Field(..., gt=0)
    openings: list[Opening] = Field(default_factory=list)

    @property
    def gross_area_mm2(self) -> float:
        return self.length_mm * self.height_mm

    @property
    def openings_area_mm2(self) -> float:
        return sum(o.area_mm2 for o in self.openings)

    @property
    def net_area_mm2(self) -> float:
        return self.gross_area_mm2 - self.openings_area_mm2


class Building(BaseModel):
    id: str = "building-1"
    walls: list[ExteriorWall] = Field(default_factory=list)
    length_mm: float = 0.0
    width_mm: float = 0.0
    eave_height_mm: float = 0.0
    assumptions: list[str] = Field(default_factory=list)
    confidence_notes: list[str] = Field(default_factory=list)
