EXTRACTION_PROMPT = """
You are extracting structured building geometry from Finnish architectural drawings.

You are given text/image-derived content from:
- Pohjakuva (floor plan)
- Julkisivut (elevations)
- Leikkaus (section)

Your task:
Extract a simplified outer building footprint and key parameters.

IMPORTANT RULES:
- Return ONLY valid JSON (no markdown, no explanation)
- Units must be in meters
- Footprint must be represented as ordered wall segments
- Directions allowed: E, N, W, S
- Segments must form a closed loop
- If uncertain, still estimate and explain in confidence_notes

JSON schema:
{
  "footprint_segments_m": [
    {"direction": "E", "length_m": 0.0}
  ],
  "wall_height_m": 0.0,
  "gable_extra_height_m": 0.0,
  "cladding_type_main": "",
  "cladding_type_secondary": "",
  "openings_subtracted": false,
  "assumptions": [],
  "source_notes": [],
  "confidence_notes": []
}

Guidance:
- Use Pohjakuva to extract outer perimeter shape (ignore furniture)
- Follow dimension chains to build segments
- Use Leikkaus for wall height
- Use Julkisivut for cladding materials
- Convert mm → meters
- If shape is rectangular, still output 4 segments

Now extract the values.
"""