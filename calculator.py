"""
SpatialKit Deterministic Math Engine
=====================================
Pure Python — zero LLM calls.  Takes a validated Building object and
computes every construction metric deterministically.

All internal arithmetic is in mm / mm².  Public results are in metres / m².

Cladding output is LINEAR METRES of board (not m²), matching the industry
standard for ordering horizontal cladding panels.
"""

from __future__ import annotations

from dataclasses import dataclass

from schema import Building

MM2_PER_M2 = 1_000_000.0
MM_PER_M = 1_000.0

# VAAKAULKOVERHOUSPANEELI 28×170: nominal 170 mm, effective coverage 158 mm
# (12 mm lost to tongue-and-groove overlap per board).
BOARD_COVERAGE_M = 0.158
BOARD_DESCRIPTION = "VAAKAULKOVERHOUSPANEELI, 28x170, tumma harmaa"


@dataclass
class EstimationResult:
    """Plain data object holding every calculated metric."""

    perimeter_mm: float
    perimeter_m: float
    gross_wall_area_mm2: float
    gross_wall_area_m2: float
    total_openings_area_mm2: float
    total_openings_area_m2: float
    net_wall_area_mm2: float
    net_wall_area_m2: float
    cladding_linear_m: float
    board_coverage_m: float
    board_description: str
    wall_count: int
    opening_count: int

    def summary(self) -> str:
        lines = [
            "╔═══════════════════════════════════════════════════════════╗",
            "║           SpatialKit — Construction Estimate              ║",
            "╠═══════════════════════════════════════════════════════════╣",
            f"║  Walls analysed          :  {self.wall_count:>6}                        ║",
            f"║  Openings detected       :  {self.opening_count:>6}                        ║",
            "╠═══════════════════════════════════════════════════════════╣",
            f"║  Perimeter               :  {self.perimeter_m:>10.2f} m                 ║",
            f"║  Gross wall area         :  {self.gross_wall_area_m2:>10.2f} m²                ║",
            f"║  Openings area           :  {self.total_openings_area_m2:>10.2f} m²                ║",
            f"║  Net wall area           :  {self.net_wall_area_m2:>10.2f} m²                ║",
            "╠═══════════════════════════════════════════════════════════╣",
            f"║  Cladding (no deductions):  {self.cladding_linear_m:>10.0f} linear m           ║",
            f"║  Board: {self.board_description:<49s}║",
            "╚═══════════════════════════════════════════════════════════╝",
        ]
        return "\n".join(lines)


class ConstructionEstimator:
    """Deterministic calculator — no LLM, no guessing."""

    def __init__(self, building: Building) -> None:
        self.building = building

    def calculate_perimeter(self) -> float:
        """Sum of all wall lengths (mm)."""
        return sum(w.length_mm for w in self.building.walls)

    def calculate_gross_wall_area(self) -> float:
        """Sum of length × height for every wall (mm²)."""
        return sum(w.gross_area_mm2 for w in self.building.walls)

    def calculate_total_openings_area(self) -> float:
        """Sum of all opening areas across all walls (mm²)."""
        return sum(w.openings_area_mm2 for w in self.building.walls)

    def calculate_net_wall_area(self) -> float:
        """Gross wall area minus openings (mm²)."""
        return self.calculate_gross_wall_area() - self.calculate_total_openings_area()

    def calculate_cladding_linear_m(self) -> float:
        """
        Cladding linear metres = gross wall area / board coverage width.
        Uses GROSS area (windows and doors NOT subtracted) per industry practice.
        """
        gross_m2 = self.calculate_gross_wall_area() / MM2_PER_M2
        return gross_m2 / BOARD_COVERAGE_M

    def run(self) -> EstimationResult:
        perimeter_mm = self.calculate_perimeter()
        gross_mm2 = self.calculate_gross_wall_area()
        openings_mm2 = self.calculate_total_openings_area()
        net_mm2 = self.calculate_net_wall_area()

        return EstimationResult(
            perimeter_mm=perimeter_mm,
            perimeter_m=perimeter_mm / MM_PER_M,
            gross_wall_area_mm2=gross_mm2,
            gross_wall_area_m2=gross_mm2 / MM2_PER_M2,
            total_openings_area_mm2=openings_mm2,
            total_openings_area_m2=openings_mm2 / MM2_PER_M2,
            net_wall_area_mm2=net_mm2,
            net_wall_area_m2=net_mm2 / MM2_PER_M2,
            cladding_linear_m=self.calculate_cladding_linear_m(),
            board_coverage_m=BOARD_COVERAGE_M,
            board_description=BOARD_DESCRIPTION,
            wall_count=len(self.building.walls),
            opening_count=sum(len(w.openings) for w in self.building.walls),
        )
