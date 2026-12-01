R9.3B8 — Mini3D dual-status final layout

- Embedded WebView2 no longer shows native/browser scrollbars (including the dark ~14 px horizontal strip).
- The internal WebGL footer keeps renderer metrics (buffers/triangles/build ms/zoom).
- exact/fast polling no longer overwrites that metrics footer in embedded mode; exact state remains in the upper sync indicator.
- Native Tk footer under the WebView remains separate: "Podgląd konstrukcyjny · model wycentrowany".
- No geometry/SCAD changes.
