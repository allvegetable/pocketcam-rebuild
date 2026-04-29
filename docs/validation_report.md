# Validation Report

Latest generated main case:

```text
runs/50045048/manifest.json
runs/50045048/reports/validation.json
runs/50045048/reports/metrics.csv
```

Key validation results:

- Student ID `50045048`: `D1=1`, `D2=2`.
- Geometry: 3 curved pockets, 2 smooth non-convex islands, 2 chain channels.
- Channel width: `9.0 mm`.
- Channel exposed lengths: approximately `14.98 mm` and `15.01 mm`.
- Tool-center region: connected for the chain-linked case.
- Baseline and optimized toolpaths pass coverage and collision checks.
- MAT skeleton exists and marks 2 narrow throats.
- Optimized estimated machining time improves by more than `10%`.

Reproduction commands:

```powershell
python -m pytest
python -m pocketcam run --student-id 50045048 --out runs\50045048
python -m pocketcam validate --run runs\50045048
python -m pocketcam batch --mode variants9 --out runs\batch_variants9
python -m pocketcam batch --mode suffix100 --out runs\batch_suffix100
```

