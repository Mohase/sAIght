import os
import json
import base64
import sys
from pathlib import Path

from dotenv import load_dotenv

from prompts import EXTRACTION_PROMPT

import anthropic

_PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(_PROJECT_ROOT / ".env")

# Prefer Anthropic’s usual env name; support legacy names (see README).
_api_key = (
    os.getenv("ANTHROPIC_API_KEY")
    or os.getenv("CLAUDE_API_KEY")
    or os.getenv("claude_key")
)
if not _api_key:
    print(
        "Missing API key. Copy .env.example to .env and set ANTHROPIC_API_KEY, "
        "or export ANTHROPIC_API_KEY / CLAUDE_API_KEY / claude_key in your shell. "
        "See README.md.",
        file=sys.stderr,
    )
    sys.exit(1)

client = anthropic.Anthropic(api_key=_api_key)

INPUT_DIR = "inputs"
OUTPUT_FILE = "outputs/extracted.json"


# -------------------------
# Helper: PDF → base64 images
# -------------------------
def encode_pdf_as_base64(pdf_path):
    with open(pdf_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


# -------------------------
# Call Claude
# -------------------------
def call_claude(pdf_files):
    content = []

    # Add instruction prompt
    content.append({
        "type": "text",
        "text": EXTRACTION_PROMPT
    })

    # Attach PDFs
    for pdf_path in pdf_files:
        encoded = encode_pdf_as_base64(pdf_path)

        content.append({
            "type": "document",
            "source": {
                "type": "base64",
                "media_type": "application/pdf",
                "data": encoded
            }
        })

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        temperature=0,
        messages=[
            {
                "role": "user",
                "content": content
            }
        ]
    )

    return response.content[0].text


# -------------------------
# JSON sanitation
# -------------------------
REQUIRED = {
    "footprint_segments_m": [],
    "wall_height_m": 0.0,
    "gable_extra_height_m": 0.0,
    "cladding_type_main": "",
    "cladding_type_secondary": "",
    "openings_subtracted": False,
    "assumptions": [],
    "source_notes": [],
    "confidence_notes": []
}


def sanitize(data):
    clean = REQUIRED.copy()
    clean.update(data if isinstance(data, dict) else {})

    # Fix segments
    segments = []
    for seg in clean["footprint_segments_m"]:
        try:
            direction = str(seg["direction"]).upper()
            length = float(seg["length_m"])
            if direction in ["E", "N", "W", "S"]:
                segments.append({
                    "direction": direction,
                    "length_m": length
                })
        except:
            continue

    clean["footprint_segments_m"] = segments

    # Fix numeric fields
    for k in ["wall_height_m", "gable_extra_height_m"]:
        try:
            clean[k] = float(clean[k])
        except:
            clean[k] = 0.0

    # Fix lists
    for k in ["assumptions", "source_notes", "confidence_notes"]:
        if not isinstance(clean[k], list):
            clean[k] = [str(clean[k])]
        clean[k] = [str(x) for x in clean[k]]

    return clean


# -------------------------
# Save output
# -------------------------
def save_output(data):
    Path("outputs").mkdir(exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# -------------------------
# MAIN
# -------------------------
if __name__ == "__main__":
    pdf_files = [str(p) for p in Path(INPUT_DIR).glob("*.pdf")]

    if not pdf_files:
        print("❌ No PDFs found in inputs/")
        exit()

    print("📄 Sending PDFs to Claude...")
    raw = call_claude(pdf_files)

    print("\n🔍 Raw Claude output:\n")
    print(raw)

    try:
        parsed = json.loads(raw)
    except Exception:
        print("⚠️ Failed to parse JSON directly. Trying to extract...")
        import re
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        parsed = json.loads(match.group()) if match else {}

    clean = sanitize(parsed)
    save_output(clean)

    print("\n✅ Clean JSON saved to outputs/extracted.json\n")
    print(json.dumps(clean, indent=2, ensure_ascii=False))