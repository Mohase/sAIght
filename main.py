"""
SpatialKit — Main Runner
=========================
1. Discover PDFs in inputs/.
2. LLM extraction → BuildingExtraction (ordered exterior edges + openings).
3. Python resolves → Building (one wall per edge).
4. Deterministic calculator → console estimate.
5. Renderer → house.scad (approximate 3D; metrics come from edge list).
"""

from __future__ import annotations #jdj

import argparse
import math
import sys
from pathlib import Path

from schema import Building, BuildingExtraction, ExteriorWall, Opening
from extractor import extract_spatial_data
from extraction_io import load_building_extraction
from calculator import ConstructionEstimator
from renderer import generate_3d_model

DEFAULT_INPUT_DIR = "inputs"
EXTRACTED_JSON = "outputs/extracted_building.json"
RESOLVED_JSON = "outputs/resolved_building.json"

# Turtle step per outward direction (must match renderer.py)
_TRAVEL: dict[str, tuple[float, float]] = {
    "E": (0.0, 1.0),
    "N": (-1.0, 0.0),
    "W": (0.0, -1.0),
    "S": (1.0, 0.0),
}


def discover_pdfs(folder: str) -> list[str]:
    p = Path(folder)
    if not p.is_dir():
        print(f"Input folder not found: {folder}", file=sys.stderr)
        sys.exit(1)
    pdfs = sorted(str(f) for f in p.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs in {folder}/", file=sys.stderr)
        sys.exit(1)
    return pdfs


def _footprint_bbox_mm(ext: BuildingExtraction) -> tuple[float, float]:
    """Axis-aligned bounding box size from edge turtle (mm)."""
    x = y = 0.0
    xs = [0.0]
    ys = [0.0]
    for edge in ext.exterior_edges:
        dx, dy = _TRAVEL.get(edge.outward, (1.0, 0.0))
        x += dx * edge.length_mm
        y += dy * edge.length_mm
        xs.append(x)
        ys.append(y)
    w = max(xs) - min(xs)
    h = max(ys) - min(ys)
    return w, h


def resolve_building(ext: BuildingExtraction) -> Building:
    """One ExteriorWall per perimeter edge; openings mapped by segment_index."""
    h_mm = ext.eave_height_mm
    n = len(ext.exterior_edges)
    if n == 0:
        raise ValueError("exterior_edges is empty")

    openings_by_seg: dict[int, list[Opening]] = {i: [] for i in range(n)}
    for o in ext.openings:
        idx = min(max(0, int(o.segment_index)), n - 1)
        openings_by_seg[idx].append(
            Opening(
                width_mm=o.width_mm,
                height_mm=o.height_mm,
                type=o.type,
            )
        )

    walls: list[ExteriorWall] = []
    for i, edge in enumerate(ext.exterior_edges):
        walls.append(
            ExteriorWall(
                id=f"edge-{i}",
                orientation=edge.outward,
                length_mm=edge.length_mm,
                height_mm=h_mm,
                openings=openings_by_seg[i],
            )
        )

    bbox_w, bbox_h = _footprint_bbox_mm(ext)
    p_mm = sum(e.length_mm for e in ext.exterior_edges)

    print(f"    Exterior edges: {n}  (true perimeter = {p_mm:.0f} mm = {p_mm/1000:.3f} m)")
    print(f"    Footprint AABB:   {bbox_w:.0f} × {bbox_h:.0f} mm (for reference only)")
    print(f"    Eave height:      {h_mm:.0f} mm")

    # Closure check (same turtle as renderer)
    x = y = 0.0
    for edge in ext.exterior_edges:
        dx, dy = _TRAVEL.get(edge.outward, (1.0, 0.0))
        x += dx * edge.length_mm
        y += dy * edge.length_mm
    err = math.hypot(x, y)
    if err > 5.0:  # mm tolerance
        print(
            f"    ⚠  Perimeter walk does not close (Δ ≈ {err:.1f} mm). "
            "Check edge order / outward directions in extraction.",
            file=sys.stderr,
        )

    return Building(
        id="building-1",
        walls=walls,
        length_mm=max(bbox_w, bbox_h),
        width_mm=min(bbox_w, bbox_h),
        eave_height_mm=h_mm,
        assumptions=ext.assumptions,
        confidence_notes=ext.confidence_notes,
    )


def main(input_dir: str = DEFAULT_INPUT_DIR, from_json: str | None = None) -> None:
    Path("outputs").mkdir(exist_ok=True)

    if from_json:
        jp = Path(from_json)
        if not jp.is_file():
            print(f"File not found: {from_json}", file=sys.stderr)
            sys.exit(1)
        print(f"\n📂  Loading extraction from {jp} (no API call)")
        extraction = load_building_extraction(jp)
    else:
        pdfs = discover_pdfs(input_dir)
        print(f"\n📄  Found {len(pdfs)} PDF(s):")
        for p in pdfs:
            print(f"    • {p}")

        print("\n🔍  Sending drawings to Claude for extraction …")
        try:
            extraction = extract_spatial_data(pdfs)
        except Exception as e:
            err = str(e).lower()
            if "credit balance is too low" in err or "billing" in err:
                print(
                    "\n❌  Anthropic API: account has no usable credits.\n"
                    "    Add credits at https://console.anthropic.com/settings/plans\n"
                    f"    Or run offline:\n"
                    f"        python main.py --from-json {EXTRACTED_JSON}\n",
                    file=sys.stderr,
                )
            raise

        with open(EXTRACTED_JSON, "w", encoding="utf-8") as f:
            f.write(extraction.model_dump_json(indent=2))
        print(f"    ✔  Raw extraction saved to {EXTRACTED_JSON}")

    print("\n🧠  Resolving geometry (Python brain) …")
    building: Building = resolve_building(extraction)

    with open(RESOLVED_JSON, "w", encoding="utf-8") as f:
        f.write(building.model_dump_json(indent=2))

    if extraction.assumptions:
        print("\n📝  Assumptions:")
        for a in extraction.assumptions:
            print(f"    – {a}")

    print("\n🧮  Running deterministic calculations …")
    estimator = ConstructionEstimator(building)
    result = estimator.run()
    print()
    print(result.summary())

    TARGET_PERIMETER = 59.43
    TARGET_AREA = 238.53
    TARGET_CLADDING = 1509
    print(f"\n📊  Target comparison (easy house benchmark):")
    print(f"    Perimeter:  {result.perimeter_m:.2f} m   (target {TARGET_PERIMETER} m,  Δ {result.perimeter_m - TARGET_PERIMETER:+.2f})")
    print(f"    Wall area:  {result.gross_wall_area_m2:.2f} m²  (target {TARGET_AREA} m², Δ {result.gross_wall_area_m2 - TARGET_AREA:+.2f})")
    print(f"    Cladding:   {result.cladding_linear_m:.0f} m    (target {TARGET_CLADDING} m,   Δ {result.cladding_linear_m - TARGET_CLADDING:+.0f})")

    print("\n🏗️   Generating 3D verification model …")
    scad_path = generate_3d_model(building)
    print(f"    ✔  OpenSCAD file written to {scad_path}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SpatialKit construction estimate pipeline")
    parser.add_argument(
        "input_dir",
        nargs="?",
        default=DEFAULT_INPUT_DIR,
        help=f"Folder containing PDF blueprints (default: {DEFAULT_INPUT_DIR})",
    )
    parser.add_argument(
        "--from-json",
        metavar="PATH",
        dest="from_json",
        help="Skip Claude API; load extraction JSON (legacy two-chain JSON is auto-migrated)",
    )
    args = parser.parse_args()
    main(input_dir=args.input_dir, from_json=args.from_json)
