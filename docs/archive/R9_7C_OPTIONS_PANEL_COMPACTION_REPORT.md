# CaseLab 3D — R9.7C Options Panel Compaction

## Decision

**R9.7C PASS — compact Options toolbar implemented on top of R9.7B.**

User-facing scope is intentionally limited to the second toolbar opened with **Opcje** (`Audyt`, `Kontrola`, `Dokumentacja`, `Wydania`, etc.). Mini3D, exact-render progress panel, geometry, SCAD/STL, TFT interaction, startup and export behavior are unchanged.

## UI change

Production file changed vs R9.7B:

- `caselab_ui/top_status_bar.py`

The Options notebook no longer stretches across the whole application width. It is left-aligned and uses a responsive capped width:

- desktop maximum: **840 px** logical Tk width,
- minimum responsive target: **520 px** when space permits,
- narrower windows continue to shrink to the actually available width.

At a 1600×900 test window the project-tools tab measures approximately **844×148 px** including Notebook chrome and uses **3 rows**. The accepted R9.7B behavior was approximately 1252 px wide in the same harness. This gives a visibly shorter horizontal bar and a taller, more balanced control block.

The layout remains responsive: at a narrow 760 px root window the panel reduces to the available space and wraps further rather than clipping controls.

## Regression protection

`tools/test_r9_toolbar_ergonomics.py` was strengthened to verify:

- three project-tool rows on a desktop-width window,
- compact width (<= 860 px including Notebook chrome),
- increased height,
- left alignment,
- responsive shrinking on narrow windows,
- every control remains inside the page bounds,
- natural button widths remain enabled.

Historical R9.7A/R9.7B freeze tests explicitly allow only this one sanctioned production-file change through `verification/R9_7C_PRODUCTION_MANIFEST.json`; all other frozen production/UI files remain checked byte-for-byte.

## Verification

- R1–R5: **187/187 PASS + 33 subtests**
- R6–R8: **107/107 PASS + 154 subtests**
- R9: **288/288 PASS + 7 subtests**
- Z block: **27/27 PASS + 11 subtests**
- Total collected contracts: **609**
- Collection/environment boundary: **8/8 PASS**
- Focused toolbar ergonomics: **9/9 PASS**
- Python compile: **434/434 PASS**
- JavaScript syntax: **12/12 PASS**
- Release smoke: **PASS**

A monolithic all-tools pytest invocation was also attempted, but exceeded the execution time limit; the authoritative segmented suites above cover the same collection and complete successfully.

## Production manifest

`verification/R9_7C_PRODUCTION_MANIFEST.json` records the production tree and confirms that the only production drift from R9.7B is:

- `caselab_ui/top_status_bar.py`

Production tree SHA256 after R9.7C:

`68642a9560d0dbc43f72db880acab74ae93b704a3aa0fa0da572934f496ae503`
