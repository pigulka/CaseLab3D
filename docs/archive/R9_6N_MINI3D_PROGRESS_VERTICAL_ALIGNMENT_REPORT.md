# CaseLab 3D — R9.6N Mini3D progress-card vertical alignment

## User clarification
The bottom construction-status / WebGL strips and the small black native strip are acceptable.
The actual issue is only the exact-render progress card (`Generowanie modelu do druku`): it sits too low during 3D generation and should be visibly higher and horizontally aligned.

## Baseline
R9.6M, which restored the accepted R9.6E Mini3D rendering/toolbar behavior after the R9.6L scaling regression.

## Production change
Exactly one embedded CSS property is changed in `web/desktop_viewer.html`:

- before: `left:7px; right:7px; bottom:7px`
- after:  `left:7px; right:7px; bottom:24px`

The progress card therefore moves upward while retaining identical width, side alignment, padding, border radius, typography and progress-track geometry.

## Explicit non-goals
R9.6N does **not** change:
- the bottom construction-status text,
- the black/native strip,
- embedded Chromium/window geometry,
- DPI/embed scaling,
- scrollbar handling,
- camera/model size,
- visibility checkboxes,
- geometry/SCAD/STL/export,
- TFT interaction,
- startup lifecycle.

## Acceptance contract
- embedded progress card `left == right == 7px`,
- embedded progress card `bottom == 24px`,
- no CSS `transform` or `zoom` is introduced into `applyEmbedScale()`,
- all Mini3D visibility controls remain present.

## Validation
- Focused R9.4C/R9.5/R9.6A-N regression set: **54/54 PASS**.
- Canonical pytest collection: **596 tests**.
- `tools/release_smoke_test.py`: **PASS**.
- Production delta vs R9.6M: only `web/desktop_viewer.html` (one CSS value: embedded progress-card bottom offset).
