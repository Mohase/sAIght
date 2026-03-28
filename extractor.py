"""
SpatialKit Vision Extractor
============================
Sends PDFs + extracted text to Claude; returns BuildingExtraction.

The LLM lists the full **outer perimeter** as ordered edges (any rectilinear
footprint).  Python sums lengths — no bounding-box shortcut for estimates.
"""

from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

import anthropic
import instructor
import pymupdf
from dotenv import load_dotenv

from schema import BuildingExtraction

_PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(_PROJECT_ROOT / ".env")

_api_key = (
    os.getenv("ANTHROPIC_API_KEY")
    or os.getenv("CLAUDE_API_KEY")
    or os.getenv("claude_key")
)
if not _api_key:
    print("Missing API key. Set ANTHROPIC_API_KEY in .env", file=sys.stderr)
    sys.exit(1)


def extract_text_from_pdf(path: str | Path) -> str:
    doc = pymupdf.open(str(path))
    pages: list[str] = []
    for i, page in enumerate(doc):
        text = page.get_text().strip()
        if text:
            pages.append(f"--- Page {i + 1} ---\n{text}")
    doc.close()
    return "\n\n".join(pages) if pages else "(no extractable text)"


SYSTEM_PROMPT = """\
You are a senior Finnish quantity surveyor reading architectural drawings for
exterior cladding quantities.

══════════════════════════════════════════════════════════════════════════════
ROLE — You are the "eyes".  Read numbers printed on the drawings.  Report them
exactly.  DO NOT add, subtract, multiply, divide, or convert units.
══════════════════════════════════════════════════════════════════════════════

TASK 1 — FULL OUTER FOOTPRINT (Floor plan / Pohjakuva)

Trace the OUTERMOST closed outline of the building in plan view (include all
porches, kuisti, step-backs, and recesses).  Decompose that outline into
straight segments in **order** walking around the building (either clockwise
or counter-clockwise — stay consistent).

For EACH segment output:
  • `length_mm` — the length printed on that edge in millimetres (raw number).
  • `outward` — one of N, E, S, W: the compass direction that façade **faces**
    outward (toward the yard / away from the building interior).

Examples:
  • Simple rectangle → **4** edges (e.g. N, E, S, W façades).
  • L-shaped or H-shaped plan → **6 or more** edges — every corner creates a
    new segment.  Do NOT collapse the shape to a bounding rectangle.

If multiple dimension chains exist, prefer the chain that lies on the **outer**
wall line.  Ignore interior partition dimensions.

TASK 2 — EAVE HEIGHT (Section / Leikkaus)

`eave_height_mm` = height from ±0.000 to the **räystäs** (eave) level in mm.
Read from section/elevation level marks (e.g. +4.015 → 4015).  Do NOT use
interior ceiling height (+2.655) as wall height.

TASK 3 — OPENINGS (plan + elevations)

For each exterior window/door: code, width_mm, height_mm, type, and
`segment_index` = the 0-based index in `exterior_edges` of the wall that
carries that opening.  If unsure, pick the closest matching façade.

Ignore: skylights (SLO), loft hatches (A-8x8), ventilation TI windows unless
they are clearly in an exterior wall schedule.

Ignore interior-only doors.
"""


def _encode_pdf_b64(path: str | Path) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def extract_spatial_data(pdf_paths: list[str]) -> BuildingExtraction:
    raw_client = anthropic.Anthropic(api_key=_api_key)
    client = instructor.from_anthropic(raw_client)

    text_sections: list[str] = []
    for pdf_path in pdf_paths:
        p = Path(pdf_path)
        if not p.exists():
            continue
        text_sections.append(f"=== TEXT FROM: {p.name} ===\n{extract_text_from_pdf(p)}")
    text_context = "\n\n".join(text_sections)

    content: list[dict] = []
    if text_context.strip():
        content.append(
            {
                "type": "text",
                "text": "SUPPLEMENTARY TEXT from PDFs:\n\n" + text_context,
            }
        )

    for pdf_path in pdf_paths:
        p = Path(pdf_path)
        if not p.exists():
            continue
        content.append(
            {
                "type": "document",
                "source": {
                    "type": "base64",
                    "media_type": "application/pdf",
                    "data": _encode_pdf_b64(p),
                },
            }
        )

    if not content:
        raise FileNotFoundError("No valid PDFs provided to the extractor.")

    content.append(
        {
            "type": "text",
            "text": (
                "Extract `exterior_edges` (ordered outer footprint), "
                "`eave_height_mm`, and `openings` with `segment_index`.\n\n"
                "For a complex footprint, list **every** outer edge — not just "
                "two overall length/width totals."
            ),
        }
    )

    extraction: BuildingExtraction = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=16384,
        temperature=0,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
        response_model=BuildingExtraction,
    )

    return extraction
