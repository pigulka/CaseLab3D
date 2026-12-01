"""Jawne, walidowane kontrakty integracyjne rendererów podglądu.

FIX278W1110: surowe ``locals().copy()`` zastąpiono kontekstami, które:
- wybierają wyłącznie pola wymagane przez konkretny renderer,
- zgłaszają wszystkie brakujące pola przed rozpoczęciem rysowania,
- są niemodyfikowalne po utworzeniu.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterator, Mapping, Sequence

@dataclass(frozen=True)
class PreviewRendererContext(Mapping[str, Any]):
    """Niemodyfikowalny, walidowany kontrakt danych renderera."""
    renderer_name: str
    _values: Mapping[str, Any]

    @classmethod
    def from_namespace(cls, renderer_name: str, namespace: Mapping[str, Any], required: Sequence[str]):
        missing = tuple(key for key in required if key not in namespace)
        if missing:
            joined = ", ".join(missing)
            raise KeyError(f"Brak pól kontekstu {renderer_name}: {joined}")
        selected = {key: namespace[key] for key in required}
        return cls(renderer_name=renderer_name, _values=MappingProxyType(selected))

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

BODY_REQUIRED_KEYS = (
    'add_preview_hitbox',
    'back_panel_enabled',
    'body_bottom_preview',
    'body_snap_clearance',
    'body_snap_receivers',
    'c',
    'cl',
    'corner_r',
    'corner_style',
    'cw',
    'draw_case_shape',
    'draw_feature_tag',
    'draw_hole_shape',
    'draw_preview_layer_badge',
    'draw_selected_overlay',
    'estimate_preview_text_box',
    'flatten_preview_points',
    'front_panel_enabled',
    'is_preview_selected',
    'lid_snap_d',
    'lid_snap_w',
    'max_wall',
    'normalize_feature_mode',
    'params',
    'preview_feature_style',
    'preview_layer_kind',
    'preview_layer_text_color',
    'preview_points_bbox',
    'rect_from_center',
    'rotate_preview_points',
    'scale',
    'selected_text_index',
    'sx',
    'sy',
    'tight_body_bottom',
    'tight_body_left',
    'tight_body_right',
    'tight_body_top',
    'wall_back',
    'wall_front',
    'wall_left',
    'wall_right',
    'back_panel_mount',
    'back_panel_w',
    'back_panel_x',
    'back_slide_bottom_stop',
    'back_slide_left_rail',
    'back_slide_left_rail_d',
    'back_slide_left_rail_w',
    'back_slide_pocket_w',
    'back_slide_pocket_x',
    'back_slide_right_rail',
    'back_slide_right_rail_d',
    'back_slide_right_rail_w',
    'back_slide_stop_w',
    'back_slide_stop_x',
    'body_posts',
    'front_panel_mount',
    'front_panel_w',
    'front_panel_x',
    'front_slide_bottom_stop',
    'front_slide_left_rail',
    'front_slide_left_rail_d',
    'front_slide_left_rail_w',
    'front_slide_pocket_w',
    'front_slide_pocket_x',
    'front_slide_right_rail',
    'front_slide_right_rail_d',
    'front_slide_right_rail_w',
    'front_slide_stop_w',
    'front_slide_stop_x',
    'panel_rail_w',
    'post_d',
    'post_offset',
)

@dataclass(frozen=True)
class BodyTopViewContext(PreviewRendererContext):
    @classmethod
    def build(cls, namespace: Mapping[str, Any]) -> "BodyTopViewContext":
        base = PreviewRendererContext.from_namespace('body', namespace, BODY_REQUIRED_KEYS)
        return cls(renderer_name=base.renderer_name, _values=base._values)

LID_REQUIRED_KEYS = (
    'lid_inside_preview',
    'is_preview_selected',
    'c',
    'lid_view_left',
    'lid_view_top',
    'lid_view_right',
    'lid_view_bottom',
    'add_preview_hitbox',
    'lid_preview_pad',
    'lid_preview_label_h',
    'scale',
    'cw',
    'cl',
    'lid_style',
    'inner_w',
    'lid_gap',
    'inner_l',
    'lid_rim_wall',
    'inner_x',
    'inner_y',
    'lid_mount_holes',
    'lid_posts',
    'lid_snaps',
    'lid_top_edge',
    'post_d',
    'params',
    'post_offset',
    'lid_snap_d',
    'lid_snap_w',
    'preview_holes',
    'selected_hole_index',
    'selected_hole_group_id',
    'normalize_feature_mode',
    'preview_layer_kind',
    'apply_preview_layer_style',
    'preview_feature_style',
    'draw_lid_hole_in_top_view',
    'draw_feature_tag',
    'draw_selected_overlay',
    'draw_preview_layer_badge',
    'selected_text_index',
    'preview_layer_text_color',
    'estimate_preview_text_box',
    'rotate_preview_points',
    'preview_points_bbox',
    'flatten_preview_points',
    'corner_style',
    'corner_r',
)

@dataclass(frozen=True)
class LidTopViewContext(PreviewRendererContext):
    @classmethod
    def build(cls, namespace: Mapping[str, Any]) -> "LidTopViewContext":
        base = PreviewRendererContext.from_namespace('lid', namespace, LID_REQUIRED_KEYS)
        return cls(renderer_name=base.renderer_name, _values=base._values)

WALL_REQUIRED_KEYS = (
    'add_preview_hitbox',
    'back_panel_enabled',
    'back_panel_h',
    'back_panel_mount',
    'back_panel_w',
    'back_panel_x',
    'back_panel_z',
    'back_slide_bottom_stop',
    'back_slide_floor_z',
    'back_slide_left_rail',
    'back_slide_left_rail_w',
    'back_slide_pocket_w',
    'back_slide_pocket_x',
    'back_slide_right_rail',
    'back_slide_right_rail_w',
    'back_slide_stop_h',
    'back_slide_stop_w',
    'back_slide_stop_x',
    'back_slide_stop_z_offset',
    'back_slide_top_z',
    'c',
    'case_h',
    'cl',
    'cw',
    'draw_feature_tag',
    'draw_lid_hole_in_top_view',
    'draw_selected_overlay',
    'estimate_preview_text_box',
    'flatten_preview_points',
    'front_panel_enabled',
    'front_panel_h',
    'front_panel_mount',
    'front_panel_w',
    'front_panel_x',
    'front_panel_z',
    'front_slide_bottom_stop',
    'front_slide_floor_z',
    'front_slide_left_rail',
    'front_slide_left_rail_w',
    'front_slide_pocket_w',
    'front_slide_pocket_x',
    'front_slide_right_rail',
    'front_slide_right_rail_w',
    'front_slide_stop_h',
    'front_slide_stop_w',
    'front_slide_stop_x',
    'front_slide_stop_z_offset',
    'front_slide_top_z',
    'is_preview_selected',
    'normalize_feature_mode',
    'panel_clearance',
    'params',
    'preview_feature_style',
    'preview_holes',
    'preview_points_bbox',
    'preview_text_color',
    'rotate_preview_points',
    'scale',
    'selected_hole_group_id',
    'selected_hole_index',
    'selected_text_index',
    'shell_split_z_preview',
    'two_halves_preview',
)

@dataclass(frozen=True)
class WallViewContext(PreviewRendererContext):
    @classmethod
    def build(cls, namespace: Mapping[str, Any]) -> "WallViewContext":
        base = PreviewRendererContext.from_namespace('wall', namespace, WALL_REQUIRED_KEYS)
        return cls(renderer_name=base.renderer_name, _values=base._values)

SINGLE_REQUIRED_KEYS = (
    'add_preview_hitbox',
    'apply_preview_layer_style',
    'back_panel_enabled',
    'back_panel_h',
    'back_panel_mount',
    'back_panel_w',
    'back_panel_x',
    'back_panel_z',
    'back_slide_bottom_stop',
    'back_slide_left_rail',
    'back_slide_left_rail_d',
    'back_slide_left_rail_w',
    'back_slide_pocket_h',
    'back_slide_pocket_w',
    'back_slide_pocket_x',
    'back_slide_pocket_z',
    'back_slide_right_rail',
    'back_slide_right_rail_d',
    'back_slide_right_rail_w',
    'back_slide_stop_h',
    'back_slide_stop_w',
    'back_slide_stop_x',
    'back_slide_stop_z_offset',
    'body_posts',
    'bottom_th',
    'c',
    'canvas_h',
    'canvas_w',
    'case_h',
    'cl',
    'corner_r',
    'corner_style',
    'cw',
    'draw_feature_tag',
    'draw_full_wall_legend',
    'draw_preview_layer_badge',
    'draw_selected_overlay',
    'drawing_bottom',
    'drawing_left',
    'drawing_right',
    'drawing_top',
    'estimate_preview_text_box',
    'flatten_preview_points',
    'front_panel_enabled',
    'front_panel_h',
    'front_panel_mount',
    'front_panel_w',
    'front_panel_x',
    'front_panel_z',
    'front_slide_bottom_stop',
    'front_slide_left_rail',
    'front_slide_left_rail_d',
    'front_slide_left_rail_w',
    'front_slide_pocket_h',
    'front_slide_pocket_w',
    'front_slide_pocket_x',
    'front_slide_pocket_z',
    'front_slide_right_rail',
    'front_slide_right_rail_d',
    'front_slide_right_rail_w',
    'front_slide_stop_h',
    'front_slide_stop_w',
    'front_slide_stop_x',
    'front_slide_stop_z_offset',
    'is_preview_selected',
    'legend_h',
    'lid_inside_preview',
    'max_wall',
    'normalize_feature_mode',
    'panel_clearance',
    'panel_rail_w',
    'params',
    'post_d',
    'post_offset',
    'preview_feature_style',
    'preview_layer_kind',
    'preview_layer_text_color',
    'preview_points_bbox',
    'preview_text_color',
    'rotate_preview_points',
    'show_body_preview',
    'wall_back',
    'wall_front',
    'wall_left',
    'wall_right',
)

@dataclass(frozen=True)
class SingleProjectionContext(PreviewRendererContext):
    @classmethod
    def build(cls, namespace: Mapping[str, Any]) -> "SingleProjectionContext":
        base = PreviewRendererContext.from_namespace('single', namespace, SINGLE_REQUIRED_KEYS)
        return cls(renderer_name=base.renderer_name, _values=base._values)
