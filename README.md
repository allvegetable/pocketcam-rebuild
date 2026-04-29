# PocketCAM Rebuild

Python implementation for the 2.5D CNC pocket milling term project.

## Algorithm Map

Core algorithm files are included under `src/pocketcam/`:

- `geometry/generate.py`  
  Main geometry generator. It derives the student variant, places three curved pockets, generates closed centripetal Catmull-Rom pocket boundaries, searches valid inter-pocket channels by boundary sampling, and creates smooth non-convex islands with rotated concavity.

- `geometry/curves.py`  
  Curve primitives: Catmull-Rom sampling, polygon construction, boundary sampling, vector helpers, and rotation.

- `geometry/validate.py`  
  Geometry validation checks for stock bounds, pocket containment, island containment, channel width, exposed channel length, and feature intersection constraints.

- `cam/toolpath.py`  
  CAM planner. It builds contour-parallel clearing paths, raster fill paths, channel clearing paths, and baseline/optimized toolpath plans. The optimized plan applies nearest-neighbor path ordering and adjusted stepover/feed settings.

- `cam/mat.py`  
  MAT skeleton generation for downstream manufacturing-analysis output.

- `export/gcode.py`  
  G-code writer and validator. It emits safe-Z moves, plunge/cut feeds, XY motion, spindle commands, program end, and checks generated G-code bounds.

- `export/dxf.py`, `export/plots.py`  
  DXF/SolidWorks parameter export and geometry/toolpath plotting.

- `workflow/run.py`, `workflow/validate_run.py`, `workflow/batch.py`  
  End-to-end run, validation, manifest generation, and batch variant generation.

Generated outputs are intentionally excluded from Git under `runs/`.

Main case:

```powershell
python -m pocketcam run --student-id 50045048 --out runs\50045048
python -m pocketcam validate --run runs\50045048
python -m pytest
```

The generator creates:

- curved pocket geometry and smooth non-convex islands
- chain-linked narrow channels for `D2=2`
- DXF and SolidWorks parameter CSV output
- baseline and optimized toolpath JSON
- G-code for both toolpath plans
- MAT skeleton JSON and report plots
- manifest, validation report, and metrics CSV

Install for command-line use:

```powershell
python -m pip install -e .
```
