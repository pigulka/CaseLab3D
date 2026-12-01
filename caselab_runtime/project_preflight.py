# -*- coding: utf-8 -*-
"""FIX278W1370 — kontrola wstępna projektu i bramka eksportu.

Moduł wydziela preflight, bezpieczne poprawki i kontrolę niezmienności projektu
bez zmiany publicznego API CaseLabApp.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
import traceback
from datetime import datetime
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

# R9.11C: jawne zależności (wcześniej kopiowane w czasie działania
# z przestrzeni nazw caselab_app.application; patrz caselab_runtime/app_port.py).
from caselab_runtime.app_port import app_symbols
(
    APP_VERSION_LABEL,
    DEFAULT_OUTPUT_DIR,
) = app_symbols(
    __name__,
    "APP_VERSION_LABEL",
    "DEFAULT_OUTPUT_DIR",
)


class ProjectPreflightController:
    """Obsługuje kontrolę gotowości projektu i bramkę eksportu."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        self._bind_required_app_globals()

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _bind_required_app_globals(self):
        """Wiąże helpery i stałe aplikacji (R9.11C: jawne app_symbols)."""
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(self.app)

    def collect_project_preflight_checks(self):
            """FIX278W82: szybki, nieinwazyjny preflight przed zapisem i eksportem."""
            checks = []
            def add(level, category, title, detail):
                checks.append({"level": level, "category": category, "title": title, "detail": detail})
            def num(params, key, default=0.0):
                try:
                    return float(params.get(key, default))
                except Exception:
                    return float(default)
            try:
                params = self.read_params()
            except Exception as exc:
                return [{"level":"ERROR","category":"Projekt","title":"Nie można odczytać parametrów","detail":str(exc)}]
    
            shape = str(params.get("case_shape", "prostokątna")).lower()
            w = num(params, "case_w")
            l = num(params, "case_l")
            h = num(params, "case_h")
            bottom = num(params, "bottom")
            lid = num(params, "lid_th")
            walls = [num(params, k) for k in ("wall_front","wall_back","wall_left","wall_right")]
    
            if min(w, l, h) <= 0:
                add("ERROR", "Geometria", "Nieprawidłowe wymiary obudowy", f"W={w:g}, L={l:g}, H={h:g} mm. Każdy wymiar musi być większy od zera.")
            else:
                add("OK", "Geometria", "Wymiary główne", f"W={w:g}, L={l:g}, H={h:g} mm.")
            if min(walls + [bottom, lid]) <= 0:
                add("ERROR", "Geometria", "Grubość równa lub mniejsza od zera", "Ścianki, dno i pokrywka muszą mieć dodatnią grubość.")
            else:
                thin = [x for x in walls + [bottom, lid] if x < 1.2]
                if thin:
                    add("WARN", "Druk", "Bardzo cienkie elementy", "Co najmniej jedna ścianka, dno lub dach ma mniej niż 1,2 mm.")
                else:
                    add("OK", "Druk", "Minimalne grubości", "Ścianki, dno i dach mają co najmniej 1,2 mm.")
    
            inner_w = w - num(params, "wall_left") - num(params, "wall_right")
            inner_l = l - num(params, "wall_front") - num(params, "wall_back")
            inner_h = h - bottom
            if min(inner_w, inner_l, inner_h) <= 0:
                add("ERROR", "Geometria", "Brak przestrzeni wewnętrznej", f"Wnętrze: {inner_w:g} × {inner_l:g} × {inner_h:g} mm.")
            else:
                add("OK", "Geometria", "Przestrzeń wewnętrzna", f"Około {inner_w:g} × {inner_l:g} × {inner_h:g} mm.")
    
            mode = str(params.get("shell_construction_mode", "")).lower()
            if "2 połów" in mode:
                split = num(params, "shell_split_z", h/2 if h else 0)
                roof = num(params, "shell_upper_top_th", lid)
                if split <= bottom or split >= h - roof:
                    add("ERROR", "Dwie połówki", "Nieprawidłowa linia podziału", f"Podział Z={split:g} mm koliduje z dnem lub dachem.")
                else:
                    add("OK", "Dwie połówki", "Linia podziału", f"Dolna część={split:g} mm, górna={h-split:g} mm.")
    
            for side in ("front", "back"):
                if bool(params.get(f"{side}_panel_enabled", False)):
                    pw = num(params, f"{side}_panel_w")
                    ph = num(params, f"{side}_panel_h")
                    if pw <= 0 or ph <= 0:
                        add("ERROR", "Panele", f"Panel {side.upper()} ma zły rozmiar", f"W={pw:g}, H={ph:g} mm.")
                    elif pw > w + 0.01 or ph > h + 0.01:
                        add("WARN", "Panele", f"Panel {side.upper()} przekracza obudowę", f"Panel {pw:g} × {ph:g} mm, obudowa {w:g} × {h:g} mm.")
                    else:
                        add("OK", "Panele", f"Panel {side.upper()}", f"Rozmiar {pw:g} × {ph:g} mm.")
            clearance = num(params, "panel_clearance", 0.25)
            if clearance < 0:
                add("ERROR", "Panele", "Ujemny luz panelu", f"Luz={clearance:g} mm.")
            elif clearance < 0.1:
                add("WARN", "Panele", "Bardzo mały luz panelu", f"Luz={clearance:g} mm może być za mały po wydruku.")
    
            holes = [x for x in (params.get("holes", []) or []) if isinstance(x, dict) and x.get("enabled", True) is not False]
            texts = [x for x in (params.get("texts", params.get("text_items", [])) or []) if isinstance(x, dict) and x.get("enabled", True) is not False]
            add("OK", "Elementy", "Aktywne elementy", f"Otwory: {len(holes)}, napisy: {len(texts)}.")
            unnamed = sum(1 for x in holes if not str(x.get("name", "")).strip())
            if unnamed:
                add("WARN", "Elementy", "Otwory bez nazw", f"Liczba otworów bez nazwy: {unnamed}. Nazwy ułatwiają diagnostykę i edycję.")
    
            out_dir = Path(str(getattr(self, "output_dir_var", tk.StringVar(value=str(DEFAULT_OUTPUT_DIR))).get() or DEFAULT_OUTPUT_DIR))
            try:
                io_fs.ensure_directory(out_dir, parents=True, exist_ok=True)
                probe = out_dir / ".caselab_write_test.tmp"
                io_fs.save_text(probe, 'ok', encoding='utf-8')
                io_fs.remove_path(probe, missing_ok=True)
                add("OK", "Eksport", "Katalog wyjściowy", str(out_dir))
            except Exception as exc:
                add("ERROR", "Eksport", "Brak zapisu do katalogu output", f"{out_dir}: {exc}")
    
            openscad = None
            try:
                openscad = self.ensure_openscad_path_var(silent=True, save=False)
            except Exception:
                openscad = None
            if openscad and Path(openscad).exists():
                add("OK", "OpenSCAD", "OpenSCAD dostępny", str(openscad))
            else:
                add("ERROR", "OpenSCAD", "Nie znaleziono OpenSCAD", "Automatyczny eksport STL i PNG nie będzie działał.")
    
            if self.has_unsaved_project_changes():
                add("WARN", "Zapis", "Projekt ma niezapisane zmiany", "Przed eksportem zalecany jest ręczny zapis projektu.")
            else:
                add("OK", "Zapis", "Stan projektu", "Brak niezapisanych zmian.")
            return checks

    def _preflight_action_for_check(self, check):
            """FIX278W82: przypisuje wynik kontroli do konkretnego miejsca lub działania."""
            category = str(check.get("category", ""))
            title = str(check.get("title", ""))
            text = f"{category} {title}".lower()
            if category == "OpenSCAD":
                return {"kind": "command", "command": "openscad", "label": "Wskaż OpenSCAD"}
            if category == "Eksport":
                return {"kind": "command", "command": "output_dir", "label": "Wybierz katalog output"}
            if category == "Zapis":
                return {"kind": "command", "command": "save", "label": "Zapisz projekt"}
            if category == "Elementy" and "bez nazw" in text:
                return {"kind": "widget", "tab": "tab_holes", "attr": "hole_name", "label": "Przejdź do nazw otworów"}
            if category == "Elementy":
                return {"kind": "tab", "tab": "tab_holes", "label": "Otwórz elementy"}
            if category == "Panele":
                side = "back" if "back" in text else "front"
                field = "panel_clearance" if "luz" in text else f"{side}_panel_w"
                return {"kind": "widget", "tab": "tab_panels", "field": field, "label": "Przejdź do paneli"}
            if category == "Dwie połówki":
                return {"kind": "widget", "tab": "tab_case", "field": "shell_split_z", "label": "Przejdź do podziału"}
            if category in ("Geometria", "Druk"):
                field = "bottom" if ("grubo" in text or "cien" in text) else "case_w"
                return {"kind": "widget", "tab": "tab_case", "field": field, "label": "Przejdź do wymiarów"}
            return None

    def _jump_to_preflight_widget(self, tab_attr, field_key=None, attr_name=None):
            """Przełącza zakładkę, przewija i podświetla pole wskazane przez kontrolę."""
            self.select_app_tab(tab_attr)
            widget = None
            if field_key:
                widget = (getattr(self, "entries", {}) or {}).get(field_key)
            if widget is None and attr_name:
                widget = getattr(self, attr_name, None)
            if widget is None:
                return True
            def reveal():
                try:
                    inner = self._get_tab_inner_for_widget(widget)
                    self._scroll_to_widget_in_tab(widget, inner)
                    self._focus_and_flash_setting_widget(widget)
                except Exception:
                    try:
                        widget.focus_set()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.after_idle(reveal)
            self.after(90, reveal)
            return True

    def activate_project_preflight_check(self, check, parent=None):
            """FIX278W82: wykonuje bezpieczną akcję przypisaną do wyniku kontroli."""
            action = self._preflight_action_for_check(check or {})
            if not action:
                messagebox.showinfo("Centrum kontroli", "Ta pozycja ma charakter informacyjny i nie wymaga przejścia do ustawień.", parent=parent or self)
                return False
            kind = action.get("kind")
            if kind == "widget":
                return self._jump_to_preflight_widget(action.get("tab"), action.get("field"), action.get("attr"))
            if kind == "tab":
                return self.select_app_tab(action.get("tab"))
            command = action.get("command")
            if command == "openscad":
                try:
                    self.choose_openscad_exe_path()
                except Exception:
                    self.browse_openscad_path()
                return True
            if command == "output_dir":
                self.browse_output_dir()
                return True
            if command == "save":
                self.save_project()
                return True
            return False

    def collect_preflight_safe_fix_plan(self):
            """FIX278W82: tworzy plan wyłącznie jednoznacznych, odwracalnych napraw preflight."""
            plan = []
            params = self.read_params()
            def f(key, default=0.0):
                try: return float(params.get(key, default))
                except Exception: return float(default)
            # Minimalna drukowalna grubość. Nie zmieniamy wymiarów głównych, bo wymagałyby decyzji użytkownika.
            for key, label in (("wall_front","ścianka FRONT"),("wall_back","ścianka BACK"),
                               ("wall_left","ścianka LEFT"),("wall_right","ścianka RIGHT"),
                               ("bottom","dno"),("lid_th","pokrywka/dach")):
                value=f(key)
                if value < 1.2:
                    plan.append({"kind":"entry","key":key,"old":value,"new":1.2,
                                 "label":f"{label}: {value:g} → 1,2 mm"})
            clearance=f("panel_clearance",0.25)
            if clearance < 0.1:
                plan.append({"kind":"entry","key":"panel_clearance","old":clearance,"new":0.25,
                             "label":f"luz panelu: {clearance:g} → 0,25 mm"})
            mode=str(params.get("shell_construction_mode","")).lower()
            h=f("case_h"); bottom=f("bottom"); roof=f("shell_upper_top_th",f("lid_th",2.4)); split=f("shell_split_z",h/2 if h else 0)
            if "2 połów" in mode and h > 0:
                lo=bottom+1.0; hi=h-roof-1.0
                if hi > lo and (split <= bottom or split >= h-roof):
                    new_split=max(lo,min(split,hi))
                    if new_split <= bottom or new_split >= h-roof:
                        new_split=(lo+hi)/2.0
                    plan.append({"kind":"entry","key":"shell_split_z","old":split,"new":round(new_split,3),
                                 "label":f"linia podziału Z: {split:g} → {new_split:g} mm"})
            # Bezpieczne ograniczenie głębokości wgłębień: pozostaw co najmniej 0,60 mm materiału.
            # Zmiana jest proponowana użytkownikowi, wykonywana jako jeden krok Cofnij i nie zmienia obrysu otworu.
            holes=getattr(self,"holes",[]) or []
            min_skin = 0.60
            wall_keys = {
                "front":"wall_front", "front_inside":"wall_front",
                "back":"wall_back", "back_inside":"wall_back",
                "left":"wall_left", "left_inside":"wall_left",
                "right":"wall_right", "right_inside":"wall_right",
                "lid":"lid_th", "lid_inside":"lid_th",
                "bottom":"bottom", "bottom_inside":"bottom",
            }
            for idx, item in enumerate(holes):
                if not isinstance(item, dict) or item.get("enabled", True) is False:
                    continue
                mode = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").lower()
                if mode != "recess":
                    continue
                wall = str(item.get("wall", ""))
                if wall in wall_keys:
                    thickness = f(wall_keys[wall], 0.0)
                elif wall in ("panel_front", "panel_back"):
                    side = "front" if wall.endswith("front") else "back"
                    thickness = f(f"{side}_panel_th", f("panel_th", 1.2))
                else:
                    thickness = 0.0
                try:
                    old_depth = float(item.get("feature_depth", item.get("depth", 0)) or 0)
                except Exception:
                    old_depth = 0.0
                max_depth = max(0.10, thickness - min_skin) if thickness > min_skin else 0.0
                if max_depth > 0 and old_depth > max_depth + 1e-9:
                    name = str(item.get("name", "") or f"element #{idx+1}")
                    plan.append({
                        "kind":"hole_depth", "index":idx, "old":old_depth, "new":round(max_depth, 4),
                        "label":f"{name}: głębokość wgłębienia {old_depth:g} → {max_depth:g} mm (pozostaje 0,60 mm ścianki)"
                    })
    
            # Nazwy otworów są diagnostyczne i nie zmieniają geometrii.
            used={str(x.get("name","")).strip() for x in holes if isinstance(x,dict) and str(x.get("name","")).strip()}
            counter=1
            for idx,item in enumerate(holes):
                if not isinstance(item,dict) or item.get("enabled",True) is False or str(item.get("name","")).strip():
                    continue
                while f"Otwór {counter}" in used: counter+=1
                name=f"Otwór {counter}"; used.add(name); counter+=1
                plan.append({"kind":"hole_name","index":idx,"old":"","new":name,"label":f"nazwa elementu #{idx+1}: {name}"})
            return plan

    def apply_preflight_safe_fixes(self, parent=None):
            """FIX278W82: wykonuje wszystkie bezpieczne poprawki jako jeden krok Cofnij."""
            if self._project_edit_is_locked():
                messagebox.showwarning("Automatyczna naprawa", "Projekt jest zablokowany. Odblokuj edycję przed zastosowaniem poprawek.", parent=parent or self)
                return False
            plan=self.collect_preflight_safe_fix_plan()
            if not plan:
                messagebox.showinfo("Automatyczna naprawa", "Nie znaleziono jednoznacznych poprawek do wykonania.", parent=parent or self)
                return False
            preview="\n".join(f"• {x['label']}" for x in plan[:16])
            if len(plan)>16: preview += f"\n• ... oraz {len(plan)-16} kolejnych"
            if not messagebox.askyesno("Automatyczna naprawa projektu",
                f"Program wykona {len(plan)} bezpiecznych poprawek:\n\n{preview}\n\nZmiany zostaną zapisane jako jeden krok Cofnij. Kontynuować?",
                parent=parent or self):
                return False
            before=self.make_project_snapshot()
            for item in plan:
                if item["kind"]=="entry":
                    self.set_entry_value(item["key"],item["new"])
                elif item["kind"]=="hole_name":
                    idx=item["index"]
                    if 0 <= idx < len(self.holes): self.holes[idx]["name"]=item["new"]
                elif item["kind"]=="hole_depth":
                    idx=item["index"]
                    if 0 <= idx < len(self.holes):
                        self.holes[idx]["depth"]=item["new"]
                        self.holes[idx]["feature_depth"]=item["new"]
            self.push_undo_snapshot(before,"automatyczne poprawki gotowości projektu")
            try: self.refresh_holes_tree()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try: self.draw_preview(); self.schedule_preview_update()
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.write_log(f"OK: Centrum kontroli wykonało {len(plan)} bezpiecznych poprawek.")
            messagebox.showinfo("Automatyczna naprawa", f"Wykonano {len(plan)} poprawek. Operację można cofnąć jednym poleceniem Cofnij.", parent=parent or self)
            return True

    def _export_project_fingerprint(self):
            """FIX278W83: pełny odcisk stanu, który rzeczywiście ma zostać wyeksportowany.
    
            Obejmuje parametry projektu oraz ustawienia wpływające na wynik lub miejsce
            eksportu. Dzięki temu zgoda na ostrzeżenia nie przechodzi przypadkowo na
            inny projekt o podobnej liście komunikatów.
            """
            try:
                params = self.get_clean_project_params()
            except Exception:
                params = self.read_params()
            if isinstance(params, dict):
                params = dict(params)
                params.pop("_app_version", None)
                params.pop("_app_version_label", None)
            payload = {
                "project": params,
                "export_mode": str(self.export_mode.get() if hasattr(self, "export_mode") else "assembly"),
                "output_dir": str(self.get_output_dir()),
                "openscad": str(getattr(self, "openscad_path_var", tk.StringVar(value="")).get() or ""),
                "png_size": tuple(self.get_png_preview_imgsize()) if hasattr(self, "get_png_preview_imgsize") else None,
                "png_mode": str(self.get_png_preview_mode()) if hasattr(self, "get_png_preview_mode") else None,
            }
            raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8", errors="replace")
            return hashlib.sha256(raw).hexdigest()

    def _record_export_gate_state(self, export_name, result):
            """Zapamiętuje dokładny stan dopuszczony przez bramkę eksportu."""
            fingerprint = self._export_project_fingerprint()
            self._last_export_gate_state = {
                "fingerprint": fingerprint,
                "export_name": str(export_name),
                "warning_signature": self._export_preflight_signature(result),
                "approved_at": time.time(),
            }
            return fingerprint

    def ensure_export_state_unchanged(self, export_name="Eksport", parent=None):
            """FIX278W83: nie pozwala renderować innego stanu niż zaakceptowany.
    
            Funkcja jest lekka i można ją wywołać tuż przed uruchomieniem OpenSCAD.
            Jeżeli stan zmienił się po kontroli, bramka jest wykonywana ponownie.
            """
            state = getattr(self, "_last_export_gate_state", None) or {}
            current = self._export_project_fingerprint()
            if state.get("fingerprint") == current:
                return True
            self.write_log(f"INFO: stan projektu zmienił się po kontroli — ponawiam bramkę: {export_name}")
            return self.ensure_export_preflight(export_name, parent=parent)

    def _export_preflight_signature(self, result):
            """FIX278W83: podpis ostrzeżeń związany z pełnym stanem projektu i eksportu."""
            payload = [("PROJECT_FINGERPRINT", self._export_project_fingerprint())]
            for item in (result.get("checks", []) or []):
                if item.get("level") in ("ERROR", "WARN"):
                    payload.append((item.get("level"), item.get("category"), item.get("title"), item.get("detail")))
            for item in (result.get("tolerance", []) or []):
                if item.get("level") in ("BŁĄD", "OSTRZEŻENIE"):
                    payload.append((item.get("level"), item.get("kind"), item.get("name"), item.get("message")))
            raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8", errors="replace")
            return hashlib.sha256(raw).hexdigest()

    def _write_export_preflight_report(self, export_name, result, decision):
            """FIX278W82: zapisuje atomowy raport bramki eksportu do output/REPORTS."""
            try:
                reports = self.get_output_dir() / "REPORTS"
                io_fs.ensure_directory(reports, parents=True, exist_ok=True)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(export_name or "export")).strip("_") or "export"
                path = reports / f"PREFLIGHT_{safe_name}_{stamp}.txt"
                lines = [
                    f"CASELAB 3D {APP_VERSION_LABEL}",
                    "BRAMKA GOTOWOŚCI EKSPORTU",
                    "=" * 72,
                    f"Operacja: {export_name}",
                    f"Decyzja: {decision}",
                    f"Błędy: {result.get('errors', 0)}",
                    f"Ostrzeżenia: {result.get('warnings', 0)}",
                    f"Auto-poprawki: {result.get('safe_fixes', 0)}",
                    "",
                    "KONTROLE PODSTAWOWE",
                    "-" * 72,
                ]
                for item in result.get("checks", []) or []:
                    lines.append(f"[{item.get('level')}] {item.get('category')} — {item.get('title')}: {item.get('detail')}")
                lines += ["", "AUDYT ELEMENTÓW I TOLERANCJI", "-" * 72]
                for item in result.get("tolerance", []) or []:
                    lines.append(
                        f"[{item.get('level')}] {item.get('kind','')} {item.get('name','')}: {item.get('message','')}"
                    )
                self._atomic_write_text_file(path, "\n".join(lines).rstrip() + "\n")
                self.write_log(f"OK: zapisano raport bramki eksportu: {path}")
                return path
            except Exception as exc:
                self.write_log(f"UWAGA: nie udało się zapisać raportu bramki eksportu: {exc}")
                return None

    def ensure_export_preflight(self, export_name="Eksport", parent=None):
            """FIX278W82: rzeczywista bramka przed kosztownymi eksportami STL/PNG/paczki.
    
            Błędy blokują eksport. Ostrzeżenia wymagają potwierdzenia tylko raz dla
            niezmienionego stanu projektu. Dostępne jednoznaczne poprawki można wykonać
            bezpośrednio z bramki i następnie automatycznie powtórzyć kontrolę.
            """
            parent = parent or self
            # FIX278W90: preflight musi analizować dokładnie wartości widoczne w formularzu,
            # a nie starszy stan elementów sprzed kliknięcia „Aktualizuj”.
            if not self.commit_pending_element_editors(export_name, parent=parent, interactive=True):
                return False
            result = self.collect_export_readiness_result()
    
            # FIX278W700: bezpieczne, odwracalne poprawki proponujemy również dla ostrzeżeń
            # (np. zbyt głębokiego wgłębienia USB-C pozostawiającego tylko 0,20 mm ścianki).
            if (result.get("errors", 0) > 0 or result.get("warnings", 0) > 0) and result.get("safe_fixes", 0) > 0:
                do_fix = messagebox.askyesno(
                    "Kontrola przed eksportem",
                    f"Operacja: {export_name}\n\n"
                    f"Wykryto błędy: {result['errors']}\n"
                    f"Ostrzeżenia: {result['warnings']}\n"
                    f"Dostępne bezpieczne poprawki: {result['safe_fixes']}\n\n"
                    "Uruchomić teraz bezpieczne automatyczne poprawki i ponowić kontrolę?\n\n"
                    "Każda zmiana zostanie wykonana jako jeden krok Cofnij.",
                    parent=parent,
                )
                if do_fix:
                    if self.apply_preflight_safe_fixes(parent):
                        result = self.collect_export_readiness_result()
    
            if result.get("errors", 0) > 0:
                self._write_export_preflight_report(export_name, result, "ZABLOKOWANO — BŁĘDY")
                open_center = messagebox.askyesno(
                    "Eksport zablokowany",
                    f"Nie uruchomiono operacji: {export_name}.\n\n"
                    f"Błędy blokujące: {result['errors']}\n"
                    f"Ostrzeżenia: {result['warnings']}\n\n"
                    "Otworzyć Centrum kontroli i przejść do problemów?",
                    parent=parent,
                )
                if open_center:
                    self.after_idle(self.show_project_preflight_center)
                self.write_log(f"BLOKADA EKSPORTU: {export_name} — błędy={result['errors']}, ostrzeżenia={result['warnings']}")
                return False
    
            # Niezapisany projekt obsługujemy osobno, aby użytkownik mógł świadomie
            # zapisać, kontynuować bez zapisu albo anulować operację.
            unsaved = any(
                item.get("level") == "WARN" and item.get("category") == "Zapis"
                for item in result.get("checks", []) or []
            )
            if unsaved:
                answer = messagebox.askyesnocancel(
                    "Niezapisane zmiany przed eksportem",
                    f"Projekt ma niezapisane zmiany.\n\nOperacja: {export_name}\n\n"
                    "Tak — zapisz projekt przed eksportem\n"
                    "Nie — kontynuuj bez zapisu\n"
                    "Anuluj — przerwij eksport",
                    parent=parent,
                )
                if answer is None:
                    self._write_export_preflight_report(export_name, result, "ANULOWANO — NIEZAPISANE ZMIANY")
                    return False
                if answer is True:
                    self.save_project()
                    if self.has_unsaved_project_changes():
                        self.write_log(f"BLOKADA EKSPORTU: {export_name} — projekt nie został zapisany")
                        return False
                    result = self.collect_export_readiness_result()
    
            # Ostrzeżenie o niezapisanym projekcie zostało już rozstrzygnięte osobnym
            # dialogiem Tak/Nie/Anuluj, więc nie pytamy o nie drugi raz.
            remaining_warning_checks = [
                item for item in (result.get("checks", []) or [])
                if item.get("level") == "WARN" and item.get("category") != "Zapis"
            ]
            tolerance_warnings = [
                item for item in (result.get("tolerance", []) or [])
                if item.get("level") == "OSTRZEŻENIE"
            ]
            remaining_warning_count = len(remaining_warning_checks) + len(tolerance_warnings)
            warning_signature = self._export_preflight_signature(result)
            approved_signature = getattr(self, "_approved_export_warning_signature", None)
            if remaining_warning_count > 0 and warning_signature != approved_signature:
                proceed = messagebox.askyesno(
                    "Eksport z ostrzeżeniami",
                    f"Operacja: {export_name}\n\n"
                    f"Nie wykryto błędów blokujących, ale pozostały ostrzeżenia: {remaining_warning_count}.\n\n"
                    "Kontynuować eksport mimo ostrzeżeń?\n\n"
                    "Potwierdzenie obowiązuje wyłącznie dla dokładnie tego stanu projektu i ustawień eksportu.",
                    parent=parent,
                )
                if not proceed:
                    self._write_export_preflight_report(export_name, result, "ANULOWANO — OSTRZEŻENIA")
                    return False
                self._approved_export_warning_signature = warning_signature
    
            if remaining_warning_count:
                decision = "DOPUSZCZONO Z OSTRZEŻENIAMI"
            elif unsaved and self.has_unsaved_project_changes():
                decision = "DOPUSZCZONO — ŚWIADOMIE BEZ ZAPISU"
            else:
                decision = "DOPUSZCZONO — BEZ UWAG"
            self._record_export_gate_state(export_name, result)
            self._write_export_preflight_report(export_name, result, decision)
            self.write_log(f"OK BRAMKA EKSPORTU: {export_name} — {decision}")
            return True

    def collect_export_readiness_result(self):
            """FIX278W82: łączy preflight z audytem elementów w jedną bramkę eksportu."""
            checks=self.collect_project_preflight_checks()
            tolerance=[]
            try: tolerance=self.collect_calibration_tolerance_audit()
            except Exception as exc:
                tolerance=[{"level":"BŁĄD","kind":"Audyt","message":str(exc),"name":"","wall":"","group":""}]
            errors=sum(x.get("level")=="ERROR" for x in checks)+sum(x.get("level")=="BŁĄD" for x in tolerance)
            warnings=sum(x.get("level")=="WARN" for x in checks)+sum(x.get("level")=="OSTRZEŻENIE" for x in tolerance)
            safe_fixes=len(self.collect_preflight_safe_fix_plan())
            return {"checks":checks,"tolerance":tolerance,"errors":errors,"warnings":warnings,"safe_fixes":safe_fixes,
                    "ready": errors==0}

    def show_export_readiness_test(self, parent=None):
            """FIX278W82: końcowy test gotowości przed uruchomieniem kosztownego eksportu."""
            result=self.collect_export_readiness_result()
            title="GOTOWY DO EKSPORTU" if result["ready"] else "EKSPORT ZABLOKOWANY PRZEZ BŁĘDY"
            lines=[title,"",f"Błędy: {result['errors']}",f"Ostrzeżenia: {result['warnings']}",
                   f"Dostępne bezpieczne auto-poprawki: {result['safe_fixes']}",""]
            if result["errors"]:
                lines.append("Najważniejsze błędy:")
                for x in [c for c in result["checks"] if c.get("level")=="ERROR"][:8]:
                    lines.append(f"• {x.get('category')}: {x.get('title')} — {x.get('detail')}")
                for x in [c for c in result["tolerance"] if c.get("level")=="BŁĄD"][:8]:
                    lines.append(f"• {x.get('kind')}: {x.get('name')} — {x.get('message')}")
            elif result["warnings"]:
                lines.append("Projekt może być eksportowany, ale warto przejrzeć ostrzeżenia.")
            else:
                lines.append("Nie wykryto błędów ani ostrzeżeń blokujących przygotowanie plików.")
            messagebox.showinfo("Test gotowości eksportu", "\n".join(lines), parent=parent or self)
            return result["ready"]

    def format_project_preflight_report(self, checks):
            counts = {k: sum(1 for x in checks if x["level"] == k) for k in ("ERROR","WARN","OK")}
            lines = [f"CASELAB 3D {APP_VERSION_LABEL}", "CENTRUM KONTROLI PROJEKTU", "="*60,
                     f"BŁĘDY: {counts['ERROR']} | OSTRZEŻENIA: {counts['WARN']} | OK: {counts['OK']}", ""]
            for level in ("ERROR","WARN","OK"):
                group = [x for x in checks if x["level"] == level]
                if not group: continue
                lines.append(f"[{level}]")
                for x in group:
                    lines.append(f"- {x['category']} — {x['title']}: {x['detail']}")
                lines.append("")
            return "\n".join(lines).rstrip() + "\n"

    def show_project_preflight_center(self):
            """FIX278W82: zintegrowane centrum gotowości, nawigacji i audytu elementów."""
            win = tk.Toplevel(self)
            win.title(f"Centrum kontroli projektu — {APP_VERSION_LABEL}")
            win.geometry("1180x720")
            win.minsize(900, 560)
            win.transient(self)
    
            body = ttk.Frame(win, padding=12)
            body.pack(fill="both", expand=True)
            header_var = tk.StringVar(value="Sprawdzanie projektu...")
            ttk.Label(body, textvariable=header_var, font=("Segoe UI", 13, "bold")).pack(fill="x", pady=(0,4))
            ttk.Label(body, text="Wybierz błąd lub ostrzeżenie i użyj „Przejdź do problemu”. Dwuklik wykonuje tę samą akcję.", foreground="#555555").pack(fill="x", pady=(0,10))
    
            cards_row = ttk.Frame(body)
            cards_row.pack(fill="x", pady=(0,10))
            card_vars = {}
            for label in ("Błędy", "Ostrzeżenia", "Poprawne", "Auto-poprawki"):
                box=ttk.LabelFrame(cards_row,text=label,padding=(12,6)); box.pack(side="left",fill="x",expand=True,padx=(0,8))
                var=tk.StringVar(value="0"); ttk.Label(box,textvariable=var,font=("Segoe UI",16,"bold")).pack(); card_vars[label]=var
    
            filter_row = ttk.Frame(body)
            filter_row.pack(fill="x", pady=(0,8))
            level_var = tk.StringVar(value="Wszystkie")
            category_var = tk.StringVar(value="Wszystkie")
            search_var = tk.StringVar(value="")
            ttk.Label(filter_row, text="Poziom").pack(side="left")
            level_combo = ttk.Combobox(filter_row, textvariable=level_var, values=("Wszystkie","ERROR","WARN","OK"), state="readonly", width=14)
            level_combo.pack(side="left", padx=(5,14))
            ttk.Label(filter_row, text="Obszar").pack(side="left")
            category_combo = ttk.Combobox(filter_row, textvariable=category_var, state="readonly", width=20)
            category_combo.pack(side="left", padx=(5,14))
            ttk.Label(filter_row, text="Szukaj").pack(side="left")
            search_entry = ttk.Entry(filter_row, textvariable=search_var, width=38)
            search_entry.pack(side="left", fill="x", expand=True, padx=(5,8))
    
            cols=("status","category","title","detail","action")
            tree_frame=ttk.Frame(body); tree_frame.pack(fill="both",expand=True)
            tree=ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="browse")
            specs=(("status","Status",75),("category","Obszar",120),("title","Kontrola",235),("detail","Opis",500),("action","Działanie",180))
            for c,t,w in specs:
                tree.heading(c,text=t); tree.column(c,width=w,anchor="w",stretch=(c=="detail"))
            tree.pack(side="left",fill="both",expand=True)
            y=ttk.Scrollbar(tree_frame,orient="vertical",command=tree.yview); y.pack(side="right",fill="y"); tree.configure(yscrollcommand=y.set)
            tree.tag_configure("ERROR", background="#ffd9d9")
            tree.tag_configure("WARN", background="#fff1c7")
            tree.tag_configure("OK", background="#ddf5df")
            state={"checks":[],"visible":{}}
    
            def rebuild():
                checks=state["checks"]
                categories=["Wszystkie"]+sorted({x["category"] for x in checks})
                category_combo.configure(values=categories)
                if category_var.get() not in categories: category_var.set("Wszystkie")
                query=search_var.get().strip().lower()
                tree.delete(*tree.get_children()); state["visible"]={}
                order={"ERROR":0,"WARN":1,"OK":2}
                for x in sorted(checks,key=lambda q:(order.get(q["level"],9),q["category"],q["title"])):
                    if level_var.get()!="Wszystkie" and x["level"]!=level_var.get(): continue
                    if category_var.get()!="Wszystkie" and x["category"]!=category_var.get(): continue
                    hay=f"{x['category']} {x['title']} {x['detail']}".lower()
                    if query and query not in hay: continue
                    action=self._preflight_action_for_check(x)
                    iid=tree.insert("","end",values=(x["level"],x["category"],x["title"],x["detail"],action.get("label","") if action else "Informacja"),tags=(x["level"],))
                    state["visible"][iid]=x
    
            def refresh():
                checks=self.collect_project_preflight_checks(); state["checks"]=checks
                e=sum(x["level"]=="ERROR" for x in checks); w=sum(x["level"]=="WARN" for x in checks); ok=sum(x["level"]=="OK" for x in checks)
                status="PROJEKT WYMAGA POPRAWY" if e else ("PROJEKT GOTOWY Z OSTRZEŻENIAMI" if w else "PROJEKT GOTOWY DO EKSPORTU")
                header_var.set(f"{status}   |   błędy: {e}, ostrzeżenia: {w}, OK: {ok}")
                card_vars["Błędy"].set(str(e)); card_vars["Ostrzeżenia"].set(str(w)); card_vars["Poprawne"].set(str(ok))
                try: card_vars["Auto-poprawki"].set(str(len(self.collect_preflight_safe_fix_plan())))
                except Exception: card_vars["Auto-poprawki"].set("0")
                rebuild()
    
            def selected_check():
                sel=tree.selection()
                return state["visible"].get(sel[0]) if sel else None
    
            def go_selected(event=None):
                check=selected_check()
                if check:
                    self.activate_project_preflight_check(check, win)
    
            def copy_report():
                text=self.format_project_preflight_report(state["checks"]); self.clipboard_clear(); self.clipboard_append(text); self.write_log("Skopiowano raport Centrum kontroli projektu.")
            def save_report():
                path=filedialog.asksaveasfilename(parent=win,title="Zapisz raport kontroli",defaultextension=".txt",filetypes=[("Plik tekstowy","*.txt")],initialfile="CaseLab3D_kontrola_projektu.txt")
                if path: self._atomic_write_text_file(Path(path), self.format_project_preflight_report(state["checks"]))
    
            level_combo.bind("<<ComboboxSelected>>",lambda _e:rebuild())
            category_combo.bind("<<ComboboxSelected>>",lambda _e:rebuild())
            search_entry.bind("<KeyRelease>",lambda _e:rebuild())
            tree.bind("<Double-1>",go_selected)
    
            buttons=ttk.Frame(win,padding=(12,0,12,12)); buttons.pack(fill="x")
            ttk.Button(buttons,text="Przejdź do problemu",command=go_selected).pack(side="left")
            ttk.Button(buttons,text="Napraw bezpieczne",command=lambda:(self.apply_preflight_safe_fixes(win),refresh())).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Test gotowości eksportu",command=lambda:self.show_export_readiness_test(win)).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Centrum elementów / tolerancji…",command=lambda:self.open_project_control_center(win)).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Pełny audyt",command=lambda:self.run_project_audit_log(show_popup=True,show_panel=True,force=True)).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Odśwież",command=refresh).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Kopiuj raport",command=copy_report).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Zapisz raport",command=save_report).pack(side="left",padx=(6,0))
            ttk.Button(buttons,text="Zamknij",command=win.destroy).pack(side="right")
            refresh()
