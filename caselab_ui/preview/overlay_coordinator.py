"""Koordynacja końcowych nakładek podglądu CaseLab 3D.

Moduł utrzymuje jednoznaczną kolejność warstw ekranowych. Nie oblicza geometrii
modelu i nie modyfikuje canvasu poza wywołaniem istniejących rendererów aplikacji.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def draw_final_preview_overlays(
    app: Any,
    *,
    params: dict[str, Any],
    canvas_w: int,
    canvas_h: int,
    draw_selected_alignment_guides: Callable[[], None],
    draw_responsive_preview_header: Callable[[], None],
) -> None:
    """Rysuje końcowe nakładki w zachowanej kolejności warstw.

    Kolejność jest częścią kontraktu podglądu: prowadnice i linijka znajdują się
    pod informacjami ekranowymi, a HUD pozostaje najwyższą warstwą.
    """
    draw_selected_alignment_guides()
    app.draw_preview_ruler_overlay()
    app.draw_body_space_overlay(params, canvas_w, canvas_h)
    app.draw_preview_floating_legend(params, canvas_w, canvas_h)
    from caselab_ui.preview.fixed_dimension_panels_renderer import draw_fixed_dimension_panels
    draw_fixed_dimension_panels(app, params, canvas_w, canvas_h)
    from caselab_ui.preview.selected_dimension_overlay import draw_selected_dimension_overlay
    draw_selected_dimension_overlay(app, params, canvas_w, canvas_h)
    draw_responsive_preview_header()
    app.draw_preview_position_hud(canvas_w, canvas_h)
    try:
        app.update_selected_preview_toolbar()
    except Exception:
        # Pasek właściwości jest elementem pomocniczym i nie może przerwać renderu.
        pass
