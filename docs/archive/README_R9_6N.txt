R9.6N — Mini3D progress card vertical alignment

- Baseline: accepted R9.6M rollback (production = R9.6E behavior).
- Scope: ONLY the embedded exact-render progress card position.
- The card is moved upward by changing embedded bottom offset from 7px to 24px.
- Left/right margins remain 7px and the card size/padding are unchanged.
- Bottom construction-status / WebGL diagnostic strips are intentionally unchanged.
- No Chromium HWND, DPI, scrollbar, region, scaling, geometry, SCAD, STL, TFT, or startup changes.
