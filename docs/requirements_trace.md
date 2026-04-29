# Requirements Trace

| Requirement | Implementation |
| --- | --- |
| Student ID mapping | `pocketcam.student_id.variant_from_student_id` |
| Three pockets | `pocketcam.geometry.generate.generate_part_model` |
| Two non-convex islands | `make_concave_island` in geometry generation |
| Chain channels for `D2=2` | boundary-pair channel search in geometry generation |
| Tool-center validation | `pocketcam.geometry.validate.validate_geometry` |
| Baseline and optimized paths | `pocketcam.cam.toolpath.generate_toolpath_plan` |
| G-code output | `pocketcam.export.gcode.write_gcode` |
| MAT analysis | `pocketcam.cam.mat.build_medial_axis` |
| Manifest and reports | `pocketcam.workflow.run.run_project` |

