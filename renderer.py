"""
SpatialKit 3D Grounding Engine
===============================
Generates an OpenSCAD (.scad) file from the Building schema.

Places one thick wall slab per exterior edge (union of cubes), subtracts
openings.  Approximate visualization — not a guaranteed closed solid for all
edge orderings.

Requires: solidpython2
Viewer:   OpenSCAD
"""

from __future__ import annotations

from pathlib import Path

from solid2 import cube, translate, union, difference, rotate, scad_render

from schema import Building, ExteriorWall

WALL_THICKNESS_MM = 250.0
# Clockwise travel direction for each outward-facing orientation.
# Convention: X = East, Y = North.
_TRAVEL: dict[str, tuple[float, float]] = {
    "E": (0.0, 1.0),   # facing east  → travel north (+Y)
    "N": (-1.0, 0.0),  # facing north → travel west  (−X)
    "W": (0.0, -1.0),  # facing west  → travel south (−Y)
    "S": (1.0, 0.0),   # facing south → travel east  (+X)
}

# Angle (degrees CCW from +X) for each orientation — used to rotate
# individual wall slabs so their "front face" points in the right direction.
_ANGLE: dict[str, float] = {
    "S": 0.0,
    "E": 90.0,
    "N": 180.0,
    "W": 270.0,
}


def _wall_slab_with_openings(wall: ExteriorWall) -> object:
    """Single wall slab (cube) with boolean-subtracted openings."""
    slab = cube([wall.length_mm, WALL_THICKNESS_MM, wall.height_mm])

    if not wall.openings:
        return slab

    cuts = []
    total_openings_width = sum(o.width_mm for o in wall.openings)
    gap = (wall.length_mm - total_openings_width) / max(len(wall.openings) + 1, 1)
    x_pos = gap

    for opening in wall.openings:
        sill = opening.sill_height_mm if opening.sill_height_mm > 0 else 900.0
        if opening.type == "door":
            sill = 0.0
        cut = translate([x_pos, -1, sill])(
            cube([opening.width_mm, WALL_THICKNESS_MM + 2, opening.height_mm])
        )
        cuts.append(cut)
        x_pos += opening.width_mm + gap

    return difference()(slab, *cuts)


def generate_3d_model(
    building: Building,
    output_path: str = "outputs/house.scad",
) -> str:
    """Build the full 3D house model and export to .scad. Returns path."""

    walls_geo = []
    x, y = 0.0, 0.0

    for wall in building.walls:
        orient = wall.orientation.upper().strip()
        angle = _ANGLE.get(orient, 0.0)
        dx, dy = _TRAVEL.get(orient, (1.0, 0.0))

        # Place the wall slab at current position, rotated to face outward
        slab = _wall_slab_with_openings(wall)
        placed = translate([x, y, 0])(rotate([0, 0, angle])(slab))
        walls_geo.append(placed)

        # Advance cursor along the perimeter
        x += dx * wall.length_mm
        y += dy * wall.length_mm

    if not walls_geo:
        walls_geo.append(cube([100, 100, 100]))

    scene = union()(*walls_geo)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(scad_render(scene))

    return str(out)
