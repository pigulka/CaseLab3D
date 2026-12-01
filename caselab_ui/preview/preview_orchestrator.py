"""Finalny orkiestrator podglądu CaseLab 3D — FIX278W1120.

Centralizuje pełny przepływ renderowania bez pobierania przypadkowych danych
z ``locals()``. Specjalizowane renderery oraz jawne kontrakty kontekstów pozostają
bez zmian funkcjonalnych.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any
import copy
import logging
import weakref


_LOGGER = logging.getLogger(__name__)


class PreviewOrchestrator:
    """Koordynuje odczyt parametrów, wybór widoku, renderery i nakładki."""

    def __init__(self, app: Any) -> None:
        # R9.8A: UIStateManager przechowuje orkiestrator jako wartość
        # WeakKeyDictionary. Orkiestrator nie może więc utrzymywać silnej
        # referencji do własnego klucza ``app``.
        self._app_ref: weakref.ReferenceType[Any] = weakref.ref(app)

    @property
    def app(self) -> Any | None:
        """Zwraca aktywną aplikację bez przedłużania jej lifecycle."""
        return self._app_ref()

    @staticmethod
    def _log_unexpected_render_error(app: Any, context: str, exc: Exception) -> None:
        """Loguje błąd renderera bez ryzyka wtórnego przerwania pętli UI."""
        try:
            log_exception = getattr(app, "log_exception", None)
            if callable(log_exception):
                log_exception(context, exc)
            else:
                _LOGGER.error(
                    context,
                    exc_info=(type(exc), exc, exc.__traceback__),
                )
        except Exception as log_exc:
            _LOGGER.error(
                "%s | app.log_exception failed: %r",
                context,
                log_exc,
                exc_info=(type(exc), exc, exc.__traceback__),
            )

    @staticmethod
    def _draw_unexpected_render_error(app: Any, exc: Exception) -> None:
        """Pokazuje nieinwazyjny komunikat błędu, jeśli Canvas nadal istnieje."""
        try:
            canvas = getattr(app, "preview_canvas", None)
            if canvas is None:
                return
            canvas.create_text(
                12,
                12,
                text="Podgląd chwilowo wstrzymany",
                anchor="nw",
                font=("Segoe UI", 11, "bold"),
                fill="#a00000",
            )
            canvas.create_text(
                12,
                38,
                text=(
                    "Wystąpił błąd podczas odświeżania podglądu.\n"
                    "Aplikacja może pracować dalej; szczegóły zapisano w logu.\n\n"
                    f"Szczegóły: {exc}"
                ),
                anchor="nw",
                font=("Segoe UI", 9),
                fill="#a00000",
            )
        except Exception as draw_exc:
            # Nie pozwalamy, aby błąd diagnostycznego komunikatu Canvas
            # przesłonił pierwotną awarię renderera.
            PreviewOrchestrator._log_unexpected_render_error(
                app,
                "PreviewOrchestrator.render [error-overlay]",
                draw_exc,
            )

    def render(self) -> None:
        """Uruchamia pełny pipeline i izoluje nieoczekiwany błąd renderera."""
        app = self._app_ref()
        if app is None:
            return

        try:
            self._render_impl()
        except Exception as exc:
            # R9.8D: PreviewScheduler celowo propaguje błędy callbacku.
            # Granicą izolacji jest więc PreviewOrchestrator: zapisujemy pełny
            # traceback i nie pozwalamy pojedynczemu refreshowi przerwać Tk.
            app._last_preview_error = str(exc)
            self._log_unexpected_render_error(
                app,
                "PreviewOrchestrator.render [render_pipeline]",
                exc,
            )
            self._draw_unexpected_render_error(app, exc)
            return

    def _render_impl(self) -> None:
        app = self._app_ref()
        if app is None:
            # Spóźniony callback po rozpoczęciu shutdownu nie powinien
            # odwoływać się do zniszczonego drzewa Tk.
            return

        self = app  # Zachowuje kompatybilność istniejącego kodu rendererów.
        """Rysuje prosty widok z góry obudowy na Canvas.

        Ważne:
        Podgląd działa w czasie pisania. Dlatego podczas edycji pole może być chwilowo puste.
        W takiej sytuacji nie pokazujemy okna błędu, tylko informację na podglądzie.
        Pełna walidacja zostaje przy generowaniu SCAD/STL i przy dodawaniu otworu.
        """
        c = self.preview_canvas
        c.delete("all")
        self.preview_hitboxes = []
        self._preview_image_refs = []

        render_stage = "read_params"
        try:
            # R9.8C: renderer konsumuje wyłącznie odłączoną migawkę parametrów.
            # Normalizacja więzów i naprawa położeń otworów należą do ścieżek
            # mutacji użytkownika / wczytywania projektu, nigdy do renderowania.
            params = copy.deepcopy(self.read_params())

            render_stage = "update_case_dimension_summary"
            self.update_case_dimension_summary()

            if str(params.get("case_shape", "prostokątna")).lower() in ["okrągła", "okragla", "round", "circle"]:
                render_stage = "draw_round_preview"
                self.draw_round_preview(params)
                return

            render_stage = "resolve_projection"
            projection_now = str(self.main_preview_projection.get() or "auto").strip().lower()
            if projection_now in ["przekrój x", "przekroj x", "section x", "przekrój y", "przekroj y", "section y"]:
                axis = "x" if projection_now.endswith("x") else "y"
                render_stage = f"draw_section_preview:{axis}"
                self.draw_section_preview(params, axis)
                return
        except ValueError as e:
            # Chwilowo niepoprawna liczba podczas edycji jest oczekiwanym
            # stanem wejścia i nie powinna zaśmiecać technicznego logu.
            self._last_preview_error = str(e)
            c.create_text(
                12,
                12,
                text="Podgląd chwilowo wstrzymany",
                anchor="nw",
                font=("Segoe UI", 11, "bold"),
                fill="#a00000"
            )
            c.create_text(
                12,
                38,
                text=(
                    "To normalne podczas edycji, np. gdy pole jest puste.\n"
                    "Wpisz liczbę, a podgląd sam się odświeży.\n\n"
                    f"Szczegóły: {e}"
                ),
                anchor="nw",
                font=("Segoe UI", 9),
                fill="#a00000"
            )
            return
        except Exception as e:
            # R9.8D: błąd programistyczny / rendererowy nie może zniknąć jako
            # „normalna edycja”. Rejestrujemy wyjątek z pełnym tracebackiem,
            # ale nadal izolujemy awarię pojedynczego odświeżenia podglądu.
            self._last_preview_error = str(e)
            PreviewOrchestrator._log_unexpected_render_error(
                self,
                f"PreviewOrchestrator.render [{render_stage}]",
                e,
            )
            PreviewOrchestrator._draw_unexpected_render_error(self, e)
            return

        # FIX239O: techniczny pseudo-3D jest wyłączony na stałe.
        # Pozostawiamy zmienną tylko dla zgodności ze starszymi konfiguracjami,
        # ale główny podgląd zawsze przechodzi przez stabilne rzuty 2D/techniczne.
        try:
            if hasattr(self, "preview_3d_enabled") and self.preview_3d_enabled.get():
                self.preview_3d_enabled.set(0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX278W910: jedna niemodyfikowalna migawka danych wejściowych podglądu.
        # Na tym etapie kontekst nie zmienia kolejności ani sposobu rysowania;
        # stabilizuje tylko wspólne dane wejściowe przed dalszym podziałem renderera.
        from caselab_ui.preview.render_context import build_preview_render_context
        preview_context = build_preview_render_context(self, params)
        from caselab_app.ui_state_manager import ui_state_manager
        ui_state_manager.set_preview_render_context(self, preview_context)

        # FIX193A: lokalne flagi widoczności muszą istnieć w każdej ścieżce draw_preview.
        show_body_preview = preview_context.show_body
        show_lid_preview = preview_context.show_lid
        lid_inside_preview = preview_context.show_lid_inside
        body_bottom_preview = preview_context.show_body_bottom
        show_front_preview = preview_context.show_front
        show_back_preview = preview_context.show_back
        show_left_preview = preview_context.show_left
        show_right_preview = preview_context.show_right

        # FIX193C:
        # Ukryty widok ma naprawdę zniknąć z podglądu.
        # Nie rysujemy prostokąta ani napisu "visible=false", bo przy zoomie wchodziło to na BODY.
        def draw_hidden_preview_placeholder(title, x0, y0, x1, y1, reason="visible = false"):
            return

        cw = preview_context.case_w
        cl = preview_context.case_l
        case_h = preview_context.case_h
        # FIX266D: stan i poziom podziału dla głównego technicznego podglądu 2D.
        two_halves_preview = self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID"))
        shell_split_z_preview = max(0.0, min(case_h, float(params.get("shell_split_z", case_h / 2.0))))
        lid_style = params.get("lid_style", "flat")
        lid_gap = float(params.get("lid_gap", 0))
        lid_rim_wall = float(params.get("lid_rim_wall", 0))
        lid_mount_holes = bool(params.get("lid_mount_holes", True))
        lid_posts = bool(params.get("lid_posts", False))
        lid_snaps = bool(params.get("lid_snaps", False))
        lid_snap_w = float(params.get("lid_snap_w", 8))
        lid_snap_d = float(params.get("lid_snap_d", 1.2))
        lid_top_edge = float(params.get("lid_top_edge", 0))
        body_posts = bool(params.get("body_posts", True))
        body_snap_receivers = bool(params.get("body_snap_receivers", False))
        body_snap_clearance = float(params.get("body_snap_clearance", 0.3))

        front_panel_enabled = bool(params.get("front_panel_enabled", False))
        back_panel_enabled = bool(params.get("back_panel_enabled", False))
        front_panel_mount = params.get("front_panel_mount", "wpuszczany od przodu")
        back_panel_mount = params.get("back_panel_mount", "wpuszczany od przodu")
        front_panel_w = float(params.get("front_panel_w", 0))
        front_panel_h = float(params.get("front_panel_h", 0))
        front_panel_z = float(params.get("front_panel_z", 0))
        front_panel_x = float(params.get("front_panel_x", 0))
        front_slide_pocket_w = float(params.get("front_slide_pocket_w", front_panel_w))
        front_slide_pocket_h = float(params.get("front_slide_pocket_h", front_panel_h))
        front_slide_rail_w = float(params.get("front_slide_rail_w", params.get("panel_rail_w", 2.0)))
        front_slide_left_rail = bool(params.get("front_slide_left_rail", True))
        front_slide_right_rail = bool(params.get("front_slide_right_rail", True))
        front_slide_left_rail_w = float(params.get("front_slide_left_rail_w", front_slide_rail_w))
        front_slide_right_rail_w = float(params.get("front_slide_right_rail_w", front_slide_rail_w))
        front_slide_rail_d = float(params.get("front_slide_rail_d", params.get("panel_rail_d", 1.6)))
        front_slide_left_rail_d = float(params.get("front_slide_left_rail_d", front_slide_rail_d))
        front_slide_right_rail_d = float(params.get("front_slide_right_rail_d", front_slide_rail_d))
        front_slide_pocket_x = float(params.get("front_slide_pocket_x", front_panel_x))
        front_slide_pocket_z = float(params.get("front_slide_pocket_z", front_panel_z))
        front_slide_bottom_stop = bool(params.get("front_slide_bottom_stop", True))
        front_slide_stop_w = float(params.get("front_slide_stop_w", front_slide_pocket_w))
        front_slide_stop_x = float(params.get("front_slide_stop_x", front_slide_pocket_x))
        front_slide_stop_z_offset = float(params.get("front_slide_stop_z_offset", 0))
        front_slide_stop_h = float(params.get("front_slide_stop_h", max(front_slide_left_rail_w, front_slide_right_rail_w)))
        # FIX239A: panel i kieszeń/szyny są rozdzielone.
        # Podgląd prowadnic używa pól front_slide_pocket_*, a nie pozycji panelu.
        # Wycięcie ściany w trybie wsuwanym nadal liczy się od aktualnego panelu
        # w generatorze SCAD, żeby ściana odbudowywała się po zmianie wymiaru panelu.
        back_panel_w = float(params.get("back_panel_w", 0))
        back_panel_h = float(params.get("back_panel_h", 0))
        back_panel_z = float(params.get("back_panel_z", 0))
        back_panel_x = float(params.get("back_panel_x", 0))
        back_slide_pocket_w = float(params.get("back_slide_pocket_w", back_panel_w))
        back_slide_pocket_h = float(params.get("back_slide_pocket_h", back_panel_h))
        back_slide_rail_w = float(params.get("back_slide_rail_w", params.get("panel_rail_w", 2.0)))
        back_slide_left_rail = bool(params.get("back_slide_left_rail", True))
        back_slide_right_rail = bool(params.get("back_slide_right_rail", True))
        back_slide_left_rail_w = float(params.get("back_slide_left_rail_w", back_slide_rail_w))
        back_slide_right_rail_w = float(params.get("back_slide_right_rail_w", back_slide_rail_w))
        back_slide_rail_d = float(params.get("back_slide_rail_d", params.get("panel_rail_d", 1.6)))
        back_slide_left_rail_d = float(params.get("back_slide_left_rail_d", back_slide_rail_d))
        back_slide_right_rail_d = float(params.get("back_slide_right_rail_d", back_slide_rail_d))
        back_slide_pocket_x = float(params.get("back_slide_pocket_x", back_panel_x))
        back_slide_pocket_z = float(params.get("back_slide_pocket_z", back_panel_z))
        back_slide_bottom_stop = bool(params.get("back_slide_bottom_stop", True))
        back_slide_stop_w = float(params.get("back_slide_stop_w", back_slide_pocket_w))
        back_slide_stop_x = float(params.get("back_slide_stop_x", back_slide_pocket_x))
        back_slide_stop_z_offset = float(params.get("back_slide_stop_z_offset", 0))
        back_slide_stop_h = float(params.get("back_slide_stop_h", max(back_slide_left_rail_w, back_slide_right_rail_w)))
        # FIX239A: panel i kieszeń/szyny są rozdzielone.
        # Podgląd prowadnic używa pól back_slide_pocket_*, a nie pozycji panelu.
        panel_clearance = float(params.get("panel_clearance", 0))
        panel_rail_w = float(params.get("panel_rail_w", 2.0))
        # FIX238N: podgląd pokazuje prowadnice jako oparte o podłogę body.
        # W SCAD mają dodatkowe techniczne wtopienie -0.2 mm w dno dla druku.
        bottom_th = float(params.get("bottom", 0))
        lid_rim_h_preview = float(params.get("lid_rim_h", 0))
        panel_guide_top_clearance_preview = float(params.get("panel_guide_top_clearance", 0))
        panel_lid_rim_clear_h_preview = (
            lid_rim_h_preview + panel_guide_top_clearance_preview
            if str(params.get("lid_style", "flat")) == "inner_rim"
            else panel_guide_top_clearance_preview
        )
        slide_floor_z = bottom_th
        rail_floor_overlap_preview = 0.2
        # FIX238O: dla podglądu Z kieszeni oznacza podniesienie startu szyny/kieszeni
        # względem górnej powierzchni dna body. Z=0 => start na podłodze body.
        front_slide_floor_z = bottom_th + max(front_slide_pocket_z, 0.0)
        back_slide_floor_z = bottom_th + max(back_slide_pocket_z, 0.0)
        panel_pocket_top_limit_preview = max(bottom_th + 0.1, case_h - panel_lid_rim_clear_h_preview)
        front_slide_top_z = min(panel_pocket_top_limit_preview, front_slide_floor_z + max(front_slide_pocket_h, 0.1))
        back_slide_top_z = min(panel_pocket_top_limit_preview, back_slide_floor_z + max(back_slide_pocket_h, 0.1))
        slide_top_z = max(slide_floor_z + 0.1, case_h - panel_lid_rim_clear_h_preview)

        wall_front = float(params["wall_front"])
        wall_back = float(params["wall_back"])
        wall_left = float(params["wall_left"])
        wall_right = float(params["wall_right"])
        corner_style = params.get("corner_style", "round")
        corner_r = float(params.get("corner_r", 0))
        max_wall = max(wall_front, wall_back, wall_left, wall_right)
        post_offset = float(params["post_offset"])
        post_d = float(params["post_d"])

        # FIX278W1100: układ automatycznego podglądu i transformacje osi są
        # budowane przez osobny, jawny kontekst zamiast rozproszonego bloku lokalnego.
        from caselab_ui.preview.auto_layout_context import build_auto_preview_layout
        auto_layout = build_auto_preview_layout(self, c, cw, cl, case_h)

        canvas_w = auto_layout.canvas_w
        canvas_h = auto_layout.canvas_h
        legend_h = 12  # Stała wysokość legendy zgodna z AutoPreviewLayout.
        drawing_left = auto_layout.drawing_left
        drawing_right = auto_layout.drawing_right
        drawing_top = auto_layout.drawing_top
        drawing_bottom = auto_layout.drawing_bottom
        top_view_top = auto_layout.top_view_top
        top_view_bottom = auto_layout.top_view_bottom
        body_view_left = auto_layout.body_view_left
        body_view_right = auto_layout.body_view_right
        top_view_left = auto_layout.top_view_left
        top_view_right = auto_layout.top_view_right
        center_left = auto_layout.center_left
        center_right = auto_layout.center_right
        scale = auto_layout.scale
        cx = auto_layout.cx
        cy = auto_layout.cy
        sx = auto_layout.sx
        sy = auto_layout.sy
        rect_from_center = auto_layout.rect_from_center
        body_bbox = auto_layout.body_bbox
        body_px1, body_py1, body_px2, body_py2 = body_bbox
        tight_body_left = auto_layout.tight_body_left
        tight_body_right = auto_layout.tight_body_right
        tight_body_top = auto_layout.tight_body_top
        tight_body_bottom = auto_layout.tight_body_bottom
        preview_view_offsets = auto_layout.preview_view_offsets
        apply_preview_view_offset = auto_layout.apply_preview_view_offset
        lid_view_left = auto_layout.lid_view_left
        lid_view_right = auto_layout.lid_view_right
        lid_view_top = auto_layout.lid_view_top
        lid_view_bottom = auto_layout.lid_view_bottom
        lid_preview_pad = auto_layout.lid_preview_pad
        lid_preview_label_h = auto_layout.lid_preview_label_h

        from caselab_ui.preview.interaction_helpers import (
            add_preview_hitbox as _add_preview_hitbox,
            is_preview_selected as _is_preview_selected,
            resolve_selected_text_index,
        )

        def add_preview_hitbox(kind, data, bbox, label="", pad=4):
            return _add_preview_hitbox(
                self, kind, data, bbox, label=label, pad=pad, scale=scale
            )

        def is_preview_selected(kind, **data):
            return _is_preview_selected(self, kind, **data)

        selected_text_index = resolve_selected_text_index(self)

        from caselab_ui.preview.feature_style_helpers import (
            apply_preview_layer_style,
            estimate_preview_text_box,
            flatten_preview_points,
            normalize_feature_mode,
            preview_feature_style,
            preview_layer_kind,
            preview_layer_text_color,
            preview_points_bbox,
            preview_text_color,
            rotate_preview_points,
            draw_preview_layer_badge as _draw_preview_layer_badge,
            draw_full_wall_legend as _draw_full_wall_legend,
            draw_feature_tag as _draw_feature_tag,
        )

        def draw_preview_layer_badge(bbox, layer_kind):
            return _draw_preview_layer_badge(c, bbox, layer_kind)

        def draw_full_wall_legend(x, y):
            return _draw_full_wall_legend(c, x, y)

        from caselab_ui.preview.selection_overlay_renderer import SelectionOverlayRenderer

        selection_overlay_renderer = SelectionOverlayRenderer(c, self)
        draw_selected_overlay = selection_overlay_renderer.draw

        def draw_feature_tag(px, py, feature_style, selected=False, anchor="center"):
            return _draw_feature_tag(c, px, py, feature_style, selected=selected, anchor=anchor)

        from caselab_ui.preview.shape_helpers import (
            chamfer_rect_points as _chamfer_rect_points,
            poly_points_from_mm as _poly_points_from_mm,
            rect_poly_points,
            rounded_rect_points as _rounded_rect_points,
            trapezoid_points,
            usb_b_points,
        )

        def rounded_rect_points(x, y, w, h, r, steps=6):
            return _rounded_rect_points(x, y, w, h, r, sx=sx, sy=sy, steps=steps)

        def chamfer_rect_points(x, y, w, h, r):
            return _chamfer_rect_points(x, y, w, h, r, sx=sx, sy=sy)

        def poly_points_from_mm(points):
            return _poly_points_from_mm(points, sx=sx, sy=sy)

        from caselab_ui.preview.primitive_renderers import (
            draw_case_shape as _draw_case_shape,
            draw_hole_shape as _draw_hole_shape,
        )

        def draw_case_shape(x, y, w, h, style, r, outline, width=2, dash=None, fill=""):
            return _draw_case_shape(
                c, x, y, w, h, style, r, outline,
                rect_from_center=rect_from_center,
                rounded_rect_points=rounded_rect_points,
                chamfer_rect_points=chamfer_rect_points,
                width=width, dash=dash, fill=fill,
            )

        def draw_hole_shape(x, y, w, h, hole_type, radius, outline, width=2, dash=None, fill=""):
            return _draw_hole_shape(
                c, x, y, w, h, hole_type, radius, outline,
                rect_from_center=rect_from_center,
                rounded_rect_points=rounded_rect_points,
                poly_points_from_mm=poly_points_from_mm,
                usb_b_points=usb_b_points,
                trapezoid_points=trapezoid_points,
                width=width, dash=dash, fill=fill,
            )

        from caselab_ui.preview.transform_projection_helpers import (
            normalize_single_projection_mode as _normalize_single_projection_mode,
        )

        def get_single_projection_mode():
            try:
                value = self.main_preview_projection.get()
            except Exception:
                value = "auto"
            return _normalize_single_projection_mode(value)

        single_projection_mode = get_single_projection_mode()
        _selected_for_card = getattr(self, "preview_selected_element", None)
        _selected_kind_for_card = (
            str(_selected_for_card.get("kind", "")).strip().lower()
            if isinstance(_selected_for_card, dict) else ""
        )
        _single_card_active = (
            single_projection_mode != "auto"
            and _selected_kind_for_card in {"hole", "text", "panel", "pcb_board", "post"}
        )
        _single_card_column_w = 0.0
        _single_drawing_left = drawing_left
        if _single_card_active and float(canvas_w) >= 700.0:
            _single_card_column_w = min(292.0, max(248.0, float(canvas_w) * 0.31))
            _single_drawing_left = min(
                float(drawing_right) - 320.0,
                float(drawing_left) + _single_card_column_w,
            )

        from caselab_ui.preview.context_contracts import SingleProjectionContext
        _single_projection_context = SingleProjectionContext.build({
                        'add_preview_hitbox': add_preview_hitbox,
                        'apply_preview_layer_style': apply_preview_layer_style,
                        'back_panel_enabled': back_panel_enabled,
                        'back_panel_h': back_panel_h,
                        'back_panel_mount': back_panel_mount,
                        'back_panel_w': back_panel_w,
                        'back_panel_x': back_panel_x,
                        'back_panel_z': back_panel_z,
                        'back_slide_bottom_stop': back_slide_bottom_stop,
                        'back_slide_left_rail': back_slide_left_rail,
                        'back_slide_left_rail_d': back_slide_left_rail_d,
                        'back_slide_left_rail_w': back_slide_left_rail_w,
                        'back_slide_pocket_h': back_slide_pocket_h,
                        'back_slide_pocket_w': back_slide_pocket_w,
                        'back_slide_pocket_x': back_slide_pocket_x,
                        'back_slide_pocket_z': back_slide_pocket_z,
                        'back_slide_right_rail': back_slide_right_rail,
                        'back_slide_right_rail_d': back_slide_right_rail_d,
                        'back_slide_right_rail_w': back_slide_right_rail_w,
                        'back_slide_stop_h': back_slide_stop_h,
                        'back_slide_stop_w': back_slide_stop_w,
                        'back_slide_stop_x': back_slide_stop_x,
                        'back_slide_stop_z_offset': back_slide_stop_z_offset,
                        'body_posts': body_posts,
                        'bottom_th': bottom_th,
                        'c': c,
                        'canvas_h': canvas_h,
                        'canvas_w': canvas_w,
                        'case_h': case_h,
                        'cl': cl,
                        'corner_r': corner_r,
                        'corner_style': corner_style,
                        'cw': cw,
                        'draw_feature_tag': draw_feature_tag,
                        'draw_full_wall_legend': draw_full_wall_legend,
                        'draw_preview_layer_badge': draw_preview_layer_badge,
                        'draw_selected_overlay': draw_selected_overlay,
                        'drawing_bottom': drawing_bottom,
                        'drawing_left': _single_drawing_left,
                        'drawing_right': drawing_right,
                        'drawing_top': drawing_top,
                        'estimate_preview_text_box': estimate_preview_text_box,
                        'flatten_preview_points': flatten_preview_points,
                        'front_panel_enabled': front_panel_enabled,
                        'front_panel_h': front_panel_h,
                        'front_panel_mount': front_panel_mount,
                        'front_panel_w': front_panel_w,
                        'front_panel_x': front_panel_x,
                        'front_panel_z': front_panel_z,
                        'front_slide_bottom_stop': front_slide_bottom_stop,
                        'front_slide_left_rail': front_slide_left_rail,
                        'front_slide_left_rail_d': front_slide_left_rail_d,
                        'front_slide_left_rail_w': front_slide_left_rail_w,
                        'front_slide_pocket_h': front_slide_pocket_h,
                        'front_slide_pocket_w': front_slide_pocket_w,
                        'front_slide_pocket_x': front_slide_pocket_x,
                        'front_slide_pocket_z': front_slide_pocket_z,
                        'front_slide_right_rail': front_slide_right_rail,
                        'front_slide_right_rail_d': front_slide_right_rail_d,
                        'front_slide_right_rail_w': front_slide_right_rail_w,
                        'front_slide_stop_h': front_slide_stop_h,
                        'front_slide_stop_w': front_slide_stop_w,
                        'front_slide_stop_x': front_slide_stop_x,
                        'front_slide_stop_z_offset': front_slide_stop_z_offset,
                        'is_preview_selected': is_preview_selected,
                        'legend_h': legend_h,
                        'lid_inside_preview': lid_inside_preview,
                        'max_wall': max_wall,
                        'normalize_feature_mode': normalize_feature_mode,
                        'panel_clearance': panel_clearance,
                        'panel_rail_w': panel_rail_w,
                        'params': params,
                        'post_d': post_d,
                        'post_offset': post_offset,
                        'preview_feature_style': preview_feature_style,
                        'preview_layer_kind': preview_layer_kind,
                        'preview_layer_text_color': preview_layer_text_color,
                        'preview_points_bbox': preview_points_bbox,
                        'preview_text_color': preview_text_color,
                        'rotate_preview_points': rotate_preview_points,
                        'show_body_preview': show_body_preview,
                        'wall_back': wall_back,
                        'wall_front': wall_front,
                        'wall_left': wall_left,
                        'wall_right': wall_right,
                    })

        def draw_single_projection(view_name):
            """Delegat pełnego pojedynczego rzutu do osobnego renderera."""
            from caselab_ui.preview.single_projection_renderer import (
                draw_single_projection as _draw_single_projection,
            )
            return _draw_single_projection(
                self,
                _single_projection_context,
                view_name,
            )

        if single_projection_mode != "auto":
            if draw_single_projection(single_projection_mode):
                # FIX236C: linijka działa także w pełnych rzutach edycyjnych.
                self.draw_preview_ruler_overlay()
                # FIX278W1705A: ta sama edytowalna karta zaznaczenia działa
                # również w każdym pełnym pojedynczym rzucie.
                from caselab_ui.preview.selected_dimension_overlay import (
                    prepare_single_projection_dimension_overlay,
                    draw_selected_dimension_overlay,
                )
                prepare_single_projection_dimension_overlay(
                    self, canvas_w, canvas_h, single_projection_mode
                )
                if _single_card_active and _single_card_column_w > 0.0:
                    self.preview_selected_dimension_slot = {
                        "x": 8.0,
                        "y": 56.0,
                        "max_width": max(228.0, _single_card_column_w - 18.0),
                        "single_projection": single_projection_mode,
                    }
                draw_selected_dimension_overlay(self, params, canvas_w, canvas_h)
                # FIX231: ciche odświeżanie podglądu — bez spamowania logu.
                return

        # Tło i tytuł.
        visible_parts = []
        if show_body_preview:
            visible_parts.append("body/top")
        if show_lid_preview:
            visible_parts.append("lid")
        wall_parts = []
        if show_front_preview:
            wall_parts.append("front")
        if show_back_preview:
            wall_parts.append("back")
        if show_left_preview:
            wall_parts.append("left")
        if show_right_preview:
            wall_parts.append("right")
        if wall_parts:
            visible_parts.append("ściany " + "/".join(wall_parts))
        visible_title = " + ".join(visible_parts) if visible_parts else "brak widocznych części"
        from caselab_ui.preview.responsive_header_renderer import draw_responsive_preview_header as _draw_preview_header

        def draw_responsive_preview_header():
            return _draw_preview_header(
                self,
                canvas=c,
                canvas_w=canvas_w,
                visible_title=visible_title,
                two_halves_preview=two_halves_preview,
                shell_split_z_preview=shell_split_z_preview,
                case_w=cw,
                case_l=cl,
                wall_front=wall_front,
                wall_back=wall_back,
                wall_left=wall_left,
                wall_right=wall_right,
                params=params,
            )

        # FIX278W8: nagłówek rysujemy na końcu jako overlay, żeby model go nie przykrywał.
        # FIX254J: szybki okrągły przycisk SCAD > — jeszcze niżej domyślnie i z możliwością przesuwania.
        try:
            pos = getattr(self, "preview_quick_scad_button_pos", None)
            if not isinstance(pos, dict):
                cfg_pos = {}
                try:
                    cfg_pos = (getattr(self, "app_config", {}) or {}).get("preview_quick_scad_button_pos", {}) or {}
                except Exception:
                    cfg_pos = {}
                # FIX256C:
                # Nowa pozycja domyślna przycisku SCAD > jest niżej.
                # Jeżeli w configu została tylko stara domyślna pozycja Y=72,
                # traktujemy ją jako niezmienioną przez użytkownika i przenosimy na Y=118.
                try:
                    if abs(float(cfg_pos.get("x", 12)) - 12.0) < 0.01 and abs(float(cfg_pos.get("y", 118)) - 72.0) < 0.01:
                        cfg_pos = {"x": 12, "y": 118}
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                pos = {"x": float(cfg_pos.get("x", 12)), "y": float(cfg_pos.get("y", 118))}
                self.preview_quick_scad_button_pos = dict(pos)
            bx1 = float(pos.get("x", 12) or 12)
            by1 = float(pos.get("y", 118) or 72)
            bx2 = bx1 + 64
            by2 = by1 + 32
            # Gdy okno zmieni rozmiar, trzymaj przycisk w obrębie płótna.
            try:
                bx1 = max(2.0, min(bx1, max(float(canvas_w) - 70.0, 2.0)))
                by1 = max(2.0, min(by1, max(float(canvas_h) - 36.0, 2.0)))
                bx2 = bx1 + 64
                by2 = by1 + 32
                self.preview_quick_scad_button_pos = {"x": bx1, "y": by1}
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.preview_quick_scad_button_bbox = (bx1, by1, bx2, by2)
            hovered = bool(getattr(self, "preview_quick_scad_button_hover", False))
            pressed = bool(getattr(self, "preview_quick_scad_button_pressed", False))
            fill = "#1d4ed8" if pressed else ("#3b82f6" if hovered else "#2563eb")
            outline = "#0f172a" if pressed else ("#1d4ed8" if hovered else "#1e40af")
            text_fill = "#ffffff"
            dy_btn = 1 if pressed else 0
            shadow_fill = "#94a3b8" if hovered else "#cbd5e1"
            c.create_oval(bx1 + 2, by1 + 3, bx2 + 2, by2 + 3, fill=shadow_fill, outline="")
            c.create_oval(bx1, by1 + dy_btn, bx2, by2 + dy_btn, fill=fill, outline=outline, width=3 if hovered or pressed else 2)
            c.create_text((bx1 + bx2) / 2, (by1 + by2) / 2 + dy_btn, text="SCAD >", fill=text_fill, font=("Segoe UI", 8, "bold"))
            hint = "kliknij / przeciągnij" if hovered else "przeciągnij"
            c.create_text((bx1 + bx2) / 2, by2 + 8, text=hint, fill=("#1d4ed8" if hovered else "#475569"), font=("Segoe UI", 7, "bold" if hovered else "normal"))
        except Exception:
            self.preview_quick_scad_button_bbox = None
        # FIX278W1090: kompletny automatyczny renderer BODY poza CaseLabApp.
        from caselab_ui.preview.context_contracts import BodyTopViewContext
        _body_top_context = BodyTopViewContext.build({
                        'add_preview_hitbox': add_preview_hitbox,
                        'back_panel_enabled': back_panel_enabled,
                        'body_bottom_preview': body_bottom_preview,
                        'body_snap_clearance': body_snap_clearance,
                        'body_snap_receivers': body_snap_receivers,
                        'c': c,
                        'cl': cl,
                        'corner_r': corner_r,
                        'corner_style': corner_style,
                        'cw': cw,
                        'draw_case_shape': draw_case_shape,
                        'draw_feature_tag': draw_feature_tag,
                        'draw_hole_shape': draw_hole_shape,
                        'draw_preview_layer_badge': draw_preview_layer_badge,
                        'draw_selected_overlay': draw_selected_overlay,
                        'estimate_preview_text_box': estimate_preview_text_box,
                        'flatten_preview_points': flatten_preview_points,
                        'front_panel_enabled': front_panel_enabled,
                        'is_preview_selected': is_preview_selected,
                        'lid_snap_d': lid_snap_d,
                        'lid_snap_w': lid_snap_w,
                        'max_wall': max_wall,
                        'normalize_feature_mode': normalize_feature_mode,
                        'params': params,
                        'preview_feature_style': preview_feature_style,
                        'preview_layer_kind': preview_layer_kind,
                        'preview_layer_text_color': preview_layer_text_color,
                        'preview_points_bbox': preview_points_bbox,
                        'rect_from_center': rect_from_center,
                        'rotate_preview_points': rotate_preview_points,
                        'scale': scale,
                        'selected_text_index': selected_text_index,
                        'sx': sx,
                        'sy': sy,
                        'tight_body_bottom': tight_body_bottom,
                        'tight_body_left': tight_body_left,
                        'tight_body_right': tight_body_right,
                        'tight_body_top': tight_body_top,
                        'wall_back': wall_back,
                        'wall_front': wall_front,
                        'wall_left': wall_left,
                        'wall_right': wall_right,
                        'back_panel_mount': back_panel_mount,
                        'back_panel_w': back_panel_w,
                        'back_panel_x': back_panel_x,
                        'back_slide_bottom_stop': back_slide_bottom_stop,
                        'back_slide_left_rail': back_slide_left_rail,
                        'back_slide_left_rail_d': back_slide_left_rail_d,
                        'back_slide_left_rail_w': back_slide_left_rail_w,
                        'back_slide_pocket_w': back_slide_pocket_w,
                        'back_slide_pocket_x': back_slide_pocket_x,
                        'back_slide_right_rail': back_slide_right_rail,
                        'back_slide_right_rail_d': back_slide_right_rail_d,
                        'back_slide_right_rail_w': back_slide_right_rail_w,
                        'back_slide_stop_w': back_slide_stop_w,
                        'back_slide_stop_x': back_slide_stop_x,
                        'body_posts': body_posts,
                        'front_panel_mount': front_panel_mount,
                        'front_panel_w': front_panel_w,
                        'front_panel_x': front_panel_x,
                        'front_slide_bottom_stop': front_slide_bottom_stop,
                        'front_slide_left_rail': front_slide_left_rail,
                        'front_slide_left_rail_d': front_slide_left_rail_d,
                        'front_slide_left_rail_w': front_slide_left_rail_w,
                        'front_slide_pocket_w': front_slide_pocket_w,
                        'front_slide_pocket_x': front_slide_pocket_x,
                        'front_slide_right_rail': front_slide_right_rail,
                        'front_slide_right_rail_d': front_slide_right_rail_d,
                        'front_slide_right_rail_w': front_slide_right_rail_w,
                        'front_slide_stop_w': front_slide_stop_w,
                        'front_slide_stop_x': front_slide_stop_x,
                        'panel_rail_w': panel_rail_w,
                        'post_d': post_d,
                        'post_offset': post_offset,
                    })
        from caselab_ui.preview.body_top_view_renderer import draw_body_top_view as _draw_body_top_view
        _body_top_artifacts = _draw_body_top_view(self, _body_top_context)
        preview_holes = _body_top_artifacts.get("preview_holes", [])
        inner_w = _body_top_artifacts.get("inner_w", 0.0)
        inner_l = _body_top_artifacts.get("inner_l", 0.0)
        inner_x = _body_top_artifacts.get("inner_x", 0.0)
        inner_y = _body_top_artifacts.get("inner_y", 0.0)
        selected_hole_index = _body_top_artifacts.get("selected_hole_index")
        selected_hole_group_id = _body_top_artifacts.get("selected_hole_group_id")

        # Osobny podgląd pokrywki obok widoku dolnej części.
        # To będzie docelowe miejsce do późniejszej edycji pokrywki.
        def draw_lid_hole_in_top_view(px, py, pw, ph, hole_type, radius_px, outline, width=2, dash=None, fill="", rotate_deg=0.0):
            """Rysuje otwór pokrywki w widoku TOP / lid, także po obrocie W1745K."""
            x1 = px - pw / 2
            y1 = py - ph / 2
            x2 = px + pw / 2
            y2 = py + ph / 2

            if hole_type == "circle":
                d = pw
                c.create_oval(px - d / 2, py - d / 2, px + d / 2, py + d / 2, outline=outline, fill=fill or "", width=width)
            elif hole_type == "oval":
                c.create_oval(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width)
            elif hole_type in ["rounded", "slot"]:
                rr = min(pw, ph) / 2 if hole_type == "slot" else max(0, min(radius_px, min(pw, ph) / 2))
                pts_pairs = [
                    (x1 + rr, y1), (x2 - rr, y1),
                    (x2, y1 + rr), (x2, y2 - rr),
                    (x2 - rr, y2), (x1 + rr, y2),
                    (x1, y2 - rr), (x1, y1 + rr),
                ]
                if abs(float(rotate_deg or 0.0)) > 1e-9:
                    pts_pairs = rotate_preview_points(pts_pairs, px, py, float(rotate_deg))
                    c.create_polygon(flatten_preview_points(pts_pairs), outline=outline, fill=fill or "", width=width, smooth=bool(rr > 1), dash=dash)
                elif rr <= 1:
                    c.create_rectangle(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)
                else:
                    c.create_polygon(flatten_preview_points(pts_pairs), outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
            elif hole_type == "usb_b":
                cut = min(pw, ph) * 0.22
                pts = [x1, y2, x2, y2, x2, y1 + cut, x2 - cut, y1, x1 + cut, y1, x1, y1 + cut]
                c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
            elif hole_type == "mini_usb":
                top_w = pw
                bottom_w = pw * 0.82
                pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
                c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
            elif hole_type == "micro_usb":
                top_w = pw
                bottom_w = pw * 0.76
                pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
                c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
            elif hole_type in ["hdmi", "mini_hdmi", "micro_hdmi"]:
                top_w = pw
                bottom_w = pw * 0.72
                pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
                c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
            elif hole_type == "db9":
                top_w = pw
                bottom_w = pw * 0.78
                pts = [px - bottom_w/2, y2, px + bottom_w/2, y2, px + top_w/2, y1, px - top_w/2, y1]
                c.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
            elif hole_type == "rj45":
                c.create_rectangle(x1, y1 + ph * 0.07, x2, y2 - ph * 0.07, outline=outline, fill=fill or "", width=width, dash=dash)
                c.create_rectangle(px - pw * 0.21, y2 - ph * 0.24, px + pw * 0.21, y2, outline=outline, width=width)
            else:
                c.create_rectangle(x1, y1, x2, y2, outline=outline, fill=fill or "", width=width, dash=dash)

        if not show_body_preview:
            # FIX197C:
            # BODY rysuje się wcześniej niż LID i ściany. Czyścimy więc cały obszar roboczy
            # już teraz, PRZED ponownym rysowaniem LID/FRONT/BACK/LEFT/RIGHT.
            # Dzięki temu nawet przy dużym zoomie/pan BODY nie zostaje pod spodem.
            try:
                c.create_rectangle(
                    drawing_left - 4,
                    drawing_top - 4,
                    drawing_right + 4,
                    drawing_bottom + 4,
                    outline="#ffffff",
                    fill="#ffffff",
                    width=0
                )
                # Przywróć cały responsywny nagłówek po wyczyszczeniu BODY.
                draw_responsive_preview_header()
                try:
                    self.preview_hitboxes = [
                        hb for hb in self.preview_hitboxes
                        if hb.get("kind") not in ["body_area", "pcb_board", "pcb_clip", "post"]
                    ]
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX278W1050: kompletny renderer rzutu LID od góry poza CaseLabApp.
        from caselab_ui.preview.context_contracts import LidTopViewContext
        _lid_top_view_context = LidTopViewContext.build({
                        'lid_inside_preview': lid_inside_preview,
                        'is_preview_selected': is_preview_selected,
                        'c': c,
                        'lid_view_left': lid_view_left,
                        'lid_view_top': lid_view_top,
                        'lid_view_right': lid_view_right,
                        'lid_view_bottom': lid_view_bottom,
                        'add_preview_hitbox': add_preview_hitbox,
                        'lid_preview_pad': lid_preview_pad,
                        'lid_preview_label_h': lid_preview_label_h,
                        'scale': scale,
                        'cw': cw,
                        'cl': cl,
                        'lid_style': lid_style,
                        'inner_w': inner_w,
                        'lid_gap': lid_gap,
                        'inner_l': inner_l,
                        'lid_rim_wall': lid_rim_wall,
                        'inner_x': inner_x,
                        'inner_y': inner_y,
                        'lid_mount_holes': lid_mount_holes,
                        'lid_posts': lid_posts,
                        'lid_snaps': lid_snaps,
                        'lid_top_edge': lid_top_edge,
                        'post_d': post_d,
                        'params': params,
                        'post_offset': post_offset,
                        'lid_snap_d': lid_snap_d,
                        'lid_snap_w': lid_snap_w,
                        'preview_holes': preview_holes,
                        'selected_hole_index': selected_hole_index,
                        'selected_hole_group_id': selected_hole_group_id,
                        'normalize_feature_mode': normalize_feature_mode,
                        'preview_layer_kind': preview_layer_kind,
                        'apply_preview_layer_style': apply_preview_layer_style,
                        'preview_feature_style': preview_feature_style,
                        'draw_lid_hole_in_top_view': draw_lid_hole_in_top_view,
                        'draw_feature_tag': draw_feature_tag,
                        'draw_selected_overlay': draw_selected_overlay,
                        'draw_preview_layer_badge': draw_preview_layer_badge,
                        'selected_text_index': selected_text_index,
                        'preview_layer_text_color': preview_layer_text_color,
                        'estimate_preview_text_box': estimate_preview_text_box,
                        'rotate_preview_points': rotate_preview_points,
                        'preview_points_bbox': preview_points_bbox,
                        'flatten_preview_points': flatten_preview_points,
                        'corner_style': corner_style,
                        'corner_r': corner_r,
                    })
        def draw_lid_top_view():
            from caselab_ui.preview.lid_top_view_renderer import draw_lid_top_view as _draw_lid_top_view
            return _draw_lid_top_view(self, _lid_top_view_context)

        if show_lid_preview:
            draw_lid_top_view()
        else:
            draw_hidden_preview_placeholder("POKRYWKA / lid", lid_view_left, lid_view_top, lid_view_right, lid_view_bottom)

        # Widoki ścian: front, back, left, right.
        # To są techniczne rzuty 2D ścian, ułatwiające ustawianie X/Y/Z.

        from caselab_ui.preview.context_contracts import WallViewContext
        _wall_views_context = WallViewContext.build({
                        'add_preview_hitbox': add_preview_hitbox,
                        'back_panel_enabled': back_panel_enabled,
                        'back_panel_h': back_panel_h,
                        'back_panel_mount': back_panel_mount,
                        'back_panel_w': back_panel_w,
                        'back_panel_x': back_panel_x,
                        'back_panel_z': back_panel_z,
                        'back_slide_bottom_stop': back_slide_bottom_stop,
                        'back_slide_floor_z': back_slide_floor_z,
                        'back_slide_left_rail': back_slide_left_rail,
                        'back_slide_left_rail_w': back_slide_left_rail_w,
                        'back_slide_pocket_w': back_slide_pocket_w,
                        'back_slide_pocket_x': back_slide_pocket_x,
                        'back_slide_right_rail': back_slide_right_rail,
                        'back_slide_right_rail_w': back_slide_right_rail_w,
                        'back_slide_stop_h': back_slide_stop_h,
                        'back_slide_stop_w': back_slide_stop_w,
                        'back_slide_stop_x': back_slide_stop_x,
                        'back_slide_stop_z_offset': back_slide_stop_z_offset,
                        'back_slide_top_z': back_slide_top_z,
                        'c': c,
                        'case_h': case_h,
                        'cl': cl,
                        'cw': cw,
                        'draw_feature_tag': draw_feature_tag,
                        'draw_lid_hole_in_top_view': draw_lid_hole_in_top_view,
                        'draw_selected_overlay': draw_selected_overlay,
                        'estimate_preview_text_box': estimate_preview_text_box,
                        'flatten_preview_points': flatten_preview_points,
                        'front_panel_enabled': front_panel_enabled,
                        'front_panel_h': front_panel_h,
                        'front_panel_mount': front_panel_mount,
                        'front_panel_w': front_panel_w,
                        'front_panel_x': front_panel_x,
                        'front_panel_z': front_panel_z,
                        'front_slide_bottom_stop': front_slide_bottom_stop,
                        'front_slide_floor_z': front_slide_floor_z,
                        'front_slide_left_rail': front_slide_left_rail,
                        'front_slide_left_rail_w': front_slide_left_rail_w,
                        'front_slide_pocket_w': front_slide_pocket_w,
                        'front_slide_pocket_x': front_slide_pocket_x,
                        'front_slide_right_rail': front_slide_right_rail,
                        'front_slide_right_rail_w': front_slide_right_rail_w,
                        'front_slide_stop_h': front_slide_stop_h,
                        'front_slide_stop_w': front_slide_stop_w,
                        'front_slide_stop_x': front_slide_stop_x,
                        'front_slide_stop_z_offset': front_slide_stop_z_offset,
                        'front_slide_top_z': front_slide_top_z,
                        'is_preview_selected': is_preview_selected,
                        'normalize_feature_mode': normalize_feature_mode,
                        'panel_clearance': panel_clearance,
                        'params': params,
                        'preview_feature_style': preview_feature_style,
                        'preview_holes': preview_holes,
                        'preview_points_bbox': preview_points_bbox,
                        'preview_text_color': preview_text_color,
                        'rotate_preview_points': rotate_preview_points,
                        'scale': scale,
                        'selected_hole_group_id': selected_hole_group_id,
                        'selected_hole_index': selected_hole_index,
                        'selected_text_index': selected_text_index,
                        'shell_split_z_preview': shell_split_z_preview,
                        'two_halves_preview': two_halves_preview,
                    })

        def draw_wall_view(title, side_name, x0, y0, x1, y1):
            """Delegat renderowania rozwiniętego widoku pojedynczej ściany."""
            from caselab_ui.preview.wall_views_renderer import draw_wall_view as _draw_wall_view
            return _draw_wall_view(self, _wall_views_context, title, side_name, x0, y0, x1, y1)

        # Rozmieszczenie widoków ścian wokół rzutu z góry.
        # FIX236C:
        # Poprzednio przy większym zoomie pola front/back/left/right były ograniczane
        # do ramki rysunku i liczone od przyciętego tight_body_*. W efekcie po scrollu/zoomie
        # ściany zaczynały wchodzić na BODY. Teraz pozycje liczymy od rzeczywistego
        # bboxu obudowy w pikselach, a odstęp rośnie ze skalą. Widok może wyjść poza
        # aktualny canvas, ale nie powinien nachodzić na centralne body — można go obejrzeć
        # przez przesunięcie podglądu środkowym przyciskiem myszy.
        preview_gap_mm = 10.0
        preview_gap_px = max(preview_gap_mm * scale, 12)

        wall_header_px = 24
        wall_pad_px = max(10, min(22, 8 + int(scale * 0.05)))

        front_back_field_w = cw * scale + 2 * wall_pad_px
        front_back_field_h = case_h * scale + wall_header_px + 2 * wall_pad_px

        side_field_w = case_h * scale + 2 * wall_pad_px
        side_field_h = cl * scale + wall_header_px + 2 * wall_pad_px

        # Rzeczywisty, nieprzycięty bbox BODY. Przy dużym zoomie może wychodzić poza panel,
        # ale właśnie dzięki temu ściany nie są dociskane z powrotem na środek.
        body_real_left = min(body_px1, body_px2)
        body_real_right = max(body_px1, body_px2)
        body_real_top = min(body_py1, body_py2)
        body_real_bottom = max(body_py1, body_py2)
        center_body_cx = (body_real_left + body_real_right) / 2
        center_body_cy = (body_real_top + body_real_bottom) / 2

        fb_x0 = center_body_cx - front_back_field_w / 2
        fb_x1 = center_body_cx + front_back_field_w / 2

        back_y1 = body_real_top - preview_gap_px
        back_y0 = back_y1 - front_back_field_h
        front_y0 = body_real_bottom + preview_gap_px
        front_y1 = front_y0 + front_back_field_h

        left_x1 = body_real_left - preview_gap_px
        left_x0 = left_x1 - side_field_w
        right_x0 = body_real_right + preview_gap_px
        right_x1 = right_x0 + side_field_w

        side_y0 = center_body_cy - side_field_h / 2
        side_y1 = center_body_cy + side_field_h / 2

        fb_x0_back, back_y0, fb_x1_back, back_y1 = apply_preview_view_offset("back", fb_x0, back_y0, fb_x1, back_y1)
        fb_x0_front, front_y0, fb_x1_front, front_y1 = apply_preview_view_offset("front", fb_x0, front_y0, fb_x1, front_y1)
        left_x0, side_y0_left, left_x1, side_y1_left = apply_preview_view_offset("left", left_x0, side_y0, left_x1, side_y1)
        right_x0, side_y0_right, right_x1, side_y1_right = apply_preview_view_offset("right", right_x0, side_y0, right_x1, side_y1)

        if show_back_preview:
            draw_wall_view(
                "TYŁ / back",
                "back",
                fb_x0_back,
                back_y0,
                fb_x1_back,
                back_y1
            )
        else:
            draw_hidden_preview_placeholder("TYŁ / back", fb_x0_back, back_y0, fb_x1_back, back_y1)

        if show_front_preview:
            draw_wall_view(
                "PRZÓD / front",
                "front",
                fb_x0_front,
                front_y0,
                fb_x1_front,
                front_y1
            )
        else:
            draw_hidden_preview_placeholder("PRZÓD / front", fb_x0_front, front_y0, fb_x1_front, front_y1)

        # Widoki boczne rysujemy jako obrócone rzuty boczne:
        # szerokość pola = wysokość Z, wysokość pola = długość Y.
        if show_left_preview:
            draw_wall_view(
                "LEWA / left",
                "left",
                left_x0,
                side_y0_left,
                left_x1,
                side_y1_left
            )
        else:
            draw_hidden_preview_placeholder("LEWA / left", left_x0, side_y0_left, left_x1, side_y1_left)

        if show_right_preview:
            draw_wall_view(
                "PRAWA / right",
                "right",
                right_x0,
                side_y0_right,
                right_x1,
                side_y1_right
            )
        else:
            draw_hidden_preview_placeholder("PRAWA / right", right_x0, side_y0_right, right_x1, side_y1_right)


        def draw_selected_alignment_guides():
            from caselab_ui.preview.selection_guides_renderer import draw_selected_alignment_guides as render_selection_guides
            return render_selection_guides(
                self,
                params=params,
                canvas_w=canvas_w,
                canvas_h=canvas_h,
                case_w=cw,
                case_l=cl,
                post_offset=post_offset,
                wall_front=wall_front,
                wall_back=wall_back,
                wall_left=wall_left,
                wall_right=wall_right,
                body_view_left=body_view_left,
                body_view_right=body_view_right,
                top_view_top=top_view_top,
                top_view_bottom=top_view_bottom,
                sx=sx,
                sy=sy,
            )

        # FIX193D:
        # Dolna legenda została przeniesiona do zwartego opisu nad canvasem,
        # aby odzyskać miejsce na rysunek poglądowy.

        # FIX278W910: końcową kolejność nakładek koordynuje osobny moduł.
        from caselab_ui.preview.overlay_coordinator import draw_final_preview_overlays
        draw_final_preview_overlays(
            self,
            params=params,
            canvas_w=canvas_w,
            canvas_h=canvas_h,
            draw_selected_alignment_guides=draw_selected_alignment_guides,
            draw_responsive_preview_header=draw_responsive_preview_header,
        )

        # FIX278W1735: czytelny znacznik docelowej ściany dla edytora Otwory.
        # Nie ingeruje w geometrię ani hitboxy; informuje, do której powierzchni
        # trafi bieżący formularz/preset.
        try:
            active_tab = str(self.main_tabs.tab(self.main_tabs.select(), "text") or "").lower()
        except Exception:
            active_tab = ""
        if "otwor" in active_tab or "otwór" in active_tab:
            try:
                target_wall = str(self.hole_wall.get() or "front").upper()
                banner_text = f"OTWÓR → {target_wall}"
                c.create_rectangle(
                    canvas_w - 172, 8, canvas_w - 10, 34,
                    fill="#fff2cc", outline="#f0a000", width=2,
                    tags=("hole_target_wall_overlay",),
                )
                c.create_text(
                    canvas_w - 91, 21,
                    text=banner_text,
                    fill="#8a4300",
                    font=("Segoe UI", 9, "bold"),
                    tags=("hole_target_wall_overlay",),
                )
                c.tag_raise("hole_target_wall_overlay")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
