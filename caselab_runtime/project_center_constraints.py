"""Kontroler centrum projektu, więzów i edycji grupowej CaseLab 3D.

FIX278W1280: wydzielenie pulpitu stanu projektu, inteligentnych więzów
oraz macierzowej edycji wielu elementów bez zmiany publicznego API aplikacji.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import importlib

from datetime import datetime
import copy
import uuid
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import ttk as ttk
from caselab_runtime.ui_bridge import messagebox as messagebox


class ProjectCenterConstraintsController:
    """Obsługuje centrum projektu, relacje i edycję grupową."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_constant(self, name, default=None):
        module = importlib.import_module(self.app.__class__.__module__)
        return getattr(module, name, default)

    def _project_center_snapshot(self):
        """Zbiera lekkie dane diagnostyczne bez uruchamiania OpenSCAD."""
        params = self.read_params()
        project_name = self.get_base_filename() or self.get_project_title() or "Nowy projekt"
        project_path = str(getattr(self, "current_project_path", "") or "")
        unsaved = bool(self.has_unsaved_project_changes())
        locked = bool(self._project_edit_is_locked())

        # Geometria: wyłącznie ostatnia aktualna kontrola Model 3D.
        geometry = {"status": "BRAK KONTROLI", "ok": 0, "warn": 0, "err": 0, "parts": 0, "current": False}
        cache = getattr(self, "_last_geometry_validation_cache", None)
        try:
            current_fp = self._print_planner_current_fingerprint()
        except Exception:
            current_fp = ""
        if isinstance(cache, dict) and isinstance(cache.get("results"), list):
            results = cache.get("results") or []
            geometry["parts"] = len(results)
            geometry["current"] = bool(current_fp and cache.get("fingerprint") == current_fp)
            for item in results:
                st = str(item.get("status", ""))
                if st == "OK": geometry["ok"] += 1
                elif st == "UWAGA": geometry["warn"] += 1
                elif st == "BŁĄD": geometry["err"] += 1
            if not geometry["current"]:
                geometry["status"] = "NIEAKTUALNA"
            elif geometry["err"]:
                geometry["status"] = "BŁĘDY"
            elif geometry["warn"]:
                geometry["status"] = "UWAGI"
            else:
                geometry["status"] = "GOTOWA"

        # Walidacja złożenia jest szybka i może być liczona na bieżąco.
        assembly_rows = self._assembly_validation_rows(params)
        assembly_rows = self._enrich_assembly_validation_rows(assembly_rows, params)
        assembly_rows = self._apply_assembly_warning_acceptances(assembly_rows)
        assembly_counts = {"OK": 0, "AKCEPTOWANO": 0, "UWAGA": 0, "BŁĄD": 0}
        for row in assembly_rows:
            st = str(row.get("status", ""))
            assembly_counts[st] = assembly_counts.get(st, 0) + 1
        if assembly_counts["BŁĄD"]:
            assembly_status = "NIEGOTOWE"
        elif assembly_counts["UWAGA"]:
            assembly_status = "WYMAGA KONTROLI"
        else:
            assembly_status = "GOTOWE"

        # Konfiguracje projektu i ich zapisane wyniki zbiorczej kontroli.
        variants = getattr(self, "project_design_variants", {}) or {}
        variant_stats = {"total": len(variants), "ready": 0, "warn": 0, "err": 0, "stale": 0, "unchecked": 0}
        for item in variants.values():
            val = item.get("validation", {}) if isinstance(item, dict) else {}
            status = str((val or {}).get("status", "Brak kontroli")).upper()
            payload = (item or {}).get("params", {}) if isinstance(item, dict) else {}
            stored_fp = str((val or {}).get("fingerprint", ""))
            current_variant_fp = self._design_variant_fingerprint(payload) if payload else ""
            if stored_fp and current_variant_fp and stored_fp != current_variant_fp:
                variant_stats["stale"] += 1
            elif "GOTOW" in status:
                variant_stats["ready"] += 1
            elif "BŁ" in status:
                variant_stats["err"] += 1
            elif "UWAG" in status:
                variant_stats["warn"] += 1
            else:
                variant_stats["unchecked"] += 1

        releases = self._scan_project_releases()
        approved = self._read_approved_project_release()

        history = list(getattr(self, "project_print_job_history", []) or [])
        history_stats = {"total": len(history), "confirmed": 0, "problem": 0, "old": 0}
        current_history_fp = self._print_job_history_project_fingerprint()
        for item in history:
            st = self._print_job_history_status(item, current_history_fp)
            if st == "POTWIERDZONY": history_stats["confirmed"] += 1
            elif st == "PROBLEM": history_stats["problem"] += 1
            elif st == "STARSZA GEOMETRIA": history_stats["old"] += 1

        try:
            release_doc, _txt, _assembly = self._build_project_release_documentation(params)
            release_status = str(release_doc.get("release_status", "—"))
        except Exception:
            release_status = "NIEDOSTĘPNY"

        active_parts = []
        try:
            active_parts = list(self._geometry_validation_parts(params) or [])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        alerts = []
        if unsaved: alerts.append(("UWAGA", "Projekt ma niezapisane zmiany."))
        if geometry["status"] in ("BRAK KONTROLI", "NIEAKTUALNA"): alerts.append(("UWAGA", "Walidacja Model 3D nie jest aktualna."))
        elif geometry["err"]: alerts.append(("BŁĄD", f"Geometria: {geometry['err']} części z błędami."))
        elif geometry["warn"]: alerts.append(("UWAGA", f"Geometria: {geometry['warn']} części z ostrzeżeniami."))
        if assembly_counts["BŁĄD"]: alerts.append(("BŁĄD", f"Złożenie: {assembly_counts['BŁĄD']} błędów."))
        elif assembly_counts["UWAGA"]: alerts.append(("UWAGA", f"Złożenie: {assembly_counts['UWAGA']} niezaakceptowanych ostrzeżeń."))
        if variant_stats["stale"]: alerts.append(("UWAGA", f"Konfiguracje: {variant_stats['stale']} wyników nieaktualnych."))
        if history_stats["problem"]: alerts.append(("BŁĄD", f"Rejestr druku: {history_stats['problem']} wpisów z problemem."))
        if not alerts: alerts.append(("OK", "Nie wykryto pilnych problemów w lekkiej kontroli pulpitu."))

        return {
            "project_name": project_name, "project_path": project_path, "unsaved": unsaved, "locked": locked,
            "geometry": geometry, "assembly_rows": assembly_rows, "assembly_counts": assembly_counts,
            "assembly_status": assembly_status, "variants": variant_stats,
            "releases": releases, "approved": approved, "history": history_stats,
            "release_status": release_status, "active_parts": active_parts, "alerts": alerts,
        }

    def show_project_center(self):
        """MEGA pulpit: jeden widok stanu projektu i szybkie przejście do narzędzi."""
        win = tk.Toplevel(self)
        win.title(f"Centrum projektu — {self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')}")
        win.geometry("1420x860")
        win.minsize(1080, 680)
        win.transient(self)

        outer = ttk.Frame(win, padding=10); outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer); header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text="Centrum projektu", font=("Segoe UI", 17, "bold")).pack(side="left")
        subtitle_var = tk.StringVar(value="")
        ttk.Label(header, textvariable=subtitle_var).pack(side="left", padx=14)

        body = ttk.Panedwindow(outer, orient="horizontal"); body.pack(fill="both", expand=True)
        left = ttk.Frame(body); right = ttk.Frame(body); body.add(left, weight=3); body.add(right, weight=2)

        cards = ttk.Frame(left); cards.pack(fill="x")
        for col in range(3): cards.columnconfigure(col, weight=1, uniform="pc")
        card_vars = {}
        card_details = {}
        def make_card(row, col, key, title, command, accent="#eaf2ff"):
            frm = tk.Frame(cards, bd=1, relief="groove", bg=accent, padx=10, pady=8)
            frm.grid(row=row, column=col, sticky="nsew", padx=4, pady=4)
            tk.Label(frm, text=title, bg=accent, font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
            v = tk.StringVar(value="—"); d = tk.StringVar(value="")
            tk.Label(frm, textvariable=v, bg=accent, font=("Segoe UI", 16, "bold"), anchor="w").pack(fill="x", pady=(4,1))
            tk.Label(frm, textvariable=d, bg=accent, justify="left", anchor="w", wraplength=330).pack(fill="x")
            ttk.Button(frm, text="Otwórz", command=command).pack(anchor="e", pady=(7,0))
            card_vars[key]=v; card_details[key]=d
        make_card(0,0,"geometry","MODEL 3D",self.run_geometry_print_validation,"#e8f5e9")
        make_card(0,1,"assembly","ZŁOŻENIE",self.run_assembly_validation,"#eaf2ff")
        make_card(0,2,"release","GOTOWOŚĆ WYDANIA",self.show_project_release_documentation,"#fff3cd")
        make_card(1,0,"variants","KONFIGURACJE",self.show_project_configurations_manager,"#f3e8ff")
        make_card(1,1,"releases","WYDANIA / REWIZJE",self.show_project_release_manager,"#e9ecef")
        make_card(1,2,"history","WYDRUKI I JAKOŚĆ",self.show_print_job_history,"#fdecec")

        alert_frame = self.blue_label_frame(left, text="Najważniejsze komunikaty", padding=6)
        alert_frame.pack(fill="both", expand=True, padx=4, pady=(8,4))
        alert_tree = ttk.Treeview(alert_frame, columns=("level","message"), show="headings", height=10)
        alert_tree.heading("level", text="Poziom"); alert_tree.column("level", width=95, anchor="w", stretch=False)
        alert_tree.heading("message", text="Komunikat"); alert_tree.column("message", width=720, anchor="w")
        alert_tree.tag_configure("BŁĄD", background="#f8d7da")
        alert_tree.tag_configure("UWAGA", background="#fff3cd")
        alert_tree.tag_configure("OK", background="#d1e7dd")
        alert_tree.pack(fill="both", expand=True)

        quick = self.blue_label_frame(right, text="Szybkie działania", padding=8); quick.pack(fill="x", padx=4, pady=4)
        actions = [
            ("Zapisz projekt", self.save_project),
            ("Kontrola projektu", self.show_project_preflight_center),
            ("Model 3D", self.run_geometry_print_validation),
            ("Walidacja złożenia", self.run_assembly_validation),
            ("Plan druku", self.show_print_material_planner),
            ("Produkcja", self.show_print_farm_scheduler),
            ("Konfiguracje", self.show_project_configurations_manager),
            ("Ranking konfiguracji", self.show_configuration_quality_ranking),
            ("Wydania", self.show_project_release_manager),
            ("Dokumentacja techniczna", self.show_technical_documentation_center),
            ("Odzyskiwanie", self.show_project_recovery_center),
            ("Paczka do druku", self.generate_print_package_basic),
        ]
        for i,(label,cmd) in enumerate(actions):
            ttk.Button(quick, text=label, command=cmd).grid(row=i//2, column=i%2, sticky="ew", padx=3, pady=3)
        quick.columnconfigure(0, weight=1); quick.columnconfigure(1, weight=1)

        info = self.blue_label_frame(right, text="Projekt", padding=8); info.pack(fill="both", expand=True, padx=4, pady=4)
        info_text = tk.Text(info, wrap="word", height=18, relief="flat", bg="#fafafa")
        info_text.pack(fill="both", expand=True)

        footer = ttk.Frame(outer); footer.pack(fill="x", pady=(8,0))
        status_var = tk.StringVar(value="")
        ttk.Label(footer, textvariable=status_var).pack(side="left")
        ttk.Button(footer, text="Odśwież", command=lambda: refresh()).pack(side="right", padx=(6,0))
        ttk.Button(footer, text="Zamknij", command=win.destroy).pack(side="right")

        def refresh():
            try:
                snap = self._project_center_snapshot()
                subtitle_var.set(f"{snap['project_name']}  |  {'NIEZAPISANY' if snap['unsaved'] else 'ZAPISANY'}  |  {'ZABLOKOWANY' if snap['locked'] else 'EDYCJA AKTYWNA'}")
                g=snap['geometry']; card_vars['geometry'].set(g['status']); card_details['geometry'].set(f"Części: {g['parts']} | OK {g['ok']} | uwagi {g['warn']} | błędy {g['err']}")
                a=snap['assembly_counts']; card_vars['assembly'].set(snap['assembly_status']); card_details['assembly'].set(f"OK {a['OK']} | zaakceptowane {a['AKCEPTOWANO']} | uwagi {a['UWAGA']} | błędy {a['BŁĄD']}")
                card_vars['release'].set(snap['release_status']); card_details['release'].set(f"Aktywne części: {len(snap['active_parts'])} | SHA powiązane z bieżącym stanem")
                v=snap['variants']; card_vars['variants'].set(str(v['total'])); card_details['variants'].set(f"gotowe {v['ready']} | uwagi {v['warn']} | błędy {v['err']} | nieaktualne {v['stale']}")
                approved=(snap['approved'] or {}).get('revision','brak') if isinstance(snap['approved'],dict) else 'brak'
                card_vars['releases'].set(str(len(snap['releases']))); card_details['releases'].set(f"Zatwierdzone: {approved}")
                h=snap['history']; card_vars['history'].set(str(h['total'])); card_details['history'].set(f"potwierdzone {h['confirmed']} | problemy {h['problem']} | starsza geometria {h['old']}")
                alert_tree.delete(*alert_tree.get_children())
                for idx,(level,msg) in enumerate(snap['alerts']): alert_tree.insert('', 'end', iid=f'a{idx}', values=(level,msg), tags=(level,))
                info_text.configure(state='normal'); info_text.delete('1.0','end')
                info_text.insert('end', f"Nazwa: {snap['project_name']}\n")
                info_text.insert('end', f"Plik: {snap['project_path'] or 'projekt bez przypisanej ścieżki'}\n")
                info_text.insert('end', f"Stan zapisu: {'niezapisane zmiany' if snap['unsaved'] else 'zgodny z plikiem'}\n")
                info_text.insert('end', f"Blokada edycji: {'włączona' if snap['locked'] else 'wyłączona'}\n\n")
                info_text.insert('end', "Najbliższy zalecany krok:\n")
                if g['status'] in ('BRAK KONTROLI','NIEAKTUALNA'): info_text.insert('end', "• Uruchom Model 3D, aby odświeżyć rzeczywistą walidację STL.\n")
                elif g['err']: info_text.insert('end', "• Otwórz Model 3D i usuń błędy topologii.\n")
                elif a['BŁĄD']: info_text.insert('end', "• Otwórz Złożenie i usuń kolizje montażowe.\n")
                elif a['UWAGA']: info_text.insert('end', "• Oceń aktywne ostrzeżenia złożenia.\n")
                elif snap['unsaved']: info_text.insert('end', "• Zapisz sprawdzony stan projektu.\n")
                else: info_text.insert('end', "• Projekt jest gotowy do dokumentacji, wydania lub Paczki do druku.\n")
                info_text.configure(state='disabled')
                status_var.set(f"Odświeżono: {datetime.now():%H:%M:%S}")
            except Exception as exc:
                self.log_exception('show_project_center.refresh', exc)
                status_var.set(f"Błąd odświeżania: {exc}")
        refresh()

    def _smart_edit_collect_selection(self):
        """Zbiera zaznaczone otwory i napisy z podglądu oraz tabel bez duplikatów."""
        refs = []
        seen = set()
        try:
            for rec in self.get_preview_multi_selection():
                kind = str(rec.get("kind", ""))
                if kind not in ("hole", "text"):
                    continue
                idx = int((rec.get("data", {}) or {}).get("index", -1))
                key = (kind, idx)
                if idx >= 0 and key not in seen:
                    refs.append({"kind": kind, "index": idx})
                    seen.add(key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            for idx in self.get_selected_hole_indices():
                key = ("hole", int(idx))
                if key not in seen:
                    refs.append({"kind": "hole", "index": int(idx)})
                    seen.add(key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            for idx in self.get_selected_text_indices():
                key = ("text", int(idx))
                if key not in seen:
                    refs.append({"kind": "text", "index": int(idx)})
                    seen.add(key)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        valid = []
        for rec in refs:
            kind, idx = rec["kind"], rec["index"]
            if kind == "hole" and 0 <= idx < len(self.holes):
                valid.append(rec)
            elif kind == "text" and 0 <= idx < len(self.text_items):
                valid.append(rec)
        return valid

    def _smart_edit_get_item(self, ref):
        kind, idx = ref.get("kind"), int(ref.get("index", -1))
        if kind == "hole" and 0 <= idx < len(self.holes):
            return self.holes[idx]
        if kind == "text" and 0 <= idx < len(self.text_items):
            return self.text_items[idx]
        return None

    def _smart_edit_refresh_after_apply(self, refs):
        try:
            self.refresh_holes_tree()
            hole_ids = [str(r["index"]) for r in refs if r["kind"] == "hole" and 0 <= r["index"] < len(self.holes)]
            if hole_ids:
                self.holes_tree.selection_set(hole_ids)
                self.holes_tree.see(hole_ids[-1])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.refresh_texts_tree()
            text_ids = [str(r["index"]) for r in refs if r["kind"] == "text" and 0 <= r["index"] < len(self.text_items)]
            if text_ids:
                self.texts_tree.selection_set(text_ids)
                self.texts_tree.see(text_ids[-1])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.preview_multi_selection = [
                {"kind": r["kind"], "data": {"index": r["index"]}} for r in refs
            ] if len(refs) > 1 else []
            self.preview_selected_element = (
                {"kind": refs[-1]["kind"], "data": {"index": refs[-1]["index"]}} if refs else None
            )
            self.draw_preview()
            self.update_selected_preview_toolbar()
            self.refresh_hole_info_panel()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _constraint_ensure_element_ids(self):
        """Nadaje stabilne identyfikatory otworom i napisom bez zmiany ich geometrii."""
        changed = False
        for prefix, items in (("H", self.holes), ("T", self.text_items)):
            for item in items:
                if not isinstance(item, dict):
                    continue
                if not str(item.get("_constraint_id", "")).strip():
                    item["_constraint_id"] = f"{prefix}_{uuid.uuid4().hex[:12]}"
                    changed = True
        return changed

    def _constraint_ref_label(self, ref):
        kind = str((ref or {}).get("kind", ""))
        rid = str((ref or {}).get("id", ""))
        if kind == "anchor":
            labels = {
                "case_center": "Obudowa — środek",
                "pcb_center": "PCB — środek",
                "lipo_center": "LiPo — środek",
                "front_panel_center": "Panel FRONT — środek",
                "back_panel_center": "Panel BACK — środek",
                "display_center": "Wyświetlacz LID — środek",
            }
            return labels.get(rid, rid)
        item = self._constraint_find_element(ref)
        if item is None:
            return f"{kind}:{rid} (brak)"
        if kind == "hole":
            return f"Otwór: {item.get('name','otwór')}"
        return f"Napis: {item.get('text','')}"

    def _constraint_find_element(self, ref):
        if not isinstance(ref, dict):
            return None
        rid = str(ref.get("id", ""))
        seq = self.holes if ref.get("kind") == "hole" else self.text_items if ref.get("kind") == "text" else []
        return next((x for x in seq if isinstance(x, dict) and str(x.get("_constraint_id", "")) == rid), None)

    def _constraint_anchor_position(self, anchor_id, params=None):
        p = params or self.read_params()
        def num(key, default=0.0):
            try: return float(p.get(key, default) or default)
            except Exception: return float(default)
        anchors = {
            "case_center": {"x": 0.0, "y": 0.0, "z": num("case_h") / 2.0},
            "pcb_center": {"x": num("pcb_x"), "y": num("pcb_y"), "z": num("pcb_z")},
            "lipo_center": {"x": num("lipo_x"), "y": num("lipo_y"), "z": num("lipo_z")},
            "front_panel_center": {"x": num("front_panel_x"), "y": -num("case_l")/2.0, "z": num("front_panel_z")},
            "back_panel_center": {"x": num("back_panel_x"), "y": num("case_l")/2.0, "z": num("back_panel_z")},
            "display_center": {"x": num("lid_display_x"), "y": num("lid_display_y"), "z": num("case_h")},
        }
        return anchors.get(str(anchor_id), {"x":0.0,"y":0.0,"z":0.0})

    def _constraint_ref_position(self, ref, params=None):
        if not isinstance(ref, dict): return None
        if ref.get("kind") == "anchor":
            return self._constraint_anchor_position(ref.get("id"), params)
        item = self._constraint_find_element(ref)
        if item is None: return None
        out = {}
        for axis in ("x","y","z"):
            try: out[axis] = float(item.get(axis,0) or 0)
            except Exception: out[axis] = 0.0
        return out

    def _constraint_set_axis(self, ref, axis, value):
        item = self._constraint_find_element(ref)
        if item is None or axis not in ("x","y","z"): return False
        item[axis] = float(value)
        if ref.get("kind") == "hole":
            fixed = self.clamp_hole_position(dict(item))
            item.clear(); item.update(fixed)
        return True

    def _constraint_available_refs(self):
        self._constraint_ensure_element_ids()
        refs = [
            ({"kind":"anchor","id":"case_center"}, "Obudowa — środek"),
            ({"kind":"anchor","id":"pcb_center"}, "PCB — środek"),
            ({"kind":"anchor","id":"lipo_center"}, "LiPo — środek"),
            ({"kind":"anchor","id":"front_panel_center"}, "Panel FRONT — środek"),
            ({"kind":"anchor","id":"back_panel_center"}, "Panel BACK — środek"),
            ({"kind":"anchor","id":"display_center"}, "Wyświetlacz LID — środek"),
        ]
        for item in self.holes:
            refs.append(({"kind":"hole","id":item.get("_constraint_id")}, f"Otwór: {item.get('name','otwór')}"))
        for item in self.text_items:
            refs.append(({"kind":"text","id":item.get("_constraint_id")}, f"Napis: {item.get('text','')}"))
        return refs

    def _constraint_relation_axes(self, relation, source_pos, target_pos):
        mode = str(relation.get("mode", "follow_offset"))
        axes = {}
        offsets = relation.get("offset", {}) if isinstance(relation.get("offset"), dict) else {}
        if mode == "follow_offset":
            for a in ("x","y","z"):
                axes[a] = source_pos[a] + float(offsets.get(a,0) or 0)
        elif mode in ("align_x","align_y","align_z"):
            a = mode[-1]; axes[a] = source_pos[a] + float(offsets.get(a,0) or 0)
        elif mode == "center_xy":
            axes["x"] = source_pos["x"] + float(offsets.get("x",0) or 0)
            axes["y"] = source_pos["y"] + float(offsets.get("y",0) or 0)
        elif mode == "same_z":
            axes["z"] = source_pos["z"] + float(offsets.get("z",0) or 0)
        elif mode == "mirror_x":
            ref = relation.get("mirror_reference", {}) if isinstance(relation.get("mirror_reference"), dict) else {}
            axes["x"] = 2.0 * source_pos["x"] - float(ref.get("x", target_pos["x"]) or 0)
        elif mode == "mirror_y":
            ref = relation.get("mirror_reference", {}) if isinstance(relation.get("mirror_reference"), dict) else {}
            axes["y"] = 2.0 * source_pos["y"] - float(ref.get("y", target_pos["y"]) or 0)
        return axes

    def validate_project_constraints(self, params=None):
        """Zwraca konflikty, brakujące referencje i cykle relacji."""
        self._constraint_ensure_element_ids()
        issues=[]; graph={}
        active=[r for r in (self.project_constraints or []) if isinstance(r,dict) and r.get("enabled",True)]
        for rel in active:
            src=rel.get("source",{}); tgt=rel.get("target",{})
            if self._constraint_ref_position(src,params) is None:
                issues.append(f"Brak źródła: {self._constraint_ref_label(src)}")
            if self._constraint_ref_position(tgt,params) is None:
                issues.append(f"Brak celu: {self._constraint_ref_label(tgt)}")
            if src.get("kind") in ("hole","text") and tgt.get("kind") in ("hole","text"):
                graph.setdefault(str(src.get("id")),set()).add(str(tgt.get("id")))
        visiting=set(); visited=set()
        def dfs(n):
            if n in visiting: return True
            if n in visited: return False
            visiting.add(n)
            for m in graph.get(n,()):
                if dfs(m): return True
            visiting.remove(n); visited.add(n); return False
        if any(dfs(n) for n in list(graph)):
            issues.append("Wykryto cykl zależności między elementami.")
        return issues

    def solve_project_constraints(self, params=None, refresh=True, record_undo=False, parent=None):
        """Przelicza aktywne więzy. Konfliktujące osie nie są modyfikowane."""
        if self._constraint_solver_active:
            return {"changed": 0, "conflicts": []}
        self._constraint_solver_active = True
        try:
            self._constraint_ensure_element_ids()
            active = [r for r in (self.project_constraints or []) if isinstance(r, dict) and r.get("enabled", True)]
            if not active:
                return {"changed": 0, "conflicts": []}
            issues = self.validate_project_constraints(params)
            if any("cykl" in x.lower() for x in issues):
                self._constraint_last_conflicts = issues
                return {"changed": 0, "conflicts": issues}

            # Najpierw rozwiązujemy łańcuchy relacji iteracyjnie. Każdy przebieg
            # używa już pozycji obliczonych w poprzednim przebiegu.
            before = {}
            for rel in active:
                tgt = rel.get("target", {})
                if tgt.get("kind") in ("hole", "text"):
                    pos = self._constraint_ref_position(tgt, params)
                    if pos is not None:
                        before[(str(tgt.get("kind")), str(tgt.get("id")))] = dict(pos)
            for _ in range(max(2, min(10, len(active) + 2))):
                pass_proposals = {}
                for rel in active:
                    src = rel.get("source", {}); tgt = rel.get("target", {})
                    spos = self._constraint_ref_position(src, params); tpos = self._constraint_ref_position(tgt, params)
                    if spos is None or tpos is None or tgt.get("kind") not in ("hole", "text"):
                        continue
                    for axis, value in self._constraint_relation_axes(rel, spos, tpos).items():
                        pass_proposals.setdefault((str(tgt.get("kind")), str(tgt.get("id")), axis), []).append((float(value), str(rel.get("name") or rel.get("id") or "relacja")))
                any_change = False
                for (kind, rid, axis), vals in pass_proposals.items():
                    unique = []
                    for val, _ in vals:
                        if not any(abs(val - u) <= 1e-5 for u in unique):
                            unique.append(val)
                    if len(unique) == 1:
                        cur = self._constraint_ref_position({"kind": kind, "id": rid}, params)
                        if cur is not None and abs(cur.get(axis, 0.0) - unique[0]) > 1e-7:
                            self._constraint_set_axis({"kind": kind, "id": rid}, axis, unique[0])
                            any_change = True
                if not any_change:
                    break

            # Końcowa, świeża macierz propozycji służy wyłącznie do wykrycia konfliktów.
            final_proposals = {}
            for rel in active:
                src = rel.get("source", {}); tgt = rel.get("target", {})
                spos = self._constraint_ref_position(src, params); tpos = self._constraint_ref_position(tgt, params)
                if spos is None or tpos is None or tgt.get("kind") not in ("hole", "text"):
                    continue
                for axis, value in self._constraint_relation_axes(rel, spos, tpos).items():
                    final_proposals.setdefault((str(tgt.get("kind")), str(tgt.get("id")), axis), []).append((float(value), str(rel.get("name") or rel.get("id") or "relacja")))
            conflicts = []
            for (kind, rid, axis), vals in final_proposals.items():
                unique = []
                for val, name in vals:
                    if not any(abs(val - u[0]) <= 1e-5 for u in unique):
                        unique.append((val, name))
                if len(unique) > 1:
                    conflicts.append(f"Konflikt {kind}:{rid} oś {axis.upper()}: " + ", ".join(f"{name}={val:.3f}" for val, name in unique))

            changed = 0
            for key, oldpos in before.items():
                cur = self._constraint_ref_position({"kind": key[0], "id": key[1]}, params)
                if cur is not None:
                    changed += sum(1 for axis in ("x", "y", "z") if abs(cur.get(axis, 0.0) - oldpos.get(axis, 0.0)) > 1e-7)
            self._constraint_last_conflicts = issues + conflicts
            if record_undo and changed:
                self.write_log(f"Więzy: przeliczono {changed} osi elementów.")
            if refresh:
                self.refresh_holes_tree(); self.refresh_texts_tree(); self.draw_preview()
            return {"changed": changed, "conflicts": issues + conflicts}
        finally:
            self._constraint_solver_active = False

    def show_project_constraints_center(self):
        if self._project_edit_is_locked():
            messagebox.showwarning("Projekt zablokowany","Odblokuj projekt, aby edytować więzy.",parent=self); return
        if not self.prepare_pending_editors_for_mutation("otwarcie Centrum więzów", parent=self): return
        self._constraint_ensure_element_ids()
        win=tk.Toplevel(self); win.title(f"Inteligentne więzy i relacje — {self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')}"); win.transient(self)
        self.setup_child_window_geometry(win,"project_constraints_center","1180x760",min_size=(1000,650))
        head=self.blue_label_frame(win,text="Więzy geometryczne i relacje nadrzędny–podrzędny",padding=8); head.pack(fill="x",padx=10,pady=(10,6))
        status=tk.StringVar(value="Relacje automatycznie przeliczają zależne elementy przy zmianie podglądu, zapisie i eksporcie.")
        ttk.Label(head,textvariable=status,font=("Segoe UI",10,"bold")).pack(anchor="w")
        body=ttk.Panedwindow(win,orient="horizontal"); body.pack(fill="both",expand=True,padx=10,pady=(0,8))
        left=ttk.Frame(body,padding=6); right=ttk.Frame(body,padding=6); body.add(left,weight=3); body.add(right,weight=2)
        cols=("on","name","mode","source","target","offset","state")
        tree=ttk.Treeview(left,columns=cols,show="headings",selectmode="browse")
        labels={"on":"ON","name":"Nazwa","mode":"Tryb","source":"Źródło","target":"Cel","offset":"Offset X/Y/Z","state":"Stan"}
        widths={"on":42,"name":170,"mode":120,"source":180,"target":180,"offset":120,"state":160}
        for c in cols: tree.heading(c,text=labels[c]); tree.column(c,width=widths[c],anchor="w",stretch=c in ("name","source","target","state"))
        y=ttk.Scrollbar(left,orient="vertical",command=tree.yview); tree.configure(yscrollcommand=y.set); tree.pack(side="left",fill="both",expand=True); y.pack(side="right",fill="y")
        refs=self._constraint_available_refs(); display_to_ref={label:ref for ref,label in refs}; ref_labels=list(display_to_ref)
        form=self.blue_label_frame(right,text="Relacja",padding=8); form.pack(fill="x")
        name_v=tk.StringVar(value="Nowa relacja"); mode_v=tk.StringVar(value="follow_offset"); src_v=tk.StringVar(value=ref_labels[0] if ref_labels else ""); tgt_v=tk.StringVar(value=ref_labels[-1] if ref_labels else "")
        ox=tk.StringVar(value="0"); oy=tk.StringVar(value="0"); oz=tk.StringVar(value="0"); enabled_v=tk.BooleanVar(value=True)
        def row(label,widget,r): ttk.Label(form,text=label).grid(row=r,column=0,sticky="w",pady=3); widget.grid(row=r,column=1,sticky="ew",pady=3)
        row("Nazwa",ttk.Entry(form,textvariable=name_v),0)
        row("Tryb",ttk.Combobox(form,textvariable=mode_v,state="readonly",values=["follow_offset","align_x","align_y","align_z","center_xy","same_z","mirror_x","mirror_y"]),1)
        row("Źródło / nadrzędny",ttk.Combobox(form,textvariable=src_v,state="readonly",values=ref_labels),2)
        row("Cel / podrzędny",ttk.Combobox(form,textvariable=tgt_v,state="readonly",values=ref_labels),3)
        off=ttk.Frame(form)
        for i,(lab,var) in enumerate((("X",ox),("Y",oy),("Z",oz))): ttk.Label(off,text=lab).grid(row=0,column=i*2); ttk.Entry(off,textvariable=var,width=8).grid(row=0,column=i*2+1,padx=(2,8))
        row("Offset [mm]",off,4); ttk.Checkbutton(form,text="Relacja aktywna",variable=enabled_v).grid(row=5,column=1,sticky="w",pady=4); form.columnconfigure(1,weight=1)
        info=self.blue_label_frame(right,text="Znaczenie trybów",padding=8); info.pack(fill="x",pady=(8,0))
        ttk.Label(info,justify="left",wraplength=390,text="follow_offset — cel podąża za źródłem z DX/DY/DZ\nalign_x/y/z — wspólna wskazana oś\ncenter_xy — wspólny środek X/Y\nsame_z — wspólna wysokość\nmirror_x/y — odbicie celu względem osi przechodzącej przez źródło").pack(anchor="w")
        selected_id=[None]
        def refresh():
            tree.delete(*tree.get_children())
            for rel in self.project_constraints:
                if not isinstance(rel,dict): continue
                rid=str(rel.get("id","")); o=rel.get("offset",{}) if isinstance(rel.get("offset"),dict) else {}
                state="OK"
                if self._constraint_ref_position(rel.get("source",{})) is None or self._constraint_ref_position(rel.get("target",{})) is None: state="BRAK ELEMENTU"
                tree.insert("","end",iid=rid,values=("TAK" if rel.get("enabled",True) else "NIE",rel.get("name",""),rel.get("mode",""),self._constraint_ref_label(rel.get("source",{})),self._constraint_ref_label(rel.get("target",{})),f"{float(o.get('x',0)):.2f}/{float(o.get('y',0)):.2f}/{float(o.get('z',0)):.2f}",state))
            status.set(f"Relacje: {len(self.project_constraints)} | aktywne: {sum(1 for r in self.project_constraints if isinstance(r,dict) and r.get('enabled',True))} | konflikty: {len(getattr(self,'_constraint_last_conflicts',[]) or [])}")
        def load_sel(event=None):
            sel=tree.selection()
            if not sel: return
            selected_id[0]=sel[0]; rel=next((r for r in self.project_constraints if str(r.get("id"))==sel[0]),None)
            if not rel:return
            name_v.set(rel.get("name","")); mode_v.set(rel.get("mode","follow_offset")); enabled_v.set(bool(rel.get("enabled",True)))
            src_v.set(self._constraint_ref_label(rel.get("source",{}))); tgt_v.set(self._constraint_ref_label(rel.get("target",{})))
            o=rel.get("offset",{}) if isinstance(rel.get("offset"),dict) else {}; ox.set(str(o.get("x",0))); oy.set(str(o.get("y",0))); oz.set(str(o.get("z",0)))
        tree.bind("<<TreeviewSelect>>",load_sel)
        def parsef(v):
            try:return float(str(v).replace(",","."))
            except:raise ValueError("Offset musi być liczbą.")
        def save_rel():
            try:
                src=copy.deepcopy(display_to_ref.get(src_v.get())); tgt=copy.deepcopy(display_to_ref.get(tgt_v.get()))
                if not src or not tgt: raise ValueError("Wybierz źródło i cel.")
                if tgt.get("kind") == "anchor": raise ValueError("Kotwica może być źródłem, ale nie celem relacji.")
                if src==tgt: raise ValueError("Źródło i cel nie mogą być tym samym elementem.")
                rel={"id":selected_id[0] or f"R_{uuid.uuid4().hex[:10]}","name":name_v.get().strip() or "Relacja","mode":mode_v.get(),"source":src,"target":tgt,"offset":{"x":parsef(ox.get()),"y":parsef(oy.get()),"z":parsef(oz.get())},"enabled":bool(enabled_v.get())}
                if mode_v.get() in ("mirror_x", "mirror_y"):
                    _target_pos = self._constraint_ref_position(tgt) or {"x":0.0,"y":0.0,"z":0.0}
                    rel["mirror_reference"] = dict(_target_pos)
                self.push_undo_state("Więzy geometryczne")
                old=next((i for i,r in enumerate(self.project_constraints) if str(r.get("id"))==str(rel["id"])),None)
                if old is None:self.project_constraints.append(rel)
                else:self.project_constraints[old]=rel
                selected_id[0]=rel["id"]; self.solve_project_constraints(refresh=True); refresh(); tree.selection_set(rel["id"])
            except Exception as exc: messagebox.showerror("Więzy",str(exc),parent=win)
        def new_rel(): selected_id[0]=None; name_v.set("Nowa relacja"); mode_v.set("follow_offset"); ox.set("0");oy.set("0");oz.set("0");enabled_v.set(True); tree.selection_remove(tree.selection())
        def delete_rel():
            if not selected_id[0]:return
            if not messagebox.askyesno("Usuń relację","Usunąć wybraną relację? Element pozostanie w aktualnym miejscu.",parent=win):return
            self.push_undo_state("Usuń więz"); self.project_constraints=[r for r in self.project_constraints if str(r.get("id"))!=str(selected_id[0])]; selected_id[0]=None; refresh(); self.draw_preview()
        def toggle_rel():
            if not selected_id[0]:return
            rel=next((r for r in self.project_constraints if str(r.get("id"))==str(selected_id[0])),None)
            if rel: self.push_undo_state("Włącz/wyłącz więz"); rel["enabled"]=not bool(rel.get("enabled",True)); self.solve_project_constraints(refresh=True); refresh()
        def run_solver():
            self.push_undo_state("Przelicz więzy"); res=self.solve_project_constraints(refresh=True,record_undo=True,parent=win); refresh()
            if res["conflicts"]: messagebox.showwarning("Konflikty więzów","\n".join("• "+x for x in res["conflicts"][:20]),parent=win)
            else: messagebox.showinfo("Więzy",f"Przeliczono relacje. Zaktualizowane osie: {res['changed']}.",parent=win)
        btn=ttk.Frame(right);btn.pack(fill="x",pady=8)
        for text,cmd in (("Nowa",new_rel),("Zapisz relację",save_rel),("Włącz / wyłącz",toggle_rel),("Usuń / odłącz",delete_rel),("Przelicz wszystko",run_solver)):
            ttk.Button(btn,text=text,command=cmd).pack(fill="x",pady=2)
        ttk.Button(right,text="Zamknij",command=lambda:(self.save_child_window_geometry(win,"project_constraints_center"),win.destroy())).pack(side="bottom",fill="x")
        win.protocol("WM_DELETE_WINDOW",lambda:(self.save_child_window_geometry(win,"project_constraints_center"),win.destroy()))
        refresh()

    def show_smart_group_edit_center(self):
        """MEGA: zbiorcza edycja wielu otworów i napisów z podglądem zmian."""
        if self._project_edit_is_locked():
            messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt, aby użyć Centrum edycji grupowej.", parent=self)
            return
        if not self.prepare_pending_editors_for_mutation("otwarcie Centrum edycji grupowej", parent=self):
            return
        refs = self._smart_edit_collect_selection()
        if not refs:
            messagebox.showinfo(
                "Centrum edycji grupowej",
                "Zaznacz co najmniej jeden otwór lub napis w tabeli albo na podglądzie.\n\n"
                "Ctrl/Shift+LPM lub tryb Grupa pozwala zaznaczyć wiele elementów.",
                parent=self,
            )
            return

        win = tk.Toplevel(self)
        win.title(f"Centrum edycji grupowej — {self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')}")
        win.transient(self)
        self.setup_child_window_geometry(win, "smart_group_edit_center", "1120x760", min_size=(980, 650))

        header = self.blue_label_frame(win, text="Inteligentna edycja zaznaczenia", padding=8)
        header.pack(fill="x", padx=10, pady=(10, 6))
        hole_count = sum(1 for r in refs if r["kind"] == "hole")
        text_count = sum(1 for r in refs if r["kind"] == "text")
        summary_var = tk.StringVar(value=f"Zaznaczenie: {len(refs)} elementów | otwory: {hole_count} | napisy: {text_count}")
        ttk.Label(header, textvariable=summary_var, font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Label(header, text="Wszystkie zatwierdzone zmiany tworzą jeden krok Cofnij.", foreground="#555555").pack(side="right")

        main = ttk.Frame(win)
        main.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        nb = ttk.Notebook(main)
        nb.pack(fill="both", expand=True)

        tab_matrix = ttk.Frame(nb, padding=8)
        tab_transform = ttk.Frame(nb, padding=8)
        tab_props = ttk.Frame(nb, padding=8)
        nb.add(tab_matrix, text="Zaznaczenie / macierz")
        nb.add(tab_transform, text="Pozycja i nazwy")
        nb.add(tab_props, text="Kopiowanie właściwości")

        # Macierz zaznaczonych elementów.
        columns = ("lp", "kind", "name", "wall", "x", "y", "z", "shape", "size", "state")
        tree = ttk.Treeview(tab_matrix, columns=columns, show="headings", selectmode="browse")
        headings = {
            "lp":"Lp.", "kind":"Rodzaj", "name":"Nazwa / tekst", "wall":"Powierzchnia",
            "x":"X", "y":"Y", "z":"Z", "shape":"Typ", "size":"Wymiar / styl", "state":"Stan"
        }
        widths = {"lp":45,"kind":75,"name":210,"wall":110,"x":70,"y":70,"z":70,"shape":115,"size":170,"state":100}
        for c in columns:
            tree.heading(c, text=headings[c]); tree.column(c, width=widths[c], anchor="w", stretch=(c in ("name","size")))
        ysb=ttk.Scrollbar(tab_matrix, orient="vertical", command=tree.yview); xsb=ttk.Scrollbar(tab_matrix, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        tree.grid(row=0,column=0,sticky="nsew"); ysb.grid(row=0,column=1,sticky="ns"); xsb.grid(row=1,column=0,sticky="ew")
        tab_matrix.rowconfigure(0,weight=1); tab_matrix.columnconfigure(0,weight=1)

        def fmt(v):
            try: return f"{float(v):g}"
            except Exception: return str(v if v is not None else "")

        def reload_matrix():
            tree.delete(*tree.get_children())
            for pos, ref in enumerate(refs, 1):
                item = self._smart_edit_get_item(ref) or {}
                if ref["kind"] == "hole":
                    shape = str(item.get("type", ""))
                    size = f"{fmt(item.get('w',0))} × {fmt(item.get('h',0))} | gł. {fmt(item.get('feature_depth',1))}"
                    name = str(item.get("name", "otwór"))
                else:
                    shape = self.text_code_to_mode(item.get("mode", "raised"))
                    size = f"{fmt(item.get('size',0))} mm | {item.get('font','')} | {fmt(item.get('rotate',0))}°"
                    name = str(item.get("text", ""))
                state = ("ukryty" if not item.get("enabled", True) else "widoczny") + (", blokada" if item.get("locked", False) else "")
                tree.insert("", "end", iid=str(pos-1), values=(pos, "Otwór" if ref["kind"]=="hole" else "Napis", name, item.get("wall",""), fmt(item.get("x",0)), fmt(item.get("y",0)), fmt(item.get("z",0)), shape, size, state))
        reload_matrix()

        # Transformacje i nazwy.
        move_box = self.blue_label_frame(tab_transform, text="Przesunięcie względne", padding=8)
        move_box.pack(fill="x", pady=(0,8))
        dx_var=tk.StringVar(value="0"); dy_var=tk.StringVar(value="0"); dz_var=tk.StringVar(value="0")
        for label,var in (("DX [mm]",dx_var),("DY [mm]",dy_var),("DZ [mm]",dz_var)):
            f=ttk.Frame(move_box); f.pack(side="left", padx=(0,14)); ttk.Label(f,text=label).pack(anchor="w"); ttk.Entry(f,textvariable=var,width=12).pack()
        snap_var=tk.BooleanVar(value=False)
        ttk.Checkbutton(move_box,text="Zaokrąglij pozycje do aktywnego kroku Snap",variable=snap_var).pack(side="left",padx=12,pady=(16,0))

        scale_box = self.blue_label_frame(tab_transform, text="Skalowanie rozmieszczenia względem środka zaznaczenia", padding=8)
        scale_box.pack(fill="x", pady=(0,8))
        sx_var=tk.StringVar(value="1.0"); sy_var=tk.StringVar(value="1.0"); sz_var=tk.StringVar(value="1.0")
        for label,var in (("Skala X",sx_var),("Skala Y",sy_var),("Skala Z",sz_var)):
            f=ttk.Frame(scale_box); f.pack(side="left", padx=(0,14)); ttk.Label(f,text=label).pack(anchor="w"); ttk.Entry(f,textvariable=var,width=12).pack()
        ttk.Label(scale_box,text="1.0 = bez zmiany; 0.5 = ciaśniej; 2.0 = dwa razy większy rozstaw.",foreground="#555555").pack(side="left",padx=12,pady=(16,0))

        name_box = self.blue_label_frame(tab_transform, text="Nazwy i stan", padding=8)
        name_box.pack(fill="x", pady=(0,8))
        prefix_var=tk.StringVar(); suffix_var=tk.StringVar()
        ttk.Label(name_box,text="Prefix").grid(row=0,column=0,sticky="w"); ttk.Entry(name_box,textvariable=prefix_var,width=22).grid(row=1,column=0,padx=(0,10),sticky="w")
        ttk.Label(name_box,text="Suffix").grid(row=0,column=1,sticky="w"); ttk.Entry(name_box,textvariable=suffix_var,width=22).grid(row=1,column=1,padx=(0,16),sticky="w")
        visibility_var=tk.StringVar(value="bez zmian"); lock_var=tk.StringVar(value="bez zmian")
        ttk.Label(name_box,text="Widoczność").grid(row=0,column=2,sticky="w"); ttk.Combobox(name_box,textvariable=visibility_var,values=["bez zmian","pokaż","ukryj"],state="readonly",width=14).grid(row=1,column=2,padx=(0,10))
        ttk.Label(name_box,text="Blokada elementów").grid(row=0,column=3,sticky="w"); ttk.Combobox(name_box,textvariable=lock_var,values=["bez zmian","zablokuj","odblokuj"],state="readonly",width=14).grid(row=1,column=3)

        align_box = self.blue_label_frame(tab_transform, text="Wyrównanie i rozmieszczenie", padding=8)
        align_box.pack(fill="x")
        align_axis=tk.StringVar(value="X"); align_mode=tk.StringVar(value="środek")
        ttk.Label(align_box,text="Oś").pack(side="left"); ttk.Combobox(align_box,textvariable=align_axis,values=["X","Y","Z"],state="readonly",width=6).pack(side="left",padx=(5,14))
        ttk.Label(align_box,text="Wyrównaj do").pack(side="left"); ttk.Combobox(align_box,textvariable=align_mode,values=["minimum","środek","maksimum"],state="readonly",width=12).pack(side="left",padx=(5,14))
        align_requested=tk.BooleanVar(value=False); distribute_requested=tk.BooleanVar(value=False)
        ttk.Checkbutton(align_box,text="Wykonaj wyrównanie",variable=align_requested).pack(side="left",padx=6)
        ttk.Checkbutton(align_box,text="Rozmieść równomiernie na tej osi",variable=distribute_requested).pack(side="left",padx=6)

        # Kopiowanie właściwości.
        source_label=tk.StringVar(value="Źródło: pierwszy element danego rodzaju w zaznaczeniu")
        ttk.Label(tab_props,textvariable=source_label,font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(0,8))
        hole_box=self.blue_label_frame(tab_props,text="Otwory — kopiuj z pierwszego zaznaczonego otworu",padding=8); hole_box.pack(fill="x",pady=(0,8))
        hole_flags={k:tk.BooleanVar(value=False) for k in ("geometry","feature","surface","position")}
        for key,text in (("geometry","Typ, W/H i promień"),("feature","Tryb oraz głębokość"),("surface","Powierzchnia i strona panelu"),("position","Pozycja X/Y/Z")):
            ttk.Checkbutton(hole_box,text=text,variable=hole_flags[key]).pack(side="left",padx=(0,16))
        text_box=self.blue_label_frame(tab_props,text="Napisy — kopiuj z pierwszego zaznaczonego napisu",padding=8); text_box.pack(fill="x",pady=(0,8))
        text_flags={k:tk.BooleanVar(value=False) for k in ("style","surface","position","content")}
        for key,text in (("style","Rozmiar, głębokość, font, tryb, wyrównanie i obrót"),("surface","Powierzchnia"),("position","Pozycja X/Y/Z"),("content","Treść napisu")):
            ttk.Checkbutton(text_box,text=text,variable=text_flags[key]).pack(side="left",padx=(0,16))
        ttk.Label(tab_props,text="Kopiowanie nigdy nie usuwa metadanych grupy, roli presetu ani indywidualnej widoczności/blokady, chyba że ustawisz je osobno w zakładce Pozycja i nazwy.",wraplength=900,foreground="#555555").pack(anchor="w",pady=8)

        preview_box=self.blue_label_frame(win,text="Podgląd planowanych zmian",padding=6)
        preview_box.pack(fill="x",padx=10,pady=(0,6))
        preview_text=tk.Text(preview_box,height=6,wrap="word",font=("Consolas",9))
        preview_text.pack(fill="x")

        def parse_num(var,label,default):
            txt=str(var.get()).strip().replace(",", ".")
            if not txt: return default
            try: return float(txt)
            except Exception: raise ValueError(f"{label}: wpisz poprawną liczbę.")

        def build_plan():
            dx=parse_num(dx_var,"DX",0); dy=parse_num(dy_var,"DY",0); dz=parse_num(dz_var,"DZ",0)
            sx=parse_num(sx_var,"Skala X",1); sy=parse_num(sy_var,"Skala Y",1); sz=parse_num(sz_var,"Skala Z",1)
            if sx < 0 or sy < 0 or sz < 0: raise ValueError("Skala rozmieszczenia nie może być ujemna.")
            plan=[]
            if any(abs(v)>1e-12 for v in (dx,dy,dz)): plan.append(f"Przesunięcie wszystkich: DX={dx:g}, DY={dy:g}, DZ={dz:g} mm")
            if any(abs(v-1)>1e-12 for v in (sx,sy,sz)): plan.append(f"Skalowanie rozmieszczenia: X={sx:g}, Y={sy:g}, Z={sz:g}")
            if prefix_var.get() or suffix_var.get(): plan.append(f"Nazwy/treści: prefix='{prefix_var.get()}', suffix='{suffix_var.get()}'")
            if visibility_var.get()!="bez zmian": plan.append(f"Widoczność: {visibility_var.get()}")
            if lock_var.get()!="bez zmian": plan.append(f"Blokada: {lock_var.get()}")
            if align_requested.get(): plan.append(f"Wyrównanie {align_axis.get()} → {align_mode.get()}")
            if distribute_requested.get(): plan.append(f"Równomierne rozmieszczenie na osi {align_axis.get()}")
            if hole_count:
                chosen=[k for k,v in hole_flags.items() if v.get()]
                if chosen: plan.append("Otwory — kopiowanie: "+", ".join(chosen))
            if text_count:
                chosen=[k for k,v in text_flags.items() if v.get()]
                if chosen: plan.append("Napisy — kopiowanie: "+", ".join(chosen))
            return plan,(dx,dy,dz,sx,sy,sz)

        def refresh_plan():
            try:
                plan,_=build_plan()
                preview_text.configure(state="normal"); preview_text.delete("1.0","end")
                preview_text.insert("end", "Brak zmian do wykonania." if not plan else "\n".join(f"• {x}" for x in plan))
                preview_text.configure(state="disabled")
            except Exception as exc:
                preview_text.configure(state="normal"); preview_text.delete("1.0","end"); preview_text.insert("end",f"BŁĄD: {exc}"); preview_text.configure(state="disabled")
        for var in [dx_var,dy_var,dz_var,sx_var,sy_var,sz_var,prefix_var,suffix_var,visibility_var,lock_var,align_axis,align_mode,align_requested,distribute_requested,*hole_flags.values(),*text_flags.values(),snap_var]:
            try: var.trace_add("write",lambda *_:refresh_plan())
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        refresh_plan()

        def apply_changes():
            try:
                plan,nums=build_plan(); dx,dy,dz,sx,sy,sz=nums
                if not plan:
                    messagebox.showinfo("Centrum edycji grupowej","Nie wybrano żadnej zmiany.",parent=win); return
                if not messagebox.askyesno("Zastosować zmiany?", "Zmodyfikowane zostaną elementy: %d.\n\n%s\n\nCałość będzie jednym krokiem Cofnij." % (len(refs), "\n".join("• "+x for x in plan)), parent=win): return
                self.push_undo_state("Centrum edycji grupowej")
                items=[self._smart_edit_get_item(r) for r in refs]
                coords={axis:[float(i.get(axis,0) or 0) for i in items] for axis in ("x","y","z")}
                centers={axis:(sum(vals)/len(vals) if vals else 0.0) for axis,vals in coords.items()}
                hole_source=next((dict(self._smart_edit_get_item(r)) for r in refs if r["kind"]=="hole"),None)
                text_source=next((dict(self._smart_edit_get_item(r)) for r in refs if r["kind"]=="text"),None)

                # Najpierw transformacje i kopiowanie.
                for ref in refs:
                    item=dict(self._smart_edit_get_item(ref) or {})
                    for axis,delta,scale in (("x",dx,sx),("y",dy,sy),("z",dz,sz)):
                        base=float(item.get(axis,0) or 0)
                        value=centers[axis]+(base-centers[axis])*scale+delta
                        if snap_var.get(): value=self.snap_preview_value(value)
                        item[axis]=value
                    if prefix_var.get() or suffix_var.get():
                        key="name" if ref["kind"]=="hole" else "text"
                        item[key]=prefix_var.get()+str(item.get(key,""))+suffix_var.get()
                    if visibility_var.get()!="bez zmian": item["enabled"]=(visibility_var.get()=="pokaż")
                    if lock_var.get()!="bez zmian": item["locked"]=(lock_var.get()=="zablokuj")
                    if ref["kind"]=="hole" and hole_source:
                        if hole_flags["geometry"].get():
                            for k in ("type","w","h","radius"): item[k]=hole_source.get(k,item.get(k))
                        if hole_flags["feature"].get():
                            for k in ("feature_mode","feature_depth"): item[k]=hole_source.get(k,item.get(k))
                        if hole_flags["surface"].get():
                            for k in ("wall","panel_feature_side"): item[k]=hole_source.get(k,item.get(k))
                        if hole_flags["position"].get():
                            for k in ("x","y","z"): item[k]=hole_source.get(k,item.get(k))
                        item=self.clamp_hole_position(item)
                        self.holes[ref["index"]]=item
                    elif ref["kind"]=="text" and text_source:
                        if text_flags["style"].get():
                            for k in ("size","depth","font","mode","align","rotate"): item[k]=text_source.get(k,item.get(k))
                        if text_flags["surface"].get(): item["wall"]=text_source.get("wall",item.get("wall"))
                        if text_flags["position"].get():
                            for k in ("x","y","z"): item[k]=text_source.get(k,item.get(k))
                        if text_flags["content"].get(): item["text"]=text_source.get("text",item.get("text"))
                        self.text_items[ref["index"]]=item

                # Wyrównanie / rozmieszczenie wykonywane po kopiowaniu i transformacjach.
                axis=align_axis.get().lower()
                current=[self._smart_edit_get_item(r) for r in refs]
                vals=[float(i.get(axis,0) or 0) for i in current]
                if align_requested.get() and vals:
                    if align_mode.get()=="minimum": target=min(vals)
                    elif align_mode.get()=="maksimum": target=max(vals)
                    else: target=(min(vals)+max(vals))/2.0
                    for ref in refs:
                        item=dict(self._smart_edit_get_item(ref)); item[axis]=target
                        if ref["kind"]=="hole": self.holes[ref["index"]]=self.clamp_hole_position(item)
                        else: self.text_items[ref["index"]]=item
                if distribute_requested.get() and len(refs)>=3:
                    ordered=sorted(refs,key=lambda r:float((self._smart_edit_get_item(r) or {}).get(axis,0) or 0))
                    lo=float((self._smart_edit_get_item(ordered[0]) or {}).get(axis,0) or 0); hi=float((self._smart_edit_get_item(ordered[-1]) or {}).get(axis,0) or 0)
                    step=(hi-lo)/(len(ordered)-1)
                    for pos,ref in enumerate(ordered):
                        item=dict(self._smart_edit_get_item(ref)); item[axis]=lo+step*pos
                        if ref["kind"]=="hole": self.holes[ref["index"]]=self.clamp_hole_position(item)
                        else: self.text_items[ref["index"]]=item

                self._smart_edit_refresh_after_apply(refs)
                reload_matrix(); refresh_plan()
                self.write_log(f"Centrum edycji grupowej: zmieniono {len(refs)} elementów jako jeden krok historii.")
                self.warn_operation_can_be_undone("edycja grupowa", f"elementów: {len(refs)}")
                messagebox.showinfo("Centrum edycji grupowej",f"Zastosowano zmiany do {len(refs)} elementów.",parent=win)
            except Exception as exc:
                self.log_exception("show_smart_group_edit_center.apply",exc)
                messagebox.showerror("Błąd edycji grupowej",str(exc),parent=win)

        buttons=ttk.Frame(win); buttons.pack(fill="x",padx=10,pady=(0,10))
        ttk.Button(buttons,text="Zastosuj jako jeden krok",command=apply_changes).pack(side="left")
        ttk.Button(buttons,text="Odśwież macierz",command=reload_matrix).pack(side="left",padx=6)
        ttk.Button(buttons,text="Zamknij",command=lambda:(self.save_child_window_geometry(win,"smart_group_edit_center"),win.destroy())).pack(side="right")
        win.protocol("WM_DELETE_WINDOW",lambda:(self.save_child_window_geometry(win,"smart_group_edit_center"),win.destroy()))
