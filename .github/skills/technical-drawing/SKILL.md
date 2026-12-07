---
name: technical-drawing
description: Generate 2D technical drawings (A4 PDF + PNG, ISO first-angle views, section A-A, isometric, overall dimensions, hole/diameter callouts, title block with bd_materials material and mass) from any build123d script or STEP/BREP file. Use when asked to create, update or regenerate 2D/technical/engineering drawings of a part.
---

# Technical drawing generator

Script: `scripts/drawings.py` (in this skill folder). It is generic: it knows nothing
about specific parts and works on any build123d `.py` part script or `.step/.stp/.brep` file.

## Requirements

`build123d`, `matplotlib`, and optionally `bd_materials` (material + mass in the title block).

## Usage

Run from the project root (the source path printed in the title block is relative to cwd):

```powershell
python .github\skills\technical-drawing\scripts\drawings.py <part.py|part.step> [more files...] `
    [--func make_x] [--args "40, d=3"] [--views front,top,left,right] `
    [--section | --no-section] [--scale 2] [--title "..."] [--material pla] [--out dir]
```

- Output: `<part folder>\drawings\<name>.pdf` and `.png` (override with `--out`).
- `.py` scripts: `make_<file stem>()` is used first, then any other `make_*()` whose
  parameters can be bound; `--args` passes positional/keyword arguments
  (e.g. `--args 100` for `make_shaft(length)`), or a module-level shape is used.
- Sheet name / part number: `shape.label` if set, else the file stem. Set a distinct
  label (e.g. `shaft_D3x40`) for parametric variants so outputs don't overwrite each other.
- Material: taken from `shape.material` (bd_materials `FinishedMaterial`) or the script's
  `MATERIAL` constant; `--material <bd_materials name or free text>` overrides it.
  Mass = density x volume.
- Views follow the model axes as modelled (no automatic re-orientation):
  FRONT from -Y (X right, Z up), TOP from +Z, LEFT from -X, RIGHT from +X.
  Model the part in the orientation you want drawn.
- A section A-A is added automatically when a bore crosses the Y mid-plane
  (`--section` / `--no-section` to force).

## Workflow

1. Make sure the part script exposes a `make_*()` function (or a module-level shape),
   sets `part.label` and, ideally, `part.material`.
2. Run the script for the part(s).
3. Always view the generated PNG to check the result: overlapping callouts, wrong scale,
   missing views. Adjust `--views`, `--scale` or `--section` and rerun if needed.
4. Callouts are automatic; remind the user to check critical dimensions/tolerances.
