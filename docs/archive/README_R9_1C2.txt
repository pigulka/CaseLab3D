CaseLab 3D — R9.1C2 MINI3D FIRST-VIEW SETTLE

Scope:
- preserves R9.1C1 Blank Box First + visual cleanup,
- fixes the first Mini3D view-mode change after startup (for example Assembly -> Exploded) occasionally showing only the background/text layer,
- after the B12 alpha-hidden startup reveal, the embedded Chromium surface receives two lightweight settle pulses: forced host resize/repaint plus FIT/redraw,
- does not change project data, geometry, SCAD/STL, view-mode semantics, or saved visibility state.

Targeted fix only: startup compositor stabilization before the user's first Mini3D interaction.
