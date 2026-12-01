"""Kontroler interakcji głównego podglądu CaseLab 3D.

FIX278W1160: wydziela największe callbacki myszy i klawiatury z CaseLabApp,
bez zmiany ich publicznych nazw ani semantyki. Kontroler przekazuje dostęp do
stanu aplikacji, dzięki czemu istniejące obliczenia zaznaczania i przesuwania
pozostają zgodne z wcześniejszymi wersjami.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from typing import Any


class PreviewInteractionController:
    """Obsługuje press/drag/release oraz przesuwanie zaznaczenia strzałkami."""

    def __init__(self, app: Any) -> None:
        object.__setattr__(self, "app", app)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "app":
            object.__setattr__(self, name, value)
            return
        setattr(self.app, name, value)

    _GEOMETRY_DRAG_KINDS = {
        "hole", "panel", "text", "post", "display", "pcb_board", "pcb_clip",
        "multi_selection",
    }

    # R9.3A1: podstawowy TFT jest jednym zespołem mechanicznym. Pola X/Y
    # pozostają osobne (bo niektóre moduły mają ekran przesunięty względem PCB),
    # ale przeciąganie któregokolwiek elementu zespołu przesuwa wszystkie
    # warstwy o ten sam delta i zachowuje ich wzajemne offsety.
    _PRIMARY_TFT_GROUP_FIELDS = {
        # R9.3A2: ruchoma klapka ma własny hit-target, ale używa tego samego
        # kanonicznego anchoru X/Y co okno TFT. Dzięki temu użytkownik może
        # złapać widoczną klapkę, a nie tylko ukrytą kieszeń 0° pod nią.
        "tilting_display_flap": ("lid_display_x", "lid_display_y"),
        "lid_display_window": ("lid_display_x", "lid_display_y"),
        "lid_display_frame": ("lid_display_frame_x", "lid_display_frame_y"),
        "lid_display_posts": ("lid_display_posts_x", "lid_display_posts_y"),
        "lid_display_bezel": ("lid_display_bezel_x", "lid_display_bezel_y"),
        "lid_inside_tft_zero_pocket": ("lid_inside_tft_zero_x", "lid_inside_tft_zero_y"),
    }

    def _primary_tft_moving_enabled(self) -> bool:
        try:
            if hasattr(self, "tft_lid_type_var"):
                return str(self.tft_lid_type_var.get() or "").strip().upper().startswith("RUCHOMY")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, "tilting_display_enabled_var"):
                return bool(self.tilting_display_enabled_var.get())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def _primary_tft_group_targets(self) -> list[str]:
        targets = [
            "lid_display_window",
            "lid_display_frame",
            "lid_display_posts",
            "lid_display_bezel",
        ]
        if self._primary_tft_moving_enabled():
            targets.insert(0, "tilting_display_flap")
            targets.append("lid_inside_tft_zero_pocket")
        return targets

    def _is_primary_tft_group_target(self, target: str) -> bool:
        target = str(target or "lid_display_window").strip().lower()
        if target == "lid_display":
            target = "lid_display_window"
        return target in self._primary_tft_group_targets()

    def _primary_tft_group_locked(self) -> bool:
        """Czy AKTYWNA część zespołu TFT blokuje wspólny ruch.

        R9.3D1: projekt może pamiętać blokadę elementu z poprzedniego trybu
        (np. ramki wciskanej używanej tylko przez stały TFT). Taka ukryta,
        nieaktywna blokada nie może unieruchamiać ruchomej klapki po reopen.
        Sprawdzamy więc wyłącznie elementy, które faktycznie ograniczają
        bieżący zespół i są używane przez aktualny tryb.
        """
        locked = set(getattr(self, "preview_locked_display_targets", set()) or set())
        return any(target in locked for target in self._active_primary_tft_bounds_targets())

    def _activate_display_arrow_capture(self, display_target: str) -> None:
        """Utrzymaj sterowanie strzałkami po kliknięciu elementu TFT/LID."""
        target = str(display_target or "lid_display_window").strip().lower()
        if target == "lid_display":
            target = "lid_display_window"
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = {
            "kind": "display", "data": {"target": target}
        }

        # R9.4B: capture opisuje wyłącznie aktywny cel edycji. Dostarczenie
        # klawisza należy do priority-routera Tk (Sketch) albo lokalnego bridge
        # Mini3D; kontroler nie manipuluje natywnym fokusem Windows.

    def _capture_primary_tft_group_positions(self) -> dict[str, float]:
        values: dict[str, float] = {}
        for target in self._primary_tft_group_targets():
            fields = self._PRIMARY_TFT_GROUP_FIELDS.get(target)
            if not fields:
                continue
            x_key, y_key = fields
            # Brak pola w uproszczonym wariancie nie powinien materializować
            # nieistniejącego parametru. W pełnym Desktop oba Entry są obecne.
            entries = getattr(self, "entries", {}) or {}
            if x_key in entries or y_key in entries:
                values[x_key] = self.get_entry_float(x_key, 0.0)
                values[y_key] = self.get_entry_float(y_key, 0.0)
        return values

    def _active_primary_tft_bounds_targets(self) -> list[str]:
        # R9.3D2: ruchomy TFT ma własną aktywną mechanikę. Parametry stałego TFT
        # (frame/posts/bezel) są celowo zachowywane przy roundtripie i mogą mieć
        # także zapisane blokady z poprzedniego trybu. Nie są jednak aktywną
        # geometrią po przełączeniu na RUCHOMY / UCHYLNY TFT i dlatego nie mogą
        # ani blokować wspólnego ruchu, ani zawężać jego granic.
        #
        # W ruchomym trybie pełny obrys klapki zawiera okno/moduł, a osobna
        # kieszeń 0° jest jedynym drugim aktywnym footprintem LID.
        if self._primary_tft_moving_enabled():
            return ["tilting_display_flap", "lid_inside_tft_zero_pocket"]

        # Stały TFT: okno i kieszeń są bazą. Słupki/ramka ograniczają ruch
        # tylko gdy są aktywne, aby ukryty duży element nie blokował edycji.
        targets = ["lid_display_window", "lid_display_frame"]
        try:
            if bool(self.lid_display_posts_enabled_var.get()):
                targets.append("lid_display_posts")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if bool(self.lid_display_bezel_enabled_var.get()):
                targets.append("lid_display_bezel")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return targets

    def _constrain_primary_tft_group_delta(
        self, originals: dict[str, float], dx: float, dy: float
    ) -> tuple[float, float]:
        """Ogranicz wspólny delta tak, aby wszystkie aktywne warstwy zostały w LID."""
        min_dx, max_dx = -999999.0, 999999.0
        min_dy, max_dy = -999999.0, 999999.0
        used = False
        for target in self._active_primary_tft_bounds_targets():
            fields = self._PRIMARY_TFT_GROUP_FIELDS.get(target)
            if not fields:
                continue
            x_key, y_key = fields
            if x_key not in originals or y_key not in originals:
                continue
            try:
                bx0, bx1, by0, by1 = self.get_display_drag_bounds(target)
                ox = float(originals[x_key])
                oy = float(originals[y_key])
                min_dx = max(min_dx, float(bx0) - ox)
                max_dx = min(max_dx, float(bx1) - ox)
                min_dy = max(min_dy, float(by0) - oy)
                max_dy = min(max_dy, float(by1) - oy)
                used = True
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if used:
            dx = max(min_dx, min(max_dx, float(dx))) if min_dx <= max_dx else 0.0
            dy = max(min_dy, min(max_dy, float(dy))) if min_dy <= max_dy else 0.0
        return round(float(dx), 3), round(float(dy), 3)

    def _set_primary_tft_group_value(self, key: str, value: float) -> None:
        """Programowo ustaw pole zespołu TFT także wtedy, gdy UI je blokuje.

        R9.3A3: pola kieszeni 0° ruchomego TFT są celowo wyszarzone, gdy
        użytkownik korzysta z mechaniki referencyjnej/dokładnej. Ttk.Entry w
        stanie ``disabled`` odrzuca ``delete()/insert()``, więc wcześniejszy
        wspólny drag przesuwał klapkę, ale fizyczna kieszeń odbiorcza zostawała
        w starej pozycji. Zmiana stanu jest wyłącznie techniczna i natychmiast
        przywracamy poprzedni stan kontrolki.
        """
        entries = getattr(self, "entries", {}) or {}
        entry = entries.get(key)
        if entry is None:
            return

        previous_state = None
        try:
            previous_state = str(entry.cget("state") or "")
        except Exception:
            previous_state = None

        temporarily_unlocked = previous_state in {"disabled", "readonly"}
        if temporarily_unlocked:
            try:
                entry.configure(state="normal")
            except Exception:
                temporarily_unlocked = False

        try:
            self.set_entry_value(key, value)
        finally:
            if temporarily_unlocked:
                try:
                    entry.configure(state=previous_state)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _apply_primary_tft_group_delta(
        self, originals: dict[str, float], dx: float, dy: float
    ) -> None:
        """Przenieś cały TFT zachowując fabryczne/ręczne offsety okno↔PCB↔słupki."""
        for target in self._primary_tft_group_targets():
            fields = self._PRIMARY_TFT_GROUP_FIELDS.get(target)
            if not fields:
                continue
            x_key, y_key = fields
            if x_key in originals:
                self._set_primary_tft_group_value(
                    x_key, round(float(originals[x_key]) + float(dx), 3)
                )
            if y_key in originals:
                self._set_primary_tft_group_value(
                    y_key, round(float(originals[y_key]) + float(dy), 3)
                )

    def _begin_geometry_drag_refresh_decoupling(self, kind: str) -> None:
        """W1743A: zatrzymaj Mini3D przy pierwszym rzeczywistym ruchu geometrii."""
        kind = str(kind or "").strip().lower()
        if kind not in self._GEOMETRY_DRAG_KINDS:
            return
        self._preview_geometry_drag_in_progress = True
        # W1744A: żądanie pełnego redraw zaplanowane przed pierwszym ruchem
        # nie może wejść w środek B1-Motion i zablokować interakcji.
        try:
            if hasattr(self, "preview_scheduler") and self.preview_scheduler is not None:
                self.preview_scheduler.cancel()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if bool(getattr(self, "_mini3d_drag_dirty_marked", False)):
            return
        self._mini3d_drag_dirty_marked = True
        try:
            from caselab_ui.desktop_web_viewer import mark_exact_mini3d_stale
            mark_exact_mini3d_stale(self.app, reason=f"preview_drag:{kind}")
        except Exception:
            # Sam brak viewera nie może zatrzymać edycji na Canvas 2D.
            self._mini3d_exact_dirty = True
            self._mini3d_exact_dirty_reason = f"preview_drag:{kind}"

    def _move_complete_compound_multi_selection_from_hitbox(
        self, captured: Any, data: Any, dx_px: float, dy_px: float
    ) -> int | None:
        """W1745B2: przesuń pełny preset zgodnie z osiami AKTUALNEGO rzutu.

        W1745B1 szybka ścieżka wielozaznaczenia przeliczała ruch przez ogólne
        ``dx/dy`` ekranu. To jest poprawne dla FRONT/BACK i LID, ale nie dla
        obróconych rzutów LEFT/RIGHT w AUTO, gdzie ekranowy pion reprezentuje
        Y (przód/tył), a ekranowy poziom reprezentuje Z (wysokość). Po włączeniu
        shape-fit cały preset stawał się wielozaznaczeniem i ruch "do FRONT"
        był więc błędnie zapisywany jako zmiana Z. Mini3D pokazywało ducha w dół,
        a ButtonRelease utrwalał złą geometrię.

        Tutaj nie zgadujemy orientacji. Używamy dokładnie ``drag_axes`` z
        klikniętego hitboxa, czyli tej samej transformacji, z której korzysta
        pojedynczy otwór w danym rzucie/projekcji. Zwracamy ``None``, gdy
        zaznaczenie nie jest pełną jednorodną grupą otworów i należy użyć
        starszej ścieżki mieszanej.
        """
        try:
            records = list(captured or [])
            if len(records) < 2 or not all(str(rec.get("kind", "")) == "hole" for rec in records):
                return None

            hole_records = []
            group_ids = set()
            walls = set()
            by_index = {}
            for rec in records:
                idx = int((rec.get("data", {}) or {}).get("index", -1))
                values = dict(rec.get("values", {}) or {})
                if not (0 <= idx < len(self.holes)):
                    return None
                gid = str(values.get("group_id", "") or "")
                if not gid:
                    return None
                hole_records.append((idx, values))
                by_index[idx] = values
                group_ids.add(gid)
                walls.add(str(values.get("wall", "front") or "front").lower())

            if len(group_ids) != 1 or len(walls) != 1:
                return None
            gid = next(iter(group_ids))
            if set(by_index) != set(self.get_hole_group_indices(gid)):
                return None

            hit_data = dict(data or {})
            active_index = int(hit_data.get("index", -1))
            source = by_index.get(active_index)
            if source is None:
                # Zaznaczenie może zostać rozpoczęte z obrysu grupy bez jawnego
                # indeksu. Wtedy użyj ostatniego aktywnego członu jako kotwicy.
                try:
                    active_index = int(getattr(self, "editing_hole_index", -1))
                except Exception:
                    active_index = -1
                source = by_index.get(active_index)
            if source is None:
                source = hole_records[-1][1]

            drag_axes = list(hit_data.get("drag_axes", []) or [])
            if not drag_axes:
                return None

            field_deltas = {"x": 0.0, "y": 0.0, "z": 0.0}
            found = False
            for spec in drag_axes:
                if not isinstance(spec, dict):
                    continue
                field = str(spec.get("field", "") or "").lower()
                if field not in field_deltas:
                    continue
                try:
                    raw_delta = float(dx_px) * float(spec.get("dx", 0.0) or 0.0) + float(dy_px) * float(spec.get("dy", 0.0) or 0.0)
                    base_value = float(source.get(field, 0.0) or 0.0)
                    target = self.snap_preview_value(base_value + raw_delta)
                    field_deltas[field] = float(target) - base_value
                    found = True
                except Exception:
                    continue
            if not found:
                return None

            mover = getattr(self, "apply_group_delta_from_originals", None)
            if not callable(mover):
                return None
            return int(mover(
                hole_records,
                field_deltas["x"], field_deltas["y"], field_deltas["z"]
            ) or 0)
        except Exception:
            return None

    def _schedule_live_geometry_overlay(self, kind: str) -> bool:
        """W1743B: wyślij do Mini3D wyłącznie pozycję aktywnego elementu."""
        if not bool(getattr(self, "_preview_geometry_drag_in_progress", False)):
            return False
        try:
            from caselab_ui.preview.live_mini3d_interaction import schedule_live_mini3d_interaction

            return bool(schedule_live_mini3d_interaction(self.app, kind, interval_ms=40))
        except Exception:
            # Kanał roboczego obrysu nie może nigdy zatrzymać edycji Canvas 2D.
            return False

    def _clear_live_geometry_overlay(self, reason: str, *, force: bool = False) -> bool:
        """W1743C: unieważnij stary duch 3D bez wpływu na Canvas 2D."""
        try:
            from caselab_ui.preview.live_mini3d_interaction import clear_live_mini3d_interaction

            return bool(clear_live_mini3d_interaction(self.app, reason=reason, force=force))
        except Exception:
            return False

    def _update_partial_2d_drag_overlay(self, kind: str, data: Any, dx_px: float, dy_px: float) -> bool:
        """W1744A: aktualizuj tylko aktywny obiekt na Canvas bez pełnego redraw."""
        try:
            from caselab_ui.preview.partial_2d_drag_overlay import update_partial_2d_drag_overlay

            return bool(update_partial_2d_drag_overlay(self.app, kind, data, dx_px, dy_px))
        except Exception:
            return False

    def _clear_partial_2d_drag_overlay(self, reason: str = "clear") -> bool:
        """W1744A: usuń lokalny overlay 2D po zakończeniu/zerwaniu drag."""
        try:
            from caselab_ui.preview.partial_2d_drag_overlay import clear_partial_2d_drag_overlay

            return bool(clear_partial_2d_drag_overlay(self.app, reason=reason))
        except Exception:
            return False

    def _finish_geometry_drag_refresh_decoupling(self) -> bool:
        """Zakończ ruch i zgłoś dokładnie jedną lekką synchronizację WebGL."""
        was_active = bool(getattr(self, "_preview_geometry_drag_in_progress", False))
        self._preview_geometry_drag_in_progress = False
        self._mini3d_drag_dirty_marked = False
        if not was_active:
            return False
        try:
            from caselab_ui.preview.live_mini3d_interaction import finish_live_mini3d_interaction

            finish_live_mini3d_interaction(self.app)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, "schedule_mini_3d_refresh"):
                self.schedule_mini_3d_refresh(40)
            if hasattr(self, "schedule_desktop_web_sync"):
                self.schedule_desktop_web_sync(120, force=False)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return True

    def on_preview_press(self, event):
        # FIX278W1744A: nowy press usuwa także ewentualny lokalny overlay 2D
        # pozostawiony przez przerwaną interakcję.
        self._clear_partial_2d_drag_overlay("new_press")
        # FIX278W1743C: nowy press unieważnia callback poprzedniego przeciągania.
        # Zapobiega to ponownemu pojawieniu się starego obrysu przy szybkim drag→drag.
        self._clear_live_geometry_overlay("new_press")
        # FIX278W1740B: nowy klik zawsze kończy ewentualny stary stan lekkiego
        # przeciągania. Flaga służy wyłącznie do wstrzymania synchronizacji Mini3D
        # podczas ruchu myszy, nie blokuje technicznego Canvas 2D.
        self._preview_hole_drag_in_progress = False
        self._preview_geometry_drag_in_progress = False
        self._mini3d_drag_dirty_marked = False
        # FIX278W33: Spacja + LPM ma najwyższy priorytet jako chwilowe przesuwanie widoku.
        # Nie zaznacza elementów i działa również przy zablokowanej edycji projektu.
        if self.is_space_event(event):
            self.preview_press_hitbox = {"kind": "view_pan_space", "data": {}}
            self.preview_drag_start = (int(event.x), int(event.y))
            self.preview_drag_active = False
            self.on_main_preview_pan_start(event)
            return "break"

        # FIX272X: zapamiętaj zaznaczenie i modyfikator dokładnie w chwili
        # naciśnięcia myszy. Dalsza obsługa hitboxa może zmienić
        # preview_selected_element jeszcze przed ButtonRelease.
        try:
            current = getattr(self, "preview_selected_element", None)
            self.preview_multi_click_anchor = (
                self.normalize_preview_element(current.get("kind"), current.get("data", {}))
                if isinstance(current, dict) and current.get("kind") else None
            )
            self.preview_multi_click_modifier = bool(self.is_multi_select_event(event))
        except Exception:
            self.preview_multi_click_anchor = None
            self.preview_multi_click_modifier = False
        """Start kliknięcia lub przeciągania elementu na podglądzie."""
        # FIX272I: zablokowany projekt nie może zmieniać zaznaczenia ani geometrii z podglądu.
        try:
            if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX273G: NAJWYŻSZY PRIORYTET zaznaczania wielu.
        # Ta obsługa działa bezpośrednio po kontroli blokady projektu, zanim klik
        # może przejąć Pan, HUD, liniał, szybki SCAD lub zwykłe przeciąganie.
        try:
            persistent_multi_mode = bool(
                getattr(self, "preview_multi_select_mode_var", None) is not None
                and self.preview_multi_select_mode_var.get()
            )
            modifier_multi_mode = bool(self.is_multi_select_event(event))
            if persistent_multi_mode or modifier_multi_mode:
                hitboxes = list(getattr(self, "preview_hitboxes", []) or [])
                candidates = []
                for _hb in reversed(hitboxes):
                    try:
                        _kind = str(_hb.get("kind", ""))
                        if _kind not in ("hole", "text"):
                            continue
                        _x1, _y1, _x2, _y2 = _hb.get("bbox", (0, 0, 0, 0))
                        if float(_x1) <= float(event.x) <= float(_x2) and float(_y1) <= float(event.y) <= float(_y2):
                            candidates.append(_hb)
                    except Exception:
                        continue
                if candidates:
                    # Otwór ma pierwszeństwo nad napisem, potem najmniejszy hitbox.
                    candidates.sort(key=lambda _h: (
                        0 if str(_h.get("kind", "")) == "hole" else 1,
                        abs((_h.get("bbox", (0,0,0,0))[2] - _h.get("bbox", (0,0,0,0))[0]) *
                            (_h.get("bbox", (0,0,0,0))[3] - _h.get("bbox", (0,0,0,0))[1]))
                    ))
                    _hb = candidates[0]
                    _kind = str(_hb.get("kind", ""))
                    _data = dict(_hb.get("data", {}) or {})
                    _candidate = self.normalize_preview_element(_kind, _data)
                    _items = list(getattr(self, "preview_multi_selection", []) or [])

                    # Pierwszy element może pochodzić z wcześniejszego zwykłego kliknięcia.
                    if not _items:
                        _current = getattr(self, "preview_selected_element", None)
                        if isinstance(_current, dict) and _current.get("kind") in ("hole", "text"):
                            _first = self.normalize_preview_element(_current.get("kind"), _current.get("data", {}))
                            if not self.preview_elements_equal(_first, _candidate):
                                _items.append(_first)

                    _found = next((i for i, _item in enumerate(_items) if self.preview_elements_equal(_item, _candidate)), None)
                    if _found is None:
                        _items.append(_candidate)
                        self.preview_selected_element = _candidate
                    else:
                        _items.pop(_found)
                        self.preview_selected_element = _items[-1] if _items else None

                    self.preview_multi_selection = _items
                    # FIX278W1736: Ctrl/Shift+klik od razu aktywuje całą grupę
                    # dla strzałek, bez potrzeby późniejszego drag lub kliknięcia.
                    try:
                        if _items and isinstance(self.preview_selected_element, dict):
                            self._preview_arrow_capture_active = True
                            self._preview_arrow_capture_selection = {
                                "kind": self.preview_selected_element.get("kind"),
                                "data": dict(self.preview_selected_element.get("data", {}) or {}),
                            }
                            self.after_idle(self.preview_canvas.focus_set)
                        else:
                            self._preview_arrow_capture_active = False
                            self._preview_arrow_capture_selection = None
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    self.preview_press_hitbox = {"kind": "multi_select_done", "data": {}}
                    self.preview_drag_start = None
                    self.preview_drag_active = False
                    self.draw_preview()
                    self.update_selected_preview_toolbar()
                    self.write_log(
                        f"Zaznaczenie wielu FIX273G: {_kind} #{int(_data.get('index', -1)) + 1}, razem={len(_items)}."
                    )
                    return "break"
                elif persistent_multi_mode:
                    # W trybie trwałym klik pustego tła nie kasuje grupy.
                    self.preview_press_hitbox = {"kind": "multi_select_done", "data": {}}
                    return "break"
        except Exception as e:
            try:
                self.write_log(f"Błąd priorytetowego zaznaczania wielu FIX273G: {e}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX254J: szybki okrągły przycisk SCAD > można przesuwać.
        # Klik bez przeciągania uruchamia OpenSCAD, przeciąganie zmienia pozycję i zapisuje ją w configu.
        try:
            x1, y1, x2, y2 = getattr(self, "preview_quick_scad_button_bbox", (None, None, None, None))
            if x1 is not None and x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.preview_press_hitbox = {"kind": "quick_scad_button", "data": {}}
                self.preview_drag_start = (event.x, event.y)
                self.preview_quick_scad_button_hover = True
                self.preview_quick_scad_button_pressed = True
                pos = getattr(self, "preview_quick_scad_button_pos", None)
                if not isinstance(pos, dict):
                    cfg_pos = {}
                    try:
                        cfg_pos = (getattr(self, "app_config", {}) or {}).get("preview_quick_scad_button_pos", {}) or {}
                    except Exception:
                        cfg_pos = {}
                    pos = {"x": float(cfg_pos.get("x", 12)), "y": float(cfg_pos.get("y", 118))}
                self.preview_drag_original_quick_scad_button_pos = dict(pos)
                self.draw_preview()
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # FIX253R: ramka BODY / miejsce na elektronikę ma własny hitbox, zwijanie i przesuwanie.
        body_overlay = self.find_body_space_overlay_hitbox(event.x, event.y)
        if body_overlay is not None:
            if body_overlay.get("kind") == "body_space_overlay_toggle":
                self.toggle_body_space_overlay_collapsed()
                return "break"
            if self.preview_floating_overlays_locked():
                return "break"
            base = getattr(self, "body_space_overlay_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            self.preview_press_hitbox = {"kind": "body_space_overlay", "data": {}}
            self.preview_drag_start = (event.x, event.y)
            self.preview_drag_original_body_space_overlay_offset = {
                "dx": float(base.get("dx", 0.0) or 0.0),
                "dy": float(base.get("dy", 0.0) or 0.0),
            }
            return "break"

        # FIX238F: ramkę prowadnic zaznaczenia można przesunąć myszą.
        guide_box = self.find_preview_guide_info_box_hitbox(event.x, event.y)
        if guide_box is not None:
            if self.preview_floating_overlays_locked():
                return "break"
            base = getattr(self, "preview_guide_info_box_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            self.preview_press_hitbox = {"kind": "guide_info_box", "data": {}}
            self.preview_drag_start = (event.x, event.y)
            self.preview_drag_original_guide_info_box_offset = {
                "dx": float(base.get("dx", 0.0) or 0.0),
                "dy": float(base.get("dy", 0.0) or 0.0),
            }
            return "break"

        # FIX238F: opis współrzędnych zaznaczonego obiektu można przesunąć myszą.
        coord_label = self.find_preview_position_hud_hitbox(event.x, event.y)
        if coord_label is not None:
            if self.preview_floating_overlays_locked():
                return "break"
            base = getattr(self, "preview_position_hud_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            self.preview_press_hitbox = {"kind": "position_hud", "data": {}}
            self.preview_drag_start = (event.x, event.y)
            self.preview_drag_original_position_hud_offset = {
                "dx": float(base.get("dx", 0.0) or 0.0),
                "dy": float(base.get("dy", 0.0) or 0.0),
            }
            return "break"

        # FIX238F: opis wartości pomiaru można przesunąć myszą.
        ruler_label = self.find_preview_ruler_label_hitbox(event.x, event.y)
        if ruler_label is not None:
            idx = int(ruler_label.get("index", -1) or -1)
            measurements = list(getattr(self, "preview_ruler_measurements", []) or [])
            if 0 <= idx < len(measurements):
                item = measurements[idx]
                base = item.get("label_offset", {"dx": 0.0, "dy": 0.0}) if isinstance(item, dict) else {"dx": 0.0, "dy": 0.0}
                self.preview_press_hitbox = {"kind": "ruler_label", "data": {"index": idx}}
                self.preview_drag_start = (event.x, event.y)
                self.preview_drag_original_ruler_label_offset = {
                    "dx": float(base.get("dx", 0.0) or 0.0),
                    "dy": float(base.get("dy", 0.0) or 0.0),
                }
                return "break"

        # FIX253F: ramka zaznaczania musi mieć pierwszeństwo przed hitboxami obiektów.
        # Inaczej Shift+LPM na obiekcie uruchamiało przeciąganie.
        # Nowy skrót: Ctrl+Shift+LPM + przeciągnięcie = ramka zaznaczania,
        # działa nawet gdy start nastąpi nad otworem/panelem/tekstem.
        if self.is_ctrl_shift_event(event):
            append_mode = self.is_alt_event(event)
            self.preview_press_hitbox = {"kind": "marquee_select", "data": {"append": append_mode}}
            self.preview_drag_start = (event.x, event.y)
            self.preview_marquee_start = (event.x, event.y)
            self.preview_marquee_rect_id = None
            if not append_mode:
                self.preview_selected_element = None
            self.update_selected_preview_toolbar()
            return "break"

        # FIX272Y: Ctrl/Shift + klik na edytowalnym elemencie ma pierwszeństwo
        # przed trybem Pan ustawionym jako Ctrl+LPM lub Alt+LPM. Wcześniej Ctrl+klik
        # drugiego otworu uruchamiał przesuwanie widoku zamiast zaznaczenia grupowego.
        pre_hb = self.find_preview_hitbox_at(event.x, event.y, prefer_panel=False)
        multi_editable_kinds = {"hole", "text"}
        persistent_multi_mode = bool(
            getattr(self, "preview_multi_select_mode_var", None) is not None
            and self.preview_multi_select_mode_var.get()
        )
        multi_click_on_element = bool(
            (self.is_multi_select_event(event) or persistent_multi_mode)
            and pre_hb
            and str(pre_hb.get("kind", "")) in multi_editable_kinds
        )

        # FIX273A: obsługa wielokrotnego zaznaczania bezpośrednio w zwykłym
        # ButtonPress-1. Na części instalacji Tk zdarzenia
        # <Control-ButtonPress-1>/<Shift-ButtonPress-1> nie przejmowały kliknięcia
        # niezawodnie. Tutaj modyfikator i trafiony hitbox są sprawdzane zanim
        # uruchomi się Pan, przeciąganie lub zwykłe zaznaczenie.
        if False and multi_click_on_element:  # FIX273G: obsłużone priorytetowo na początku on_preview_press
            try:
                kind = str(pre_hb.get("kind", ""))
                data = dict(pre_hb.get("data", {}) or {})
                anchor = getattr(self, "preview_multi_click_anchor", None)
                if not anchor:
                    current = getattr(self, "preview_selected_element", None)
                    if isinstance(current, dict) and current.get("kind"):
                        anchor = self.normalize_preview_element(current.get("kind"), current.get("data", {}))
                self.toggle_preview_multi_selection(kind, data, anchor=anchor)
                self.write_log(
                    f"Zaznaczenie grupowe: {kind}, Ctrl={self.is_ctrl_event(event)}, "
                    f"Shift={self.is_shift_event(event)}, tryb_stały={persistent_multi_mode}, "
                    f"razem={len(self.get_preview_multi_selection())}."
                )
                # FIX273F: znacznik przechodzi do ButtonRelease. Wcześniej ustawienie
                # None powodowało skasowanie pierwszego (jednoelementowego) zaznaczenia.
                self.preview_press_hitbox = {"kind": "multi_select_done", "data": {}}
                self.preview_drag_start = None
                self.preview_drag_active = False
                self.preview_multi_click_anchor = None
                self.preview_multi_click_modifier = False
                return "break"
            except Exception as e:
                self.write_log(f"Błąd bezpośredniego zaznaczania grupowego: {e}")
                return "break"

        # FIX238F: opcjonalne przesuwanie podglądu kombinacją Alt/Ctrl + LPM.
        # Pan działa na elementach tylko bez modyfikatora zaznaczania grupowego.
        if not multi_click_on_element and self.should_start_preview_left_pan(event, background_only=False):
            self.preview_press_hitbox = {"kind": "preview_pan", "data": {}}
            self.preview_drag_start = (event.x, event.y)
            self.on_main_preview_pan_start(event)
            return "break"

        if self.handle_preview_ruler_click(event):
            return "break"
        hb = pre_hb
        if self.should_start_preview_left_pan(event, background_only=True, hitbox=hb):
            self.preview_press_hitbox = {"kind": "preview_pan", "data": {}}
            self.preview_drag_start = (event.x, event.y)
            self.on_main_preview_pan_start(event)
            return "break"

        # FIX278W90: kliknięcie innego elementu lub tła nie może cicho nadpisać
        # formularza poprzednio edytowanego otworu/napisu.
        target_kind = str(hb.get("kind", "")) if hb else ""
        target_index = None
        if hb and target_kind in ("hole", "text"):
            try:
                target_index = int((hb.get("data", {}) or {}).get("index"))
            except Exception:
                target_index = None
        if not self.guard_pending_editors_before_selection_change(target_kind, target_index, parent=self.app):
            self.preview_press_hitbox = None
            self.preview_drag_start = None
            return "break"

        self.preview_press_hitbox = hb
        self.preview_drag_start = (event.x, event.y)
        self.preview_drag_original_hole = None
        self.preview_drag_original_hole_group = []
        self.preview_drag_original_panel = None
        self.preview_drag_original_dimension_overlay_offset = None
        self.preview_drag_dimension_overlay_last_delta = {"dx": 0.0, "dy": 0.0}
        self.preview_drag_dimension_overlay_canvas_tag = ""
        self.preview_drag_original_display = None
        moved_panel_holes_count = getattr(self, "preview_drag_panel_moved_holes_count", 0)
        moved_panel_holes_names = list(getattr(self, "preview_drag_panel_moved_holes_names", []))
        self.preview_drag_original_panel_holes = []
        self.preview_drag_original_panel_texts = []
        self.preview_drag_panel_moved_holes_count = 0
        self.preview_drag_panel_moved_holes_names = []
        self.preview_drag_panel_moved_texts_count = 0
        self.preview_drag_panel_moved_texts_names = []
        self.preview_drag_active = False

        self.preview_drag_original_multi_selection = None
        self.preview_drag_group_active = False
        self.preview_drag_group_last_dx = 0.0
        self.preview_drag_group_last_dy = 0.0

        if not hb:
            # FIX253F: samo Shift+LPM nie uruchamia już ramki, bo Shift bywa używany
            # przy zaznaczaniu/przesuwaniu. Ramka tylko przez Ctrl+Shift+LPM.
            self.preview_press_hitbox = None
            self.preview_selected_element = None
            self.update_selected_preview_toolbar()
            return

        data = hb.get("data", {})
        self.preview_drag_undo_snapshot = None
        hit_kind = hb.get("kind")
        if (
            len(self.get_preview_multi_selection()) >= 2
            and self.is_preview_element_in_multi_selection(hit_kind, **dict(data or {}))
            and hit_kind in ["hole", "panel", "text", "post", "display", "pcb_board", "pcb_clip"]
        ):
            self.preview_drag_undo_snapshot = self.make_project_snapshot()
            self.preview_drag_original_multi_selection = self.capture_multi_selection_original_state()
        elif hb.get("kind") in ["hole", "panel", "text", "post", "display", "pcb_board", "pcb_clip"] and data.get("drag_axes"):
            self.preview_drag_undo_snapshot = self.make_project_snapshot()

        if hb.get("kind") == "pcb_clip" and data.get("drag_axes"):
            clip_id = int(data.get("clip_id", 1) or 1)
            if clip_id in [1, 2]:
                self.preview_drag_original_pcb_clip = {
                    "clip_id": clip_id,
                    "x": self.get_entry_float(f"pcb_edge_holder_{clip_id}_x", 0),
                    "y": self.get_entry_float(f"pcb_edge_holder_{clip_id}_y", 0),
                }
                self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}

        if hb.get("kind") == "pcb_board" and data.get("drag_axes"):
            self.preview_drag_original_pcb_board = {
                "x": self.get_entry_float("pcb_board_x", 0),
                "y": self.get_entry_float("pcb_board_y", 0),
            }
            self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}

        if hb.get("kind") == "display" and data.get("drag_axes"):
            original_values = {}
            for axis in data.get("drag_axes", []):
                field = str(axis.get("field", "")).strip()
                if field:
                    original_values[field] = self.get_entry_float(field, 0)
            display_target = str(data.get("target", "lid_display_window")).strip().lower()
            if display_target == "lid_display":
                display_target = "lid_display_window"
            group_values = (
                self._capture_primary_tft_group_positions()
                if self._is_primary_tft_group_target(display_target)
                else {}
            )
            self.preview_drag_original_display = {
                "target": display_target,
                "values": original_values,
                "group_values": group_values,
            }
            self.preview_selected_element = {"kind": "display", "data": {"target": display_target}}
            # R9.3D1: kliknięty TFT/LID ma być natychmiastowym celem strzałek,
            # niezależnie od tego, czy później fokus przejmie formularz. Dotyczy
            # to również ruchomej klapki TFT, nie tylko wnęki USB-C.
            self._activate_display_arrow_capture(display_target)
            # R9.4B: klik w Sketch ustawia fokus Canvasu, a priority-router Tk
            # pozostaje jedynym dostawcą strzałek dla desktopowego Sketchu.
            try:
                self.preview_canvas.focus_set()
                self.after_idle(self.preview_canvas.focus_set)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hb.get("kind") == "preview_view":
            self.preview_drag_original_view_offsets = {
                name: dict(item)
                for name, item in self.get_preview_view_offsets_config().items()
            }
            self.preview_selected_element = {"kind": "preview_view", "data": {"view": data.get("view", "")}}

        if hb.get("kind") == "edge_label":
            self.preview_drag_original_view_offsets = {
                name: dict(item)
                for name, item in self.get_preview_view_offsets_config().items()
            }
            self.preview_selected_element = {"kind": "edge_label", "data": {"edge": data.get("edge", "")}}

        if hb.get("kind") == "dimension_overlay":
            key = str(data.get("key", "")).strip()
            try:
                cfg = getattr(self, "app_config", {}) or {}
                offsets = cfg.get("preview_dimension_overlay_offsets", {}) or {}
                raw = offsets.get(key, {}) or {}
                self.preview_drag_original_dimension_overlay_offset = {
                    "dx": float(raw.get("dx", 0.0) or 0.0),
                    "dy": float(raw.get("dy", 0.0) or 0.0),
                }
            except Exception:
                self.preview_drag_original_dimension_overlay_offset = {"dx": 0.0, "dy": 0.0}
            self.preview_drag_dimension_overlay_last_delta = {"dx": 0.0, "dy": 0.0}
            self.preview_drag_dimension_overlay_canvas_tag = str(data.get("canvas_tag", "")).strip()
            self.preview_selected_element = {"kind": "dimension_overlay", "data": {"key": key}}

        if hb.get("kind") == "panel":
            # Panel przejmuje zaznaczenie tylko wtedy, gdy kliknięto faktycznie panel,
            # a nie otwór leżący na panelu.
            side = data.get("side", "front")
            self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
            try:
                self.holes_tree.selection_remove(self.holes_tree.selection())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if hb.get("kind") == "hole" and data.get("drag_axes"):
            index = data.get("index")
            if index is not None and 0 <= index < len(self.holes):
                # FIX278W1734I: zwykłe kliknięcie ma natychmiast aktywować otwór
                # dla klawiatury. Wcześniej pełne zaznaczenie pojawiało się dopiero
                # po rozpoczęciu przeciągania, dlatego strzałki nie działały po samym kliknięciu.
                self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
                # FIX278W1734I: jawny cel dla strzałek. Nie opieramy już
                # sterowania na fokusie, który set_hole_fields/Treeview może
                # zmienić po zwykłym kliknięciu.
                self._preview_arrow_capture_active = True
                self._preview_arrow_capture_selection = {"kind": "hole", "data": {"index": index}}
                self.editing_hole_index = index
                try:
                    self.set_hole_fields(self.holes[index])
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.select_hole_index(index)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    # TreeviewSelect może chwilowo przejąć fokus; oddajemy go Canvasowi
                    # po zakończeniu bieżącej kolejki zdarzeń Tk.
                    self.after_idle(self.preview_canvas.focus_set)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                if self.holes[index].get("locked", False):
                    self.write_log(f"Podgląd: otwór {index + 1} jest zablokowany.")
                else:
                    self.preview_drag_original_hole = dict(self.holes[index])
                    self.preview_drag_original_hole_group = self.capture_hole_group_originals(index)
                    self._preview_hole_drag_in_progress = True

        if hb.get("kind") == "panel" and data.get("drag_axes") and not self.get_preview_panel_lock_enabled():
            side = data.get("side", "front")
            if side in ["front", "back"]:
                panel_x = self.get_entry_float(f"{side}_panel_x", 0)
                panel_z = self.get_entry_float(f"{side}_panel_z", 0)
                panel_w = self.get_entry_float(f"{side}_panel_w", 0)
                panel_h = self.get_entry_float(f"{side}_panel_h", 0)

                copy_enabled = True
                try:
                    if side == "front" and hasattr(self, "front_panel_copy_holes_var"):
                        copy_enabled = bool(self.front_panel_copy_holes_var.get())
                    elif side == "back" and hasattr(self, "back_panel_copy_holes_var"):
                        copy_enabled = bool(self.back_panel_copy_holes_var.get())
                except Exception:
                    copy_enabled = True

                self.preview_drag_original_panel = {
                    "side": side,
                    "x": panel_x,
                    "z": panel_z,
                    "w": panel_w,
                    "h": panel_h,
                    "copy_enabled": copy_enabled,
                    # FIX238ZX: przy panelu wsuwanym zapamiętujemy też pozycję kieszeni/szyn,
                    # żeby przesuwanie panelu w podglądzie nie rozjeżdżało panelu i wycięcia.
                    "mount": self.front_panel_mount_mode.get() if side == "front" and hasattr(self, "front_panel_mount_mode") else (self.back_panel_mount_mode.get() if side == "back" and hasattr(self, "back_panel_mount_mode") else ""),
                    "pocket_x": self.get_entry_float(f"{side}_slide_pocket_x", panel_x),
                    "pocket_z": self.get_entry_float(f"{side}_slide_pocket_z", panel_z),
                }

                self.preview_drag_original_panel_holes = self.get_panel_holes_to_move(
                    side, panel_x, panel_z, panel_w, panel_h, copy_enabled=copy_enabled
                )
                self.preview_drag_panel_moved_holes_count = len(self.preview_drag_original_panel_holes)
                self.preview_drag_panel_moved_holes_names = [
                    str(hole.get("name", f"otwór {index + 1}"))
                    for index, hole in self.preview_drag_original_panel_holes
                ]

                self.preview_drag_original_panel_texts = self.get_panel_texts_to_move(
                    side, panel_x, panel_z, panel_w, panel_h, copy_enabled=copy_enabled
                )
                self.preview_drag_panel_moved_texts_count = len(self.preview_drag_original_panel_texts)
                self.preview_drag_panel_moved_texts_names = [
                    str(item.get("text", f"tekst {index + 1}"))
                    for index, item in self.preview_drag_original_panel_texts
                ]

        if hb.get("kind") == "text" and data.get("drag_axes"):
            index = data.get("index")
            if index is not None and 0 <= index < len(self.text_items):
                # FIX278W1742A: zwykłe kliknięcie napisu aktywuje go od razu
                # jako cel klawiatury. Wcześniej analogiczny capture istniał tylko
                # dla otworów, dlatego napis reagował na strzałki dopiero po drag.
                selection = {"kind": "text", "data": {"index": index}}
                self.preview_selected_element = selection
                self._preview_arrow_capture_active = True
                self._preview_arrow_capture_selection = selection
                self.editing_text_index = index
                text_item = dict(self.text_items[index])
                try:
                    self.set_text_fields(text_item)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.select_text_index(index)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    self.after_idle(self.preview_canvas.focus_set)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                if text_item.get("locked", False):
                    self.write_log(f"Podgląd: tekst {index + 1} ma włączoną blokadę pozycji.")
                else:
                    self.preview_drag_original_text = text_item
                try:
                    self.holes_tree.selection_remove(self.holes_tree.selection())
                    self.editing_hole_index = None
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        if hb.get("kind") == "post" and data.get("drag_axes"):
            post_id = str(data.get("post_id", "")).lower()
            if post_id in ["fl", "fr", "bl", "br"]:
                manual_mode = False
                try:
                    manual_mode = bool(self.post_position_mode.get() == "ręczne XY")
                except Exception:
                    manual_mode = False
                self.preview_drag_original_post = {
                    "post_id": post_id.upper(),
                    "x": self.get_entry_float(f"post_{post_id}_x", 0),
                    "y": self.get_entry_float(f"post_{post_id}_y", 0),
                    "manual": manual_mode,
                }

        try:
            self.update_selected_preview_toolbar()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def on_preview_drag(self, event):
        """Przeciąga otwór, panel albo słupek myszą na podglądzie."""
        # FIX278W33: kontynuacja chwilowego Pan Spacja + LPM przed kontrolą blokady projektu.
        try:
            hb_space = getattr(self, "preview_press_hitbox", None)
            if hb_space and hb_space.get("kind") == "view_pan_space":
                self.preview_drag_active = True
                return self.on_main_preview_pan_drag(event)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX272I: zablokowany projekt nie może zmieniać zaznaczenia ani geometrii z podglądu.
        try:
            if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        hb = getattr(self, "preview_press_hitbox", None)
        start = getattr(self, "preview_drag_start", None)

        if not hb or not start:
            return

        kind = hb.get("kind")
        data = hb.get("data", {})

        dx_px = event.x - start[0]
        dy_px = event.y - start[1]

        if kind == "quick_scad_button":
            if not self.preview_drag_active and abs(dx_px) < 3 and abs(dy_px) < 3:
                return "break"
            base = getattr(self, "preview_drag_original_quick_scad_button_pos", {"x": 12.0, "y": 118.0}) or {"x": 12.0, "y": 118.0}
            bx = float(base.get("x", 12.0) or 12.0) + float(dx_px)
            by = float(base.get("y", 72.0) or 118.0) + float(dy_px)
            try:
                canvas_w = max(int(self.preview_canvas.winfo_width()), 120)
                canvas_h = max(int(self.preview_canvas.winfo_height()), 90)
                bx = max(2.0, min(bx, canvas_w - 70.0))
                by = max(2.0, min(by, canvas_h - 36.0))
            except Exception:
                bx = max(2.0, bx)
                by = max(2.0, by)
            self.preview_quick_scad_button_pos = {"x": bx, "y": by}
            self.preview_quick_scad_button_hover = True
            self.preview_quick_scad_button_pressed = True
            self.preview_drag_active = True
            self.schedule_fast_preview_update()
            return "break"

        if kind == "marquee_select":
            if not self.preview_drag_active and abs(dx_px) < 3 and abs(dy_px) < 3:
                return
            self.preview_drag_active = True
            try:
                c = self.preview_canvas
                rect_id = getattr(self, "preview_marquee_rect_id", None)
                if rect_id:
                    c.delete(rect_id)
                x1, y1 = start
                x2, y2 = event.x, event.y
                self.preview_marquee_rect_id = c.create_rectangle(
                    x1, y1, x2, y2,
                    outline="#0d6efd", dash=(4, 3), width=2, fill=""
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "break"

        if kind == "preview_pan":
            self.preview_drag_active = True
            self.on_main_preview_pan_drag(event)
            return "break"

        if kind == "body_space_overlay":
            if self.preview_floating_overlays_locked():
                return "break"
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            base = getattr(self, "preview_drag_original_body_space_overlay_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            self.body_space_overlay_offset = {
                "dx": float(base.get("dx", 0.0) or 0.0) + float(dx_px),
                "dy": float(base.get("dy", 0.0) or 0.0) + float(dy_px),
            }
            self.preview_drag_active = True
            self.schedule_fast_preview_update()
            return "break"

        if kind == "guide_info_box":
            if self.preview_floating_overlays_locked():
                return "break"
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            base = getattr(self, "preview_drag_original_guide_info_box_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            self.preview_guide_info_box_offset = {
                "dx": float(base.get("dx", 0.0) or 0.0) + float(dx_px),
                "dy": float(base.get("dy", 0.0) or 0.0) + float(dy_px),
            }
            self.preview_drag_active = True
            # FIX238F: nie zmieniaj zaznaczonego obiektu na ramkę.
            # Ramka prowadnic jest tylko nakładką/HUD; po zmianie selection
            # draw_preview() nie miałby już danych obiektu i ramka znikała podczas przeciągania.
            self.schedule_fast_preview_update()
            return "break"

        if kind == "position_hud":
            if self.preview_floating_overlays_locked():
                return "break"
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            base = getattr(self, "preview_drag_original_position_hud_offset", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            self.preview_position_hud_offset = {
                "dx": float(base.get("dx", 0.0) or 0.0) + float(dx_px),
                "dy": float(base.get("dy", 0.0) or 0.0) + float(dy_px),
            }
            self.preview_drag_active = True
            # W1734D: HUD jest tylko nakładką. Zachowaj zaznaczony otwór/tekst,
            # aby podczas przeciągania nie znikały jego parametry z HUD-u.
            self.schedule_fast_preview_update()
            return "break"

        if kind == "ruler_label":
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            idx = int(data.get("index", -1) or -1)
            measurements = list(getattr(self, "preview_ruler_measurements", []) or [])
            if 0 <= idx < len(measurements) and isinstance(measurements[idx], dict):
                base = getattr(self, "preview_drag_original_ruler_label_offset", {"dx": 0.0, "dy": 0.0})
                measurements[idx]["label_offset"] = {
                    "dx": float(base.get("dx", 0.0) or 0.0) + float(dx_px),
                    "dy": float(base.get("dy", 0.0) or 0.0) + float(dy_px),
                }
                self.preview_ruler_measurements = measurements
                self.preview_drag_active = True
                self.preview_selected_element = {"kind": "ruler_label", "data": {"index": idx}}
                self.schedule_fast_preview_update()
            return

        if kind == "dimension_overlay":
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            key = str(data.get("key", "")).strip()
            if not key:
                return

            # W1690: podczas przeciągania przesuwamy istniejące elementy Canvas,
            # bez kosztownego pełnego renderowania podglądu przy każdym pikselu.
            last = getattr(self, "preview_drag_dimension_overlay_last_delta", {"dx": 0.0, "dy": 0.0}) or {"dx": 0.0, "dy": 0.0}
            step_dx = float(dx_px) - float(last.get("dx", 0.0) or 0.0)
            step_dy = float(dy_px) - float(last.get("dy", 0.0) or 0.0)
            canvas_tag = str(getattr(self, "preview_drag_dimension_overlay_canvas_tag", "") or data.get("canvas_tag", "")).strip()
            canvas = getattr(self, "preview_canvas", None)
            if canvas is not None and canvas_tag and (step_dx or step_dy):
                try:
                    canvas.move(canvas_tag, step_dx, step_dy)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.preview_drag_dimension_overlay_last_delta = {"dx": float(dx_px), "dy": float(dy_px)}
            self.preview_drag_active = True
            self.preview_selected_element = {"kind": "dimension_overlay", "data": {"key": key}}
            return "break"

        original_group = getattr(self, "preview_drag_original_multi_selection", None)
        if original_group and len(self.get_preview_multi_selection()) >= 2:
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            self.preview_drag_active = True
            self.preview_drag_group_active = True
            self._begin_geometry_drag_refresh_decoupling("multi_selection")

            try:
                scale = float(data.get("_scale", 0) or 0)
            except Exception:
                scale = 0.0
            x_drag_sign = 1.0
            if scale <= 0:
                axes = data.get("drag_axes", [])
                for axis in axes:
                    try:
                        if abs(float(axis.get("dx", 0))) > 0:
                            x_drag_sign = -1.0 if float(axis.get("dx", 0)) < 0 else 1.0
                            scale = 1.0 / abs(float(axis.get("dx", 0)))
                            break
                        if abs(float(axis.get("dy", 0))) > 0:
                            scale = 1.0 / abs(float(axis.get("dy", 0)))
                            break
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if scale <= 0:
                scale = 1.0

            dx_mm = self.snap_preview_value((dx_px / scale) * x_drag_sign)
            dy_mm = self.snap_preview_value(-dy_px / scale)

            # W1745B2: pełny preset złożony musi używać osi hitboxa bieżącego
            # rzutu. Szczególnie LEFT/RIGHT w AUTO są obrócone o 90°, więc
            # ekranowy pion to Y, a ekranowy poziom to Z. Ogólne dx/dy używane
            # przez mieszane wielozaznaczenie zamieniało te osie po włączeniu
            # shape-fit.
            moved_count = self._move_complete_compound_multi_selection_from_hitbox(
                original_group, data, dx_px, dy_px
            )
            if moved_count is None:
                moved_count = self.restore_and_move_multi_selection_drag_state(original_group, dx_mm, dy_mm)
            self.preview_drag_group_last_dx = dx_mm
            self.preview_drag_group_last_dy = dy_mm
            self._update_partial_2d_drag_overlay("multi_selection", data, dx_px, dy_px)
            self._schedule_live_geometry_overlay("multi_selection")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "edge_label":
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            edge_name = str(data.get("edge", "")).strip().lower()
            offset_key = f"edge_{edge_name}_label"
            original_offsets = getattr(self, "preview_drag_original_view_offsets", None)
            if not isinstance(original_offsets, dict):
                original_offsets = self.get_preview_view_offsets_config()
            offsets = self.get_preview_view_offsets_config()
            base = original_offsets.get(offset_key, {"dx": 0.0, "dy": 0.0})
            offsets[offset_key] = {
                "dx": float(base.get("dx", 0.0) or 0.0) + dx_px,
                "dy": float(base.get("dy", 0.0) or 0.0) + dy_px,
            }
            self.preview_selected_element = {"kind": "edge_label", "data": {"edge": edge_name}}
            self.preview_drag_active = True
            self.schedule_fast_preview_update()
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "preview_view":
            if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
                return
            view_name = str(data.get("view", "")).strip().lower()
            if self.get_preview_side_locked(view_name):
                self.preview_selected_element = {"kind": "preview_view", "data": {"view": view_name}}
                self.schedule_fast_preview_update()
                return
            self.preview_drag_active = True
            if view_name in ["front", "back", "left", "right", "lid", "case_bottom", "panel_front", "panel_back", "round_body"]:
                original_offsets = getattr(self, "preview_drag_original_view_offsets", None)
                if not isinstance(original_offsets, dict):
                    original_offsets = self.get_preview_view_offsets_config()
                offsets = self.get_preview_view_offsets_config()
                base = original_offsets.get(view_name, {"dx": 0.0, "dy": 0.0})
                offsets[view_name] = {
                    "dx": float(base.get("dx", 0.0) or 0.0) + dx_px,
                    "dy": float(base.get("dy", 0.0) or 0.0) + dy_px,
                }
                self.preview_selected_element = {"kind": "preview_view", "data": {"view": view_name}}
                # W515: offset rzutu musi być widoczny podczas ruchu, a nie dopiero
                # po zoomie/rolce. Dedykowany limiter renderuje najnowszą pozycję.
                self.schedule_auto_view_drag_live_preview(max_fps=32)
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        axes = data.get("drag_axes", [])
        if not axes:
            return

        if not self.preview_drag_active and abs(dx_px) < 2 and abs(dy_px) < 2:
            return

        self.preview_drag_active = True
        self._begin_geometry_drag_refresh_decoupling(kind)

        if kind == "hole":
            original = getattr(self, "preview_drag_original_hole", None)
            if original is None:
                return

            index = data.get("index")
            if index is None or index < 0 or index >= len(self.holes):
                return

            updated = dict(original)
            for axis in axes:
                try:
                    field = axis.get("field")
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    old_value = float(original.get(field, 0))
                    new_value = old_value + dx_px * dx_mul + dy_px * dy_mul
                    updated[field] = self.snap_preview_value(new_value)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            updated = self.clamp_hole_position(updated)
            group_originals = getattr(self, "preview_drag_original_hole_group", []) or []
            if group_originals:
                try:
                    dx_g = float(updated.get("x", 0)) - float(original.get("x", 0))
                    dy_g = float(updated.get("y", 0)) - float(original.get("y", 0))
                    dz_g = float(updated.get("z", 0)) - float(original.get("z", 0))
                    self.apply_group_delta_from_originals(group_originals, dx_g, dy_g, dz_g)
                    # W1745A3: wynik aktywnego elementu bierzemy z całej grupy.
                    # Wcześniejsze ponowne wpisanie ``updated`` nadpisywało wspólny
                    # clamp grupy i mogło ponownie rozrywać/sprasowywać preset.
                    updated = dict(self.holes[index])
                except Exception:
                    self.project_controller.update_model_item(
                        "holes", index, updated, source="preview:drag:hole:fallback"
                    )
            else:
                self.project_controller.update_model_item(
                    "holes", index, updated, source="preview:drag:hole"
                )
            self.editing_hole_index = index
            self.preview_selected_element = {"kind": "hole", "data": {"index": index}}

            # FIX278W1740U: zwykłe żądanie przez after() mogło zostać
            # zagłodzone przez ciągłe zdarzenia B1-Motion. Dedykowany limiter
            # wykonuje pierwszą i kolejne należne klatki bezpośrednio w obsłudze
            # ruchu, a pozostałe scala do maks. 30 FPS. Mini3D nadal jest
            # wstrzymane przez _preview_hole_drag_in_progress.
            # W1744A: scena techniczna 2D nie jest już renderowana 30 razy/s.
            # Przesuwamy tylko lokalny obrys aktywnego otworu/grupy.
            self._update_partial_2d_drag_overlay("hole", data, dx_px, dy_px)
            # Zachowujemy publiczny kontrakt W1740U. W1744A implementacja
            # limitera rozpoznaje aktywny partial redraw i nie uruchamia wtedy
            # pełnego draw_preview().
            self.schedule_hole_drag_live_preview(max_fps=30)
            self._schedule_live_geometry_overlay("hole")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "pcb_clip":
            clip_id_for_lock = int(data.get("clip_id", 1) or 1)
            if clip_id_for_lock in getattr(self, "preview_locked_pcb_clips", set()):
                self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id_for_lock}}
                self.schedule_fast_preview_update()
                return
            original_clip = getattr(self, "preview_drag_original_pcb_clip", None)
            if not original_clip:
                return

            clip_id = int(original_clip.get("clip_id", data.get("clip_id", 1)) or 1)
            if clip_id not in [1, 2]:
                return

            values = {
                f"pcb_edge_holder_{clip_id}_x": float(original_clip.get("x", 0)),
                f"pcb_edge_holder_{clip_id}_y": float(original_clip.get("y", 0)),
            }

            for axis in axes:
                try:
                    field = axis.get("field")
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    if field in values:
                        values[field] = self.snap_preview_value(values[field] + dx_px * dx_mul + dy_px * dy_mul)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.set_entry_value(f"pcb_edge_holder_{clip_id}_x", values[f"pcb_edge_holder_{clip_id}_x"])
            self.set_entry_value(f"pcb_edge_holder_{clip_id}_y", values[f"pcb_edge_holder_{clip_id}_y"])
            self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
            self._update_partial_2d_drag_overlay("pcb_clip", data, dx_px, dy_px)
            self._schedule_live_geometry_overlay("pcb_clip")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "pcb_board":
            if bool(data.get("locked", False)):
                self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
                self.schedule_fast_preview_update()
                return
            original_board = getattr(self, "preview_drag_original_pcb_board", None)
            if not original_board:
                return

            values = {
                "pcb_board_x": float(original_board.get("x", 0)),
                "pcb_board_y": float(original_board.get("y", 0)),
            }

            for axis in axes:
                try:
                    field = axis.get("field")
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    if field in values:
                        values[field] = self.snap_preview_value(values[field] + dx_px * dx_mul + dy_px * dy_mul)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.set_entry_value("pcb_board_x", values["pcb_board_x"])
            self.set_entry_value("pcb_board_y", values["pcb_board_y"])
            self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
            self._update_partial_2d_drag_overlay("pcb_board", data, dx_px, dy_px)
            self._schedule_live_geometry_overlay("pcb_board")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "display":
            original_display = getattr(self, "preview_drag_original_display", None)
            if not original_display:
                return

            values = dict(original_display.get("values", {}))
            target = str(original_display.get("target", data.get("target", "lid_display_window"))).strip().lower()
            if target == "lid_display":
                target = "lid_display_window"
            if target in getattr(self, "preview_locked_display_targets", set()):
                self.preview_selected_element = {"kind": "display", "data": {"target": target}}
                self.schedule_fast_preview_update()
                return

            for axis in axes:
                try:
                    field = str(axis.get("field", "")).strip()
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    if field in values:
                        values[field] = self.snap_preview_value(values[field] + dx_px * dx_mul + dy_px * dy_mul)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            group_originals = dict(original_display.get("group_values", {}) or {})
            if self._is_primary_tft_group_target(target) and group_originals:
                if self._primary_tft_group_locked():
                    self.preview_selected_element = {"kind": "display", "data": {"target": target}}
                    self.schedule_fast_preview_update()
                    return
                fields = self._PRIMARY_TFT_GROUP_FIELDS.get(target)
                if fields and fields[0] in values and fields[1] in values:
                    x_key, y_key = fields
                    base_x = float(group_originals.get(x_key, original_display.get("values", {}).get(x_key, 0.0)))
                    base_y = float(group_originals.get(y_key, original_display.get("values", {}).get(y_key, 0.0)))
                    delta_x = float(values[x_key]) - base_x
                    delta_y = float(values[y_key]) - base_y
                    delta_x, delta_y = self._constrain_primary_tft_group_delta(
                        group_originals, delta_x, delta_y
                    )
                    self._apply_primary_tft_group_delta(group_originals, delta_x, delta_y)
                else:
                    for field, value in values.items():
                        self.set_entry_value(field, value)
            else:
                try:
                    min_x, max_x, min_y, max_y = self.get_display_drag_bounds(target)
                    x_fields = [f for f in values if f.endswith("_x")]
                    y_fields = [f for f in values if f.endswith("_y")]
                    for field in x_fields:
                        values[field] = self.clamp_preview_value(values[field], min_x, max_x)
                    for field in y_fields:
                        values[field] = self.clamp_preview_value(values[field], min_y, max_y)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                for field, value in values.items():
                    self.set_entry_value(field, value)

            self.preview_selected_element = {"kind": "display", "data": {"target": target}}
            self._update_partial_2d_drag_overlay("display", data, dx_px, dy_px)
            self._schedule_live_geometry_overlay("display")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "panel":
            side_lock = str(data.get("side", "front")).strip().lower()
            if self.get_preview_panel_lock_enabled() or side_lock in getattr(self, "preview_locked_panels", set()):
                self.preview_selected_element = {"kind": "panel", "data": {"side": data.get("side", "front")}}
                self.schedule_fast_preview_update()
                return

            original_panel = getattr(self, "preview_drag_original_panel", None)
            if not original_panel:
                return

            side = original_panel.get("side", data.get("side", "front"))
            if side not in ["front", "back"]:
                return

            values = {
                f"{side}_panel_x": float(original_panel.get("x", 0)),
                f"{side}_panel_z": float(original_panel.get("z", 0)),
            }

            for axis in axes:
                try:
                    field = axis.get("field")
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    if field in values:
                        values[field] = self.snap_preview_value(values[field] + dx_px * dx_mul + dy_px * dy_mul)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                min_x, max_x, min_z, max_z = self.get_panel_drag_bounds(
                    side,
                    float(original_panel.get("w", self.get_entry_float(f"{side}_panel_w", 0))),
                    float(original_panel.get("h", self.get_entry_float(f"{side}_panel_h", 0))),
                )
                values[f"{side}_panel_x"] = self.clamp_preview_value(values[f"{side}_panel_x"], min_x, max_x)
                values[f"{side}_panel_z"] = self.clamp_preview_value(values[f"{side}_panel_z"], min_z, max_z)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.apply_panel_preview_position(
                side,
                values[f"{side}_panel_x"],
                values[f"{side}_panel_z"],
                original_panel=original_panel,
                original_holes=getattr(self, "preview_drag_original_panel_holes", []),
                original_texts=getattr(self, "preview_drag_original_panel_texts", []),
                refresh_lists=False,
            )

            # Kieszeń, szyny i belka mają własne współrzędne i nie są przesuwane.
            # W513: podgląd panelu odświeża się na żywo, ale jest ograniczony
            # do kontrolowanej liczby klatek, aby nie blokować pętli Tkintera.
            self._update_partial_2d_drag_overlay("panel", data, dx_px, dy_px)
            # Publiczny limiter panelu pozostaje dla zgodności, ale podczas
            # geometrycznego drag W1744A jest lekkim no-opem.
            self.schedule_panel_drag_live_preview(max_fps=28)
            self._schedule_live_geometry_overlay("panel")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "text":
            original_text = getattr(self, "preview_drag_original_text", None)
            if original_text is None:
                return

            index = data.get("index")
            if index is None or index < 0 or index >= len(self.text_items):
                return

            updated = dict(original_text)
            for axis in axes:
                try:
                    field = axis.get("field")
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    if field in ["x", "y", "z"]:
                        old_value = float(original_text.get(field, 0))
                        updated[field] = self.snap_preview_value(old_value + dx_px * dx_mul + dy_px * dy_mul)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.project_controller.update_model_item(
                "texts", index, updated, source="preview:drag:text"
            )
            self.editing_text_index = index
            self.preview_selected_element = {"kind": "text", "data": {"index": index}}

            try:
                # FIX278W1705E: aktualizujemy pola, ale nie wykonujemy
                # selection_set przy każdym pikselu ruchu myszy. Zaznaczenie
                # jest już ustalone w on_preview_press; ponowne generowanie
                # TreeviewSelect powodowało brak odpowiedzi GUI.
                self.set_text_fields(updated)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self._update_partial_2d_drag_overlay("text", data, dx_px, dy_px)
            self._schedule_live_geometry_overlay("text")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

        if kind == "post":
            original_post = getattr(self, "preview_drag_original_post", None)
            if not original_post:
                return

            if not original_post.get("manual", False):
                return

            post_id = str(original_post.get("post_id", data.get("post_id", ""))).lower()
            if post_id not in ["fl", "fr", "bl", "br"]:
                return

            values = {
                f"post_{post_id}_x": float(original_post.get("x", 0)),
                f"post_{post_id}_y": float(original_post.get("y", 0)),
            }

            for axis in axes:
                try:
                    field = axis.get("field")
                    dx_mul = float(axis.get("dx", 0))
                    dy_mul = float(axis.get("dy", 0))
                    if field in values:
                        values[field] = self.snap_preview_value(values[field] + dx_px * dx_mul + dy_px * dy_mul)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            try:
                self.set_entry_value(f"post_{post_id}_x", values[f"post_{post_id}_x"])
                self.set_entry_value(f"post_{post_id}_y", values[f"post_{post_id}_y"])
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.preview_selected_element = {"kind": "post", "data": {"post_id": post_id.upper()}}
            self._update_partial_2d_drag_overlay("post", data, dx_px, dy_px)
            self._schedule_live_geometry_overlay("post")
            self.schedule_floating_preview_object_info_update(delay=40)
            return

    def _preview_drag_keep_current_tab(self, target_tab=None):
        """FIX277W: po przeciąganiu nie zmieniaj aktywnej zakładki.

        Parametr pozostaje dla czytelności istniejących gałęzi obsługi drag.
        Użytkownik nadal może przejść do ustawień pojedynczym kliknięciem lub
        dwuklikiem, ale sam ruch myszą nie wyrywa go z aktualnego kontekstu.
        """
        return False

    def on_preview_release(self, event):
        """Kończy kliknięcie lub przeciąganie na podglądzie."""
        # FIX278W1743A: po zakończeniu dowolnego ruchu geometrycznego wolno
        # wykonać jedną lekką synchronizację WebGL. Dokładny OpenSCAD pozostaje
        # wyłącznie na żądanie użytkownika.
        self._preview_hole_drag_in_progress = False
        # W1744A: lokalny LIVE 2D znika przed jedynym pełnym redraw końcowym.
        self._clear_partial_2d_drag_overlay("button_release")
        self._finish_geometry_drag_refresh_decoupling()
        # FIX278W1734I: po każdej operacji myszą klawiatura wraca do podglądu.
        # after_idle omija chwilowe przejęcie fokusu przez Treeview/HUD podczas
        # aktualizacji zaznaczenia i pól edytora.
        try:
            self.after_idle(self.preview_canvas.focus_set)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        # FIX278W33: zakończenie chwilowego przesuwania Spacja + LPM.
        try:
            hb_space = getattr(self, "preview_press_hitbox", None)
            if hb_space and hb_space.get("kind") == "view_pan_space":
                self.on_main_preview_pan_end(event)
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX272I: zablokowany projekt nie może zmieniać zaznaczenia ani geometrii z podglądu.
        try:
            if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_active = False
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        hb = getattr(self, "preview_press_hitbox", None)
        dragged = bool(getattr(self, "preview_drag_active", False))
        dimension_overlay_base = dict(
            getattr(self, "preview_drag_original_dimension_overlay_offset", None)
            or {"dx": 0.0, "dy": 0.0}
        )
        dimension_overlay_delta = dict(
            getattr(self, "preview_drag_dimension_overlay_last_delta", None)
            or {"dx": 0.0, "dy": 0.0}
        )

        # FIX254J: kliknięcie okrągłego SCAD > uruchamia OpenSCAD, przeciągnięcie zapisuje pozycję.
        try:
            if hb and hb.get("kind") == "quick_scad_button":
                if dragged:
                    pos = getattr(self, "preview_quick_scad_button_pos", {"x": 12.0, "y": 118.0}) or {"x": 12.0, "y": 118.0}
                    if not isinstance(getattr(self, "app_config", None), dict):
                        self.app_config = {}
                    self.app_config["preview_quick_scad_button_pos"] = {
                        "x": float(pos.get("x", 12.0) or 12.0),
                        "y": float(pos.get("y", 118.0) or 118.0),
                    }
                    try:
                        self.save_app_config()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    try:
                        self.write_log(f"SCAD >: zapisano pozycję przycisku X={pos.get('x', 12):.0f}, Y={pos.get('y', 118):.0f}.")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                else:
                    self.open_scad_in_openscad()
                self.preview_press_hitbox = None
                self.preview_drag_start = None
                self.preview_drag_original_quick_scad_button_pos = None
                self.preview_quick_scad_button_pressed = False
                self.preview_drag_active = False
                self.draw_preview()
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.preview_press_hitbox = None
        self.preview_drag_start = None
        drag_undo_snapshot = getattr(self, "preview_drag_undo_snapshot", None)
        self.preview_drag_original_hole = None
        self.preview_drag_original_hole_group = []
        self.preview_drag_original_panel = None
        self.preview_drag_original_post = None
        self.preview_drag_original_pcb_board = None
        self.preview_drag_original_pcb_clip = None
        drag_group_active = bool(getattr(self, "preview_drag_group_active", False))
        drag_group_dx = float(getattr(self, "preview_drag_group_last_dx", 0.0) or 0.0)
        drag_group_dy = float(getattr(self, "preview_drag_group_last_dy", 0.0) or 0.0)
        self.preview_drag_original_multi_selection = None
        self.preview_drag_group_active = False
        self.preview_drag_group_last_dx = 0.0
        self.preview_drag_group_last_dy = 0.0
        self.preview_drag_original_text = None
        self.preview_drag_original_display = None
        self.preview_drag_original_view_offsets = None
        self.preview_drag_original_ruler_label_offset = None
        self.preview_drag_original_dimension_overlay_offset = None
        self.preview_drag_dimension_overlay_last_delta = {"dx": 0.0, "dy": 0.0}
        self.preview_drag_dimension_overlay_canvas_tag = ""
        self.preview_drag_original_position_hud_offset = None
        self.preview_drag_original_guide_info_box_offset = None
        self.preview_drag_original_body_space_overlay_offset = None
        self.preview_drag_undo_snapshot = None
        self.preview_drag_active = False

        if hb and hb.get("kind") == "multi_select_done":
            # FIX273F: klik został w całości obsłużony przy ButtonPress.
            # Nie wolno tu czyścić grupy, nawet gdy zawiera na razie jeden element.
            self.preview_press_hitbox = None
            self.preview_drag_start = None
            self.preview_drag_active = False
            self.draw_preview()
            self.update_selected_preview_toolbar()
            return "break"

        if hb is None:
            # FIX272Z: po wyspecjalizowanym Ctrl/Shift+ButtonPress stan hitboxa jest
            # celowo pusty. ButtonRelease nie może wtedy skasować utworzonej grupy.
            if not (self.is_multi_select_event(event) or len(self.get_preview_multi_selection()) >= 2):
                self.preview_selected_element = None
                self.clear_preview_multi_selection()
                self.clear_text_selection_from_preview()
                self.clear_hole_selection_from_preview()
            self.draw_preview("selection.changed")
            self.update_floating_preview_object_info_if_open()
            return

        kind = hb.get("kind")
        data = hb.get("data", {})

        if kind == "marquee_select":
            try:
                rect_id = getattr(self, "preview_marquee_rect_id", None)
                if rect_id:
                    self.preview_canvas.delete(rect_id)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.preview_marquee_rect_id = None
            start_xy = getattr(self, "preview_marquee_start", None) or (event.x, event.y)
            self.preview_marquee_start = None
            if dragged:
                self.apply_preview_marquee_selection(
                    start_xy[0], start_xy[1], event.x, event.y,
                    append=bool((data or {}).get("append", False))
                )
                self.update_floating_preview_object_info_if_open()
                return "break"
            if not bool((data or {}).get("append", False)):
                self.preview_selected_element = None
                self.clear_preview_multi_selection()
                self.clear_text_selection_from_preview()
                self.clear_hole_selection_from_preview()
            self.draw_preview("selection.changed")
            self.update_floating_preview_object_info_if_open()
            return

        if kind == "preview_pan":
            self.on_main_preview_pan_end(event)
            self.draw_preview()
            return

        if kind == "body_space_overlay":
            self.preview_drag_original_body_space_overlay_offset = None
            if dragged:
                try:
                    self.snap_preview_floating_overlay_to_edges("body_space_overlay")
                    self.save_app_config()
                    self.write_log("Podgląd: przesunięto i zapisano położenie ramki BODY / miejsce na elektronikę.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            return

        if kind == "guide_info_box":
            self.preview_drag_original_guide_info_box_offset = None
            if dragged:
                try:
                    self.snap_preview_floating_overlay_to_edges("guide_info_box")
                    self.save_app_config()
                    self.write_log("Podgląd: przesunięto i zapisano ramkę prowadnic zaznaczenia.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            return

        if kind == "position_hud":
            if dragged:
                try:
                    self.snap_preview_floating_overlay_to_edges("position_hud")
                    self.save_app_config()
                    self.write_log("Podgląd: przesunięto i zapisano opis współrzędnych zaznaczonego obiektu.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            return

        if kind == "ruler_label":
            if dragged:
                try:
                    self.write_log(f"Pomiar: przesunięto opis wartości pomiaru #{int(data.get('index', 0)) + 1}.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.draw_preview()
            return

        if kind == "dimension_overlay":
            if dragged:
                try:
                    key = str(data.get("key", "")).strip()
                    base = dimension_overlay_base
                    delta = dimension_overlay_delta
                    if not isinstance(getattr(self, "app_config", None), dict):
                        self.app_config = {}
                    overlay_bbox = data.get("overlay_bbox")
                    model_bbox = data.get("model_bbox")
                    if (isinstance(overlay_bbox, (list, tuple)) and len(overlay_bbox) == 4
                            and isinstance(model_bbox, (list, tuple)) and len(model_bbox) == 4):
                        bx1, by1, bx2, by2 = map(float, overlay_bbox)
                        mx1, my1, mx2, my2 = map(float, model_bbox)
                        dx = float(delta.get("dx", 0.0) or 0.0)
                        dy = float(delta.get("dy", 0.0) or 0.0)
                        bx1, bx2 = bx1 + dx, bx2 + dx
                        by1, by2 = by1 + dy, by2 + dy
                        gaps = {
                            "left": mx1 - bx2,
                            "right": bx1 - mx2,
                            "top": my1 - by2,
                            "bottom": by1 - my2,
                        }
                        outside = [(gap, side) for side, gap in gaps.items() if gap >= 0.0]
                        if outside:
                            gap, side = min(outside, key=lambda item: item[0])
                        else:
                            cx, cy = (bx1 + bx2) / 2.0, (by1 + by2) / 2.0
                            mcx, mcy = (mx1 + mx2) / 2.0, (my1 + my2) / 2.0
                            nx = (cx - mcx) / max(1.0, (mx2 - mx1) / 2.0)
                            ny = (cy - mcy) / max(1.0, (my2 - my1) / 2.0)
                            if abs(nx) >= abs(ny):
                                side = "right" if nx >= 0 else "left"
                            else:
                                side = "bottom" if ny >= 0 else "top"
                            gap = 12.0
                        if side in {"left", "right"}:
                            along = (by1 - my1) / max(1.0, (my2 - my1) - (by2 - by1))
                        else:
                            along = (bx1 - mx1) / max(1.0, (mx2 - mx1) - (bx2 - bx1))
                        anchors = self.app_config.get("preview_dimension_overlay_anchors")
                        if not isinstance(anchors, dict):
                            anchors = {}
                            self.app_config["preview_dimension_overlay_anchors"] = anchors
                        anchors[key] = {
                            "side": side,
                            "gap": max(8.0, min(240.0, float(gap))),
                            "along": max(0.0, min(1.0, float(along))),
                        }
                    else:
                        # Zachowanie kompatybilności dla innych starszych nakładek.
                        offsets = self.app_config.get("preview_dimension_overlay_offsets")
                        if not isinstance(offsets, dict):
                            offsets = {}
                            self.app_config["preview_dimension_overlay_offsets"] = offsets
                        offsets[key] = {
                            "dx": max(-5000.0, min(5000.0, float(base.get("dx", 0.0) or 0.0) + float(delta.get("dx", 0.0) or 0.0))),
                            "dy": max(-5000.0, min(5000.0, float(base.get("dy", 0.0) or 0.0) + float(delta.get("dy", 0.0) or 0.0))),
                        }
                    self.save_app_config()
                    self.write_log(f"Podgląd: zapisano kotwicę okna względem modelu: {str(data.get('label', key) or key)}.")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.preview_drag_dimension_overlay_last_delta = {"dx": 0.0, "dy": 0.0}
            self.preview_drag_dimension_overlay_canvas_tag = ""
            self.draw_preview()
            return

        if not dragged and bool(getattr(self, "preview_multi_click_modifier", False)):
            self.toggle_preview_multi_selection(
                kind,
                data,
                anchor=getattr(self, "preview_multi_click_anchor", None),
            )
            self.preview_multi_click_anchor = None
            self.preview_multi_click_modifier = False
            return "break"

        if dragged and drag_group_active:
            self.push_undo_snapshot(drag_undo_snapshot, "przeciągnięcie grupy elementów")
            self.refresh_holes_tree()
            if hasattr(self, "texts_tree"):
                self.refresh_texts_tree()

            # W1745B1: aktywny shape-fit może automatycznie zmienić W/R/X/Y
            # członu presetu podczas drag grupowego. Formularz musi po puszczeniu
            # myszy zostać zsynchronizowany z MODELEM, inaczej następne kliknięcie
            # uruchamia fałszywe pytanie „Niezastosowane zmiany elementów”.
            try:
                active_idx = int(getattr(self, "editing_hole_index", -1))
                selected_holes = {
                    int((item.get("data", {}) or {}).get("index", -1))
                    for item in (self.get_preview_multi_selection() or [])
                    if str(item.get("kind", "")) == "hole"
                }
                if 0 <= active_idx < len(self.holes) and active_idx in selected_holes:
                    self.set_hole_fields(self.holes[active_idx])
                    self.refresh_hole_info_panel()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            self.draw_preview()
            self.write_log(
                f"Grupa: przeciągnięto elementy myszą. "
                f"DX={drag_group_dx:g} DY={drag_group_dy:g}. "
                f"Liczba elementów: {len(self.get_preview_multi_selection())}."
            )
            return

        # FIX116:
        # Te wartości są ustawiane podczas realnego przeciągania panelu.
        # Przy samym kliknięciu / krótkim ruchu myszy mogły nie istnieć,
        # a log po puszczeniu myszy próbował ich użyć.
        moved_panel_holes_count = int(getattr(self, "preview_drag_panel_moved_holes_count", 0) or 0)
        moved_panel_holes_names = list(getattr(self, "preview_drag_panel_moved_holes_names", []) or [])
        moved_panel_texts_count = int(getattr(self, "preview_drag_panel_moved_texts_count", 0) or 0)
        moved_panel_texts_names = list(getattr(self, "preview_drag_panel_moved_texts_names", []) or [])

        if dragged and kind == "pcb_clip":
            clip_id = int(data.get("clip_id", 1) or 1)
            self.push_undo_snapshot(drag_undo_snapshot, f"przesunięcie PCB clip {clip_id}")
            self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
            self._preview_drag_keep_current_tab("tab_screws")
            self.draw_preview()
            self.write_log(
                f"Podgląd: przesunięto PCB clip {clip_id} "
                f"X={self.get_entry_float(f'pcb_edge_holder_{clip_id}_x', 0):g} "
                f"Y={self.get_entry_float(f'pcb_edge_holder_{clip_id}_y', 0):g}."
            )
            return

        if dragged and kind == "pcb_board":
            self.push_undo_snapshot(drag_undo_snapshot, "przesunięcie obrysu PCB")
            self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
            self._preview_drag_keep_current_tab("tab_screws")
            self.draw_preview()
            self.write_log(
                "Podgląd: przesunięto obrys PCB "
                f"X={self.get_entry_float('pcb_board_x', 0):g} "
                f"Y={self.get_entry_float('pcb_board_y', 0):g}."
            )
            return

        if dragged and kind == "display":
            target = str(data.get("target", "lid_display_window"))
            labels = {
                "lid_display_window": "okno wyświetlacza",
                "lid_display_frame": "ramkę/kieszeń wyświetlacza",
                "lid_display_bezel": "ramkę wciskaną",
                "lid_display_posts": "słupki wyświetlacza",
                "tilting_display_flap": "klapkę ruchomego TFT",
                "lid_inside_tft_zero_pocket": "kieszeń pozycji 0° TFT",
                "lid_inside_usb_pocket": "wnękę płytki USB-C",
                "lid_post_fl": "słupek LID FL", "lid_post_fr": "słupek LID FR",
                "lid_post_bl": "słupek LID BL", "lid_post_br": "słupek LID BR",
                "lid_hole_fl": "otwór LID FL", "lid_hole_fr": "otwór LID FR",
                "lid_hole_bl": "otwór LID BL", "lid_hole_br": "otwór LID BR",
            }
            try:
                display_label = self.get_preview_display_target_label(target)
            except Exception:
                display_label = labels.get(target, "element wyświetlacza")
            self.push_undo_snapshot(drag_undo_snapshot, f"przesunięcie: {display_label}")
            self.preview_selected_element = {"kind": "display", "data": {"target": target}}
            _display_tab = "tab_lid" if (
                target.startswith("lid_post_") or target.startswith("lid_hole_")
            ) else "tab_tft"
            self._preview_drag_keep_current_tab(_display_tab)
            self.draw_preview()
            # R9.4B: po release odnawiamy wyłącznie capture celu DISPLAY.
            self._activate_display_arrow_capture(target)
            # Po puszczeniu myszy na Sketch utrzymaj fokus na Canvasie, aby
            # priority-router Tk dostał następny KeyPress.
            try:
                self.preview_canvas.focus_set()
                self.after_idle(self.preview_canvas.focus_set)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            if self._is_primary_tft_group_target(target):
                self.write_log(f"Podgląd: przesunięto cały zespół TFT przez {display_label}.")
            else:
                self.write_log(f"Podgląd: przesunięto niezależnie {display_label}.")
            return

        if dragged and kind == "preview_view":
            view_name = str(data.get("view", "")).strip().lower()
            self.preview_selected_element = {"kind": "preview_view", "data": {"view": view_name}}
            self.save_preview_view_offsets()
            self.finish_auto_view_drag_live_preview()
            self.write_log(f"Podgląd: zapisano pozycję widoku {view_name}.")
            return

        if dragged and kind == "hole":
            self.push_undo_snapshot(drag_undo_snapshot, "przesunięcie otworu")
            index = data.get("index")
            if index is not None and 0 <= index < len(self.holes):
                hole = self.holes[index]
                wall = self.normalize_text_wall_name(hole.get("wall", ""))
                if wall:
                    self.set_holes_filter_to_wall(wall, select_index=index)
                else:
                    self.refresh_holes_tree()
                    self.select_hole_index(index)
                self.set_hole_fields(hole)
                self.refresh_hole_info_panel()
                self._preview_drag_keep_current_tab("tab_holes")
                # FIX278W1740U: anuluj ewentualną klatkę oczekującą i pokaż
                # natychmiast pozycję końcową. Zastępuje dodatkowe draw_preview,
                # więc zwolnienie myszy nie tworzy dwóch renderów 2D.
                self.finish_hole_drag_live_preview()
                group_id = hole.get("group_id", "")
                group_count = len(self.get_hole_group_indices(group_id)) if group_id else 0
                if group_count > 1:
                    self.write_log(
                        "Podgląd: przesunięto grupę otworów "
                        f"{hole.get('group_name', hole.get('name', 'grupa'))} ({group_count} elem.) "
                        f"X={hole.get('x', 0)} Y={hole.get('y', 0)} Z={hole.get('z', 0)}."
                    )
                else:
                    self.write_log(
                        "Podgląd: przesunięto otwór "
                        f"{index + 1}: {hole.get('name', '')} "
                        f"X={hole.get('x', 0)} Y={hole.get('y', 0)} Z={hole.get('z', 0)}."
                    )
            return

        if dragged and kind == "panel":
            self.push_undo_snapshot(drag_undo_snapshot, "przesunięcie panelu")
            side = data.get("side", "front")
            if self.get_preview_panel_lock_enabled():
                self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
                self._preview_drag_keep_current_tab("tab_panels")
                self.draw_preview()
                self.write_log(
                    f"Podgląd: panel {side} jest zablokowany. "
                    "Wyłącz opcję 'Blokuj panele', żeby przesuwać panel myszą."
                )
                return
            if side in ["front", "back"]:
                self.preview_selected_element = {"kind": "panel", "data": {"side": side}}
                try:
                    self.refresh_holes_tree()
                    self.holes_tree.selection_remove(self.holes_tree.selection())
                    self.editing_hole_index = None
                    self.refresh_hole_info_panel()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                self._preview_drag_keep_current_tab("tab_panels")
                self.finish_panel_drag_live_preview()
                names_txt = ""
                if moved_panel_holes_names:
                    names_txt = " (" + ", ".join(moved_panel_holes_names[:6])
                    if len(moved_panel_holes_names) > 6:
                        names_txt += ", ..."
                    names_txt += ")"

                texts_txt = ""
                if moved_panel_texts_names:
                    texts_txt = " (" + ", ".join(moved_panel_texts_names[:6])
                    if len(moved_panel_texts_names) > 6:
                        texts_txt += ", ..."
                    texts_txt += ")"

                self.write_log(
                    f"Podgląd: przesunięto panel {side}. "
                    f"X={self.get_entry_float(f'{side}_panel_x', 0):g} "
                    f"Z={self.get_entry_float(f'{side}_panel_z', 0):g}. "
                    f"Razem z panelem przesunięto otwory: {moved_panel_holes_count}{names_txt}; "
                    f"napisy: {moved_panel_texts_count}{texts_txt}."
                )
                self.preview_drag_panel_moved_holes_count = 0
                self.preview_drag_panel_moved_holes_names = []
                self.preview_drag_panel_moved_texts_count = 0
                self.preview_drag_panel_moved_texts_names = []
                self.preview_drag_original_panel_texts = []
            return

        if dragged and kind == "text":
            self.push_undo_snapshot(drag_undo_snapshot, "przesunięcie tekstu")
            index = data.get("index")
            if index is not None and 0 <= index < len(self.text_items):
                self.editing_text_index = index
                item = self.text_items[index]
                wall = self.normalize_text_wall_name(item.get("wall", ""))
                if wall:
                    self.set_texts_filter_to_wall(wall, select_index=index)
                else:
                    self.refresh_texts_tree()
                    self.select_text_index(index)
                self.set_text_fields(item)
                self._preview_drag_keep_current_tab("tab_text")
                self.preview_selected_element = {"kind": "text", "data": {"index": index}}
                self.draw_preview()
                wall = item.get("wall", "")
                self.write_log(
                    "Podgląd: przesunięto tekst "
                    f"{index + 1}: '{item.get('text', '')}' "
                    f"na {wall}. X={item.get('x', 0)} Y={item.get('y', 0)} Z={item.get('z', 0)}."
                )
            return

        if dragged and kind == "post":
            self.push_undo_snapshot(drag_undo_snapshot, "przesunięcie słupka")
            post_id = str(data.get("post_id", "")).upper()
            post_key = post_id.lower()
            if post_key in ["fl", "fr", "bl", "br"]:
                self.preview_selected_element = {"kind": "post", "data": {"post_id": post_id}}
                self._preview_drag_keep_current_tab("tab_screws")
                self.draw_preview()
                if hasattr(self, "post_position_mode") and self.post_position_mode.get() == "ręczne XY":
                    self.write_log(
                        f"Podgląd: przesunięto słupek {post_id}. "
                        f"X={self.get_entry_float(f'post_{post_key}_x', 0):g} "
                        f"Y={self.get_entry_float(f'post_{post_key}_y', 0):g}."
                    )
                else:
                    self.write_log(
                        f"Podgląd: słupek {post_id} jest w trybie auto narożniki. "
                        "Włącz tryb ręczne XY, żeby przeciągać pojedyncze słupki."
                    )
            return

        self.clear_preview_multi_selection()
        self.preview_selected_element = {"kind": kind, "data": dict(data)}
        self.select_preview_element(kind, data)
        # W514: zabezpieczenie ścieżki zwykłego kliknięcia. Nawet jeśli loader
        # formularza zakończy się wcześniej, highlight zaznaczenia ma być
        # widoczny natychmiast, bez potrzeby użycia rolki myszy.
        self.draw_preview("selection.changed")

    # R9.4C INTERACTION FREEZE: ten wykonawca jest kontraktem regresyjnym dla
    # Sketch/TFT/presetów. Zmiany wymagają testów R9.4C oraz D10-D14.
    def move_selected_preview_element_by_arrow(self, event=None):
        """Przesuwa zaznaczony element podglądu klawiszami strzałek.

        FIX156:
        - strzałki = krok snapu albo 1 mm,
        - Shift + strzałka = krok x10,
        - Ctrl + strzałka = 0.1 mm,
        - działa z Cofnij/Ponów.
        """
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (move selected preview element by arrow).")
            return
        try:
            focus = self.focus_get()
            if focus is not None:
                cls = str(focus.winfo_class())
                # FIX278W1734J/FIX278W1742A: automatyczne wczytanie danych
                # zaznaczonego otworu lub napisu może zostawić fokus w formularzu.
                # Jawny capture z Canvas ma wtedy pierwszeństwo. Rzeczywisty klik
                # użytkownika w kontrolkę wyłącza capture w priority routerze,
                # więc normalna edycja pól strzałkami pozostaje bez zmian.
                capture = bool(getattr(self, "_preview_arrow_capture_active", False))
                target = getattr(self, "_preview_arrow_capture_selection", None)
                capture_preview_target = bool(
                    capture and isinstance(target, dict) and target.get("kind")
                )
                if cls in ["Entry", "TEntry", "Spinbox", "TSpinbox", "Text", "Combobox", "TCombobox"] and not capture_preview_target:
                    return None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # R9.3D10: dla elementów DISPLAY źródłem celu klawiatury jest
        # faktycznie kliknięty hitbox Sketchu albo jawny target przekazany
        # przez Mini3D. Presety/otwory już działają poprawnie, bo ich model
        # zaznaczenia jest autorytatywny. TFT może natomiast po kliknięciu
        # zostać chwilowo nadpisany przez nawigację zakładki/formularza.
        forced_display_target = ""
        try:
            forced_display_target = str(
                getattr(event, "_caselab_forced_display_target", "") or ""
            ).strip().lower()
        except Exception:
            forced_display_target = ""
        if not forced_display_target:
            try:
                last_hitbox = getattr(self, "preview_press_hitbox", None)
                if isinstance(last_hitbox, dict) and str(last_hitbox.get("kind", "")).lower() == "display":
                    forced_display_target = str(
                        ((last_hitbox.get("data", {}) or {}).get("target", "")) or ""
                    ).strip().lower()
            except Exception:
                forced_display_target = ""
        if forced_display_target == "lid_display":
            forced_display_target = "lid_display_window"

        if forced_display_target:
            selected = {"kind": "display", "data": {"target": forced_display_target}}
            self.preview_selected_element = selected
        else:
            selected = self.get_current_preview_selection()
        if not selected:
            return None

        keysym = str(getattr(event, "keysym", "") if event is not None else "").lower()
        if keysym not in ["left", "right", "up", "down"]:
            return None

        # R9.4B: nie ma już równoległego pollingu fizycznej klawiatury ani
        # deduplikacji zdarzeń. Każdy kanał dostarcza pojedyncze zdarzenie do
        # tej jednej funkcji wykonującej ruch.

        try:
            state = int(getattr(event, "state", 0) or 0)
        except Exception:
            state = 0

        base_step = self.get_preview_snap_step() if self.get_preview_snap_enabled() else 0.0
        if base_step <= 0:
            base_step = 1.0

        # Tk state: Shift zwykle bit 0x0001, Ctrl zwykle bit 0x0004.
        if state & 0x0004:
            step = 0.1
        elif state & 0x0001:
            step = base_step * 10.0
        else:
            step = base_step

        dx = 0.0
        dy = 0.0
        if keysym == "left":
            dx = -step
        elif keysym == "right":
            dx = step
        elif keysym == "up":
            dy = step
        elif keysym == "down":
            dy = -step

        # FIX239C ARROW PANEL DIRECTION FIX:
        # Strzałki mają poruszać element wizualnie tak jak na ekranie,
        # niezależnie od tego, czy dany rzut ma oś Z rysowaną w dół (front)
        # czy w górę (back). Mysz zostaje bez zmian, bo jej kierunki były już OK.
        def front_back_arrow_z_delta(wall_name):
            wall_name = str(wall_name or "").strip().lower()
            if wall_name in ["front", "front_inside", "panel_front"]:
                if keysym == "up":
                    return -step
                if keysym == "down":
                    return step
            if wall_name in ["back", "back_inside", "panel_back"]:
                if keysym == "up":
                    return step
                if keysym == "down":
                    return -step
            return dy

        def current_lid_arrow_surface(default_wall="lid"):
            """FIX274U: ustala faktycznie oglądaną stronę pokrywki.

            Dla otworów i napisów źródłem jest ich pole wall. Dla wyświetlacza,
            ramki i słupków nie ma osobnego wall, dlatego używamy bieżącego rzutu
            oraz zsynchronizowanego przełącznika LID inside.
            """
            wall_name = str(default_wall or "lid").strip().lower()
            if wall_name in ["lid", "lid_inside"]:
                return wall_name
            projection = self._preview_projection_value()
            if projection in ["lid inside", "lid_inside", "lid od środka", "lid od srodka", "pokrywka od środka", "pokrywka od srodka"]:
                return "lid_inside"
            if projection == "auto":
                try:
                    if bool(self.show_lid_inside_preview.get()):
                        return "lid_inside"
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "lid"

        def lid_arrow_x_delta(wall_name=None):
            """Zwraca zmianę X zgodną z kierunkiem widocznym na ekranie."""
            surface = current_lid_arrow_surface(wall_name if wall_name is not None else "projection")
            return -dx if surface == "lid_inside" else dx

        def panel_arrow_x_delta(wall_name):
            """FIX275I: w osobnym widoku PANEL INSIDE oś X jest lustrzana."""
            wall_name = str(wall_name or "").strip().lower()
            projection = self._preview_projection_value()
            if wall_name == "panel_front" and projection in ["panel front inside", "panel_front_inside"]:
                return -dx
            if wall_name == "panel_back" and projection in ["panel back inside", "panel_back_inside"]:
                return -dx
            return dx

        # R9.3D11: grupa może przejąć strzałkę WYŁĄCZNIE wtedy, gdy aktualnie
        # wybrany element faktycznie należy do tej grupy. Wcześniej pozostawiona
        # multi-selection presetów przechwytywała klawisze nawet po kliknięciu
        # ruchomego TFT: mysz poruszała TFT poprawnie, lecz strzałki nadal
        # przesuwały starą grupę i kończyły obsługę przed gałęzią DISPLAY.
        _multi_selection = self.get_preview_multi_selection()
        _selected_in_multi = False
        if len(_multi_selection) >= 2 and isinstance(selected, dict):
            try:
                _selected_in_multi = bool(
                    self.is_preview_element_in_multi_selection(
                        selected.get("kind"), **dict(selected.get("data", {}) or {})
                    )
                )
            except Exception:
                _selected_in_multi = False

        if len(_multi_selection) >= 2 and _selected_in_multi:
            # W1745D1: pełny preset złożony ma poruszać się strzałkami zgodnie
            # z kierunkiem widocznym na ekranie. Przekazujemy kontekst klawisza
            # do modelu zaznaczenia; dla LEFT/RIGHT nie wolno już zakładać, że
            # poziom ekranu=Y i pion=Z.
            self._preview_group_arrow_context = {
                "keysym": keysym,
                "step": step,
                "drag_axes": list((selected.get("data", {}) or {}).get("drag_axes", []) or []),
            }
            try:
                if self.move_preview_selection_group_by_delta(dx, dy):
                    return "break"
            finally:
                self._preview_group_arrow_context = None

        kind = selected.get("kind")
        data = selected.get("data", {})

        # FIX278W1742A: blokada z polecenia „Zablokuj / odblokuj” musi
        # obowiązywać identycznie dla myszy i klawiatury. Kontrola jest przed
        # zapisem Undo, więc zablokowana próba nie tworzy pustego kroku historii.
        try:
            if self.is_selected_preview_locked_for_menu(selected):
                self.write_log(f"Strzałki: zaznaczony element ({kind}) jest zablokowany.")
                return "break"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def add_entry_delta(key, delta):
            old_value = self.get_entry_float(key, 0)
            self.set_entry_value(key, self.snap_preview_value(old_value + delta))

        def lid_group_x_delta(wall_name):
            # FIX274S: także grupy elementów na LID poruszają się zgodnie ze strzałką.
            wall_name = str(wall_name or "").strip().lower()
            return dx

        try:
            if kind == "hole":
                index = data.get("index")
                if index is None or index < 0 or index >= len(self.holes):
                    return "break"

                # FIX277H: pojedyncze zaznaczenie części presetu złożonego ma być
                # traktowane jak zaznaczenie całej grupy także dla klawiszy strzałek.
                # Mysz już przesuwała komplet, lecz strzałki modyfikowały tylko jedną
                # część i rozrywały układ. Zachowujemy dokładnie ten sam delta dla
                # wszystkich członków group_id, z uwzględnieniem orientacji ściany.
                selected_item = self.holes[index]
                group_id = str(selected_item.get("group_id", "") or "")
                group_indices = self.get_hole_group_indices(group_id) if group_id else []
                if len(group_indices) > 1:
                    self.push_undo_state("przesunięcie strzałkami: preset złożony")
                    # W1745A3: strzałki przesuwają preset złożony jako sztywną bryłę.
                    # Nie clampujemy już każdego członka osobno, bo na granicy
                    # ściany prowadziło to do nakładania się szczelin.
                    group_originals = self.capture_hole_group_originals(index)
                    wall = str(selected_item.get("wall", "front")).lower()
                    # W1745D1: użyj dokładnie tej samej orientacji ekranu co
                    # hitbox myszy. Naprawia LEFT/RIGHT, gdzie ekranowy pion=Y,
                    # a poziom=Z (z przeciwnym znakiem dla LEFT).
                    from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
                    compound_arrow_model_deltas = _domain_symbol("caselab_core.preview_arrow_mapping", "compound_arrow_model_deltas")
                    group_dx, group_dy, group_dz = compound_arrow_model_deltas(
                        wall, keysym, step, (data or {}).get("drag_axes", [])
                    )

                    moved_count = self.apply_group_delta_from_originals(
                        group_originals, group_dx, group_dy, group_dz
                    )
                    moved_items = {
                        gi: dict(self.holes[gi])
                        for gi in group_indices
                        if 0 <= gi < len(self.holes)
                    }
                    active_item = moved_items.get(index, self.holes[index])
                    self.editing_hole_index = index
                    self._remember_active_hole_identity(index)
                    self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
                    self.refresh_holes_tree()
                    self.select_hole_index(index)
                    self.set_hole_fields(active_item)
                    self.select_app_tab("tab_holes")
                    self.draw_preview()
                    self.schedule_floating_preview_object_info_update(delay=40)
                    try:
                        self.schedule_autosave()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    self.write_log(
                        f"Preset złożony: przesunięto strzałkami całą grupę "
                        f"({moved_count or len(moved_items)} elementów)."
                    )
                    return "break"

                self.push_undo_state("przesunięcie strzałkami: otwór")
                item = dict(self.holes[index])
                wall = str(item.get("wall", "front")).lower()
                if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                    x_delta = panel_arrow_x_delta(wall) if wall in ["panel_front", "panel_back"] else dx
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + x_delta)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + front_back_arrow_z_delta(wall))
                elif wall in ["left", "left_inside", "right", "right_inside"]:
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dx)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + dy)
                elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + lid_arrow_x_delta(wall))
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dy)
                item = self.clamp_hole_position(item)
                self.project_controller.update_model_item(
                    "holes", index, item, source="preview:arrow:hole"
                )
                self.editing_hole_index = index
                self._remember_active_hole_identity(index)
                self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
                self.refresh_holes_tree()
                self.select_hole_index(index)
                self.set_hole_fields(item)
                self.select_app_tab("tab_holes")
                self.draw_preview()
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

            if kind == "text":
                index = data.get("index")
                if index is None or index < 0 or index >= len(self.text_items):
                    return "break"
                self.push_undo_state("przesunięcie strzałkami: tekst")
                item = dict(self.text_items[index])
                wall = str(item.get("wall", "lid")).lower()
                if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
                    x_delta = panel_arrow_x_delta(wall) if wall in ["panel_front", "panel_back"] else dx
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + x_delta)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + front_back_arrow_z_delta(wall))
                elif wall in ["left", "left_inside", "right", "right_inside"]:
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dx)
                    item["z"] = self.snap_preview_value(float(item.get("z", 0)) + dy)
                elif wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
                    item["x"] = self.snap_preview_value(float(item.get("x", 0)) + lid_arrow_x_delta(wall))
                    item["y"] = self.snap_preview_value(float(item.get("y", 0)) + dy)
                self.project_controller.update_model_item(
                    "texts", index, item, source="preview:arrow:text"
                )
                self.editing_text_index = index
                self.preview_selected_element = {"kind": "text", "data": {"index": index}}
                self.refresh_texts_tree()
                self.select_text_index(index)
                self.set_text_fields(item)
                self.select_app_tab("tab_text")
                self.draw_preview()
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

            if kind == "display":
                target = str(data.get("target", "lid_display_window") or "lid_display_window").strip().lower()
                if target == "lid_display":
                    target = "lid_display_window"

                # Z117: strzałki korzystają z tego samego centralnego kontraktu
                # pozycji co drag, wyrównanie, dokładna pozycja i blokady. Dzięki
                # temu kieszeń 0° TFT i USB-C nie wypadają z obsługi klawiatury.
                try:
                    fields = self.get_preview_display_position_fields(target)
                except Exception:
                    fields = None
                if not fields:
                    return "break"
                x_key, y_key = fields
                try:
                    label = self.get_preview_display_target_label(target)
                except Exception:
                    label = target

                self.push_undo_state(f"przesunięcie strzałkami: {label}")
                before_x = self.get_entry_float(x_key, 0)
                before_y = self.get_entry_float(y_key, 0)
                if self._is_primary_tft_group_target(target):
                    if self._primary_tft_group_locked():
                        self.write_log("Strzałki: jeden z elementów zespołu TFT jest zablokowany.")
                        return "break"
                    originals = self._capture_primary_tft_group_positions()
                    # R9.3D10: wybrany target MUSI znaleźć się w snapshotcie
                    # nawet wtedy, gdy dany wariant UI nie zarejestrował pola
                    # w pomocniczej liście grupy. To usuwa cichy no-op TFT.
                    originals.setdefault(x_key, before_x)
                    originals.setdefault(y_key, before_y)
                    delta_x = lid_arrow_x_delta()
                    delta_y = dy
                    delta_x, delta_y = self._constrain_primary_tft_group_delta(
                        originals, delta_x, delta_y
                    )
                    self._apply_primary_tft_group_delta(originals, delta_x, delta_y)

                    # Ostateczny bezpiecznik: grupowa ścieżka historycznie mogła
                    # zwrócić sukces mimo braku zmiany wartości. Jeżeli żądany
                    # delta nie jest zerowy, a kanoniczny anchor się nie zmienił,
                    # przesuń dokładnie ten target tą samą ścieżką pól co drag.
                    after_x = self.get_entry_float(x_key, before_x)
                    after_y = self.get_entry_float(y_key, before_y)
                    no_x_move = abs(float(delta_x)) > 1e-9 and abs(float(after_x) - float(before_x)) < 1e-9
                    no_y_move = abs(float(delta_y)) > 1e-9 and abs(float(after_y) - float(before_y)) < 1e-9
                    if no_x_move or no_y_move:
                        new_x = before_x + (delta_x if no_x_move else (after_x - before_x))
                        new_y = before_y + (delta_y if no_y_move else (after_y - before_y))
                        try:
                            min_x, max_x, min_y, max_y = self.get_display_drag_bounds(target)
                            new_x = self.clamp_preview_value(new_x, min_x, max_x)
                            new_y = self.clamp_preview_value(new_y, min_y, max_y)
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                        self.set_entry_value(x_key, self.snap_preview_value(new_x))
                        self.set_entry_value(y_key, self.snap_preview_value(new_y))
                else:
                    new_x = before_x + lid_arrow_x_delta()
                    new_y = before_y + dy
                    try:
                        min_x, max_x, min_y, max_y = self.get_display_drag_bounds(target)
                        new_x = self.clamp_preview_value(new_x, min_x, max_x)
                        new_y = self.clamp_preview_value(new_y, min_y, max_y)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    self.set_entry_value(x_key, self.snap_preview_value(new_x))
                    self.set_entry_value(y_key, self.snap_preview_value(new_y))
                self.preview_selected_element = {"kind": "display", "data": {"target": target}}
                # R9.3D12: parity z działającym drag TFT.
                # Strzałki nie mogą przełączać zakładki po każdej zmianie, bo
                # przeładowanie formularza może odtworzyć stare wartości modelu
                # i wizualnie skasować wykonany właśnie krok. Drag od dawna
                # zachowuje bieżącą zakładkę przez _preview_drag_keep_current_tab().
                _display_tab = "tab_lid" if (
                    target.startswith("lid_post_") or target.startswith("lid_hole_")
                ) else "tab_tft"
                self._preview_drag_keep_current_tab(_display_tab)
                self.draw_preview()
                # Zachowaj capture celu po redraw, bez manipulacji natywnym fokusem.
                self._activate_display_arrow_capture(target)
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

            if kind == "pcb_board":
                if hasattr(self, "pcb_board_locked_var") and bool(self.pcb_board_locked_var.get()):
                    self.write_log("Strzałki: obrys PCB jest zablokowany.")
                    return "break"
                self.push_undo_state("przesunięcie strzałkami: obrys PCB")
                add_entry_delta("pcb_board_x", dx)
                add_entry_delta("pcb_board_y", dy)
                self.preview_selected_element = {"kind": "pcb_board", "data": {"target": "pcb_board"}}
                self.select_app_tab("tab_screws")
                self.draw_preview()
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

            if kind == "pcb_clip":
                clip_id = int(data.get("clip_id", 1) or 1)
                if clip_id not in [1, 2]:
                    return "break"
                self.push_undo_state(f"przesunięcie strzałkami: PCB clip {clip_id}")
                add_entry_delta(f"pcb_edge_holder_{clip_id}_x", dx)
                add_entry_delta(f"pcb_edge_holder_{clip_id}_y", dy)
                self.preview_selected_element = {"kind": "pcb_clip", "data": {"clip_id": clip_id}}
                self.select_app_tab("tab_screws")
                self.draw_preview()
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

            if kind == "post":
                post_id = str(data.get("post_id", "")).lower()
                if post_id not in ["fl", "fr", "bl", "br"]:
                    return "break"
                try:
                    manual_mode = bool(self.post_position_mode.get() == "ręczne XY")
                except Exception:
                    manual_mode = False
                if not manual_mode:
                    self.write_log("Strzałki: słupki można przesuwać tylko w trybie ręczne XY.")
                    return "break"
                self.push_undo_state(f"przesunięcie strzałkami: słupek {post_id.upper()}")
                add_entry_delta(f"post_{post_id}_x", dx)
                add_entry_delta(f"post_{post_id}_y", dy)
                self.preview_selected_element = {"kind": "post", "data": {"post_id": post_id.upper()}}
                self.select_app_tab("tab_screws")
                self.draw_preview()
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

            if kind == "panel":
                side = str(data.get("side", "front")).lower()
                if side not in ["front", "back"]:
                    return "break"
                if self.get_preview_panel_lock_enabled():
                    self.write_log("Strzałki: panel jest zablokowany w podglądzie.")
                    return "break"

                # FIX239C:
                # Strzałki dla panelu mają działać w tych samych wizualnych kierunkach
                # co poprawione przeciąganie myszą. Dodatkowo elementy przypięte
                # do panelu (otwory/wgłębienia/napisy) idą razem z panelem.
                self.push_undo_state(f"przesunięcie strzałkami: panel {side}")
                old_x = self.get_entry_float(f"{side}_panel_x", 0)
                old_z = self.get_entry_float(f"{side}_panel_z", 0)
                panel_w = self.get_entry_float(f"{side}_panel_w", 0)
                panel_h = self.get_entry_float(f"{side}_panel_h", 0)

                panel_holes = self.get_panel_holes_to_move(side, old_x, old_z, panel_w, panel_h)
                panel_texts = self.get_panel_texts_to_move(side, old_x, old_z, panel_w, panel_h)

                new_x = self.snap_preview_value(old_x + dx)
                new_z = self.snap_preview_value(old_z + front_back_arrow_z_delta(f"panel_{side}"))
                try:
                    min_x, max_x, min_z, max_z = self.get_panel_drag_bounds(side, panel_w, panel_h)
                    new_x = self.clamp_preview_value(new_x, min_x, max_x)
                    new_z = self.clamp_preview_value(new_z, min_z, max_z)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

                self.apply_panel_preview_position(
                    side,
                    new_x,
                    new_z,
                    original_panel={"side": side, "x": old_x, "z": old_z, "w": panel_w, "h": panel_h},
                    original_holes=panel_holes,
                    original_texts=panel_texts,
                    refresh_lists=True,
                )
                self.select_app_tab("tab_panels")
                self.draw_preview()
                self.schedule_floating_preview_object_info_update(delay=40)
                return "break"

        except Exception as e:
            self.write_log(f"Błąd przesuwania strzałkami: {e}")
            return "break"

        return None
