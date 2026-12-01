# CaseLab 3D — R9.7B Final Release Audit & Packaging

## Decision

**R9.7B PASS — final release package prepared from the manually accepted R9.7A release candidate.**

R9.7B is a release-audit and packaging step only. It intentionally introduces **no production-code, geometry, SCAD/STL, Mini3D, TFT interaction, startup, export, or accepted UI changes**.

The accepted R9.6N Mini3D layout remains frozen through the R9.7A UI manifest, including the exact-render progress panel position: `left: 7 px`, `right: 7 px`, `bottom: 24 px`.

## Production payload freeze

The final-release manifest freezes **340 production/runtime files** from R9.7A.

- R9.7A baseline archive SHA256: `93a67a1a025d8195ceb3619fe33161c1984430a118ac66355bbd24410f356519`
- R9.7B production tree SHA256: `e3406cd38079fbd83c252f02cd183d7bb82cadd329cf3c97ff8fa38f67d999a2`
- R9.7A accepted UI manifest SHA256: `de61c67b71e320c408f5b36df955059f9f5ae561978cd9719e665fa194c987a0`
- Changed production files vs R9.7A: **0**
- Added production files vs R9.7A: **0**
- Removed production files vs R9.7A: **0**

`verification/R9_7B_FINAL_RELEASE_MANIFEST.json` records the SHA256 and byte size of every frozen production file and recomputes the aggregate tree fingerprint during the R9.7B contract test.

## Canonical regression validation

The canonical collection contains **608 tests** after adding six final-release audit contracts.

Deterministic segmented execution:

- R1–R5: **187/187 PASS + 33 subtests PASS**
- R6–R8: **107/107 PASS + 154 subtests PASS**
- R9: **287/287 PASS + 7 subtests PASS** (executed under Xvfb because 23 UI tests require a Tk display)
- Z block: **27/27 PASS + 11 subtests PASS**
- Total: **608/608 PASS**

The first headless R9 attempt correctly exposed that the legacy Tk ergonomic tests require a display (`TclError: couldn't connect to display`). This is an environment requirement, not a product failure; the authoritative R9 segment was therefore rerun under Xvfb and passed 287/287.

## Architecture and static gates

- Full-system architecture guardrail: **5/5 PASS, 0 violations**
- R9.7A + R9.7B focused release freeze/guardrail: **17/17 PASS**
- Python syntax compilation: **434/434 PASS**
- JavaScript `node --check`: **12/12 PASS**
- `tools/release_smoke_test.py`: **PASS**
- Canonical collection check: **608 tests collected**

The R9.7A architecture hardening remains intact: GUI-to-core PCB-clearance imports remain routed through the approved boundary, Mini3D runtime writes remain behind the I/O adapter, runtime-path resolution remains UI-independent, and runtime parameter history continues to use the lazy UI bridge.

## Package hygiene

Before final packaging the tree contains **944 files / 20,115,965 bytes** uncompressed. Transient execution artifacts were removed:

- `.pytest_cache`: **0**
- `__pycache__`: **0**
- `*.pyc` / `*.pyo`: **0**
- `web/runtime` generated files: **0**
- runtime `*.log` files: **0**

The historical release/test reports intentionally remain in the archive because they are part of the project's audit trail. No user project data or accepted production assets were modified by R9.7B.

## Release status

R9.7B is the final audited package based on the manually accepted R9.7A release candidate. Further functional work should branch from this package rather than modifying the frozen R9.7B artifact in place.
