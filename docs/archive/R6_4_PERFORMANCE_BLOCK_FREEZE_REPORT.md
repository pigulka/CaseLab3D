# CaseLab 3D — R6.4 Performance Freeze & Consolidation Report

## Decision

**R6.4 PASS — Performance Block R6 frozen.**

Input baseline: `CaseLab3D_Z160_R6_3_ASYNC_EXPORT_OPTIMIZATION.zip`  
Input SHA256: `c792bcc8f74dcbdcbb16a9a27d5d7e228cd1723506ff9f91eb388fbccdfbe6c2`

R6.4 is a **100% read-only production freeze**. After restoring runtime fixtures modified only by tests, the R6.3 tree and R6.4 working tree differ only by the diagnostic harness `tools/test_r6_4_performance_freeze.py`. No production source file changed.

## 1. Consolidated performance baseline

| Metric | R6.1 | R6.2 | R6.3 / R6.4 freeze | Consolidated result |
|---|---:|---:|---:|---:|
| SharedCoreAPI `patch_params` | 18.487 ms/op | 3.555 ms/op | **3.661 ms/op** | **5.05x faster, -80.2%** |
| Dispatcher `patch_params` | 11.556 ms/op | 2.883 ms/op | 2.801 ms/op | major R6.2 gain retained |
| Public Core overhead | 6.931 ms/op | 0.673 ms/op | 0.860 ms/op | low-overhead boundary retained |
| Artifact snapshot+fingerprint | 3.071 ms | — | **2.145 ms** | **-30.1%, 1.43x** (R6.3) |
| Artifact canonicalizations | 2/export | — | **1/export** | **-50%** (R6.3) |
| Async `submit()` handoff | blocking prep before R6.3 | — | **0.0349 ms** | caller returns immediately |
| SCAD prepare | caller/UI path | — | **25.447 ms in worker** | off caller thread |

The freeze measurement differs from the original R6.2 `patch_params` result by only **+2.98%**, which is treated as normal machine/runtime noise. The R6.1 → R6.4 improvement remains above fivefold.

## 2. Async worker verification

The R6.4 clean-process probe confirmed:

- `AsyncExporter.submit()` = **0.0349 ms**;
- worker SCAD preparation = **25.447 ms**;
- preparation thread differs from caller thread: **TRUE**;
- async job completed successfully: **TRUE**;
- generated SCAD payload in the probe: **324618 bytes**.

R6.3's architecture contract remains unchanged: the artifact pipeline canonicalizes the project once per export, and the expensive SCAD preparation runs after `submit()` inside the controlled worker.

## 3. Memory freeze

| Memory metric | R6.1 | R6.2 | R6.4 clean process |
|---|---:|---:|---:|
| Python peak allocations | 2.639 MiB | 2.640 MiB | **2.639 MiB** |
| RSS peak delta | 0.992 MiB | 0.992 MiB | **1.008 MiB** |

Change vs R6.2: Python peak **-0.007%**, RSS delta **+1.57%**. No memory regression is indicated.

## 4. Canonical safety-net

The monolithic `python -m pytest -q` again reproduced the known cross-test lifecycle stall after roughly 61% of the collection, so it was **not** falsely marked as PASS. Full coverage was then executed in clean deterministic processes:

- R1–R4: **157/157 GREEN + 33 subtests, RC=0**;
- R5: **30/30 GREEN, RC=0**;
- R6 architecture/release gates: **7/7 GREEN, RC=0**;
- R7.2–R7.7: **36/36 GREEN + 33 subtests, RC=0**;
- R7 shared command contract: **7/7 GREEN + 94 subtests, RC=0**;
- Post-R7.7 / Z: **54/54 GREEN + 26 subtests, RC=0**;
- R6.1 benchmarks: **5/5 GREEN**, each in a fresh process with RC=0;
- R6.2 contract: **5/5 GREEN, RC=0**;
- R6.3 contract: **5/5 GREEN, RC=0**.

Total: **306/306 GREEN**, internal subtests **186/186 GREEN**, warnings policy remains strict (`filterwarnings=error`).

Additional gates:

- Master Architecture Guardrail: **5/5 GREEN, RC=0**;
- baseline `py_compile`: **350/350 OK**;
- R6.4 diagnostic harness `py_compile`: **PASS**;
- `node --check web/app.js`: **PASS**;
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**;
- static geometry / SCAD: **17/17 BIT-IDENTICAL**;
- canonical generated SCAD profiles: **10/10 BIT-IDENTICAL**.

## 5. Production read-only verification

After test-runtime cleanup, recursive comparison against pristine R6.3 shows **0 changed / 0 added / 0 removed production files**. The only new Python file is the non-collected diagnostic benchmark harness `tools/test_r6_4_performance_freeze.py`; it does not alter the product and keeps the canonical pytest collection at exactly **306 tests**.

## 6. R6 block closure

R6 achieved three measurable outcomes:

1. **R6.1** established reproducible performance and memory baselines.
2. **R6.2** removed redundant snapshot/clone/fingerprint work, retaining a >5x command-path acceleration.
3. **R6.3** moved expensive export preparation away from the caller/UI thread and halved artifact-pipeline canonicalization work.
4. **R6.4** confirmed that both speed and memory behavior remain stable with zero production drift.

From the performance/architecture perspective, the codebase is ready to leave Block R6 and proceed to user-facing work on top of the frozen Core/Web/Export boundaries.
