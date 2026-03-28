# SpatialKit / sAIght

AI-powered construction cost estimation from Finnish architectural PDFs.

**Philosophy:** LLMs are the *eyes* (semantic extraction of raw dimensions).
Pure Python is the *brain* (deterministic geometry calculations and 3D verification).

## Architecture

```
inputs/*.pdf
    │
    ▼
┌──────────────┐   schema.py (Pydantic)    ┌─────────────────┐
│ extractor.py │ ─────────────────────────▶ │  Building obj   │
│ (Claude VLM) │   instructor forces JSON   └────────┬────────┘
└──────────────┘                                     │
                                          ┌──────────┴──────────┐
                                          ▼                     ▼
                                   calculator.py          renderer.py
                                   (deterministic)        (solidpython2)
                                          │                     │
                                          ▼                     ▼
                                   Console estimate       house.scad
```

| Module | Purpose |
|---|---|
| `schema.py` | Pydantic — `PerimeterEdge`, `BuildingExtraction`, `Building` |
| `extractor.py` | Claude + `instructor` — ordered **exterior edges** (full perimeter walk) |
| `extraction_io.py` | Loads JSON; migrates legacy two-chain rectangle format |
| `calculator.py` | Deterministic perimeter, gross/net wall area, cladding (linear m of board) |
| `renderer.py` | OpenSCAD `.scad` — approximate shell (one slab per edge) |
| `main.py` | Orchestrates extraction → resolve → estimate → render |

### Estimates vs 3D

- **Quantities** use the **true outer perimeter**: sum of all `exterior_edges` lengths × eave height (plus opening deductions for net area). This supports **L / U / H** and other **rectilinear** footprints when the model lists every outer segment.
- **3D** is a **visual check** only (slabs along the edge list). It is not a BIM twin; gaps may appear if edge order / `outward` directions do not form a closed loop (a warning is printed).

## Run on your Mac (already cloned)

```bash
cd ~/SpatialKit/sAIght && source .venv/bin/activate && python main.py && cat outputs/extracted_building.json
```

## Fresh clone / setup

```bash
git clone <repository-url> sAIght
cd sAIght
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env → set ANTHROPIC_API_KEY=sk-ant-api03-...
# Put architectural PDFs in inputs/
python main.py
cat outputs/extracted_building.json
```

## API key

1. `cp .env.example .env`
2. Set `ANTHROPIC_API_KEY` in `.env` (it is gitignored — never committed).
3. Or export in your shell: `export ANTHROPIC_API_KEY='sk-ant-...'`

Supported variable names (in precedence order): `ANTHROPIC_API_KEY`, `CLAUDE_API_KEY`, `claude_key`.

If Anthropic returns **“credit balance is too low”**, add credits under [Plans & Billing](https://console.anthropic.com/settings/plans). To run **without** the API (calculator + 3D only), reuse a saved extraction:

```bash
python main.py --from-json outputs/extracted_building.json
```

## Outputs

| File | Contents |
|---|---|
| `outputs/extracted_building.json` | Raw Pydantic extraction from Claude |
| `outputs/house.scad` | 3D model — open with [OpenSCAD](https://openscad.org) |
| Console | Perimeter, gross/net wall area, cladding material estimate |

## Tech stack

- Python 3.11+
- `pydantic` — strict data contract
- `instructor` + `anthropic` — structured LLM extraction
- `solidpython2` — programmatic OpenSCAD 3D generation
- `python-dotenv` — safe API key management
