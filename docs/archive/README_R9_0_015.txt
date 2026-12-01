CaseLab 3D — R9.0-015 Mini3D Print Preview Guard

Baseline: R9.1B Bounds Audit test package.

Fix:
- global browser context menu disabled in Mini3D,
- Ctrl+P / Cmd+P blocked,
- window.print() blocked,
- beforeprint publishes print=blocked recovery marker,
- EmbeddedWebViewer immediately restarts only Mini3D if Print Preview still gets through.

Right-button drag/pan remains enabled because it uses mouse down/move, not the contextmenu event.
