R9.1A — Wall thickness minimum 0.8 mm (R9.0-013)
Baseline: CaseLab3D_Z160_R8_4_FUNCTIONAL_BLOCK_FREEZE.zip
Baseline SHA256: e305d16ef76078d5679989021b041ce04dee6f1c3812026455ab6fbb752916e0

Files:
- tools/test_r9_1_validation_geometry_safety.py (new)
- caselab_core/project_controller.py (modified)
- caselab_geometry/parameter_contract.py (modified)

TDD:
- RED on baseline: 0/5 GREEN, 5/5 RED
- GREEN after implementation: 5/5 PASS
- Targeted regression: 20 passed + 9 subtests

Rule:
- minimum wall thickness: 0.8 mm inclusive
- covered keys: wall, wall_front, wall_back, wall_left, wall_right, round_wall
- bottom/lid_th are intentionally unchanged in R9.1A
- no UI auto-clamping in this patch; Core rejects invalid values before mutation
