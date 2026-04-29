# Geometry Design

Main case `50045048` maps to `D1=1`, `D2=2`.

- `D1=1`: pocket boundaries are sampled from closed centripetal Catmull-Rom splines.
- `D2=2`: three pockets are chain-linked by two narrow straight channels.
- Stock is `100 x 80 x 20 mm`; tool diameter is `6 mm`.
- Pocket depths are `P1=-4 mm`, `P2=-7 mm`, `P3=-11 mm`.
- Channel depths use the shallower connected pocket depth via `max(depth_a, depth_b)`.

The generator creates pockets from normalized control polygons, applies a bounded student-ID perturbation, samples dense curve boundaries, and validates polygon quality before downstream CAM work.

Channels are not fixed-coordinate rectangles. The code samples adjacent pocket boundaries, searches boundary point pairs with exposed distance `14-16 mm`, filters by centroid direction, and sweeps the selected centerline by the configured channel width.

Islands are direct closed non-convex curves with a rotated concavity. For each island, validation checks parent containment, channel avoidance, non-convex ratio, and tool-center accessibility in the recess candidate.

