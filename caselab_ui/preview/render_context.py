"""Niemodyfikowalna migawka wspólnych danych wejściowych podglądu."""
from dataclasses import dataclass
from typing import Any, Mapping


def _value(app: Any, name: str, default: Any) -> Any:
    obj = getattr(app, name, None)
    if obj is None:
        return default
    try:
        return obj.get()
    except Exception:
        return obj


@dataclass(frozen=True)
class PreviewRenderContext:
    params: Mapping[str, Any]
    case_w: float
    case_l: float
    case_h: float
    canvas_width: int
    canvas_height: int
    projection: str
    zoom: float
    pan_x: float
    pan_y: float
    show_body: bool
    show_lid: bool
    show_front: bool
    show_back: bool
    show_left: bool
    show_right: bool
    show_lid_inside: bool
    show_body_bottom: bool
    grid_enabled: bool
    grid_step: float
    snap_enabled: bool
    snap_step: float
    selected_element: Any


def _number(value: Any, default: float) -> float:
    try:
        return float(str(value).replace(',', '.'))
    except (TypeError, ValueError):
        return float(default)


def build_preview_render_context(app: Any, params: Mapping[str, Any]) -> PreviewRenderContext:
    canvas = getattr(app, 'preview_canvas', None)
    try:
        width = max(1, int(canvas.winfo_width()))
        height = max(1, int(canvas.winfo_height()))
    except Exception:
        width, height = 1, 1
    return PreviewRenderContext(
        params=params,
        case_w=float(params['case_w']), case_l=float(params['case_l']), case_h=float(params['case_h']),
        canvas_width=width, canvas_height=height,
        projection=str(_value(app, 'main_preview_projection', 'auto') or 'auto').strip().lower(),
        zoom=_number(getattr(app, 'main_preview_zoom_factor', 1.0), 1.0),
        pan_x=_number(getattr(app, 'main_preview_pan_x', 0.0), 0.0),
        pan_y=_number(getattr(app, 'main_preview_pan_y', 0.0), 0.0),
        show_body=bool(_value(app, 'preview_visible_body_var', True)),
        show_lid=bool(_value(app, 'preview_visible_lid_var', True)),
        show_front=bool(_value(app, 'preview_visible_front_var', True)),
        show_back=bool(_value(app, 'preview_visible_back_var', True)),
        show_left=bool(_value(app, 'preview_visible_left_var', True)),
        show_right=bool(_value(app, 'preview_visible_right_var', True)),
        show_lid_inside=bool(_value(app, 'show_lid_inside_preview', False)),
        show_body_bottom=bool(_value(app, 'show_body_bottom_preview', False)),
        grid_enabled=bool(_value(app, 'preview_grid_enabled_var', True)),
        grid_step=max(0.01, _number(_value(app, 'preview_grid_step_var', 5.0), 5.0)),
        snap_enabled=bool(_value(app, 'preview_snap_enabled', True)),
        snap_step=max(0.01, _number(_value(app, 'preview_snap_step', 1.0), 1.0)),
        selected_element=getattr(app, 'preview_selected_element', None),
    )
