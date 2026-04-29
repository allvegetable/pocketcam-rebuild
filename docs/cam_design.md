# CAM Design

The machining target is:

```text
target_region = union(pockets, channels) - union(islands)
tool_center_region = target_region.buffer(-tool_radius)
```

Baseline toolpaths use contour-parallel offsets on each pocket and channel region. The generator also adds island finish paths and explicit `island_recess_clear_I1` / `island_recess_clear_I2` operations.

Optimized toolpaths use a larger stepover, higher cutting feed, nearest-neighbor path ordering, and the same safety validation as baseline. Metrics are estimated from cut length, rapid travel, and plunge count.

G-code output includes metric units, absolute XY, safe-Z retracts, plunge feed, cutting feed, operation comments, spindle start/stop, and program end. The validator checks XY bounds, Z bounds, and end block presence.

MAT analysis uses Voronoi edges from sampled target boundaries, clipped to the tool-center region. Channel centerlines are also recorded as narrow throat edges so the report can trace chain-link clearance explicitly.

