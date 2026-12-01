# -*- coding: utf-8 -*-
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import copy
import hashlib
import importlib
import json
import math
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
    parse_float,
    positive_number,
) = app_symbols(
    __name__,
    "APP_VERSION_LABEL",
    "parse_float",
    "positive_number",
)

class HolePresetOperationsMixin:
    """W1640 — wydzielony fragment edytora powierzchniowego."""

    def _activate_hole_keyboard_target(self, indices):
        """W1735B: zachowuje aktywne zaznaczenie i sterowanie strzałkami.

        Funkcja jest wspólnym domknięciem operacji tworzących lub modyfikujących
        otwory. Dzięki temu Duplikuj, Lustro, Seria i przesunięcia nie wymagają
        dodatkowego kliknięcia ani rozpoczęcia drag przed użyciem strzałek.
        """
        try:
            valid = [int(i) for i in (indices or []) if 0 <= int(i) < len(self.holes)]
        except Exception:
            valid = []
        if not valid:
            return None

        # Z126: helper jest używany po odbudowie listy. Jeżeli filtr ukrył
        # część celu, aktywujemy tylko istniejące IID. Gdy nie został żaden
        # widoczny wiersz, stan active-hole ma pozostać wyczyszczony.
        try:
            tree = getattr(self, "holes_tree", None)
            if tree is not None and hasattr(tree, "exists"):
                visible = [i for i in valid if tree.exists(str(i))]
                if not visible:
                    try:
                        self._clear_active_hole_selection_state()
                    except Exception:
                        self.editing_hole_index = None
                        self._active_hole_identity = None
                    return None
                valid = visible
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        index = valid[-1]
        self.editing_hole_index = index
        # Z125: każda programowa aktywacja otworu przejmuje stabilną
        # tożsamość Z123/Z124 zanim jakikolwiek późniejszy refresh listy
        # spróbuje odtworzyć poprzedni cel.
        try:
            self._remember_active_hole_identity(index)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.preview_selected_element = {"kind": "hole", "data": {"index": index}}
        self._preview_arrow_capture_active = True
        self._preview_arrow_capture_selection = {"kind": "hole", "data": {"index": index}}
        try:
            self.holes_tree.selection_set([str(i) for i in valid])
            self.holes_tree.focus(str(index))
            self.holes_tree.see(str(index))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.set_hole_fields(self.holes[index])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.after_idle(self.preview_canvas.focus_set)
        except Exception:
            try:
                self.preview_canvas.focus_set()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return index

    def open_hole_preset_import_export_menu(self):
        """W1745E: menu wejścia do pełnego menedżera i zgodności legacy."""
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Menedżer biblioteki presetów...", command=self.open_preset_editor)
        menu.add_separator()
        menu.add_command(label="Import starszego JSON USER", command=self.import_custom_hole_presets)
        menu.add_command(label="Eksport starszego JSON USER", command=self.export_custom_hole_presets)
        menu.add_separator()
        menu.add_command(label="Otwórz katalog pluginów USER", command=self.open_user_preset_plugin_folder)
        menu.add_command(label="Przeładuj pluginy bez restartu", command=self.reload_user_preset_plugins)
        menu.add_command(label="Presety odrzucone / raport", command=self.show_rejected_preset_plugins)
        try:
            x = self.winfo_pointerx()
            y = self.winfo_pointery()
            menu.tk_popup(x, y)
        finally:
            try:
                menu.grab_release()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def open_radial_hole_generator(self):
        """Generator otworów rozmieszczonych na okręgu."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (open radial hole generator).")
            return
        win = tk.Toplevel(self)
        win.title("Generator otworów na okręgu")
        win.transient(self)
        win.grab_set()
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)

        vars_map = {
            "count": tk.StringVar(value="6"),
            "circle_d": tk.StringVar(value="30"),
            "hole_d": tk.StringVar(value="3.2"),
            "start_angle": tk.StringVar(value="0"),
            "name": tk.StringVar(value="Otwory na okręgu"),
            "center_enabled": tk.BooleanVar(value=False),
            "center_d": tk.StringVar(value="6"),
        }
        rows = [
            ("Liczba otworów", "count"),
            ("Średnica okręgu rozmieszczenia [mm]", "circle_d"),
            ("Średnica pojedynczego otworu [mm]", "hole_d"),
            ("Kąt początkowy [°]", "start_angle"),
            ("Nazwa grupy", "name"),
        ]
        for r, (label, key) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=r, column=0, sticky="w", padx=3, pady=3)
            ttk.Entry(body, textvariable=vars_map[key], width=18).grid(row=r, column=1, sticky="ew", padx=3, pady=3)
        ttk.Checkbutton(body, text="Dodaj otwór centralny", variable=vars_map["center_enabled"]).grid(row=5, column=0, sticky="w", padx=3, pady=3)
        ttk.Entry(body, textvariable=vars_map["center_d"], width=18).grid(row=5, column=1, sticky="ew", padx=3, pady=3)
        body.columnconfigure(1, weight=1)

        info = ttk.Label(body, text="Środek układu jest pobierany z aktualnych pól X/Y/Z. Otwory trafiają na aktywną powierzchnię.", wraplength=360, justify="left")
        info.grid(row=6, column=0, columnspan=2, sticky="ew", padx=3, pady=(6, 8))

        def generate():
            try:
                count = int(float(vars_map["count"].get()))
                if count < 2 or count > 72:
                    raise ValueError("Liczba otworów musi być w zakresie 2–72.")
                circle_d = positive_number(vars_map["circle_d"].get(), "Średnica okręgu")
                hole_d = positive_number(vars_map["hole_d"].get(), "Średnica otworu")
                start_angle = parse_float(vars_map["start_angle"].get(), "Kąt początkowy")
                center_d = positive_number(vars_map["center_d"].get(), "Średnica otworu centralnego") if vars_map["center_enabled"].get() else 0.0
                group_name = vars_map["name"].get().strip() or "Otwory na okręgu"
                wall = self.apply_hole_filter_add_target() or self.hole_wall.get() or "front"
                base_x = parse_float(self.hole_x.get() or "0", "X")
                base_y = parse_float(self.hole_y.get() or "0", "Y")
                base_z = parse_float(self.hole_z.get() or "10", "Z")
            except Exception as e:
                messagebox.showerror("Błąd generatora", str(e), parent=win)
                return

            import math
            self.push_undo_state("generator otworów na okręgu")
            gid = self.make_compound_group_id("radial")
            created = []
            radius_path = circle_d / 2.0
            for i in range(count):
                angle = math.radians(start_angle + i * 360.0 / count)
                da = radius_path * math.cos(angle)
                db = radius_path * math.sin(angle)
                x, y, z = base_x, base_y, base_z
                if wall in ["front", "back", "front_inside", "back_inside", "panel_front", "panel_back"]:
                    x += da; z += db
                elif wall in ["left", "right", "left_inside", "right_inside"]:
                    y += da; z += db
                else:
                    x += da; y += db
                item = {
                    "name": f"{group_name} {i+1}", "wall": wall, "type": "circle",
                    "feature_mode": "cut", "depth": 1.0, "feature_depth": 1.0,
                    "radius": hole_d / 2.0, "x": x, "y": y, "z": z,
                    "w": hole_d, "h": hole_d, "enabled": True,
                    "group_id": gid, "group_name": group_name, "group_role": f"radial_{i+1}",
                    "rigid_group": True,
                }
                self.holes.append(self.clamp_hole_position(item))
                created.append(len(self.holes)-1)
            if center_d > 0:
                center_item = {
                    "name": f"{group_name} — środek", "wall": wall, "type": "circle",
                    "feature_mode": "cut", "depth": 1.0, "feature_depth": 1.0,
                    "radius": center_d / 2.0, "x": base_x, "y": base_y, "z": base_z,
                    "w": center_d, "h": center_d, "enabled": True,
                    "group_id": gid, "group_name": group_name, "group_role": "radial_center",
                    "rigid_group": True,
                }
                self.holes.append(self.clamp_hole_position(center_item))
                created.append(len(self.holes)-1)
            if created:
                self.editing_hole_index = created[0]
                self._remember_active_hole_identity(created[0])
                self.preview_selected_element = {"kind": "hole", "data": {"index": created[0]}}
            self.refresh_holes_tree()
            if created:
                self._activate_hole_keyboard_target([created[0]])
            self.draw_preview(); self.schedule_preview_update()
            self.write_log(f"Dodano układ kołowy: {count} otworów, Ø okręgu {circle_d:g} mm.")
            win.destroy()

        buttons = ttk.Frame(body)
        buttons.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        buttons.columnconfigure(0, weight=1); buttons.columnconfigure(1, weight=1)
        ttk.Button(buttons, text="Dodaj do projektu", command=generate).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ttk.Button(buttons, text="Anuluj", command=win.destroy).grid(row=0, column=1, sticky="ew", padx=(3, 0))
        self.center_child_window(win, 470, 360)

    def edit_custom_preset_metadata(self, preset_name=None, parent=None):
        """FIX278W303: edycja kategorii, tagów i opisu własnego presetu USER."""
        name = str(preset_name or (self.hole_preset.get() if hasattr(self, "hole_preset") else ""))
        if not name.startswith("USER: ") or name not in self.custom_hole_presets:
            messagebox.showwarning("Preset użytkownika", "Metadane można edytować tylko dla presetów USER.", parent=parent or self)
            return False
        preset = self.custom_hole_presets[name]
        win = tk.Toplevel(parent or self); win.title("Metadane presetu USER"); win.transient(parent or self); win.grab_set()
        body = ttk.Frame(win, padding=12); body.pack(fill="both", expand=True); body.columnconfigure(1, weight=1)
        cat_var=tk.StringVar(value=str(preset.get("category","Użytkownika")))
        sub_var=tk.StringVar(value=str(preset.get("subcategory","Własne presety")))
        tags_var=tk.StringVar(value=", ".join(str(x) for x in (preset.get("tags",[]) or [])))
        walls_var=tk.StringVar(value=", ".join(str(x) for x in (preset.get("recommended_walls",[]) or [])))
        ttk.Label(body,text="Kategoria").grid(row=0,column=0,sticky="w",pady=3); ttk.Entry(body,textvariable=cat_var,width=38).grid(row=0,column=1,sticky="ew",pady=3)
        ttk.Label(body,text="Podkategoria").grid(row=1,column=0,sticky="w",pady=3); ttk.Entry(body,textvariable=sub_var).grid(row=1,column=1,sticky="ew",pady=3)
        ttk.Label(body,text="Tagi (po przecinku)").grid(row=2,column=0,sticky="w",pady=3); ttk.Entry(body,textvariable=tags_var).grid(row=2,column=1,sticky="ew",pady=3)
        ttk.Label(body,text="Powierzchnie").grid(row=3,column=0,sticky="w",pady=3); ttk.Entry(body,textvariable=walls_var).grid(row=3,column=1,sticky="ew",pady=3)
        ttk.Label(body,text="Opis").grid(row=4,column=0,sticky="nw",pady=3)
        note=tk.Text(body,height=7,width=48,wrap="word"); note.grid(row=4,column=1,sticky="nsew",pady=3); note.insert("1.0",str(preset.get("note",""))); body.rowconfigure(4,weight=1)
        result={"ok":False}
        def save_meta():
            preset["category"] = cat_var.get().strip() or "Użytkownika"
            preset["subcategory"] = sub_var.get().strip() or "Własne presety"
            preset["tags"] = [x.strip() for x in tags_var.get().split(",") if x.strip()]
            preset["recommended_walls"] = [x.strip() for x in walls_var.get().split(",") if x.strip()]
            preset["note"] = note.get("1.0","end").strip()
            preset["library_pack"] = "USER"
            try: self.save_custom_hole_presets()
            except Exception as e: messagebox.showerror("Błąd zapisu",str(e),parent=win); return
            result["ok"]=True; win.destroy(); self.refresh_hole_preset_list(keep_current=True)
        buttons=ttk.Frame(body); buttons.grid(row=5,column=0,columnspan=2,sticky="ew",pady=(8,0)); buttons.columnconfigure(0,weight=1); buttons.columnconfigure(1,weight=1)
        ttk.Button(buttons,text="Zapisz",command=save_meta).grid(row=0,column=0,sticky="ew",padx=(0,3)); ttk.Button(buttons,text="Anuluj",command=win.destroy).grid(row=0,column=1,sticky="ew",padx=(3,0))
        self.center_child_window(win,620,400); win.wait_window(); return result["ok"]

    def duplicate_preset_as_user(self, preset_name, parent=None):
        """W1745A: tworzy niezależną, edytowalną definicję USER z własnym preset_id."""
        name = str(preset_name or "")
        src = copy.deepcopy(self.get_hole_presets().get(name, {}))
        if not src:
            return None
        source_id = self.project_core.presets.definition_id(name, src)
        base = str(src.get("name", name)).replace("USER: ", "").strip() or "Kopia presetu"
        new_name = simpledialog.askstring(
            "Kopia presetu", "Nazwa własnej kopii:",
            initialvalue=f"{base} — kopia", parent=parent or self
        )
        if not new_name:
            return None
        key = f"USER: {new_name.strip()}"
        suffix = 2
        while key in self.custom_hole_presets:
            key = f"USER: {new_name.strip()} ({suffix})"
            suffix += 1

        # Kopia biblioteczna jest nową definicją, a nie drugim aliasem tej samej.
        src.pop("preset_id", None)
        src["derived_from_preset_id"] = source_id
        src["derived_from_preset_name"] = name
        src["name"] = key.replace("USER: ", "", 1)
        src["category"] = "Użytkownika"
        src["subcategory"] = "Kopie fabrycznych"
        src["library_pack"] = "USER"
        src["note"] = (str(src.get("note", "")).strip() + f"\nKopia utworzona z presetu: {name}.").strip()
        self.project_core.presets.ensure_definition_id(key, src)
        self.custom_hole_presets[key] = src
        self.project_core.presets.presets = self.get_hole_presets()
        self.project_controller.core.presets.presets = self.get_hole_presets()
        self.save_custom_hole_presets()
        self.refresh_hole_preset_list(keep_current=False)
        self.hole_preset.set(key)
        self.edit_custom_preset_metadata(key, parent=parent)
        return key

    def open_professional_preset_library(self):
        """FIX278W303 MEGA: pełnoekranowa biblioteka presetów z kategoriami i metadanymi."""
        win=tk.Toplevel(self); win.title(f"Biblioteka presetów PRO — {APP_VERSION_LABEL}"); win.geometry("1240x760"); win.minsize(960,600); win.transient(self)
        main=ttk.Frame(win,padding=8); main.pack(fill="both",expand=True); main.columnconfigure(1,weight=3); main.columnconfigure(2,weight=2); main.rowconfigure(1,weight=1)
        search_var=tk.StringVar(); source_var=tk.StringVar(value="Wszystkie"); type_var=tk.StringVar(value="Wszystkie"); selected_cat={"cat":"Wszystkie","sub":"Wszystkie"}
        top=ttk.Frame(main); top.grid(row=0,column=0,columnspan=3,sticky="ew",pady=(0,6)); top.columnconfigure(1,weight=1)
        ttk.Label(top,text="Szukaj").grid(row=0,column=0,padx=(0,5)); search=ttk.Entry(top,textvariable=search_var); search.grid(row=0,column=1,sticky="ew")
        ttk.Label(top,text="Źródło").grid(row=0,column=2,padx=(10,4)); source=ttk.Combobox(top,textvariable=source_var,values=["Wszystkie","Fabryczne","W300 PRO","Użytkownika"],state="readonly",width=14); source.grid(row=0,column=3)
        ttk.Label(top,text="Typ").grid(row=0,column=4,padx=(10,4)); typ=ttk.Combobox(top,textvariable=type_var,values=["Wszystkie","Pojedyncze","Złożone"],state="readonly",width=12); typ.grid(row=0,column=5)

        cat_frame=self.blue_label_frame(main,text="Kategorie",padding=5); cat_frame.grid(row=1,column=0,sticky="nsew",padx=(0,6)); cat_frame.rowconfigure(0,weight=1); cat_frame.columnconfigure(0,weight=1)
        cat_tree=ttk.Treeview(cat_frame,show="tree",selectmode="browse"); cat_tree.grid(row=0,column=0,sticky="nsew"); cscroll=ttk.Scrollbar(cat_frame,orient="vertical",command=cat_tree.yview); cscroll.grid(row=0,column=1,sticky="ns"); cat_tree.configure(yscrollcommand=cscroll.set)

        list_frame=self.blue_label_frame(main,text="Presety",padding=5); list_frame.grid(row=1,column=1,sticky="nsew",padx=(0,6)); list_frame.rowconfigure(0,weight=1); list_frame.columnconfigure(0,weight=1)
        cols=("fav","name","category","type","dims","count","source")
        tree=ttk.Treeview(list_frame,columns=cols,show="headings",selectmode="browse")
        heads={"fav":"★","name":"Nazwa","category":"Kategoria / podkategoria","type":"Typ","dims":"Wymiary","count":"El.","source":"Pakiet"}
        widths={"fav":36,"name":260,"category":220,"type":90,"dims":110,"count":45,"source":85}
        for c in cols: tree.heading(c,text=heads[c]); tree.column(c,width=widths[c],anchor="w",stretch=(c in ("name","category")))
        tree.grid(row=0,column=0,sticky="nsew"); tscroll=ttk.Scrollbar(list_frame,orient="vertical",command=tree.yview); tscroll.grid(row=0,column=1,sticky="ns"); tree.configure(yscrollcommand=tscroll.set)

        detail=self.blue_label_frame(main,text="Szczegóły presetu",padding=8); detail.grid(row=1,column=2,sticky="nsew"); detail.rowconfigure(1,weight=1); detail.columnconfigure(0,weight=1)
        title=ttk.Label(detail,text="Wybierz preset",font=("TkDefaultFont",11,"bold"),wraplength=330,justify="left"); title.grid(row=0,column=0,sticky="ew",pady=(0,6))
        info=tk.Text(detail,wrap="word",height=20,state="disabled"); info.grid(row=1,column=0,sticky="nsew")
        selected={"name":""}

        def all_presets(): return self.get_hole_presets()
        def source_name(name,preset):
            if name.startswith("USER: "): return "Użytkownika"
            return str(preset.get("library_pack","Fabryczne"))
        def populate_categories():
            cat_tree.delete(*cat_tree.get_children()); presets=all_presets(); counts={}; subs={}
            for n,preset in presets.items():
                c,sub=self.get_hole_preset_category(n,preset); counts[c]=counts.get(c,0)+1; subs.setdefault(c,{})[sub]=subs.setdefault(c,{}).get(sub,0)+1
            root=cat_tree.insert("","end",iid="ALL",text=f"Wszystkie ({len(presets)})",open=True)
            fav=len(self.get_hole_preset_favorites()); rec=len(self._hole_preset_ui_config().get("recent",[]) or [])
            cat_tree.insert("","end",iid="FAV",text=f"★ Ulubione ({fav})"); cat_tree.insert("","end",iid="REC",text=f"Ostatnio używane ({rec})")
            order,_=self.get_hole_preset_categories()
            for c in [x for x in order if x not in ("Wszystkie","Ulubione","Ostatnio używane")]:
                if c not in counts: continue
                ci=cat_tree.insert("","end",iid="C:"+c,text=f"{c} ({counts[c]})",open=False)
                for sub,n in sorted(subs.get(c,{}).items(),key=lambda kv:kv[0].casefold()): cat_tree.insert(ci,"end",iid="S:"+c+"|"+sub,text=f"{sub} ({n})")
            cat_tree.selection_set("ALL")
        def filtered_names():
            q=search_var.get().strip().casefold(); src=source_var.get(); tf=type_var.get(); fav=self.get_hole_preset_favorites(); recent=set(self._hole_preset_ui_config().get("recent",[]) or []); out=[]
            for n,preset in all_presets().items():
                c,sub=self.get_hole_preset_category(n,preset); ps=source_name(n,preset); pt=str(preset.get("type",""));
                if selected_cat["cat"]=="Ulubione" and n not in fav: continue
                if selected_cat["cat"]=="Ostatnio używane" and n not in recent: continue
                if selected_cat["cat"] not in ("Wszystkie","Ulubione","Ostatnio używane") and c!=selected_cat["cat"]: continue
                if selected_cat["sub"]!="Wszystkie" and sub!=selected_cat["sub"]: continue
                if src!="Wszystkie" and ps!=src: continue
                if tf=="Złożone" and pt!="compound": continue
                if tf=="Pojedyncze" and pt=="compound": continue
                hay=f"{n} {c} {sub} {preset.get('note','')} {' '.join(str(x) for x in (preset.get('tags',[]) or []))} {ps}".casefold()
                if q and q not in hay: continue
                out.append(n)
            usage=self._hole_preset_ui_config().get("usage",{}) or {}
            return sorted(out,key=lambda n:(-int(usage.get(n,0) or 0),n.casefold()))
        def populate_list(*_, keep_name=None):
            wanted = str(keep_name or selected.get("name", "") or "")
            tree.delete(*tree.get_children()); fav=self.get_hole_preset_favorites(); wanted_iid = None
            for i,n in enumerate(filtered_names()):
                p=all_presets()[n]; c,sub=self.get_hole_preset_category(n,p); pt=str(p.get("type","?")); dims=(f"{len(p.get('children',[]) or [])} elementów" if pt=="compound" else f"{p.get('w','?')} × {p.get('h','?')} mm"); cnt=len(p.get("children",[]) or []) if pt=="compound" else 1
                iid=str(i)
                tree.insert("","end",iid=iid,values=("★" if n in fav else "",n,f"{c} / {sub}",pt,dims,cnt,source_name(n,p)))
                if n == wanted: wanted_iid = iid
            title.configure(text=f"Presetów: {len(tree.get_children())}")
            if wanted_iid is not None:
                tree.selection_set(wanted_iid); tree.focus(wanted_iid); tree.see(wanted_iid); on_select()
            else:
                selected["name"]=""; set_info("Wybierz preset z listy.")
        def set_info(text): info.configure(state="normal"); info.delete("1.0","end"); info.insert("1.0",text); info.configure(state="disabled")
        def on_cat(_=None):
            sel=cat_tree.selection(); iid=sel[0] if sel else "ALL"
            if iid=="ALL": selected_cat.update(cat="Wszystkie",sub="Wszystkie")
            elif iid=="FAV": selected_cat.update(cat="Ulubione",sub="Wszystkie")
            elif iid=="REC": selected_cat.update(cat="Ostatnio używane",sub="Wszystkie")
            elif iid.startswith("C:"): selected_cat.update(cat=iid[2:],sub="Wszystkie")
            elif iid.startswith("S:"): c,sub=iid[2:].split("|",1); selected_cat.update(cat=c,sub=sub)
            populate_list()
        def on_select(_=None):
            sel=tree.selection();
            if not sel: return
            vals=tree.item(sel[0],"values"); n=str(vals[1]); selected["name"]=n; p=all_presets().get(n,{})
            title.configure(text=n); set_info(self.get_hole_preset_preview_text(n)+"\n\nŹródło: "+source_name(n,p)+"\nNazwa wewnętrzna: "+str(p.get("name",n)))
        def use_fields():
            n=selected["name"]
            if not n: return
            self.hole_preset.set(n); self.apply_hole_preset(); self.record_hole_preset_usage(n); win.lift()
        def current_tree_name():
            """Zwraca aktualny wybór bez polegania na opóźnionym callbacku."""
            sel = tree.selection()
            if sel:
                vals = tree.item(sel[0], "values")
                if len(vals) > 1:
                    return str(vals[1])
            return str(selected.get("name", "") or "")

        def add_project():
            n = current_tree_name()
            if not n:
                messagebox.showwarning("Brak presetu", "Wybierz preset z listy.", parent=win)
                return
            before = len(self.holes)
            try:
                self.add_hole_from_preset(n)
            except Exception as exc:
                self.log_exception("Biblioteka PRO — dodawanie presetu", exc)
                messagebox.showerror(
                    "Błąd dodawania presetu",
                    f"Nie udało się dodać presetu:\n{n}\n\n{exc}",
                    parent=win,
                )
                return
            after = len(self.holes)
            if after <= before:
                # add_hole_from_preset mogło zakończyć operację walidacją/dialogiem.
                self.write_log(f"Biblioteka PRO: preset nie został dodany: {n}")
                return
            selected["name"] = n
            populate_categories()
            populate_list(keep_name=n)
            self.write_log(f"Biblioteka PRO: dodano preset {n} ({after-before} elementów)")
            try:
                win.bell()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        def fav_toggle():
            n=selected["name"]
            if not n: return
            self.hole_preset.set(n); self.toggle_current_hole_preset_favorite(); populate_categories(); populate_list()
        def duplicate():
            n=selected["name"]
            if n: self.duplicate_preset_as_user(n,parent=win); populate_categories(); populate_list()
        def edit_meta():
            n=selected["name"]
            if n and self.edit_custom_preset_metadata(n,parent=win): populate_categories(); populate_list()
        def edit_definition():
            n=current_tree_name()
            if not n:
                messagebox.showwarning("Brak presetu", "Wybierz preset z listy.", parent=win)
                return
            self.open_preset_editor(n)
        buttons=ttk.Frame(detail); buttons.grid(row=2,column=0,sticky="ew",pady=(8,0)); buttons.columnconfigure(0,weight=1); buttons.columnconfigure(1,weight=1)
        ttk.Button(buttons,text="Wstaw do pól",command=use_fields).grid(row=0,column=0,sticky="ew",padx=(0,3),pady=2); ttk.Button(buttons,text="Dodaj do projektu",command=add_project).grid(row=0,column=1,sticky="ew",padx=(3,0),pady=2)
        ttk.Button(buttons,text="★ Ulubione",command=fav_toggle).grid(row=1,column=0,sticky="ew",padx=(0,3),pady=2); ttk.Button(buttons,text="Kopia USER",command=duplicate).grid(row=1,column=1,sticky="ew",padx=(3,0),pady=2)
        ttk.Button(buttons,text="Edytuj preset / bibliotekę",command=edit_definition).grid(row=2,column=0,columnspan=2,sticky="ew",pady=2)
        ttk.Button(buttons,text="Edytuj metadane USER",command=edit_meta).grid(row=3,column=0,columnspan=2,sticky="ew",pady=2)
        ttk.Button(buttons,text="Zamknij",command=win.destroy).grid(row=4,column=0,columnspan=2,sticky="ew",pady=(8,0))
        cat_tree.bind("<<TreeviewSelect>>",on_cat); tree.bind("<<TreeviewSelect>>",on_select); tree.bind("<Double-1>",lambda e:add_project()); search_var.trace_add("write",populate_list); source.bind("<<ComboboxSelected>>",populate_list); typ.bind("<<ComboboxSelected>>",populate_list)
        populate_categories(); populate_list(); self.center_child_window(win,1240,760)

    def format_hole_info(self, hole, index=None):
        """Zwraca czytelny opis otworu do panelu danych."""
        name = str(hole.get("name", "otwor"))
        wall_name = hole.get("wall", "front")
        hole_type = hole.get("type", "rect")
        radius = hole.get("radius", 0)
        x = float(hole.get("x", 0))
        y = float(hole.get("y", 0))
        z = float(hole.get("z", 0))
        w = float(hole.get("w", 0))
        h = float(hole.get("h", 0))

        prefix = f"{index + 1}. " if index is not None else ""

        if wall_name in ["front", "back"]:
            pos = f"X={x:g}   Z={z:g}"
            size = f"W={w:g}   H={h:g}"
        elif wall_name in ["left", "right"]:
            pos = f"Y={y:g}   Z={z:g}"
            size = f"W={w:g}   H={h:g}"
        elif wall_name == "lid":
            pos = f"X={x:g}   Y={y:g}"
            size = f"W={w:g}   H={h:g}"
        else:
            pos = f"X={x:g}   Y={y:g}   Z={z:g}"
            size = f"W={w:g}   H={h:g}"

        r_txt = f"   R={float(radius):g}" if hole_type == "rounded" else ""
        group_txt = ""
        if hole.get("group_id"):
            group_txt = f" | grupa: {hole.get('group_name', 'zestaw')}"
        return f"{prefix}{name} | {wall_name} | {hole_type}{r_txt}{group_txt}\n    {pos}     {size}"

    def refresh_hole_info_panel(self):
        """Odświeża prawy panel danych otworów."""
        if not hasattr(self, "holes_info_text"):
            return

        self.holes_info_text.configure(state="normal")
        self.holes_info_text.delete("1.0", "end")

        if not self.holes:
            self.holes_info_text.insert("end", "Brak dodanych otworów.\n")
            self.holes_info_text.insert("end", "\nDodaj np. USB-C, a tutaj pojawią się jego dane.")
        else:
            selected_index = self.get_selected_hole_index()
            for i, hole in enumerate(self.holes):
                if i == selected_index:
                    self.holes_info_text.insert("end", "▶ EDYTOWANY / ZAZNACZONY\n", "selected")
                    self.holes_info_text.insert("end", self.format_hole_info(hole, i) + "\n\n", "selected")
                else:
                    self.holes_info_text.insert("end", self.format_hole_info(hole, i) + "\n\n", "normal")

        self.holes_info_text.configure(state="disabled")

    def get_selected_hole_indices(self):
        """Zwraca listę indeksów otworów zaznaczonych w tabeli."""
        try:
            selected = list(self.holes_tree.selection())
            indices = sorted(int(item) for item in selected if str(item).isdigit())
            return [i for i in indices if 0 <= i < len(self.holes)]
        except Exception:
            return []

    def move_selected_hole_in_list(self, direction):
        """Przenosi jeden zaznaczony otwór wyżej/niżej w bieżącej kolejności listy."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (move selected hole in list).")
            return
        indices = self.get_selected_hole_indices()
        if len(indices) != 1:
            messagebox.showwarning("Wybierz jeden otwór", "Zaznacz dokładnie jeden otwór, który chcesz przenieść wyżej lub niżej.")
            return
        index = indices[0]
        try:
            visible_indices = [int(item_id) for item_id in self.holes_tree.get_children() if str(item_id).isdigit()]
        except Exception:
            visible_indices = list(range(len(self.holes)))
        if index not in visible_indices:
            return
        position = visible_indices.index(index)
        target_position = position + (-1 if direction < 0 else 1)
        if target_position < 0 or target_position >= len(visible_indices):
            self.write_log("Otwór jest już na skraju listy.")
            return
        target_index = visible_indices[target_position]
        if not self.prepare_pending_editors_for_mutation("zmiana kolejności otworów", parent=self):
            return
        self.push_undo_state("zmiana kolejności otworów")
        self.holes[index], self.holes[target_index] = self.holes[target_index], self.holes[index]
        new_index = target_index
        self.editing_hole_index = new_index
        self._remember_active_hole_identity(new_index)
        self.preview_selected_element = {"kind": "hole", "data": {"index": new_index}}
        self.refresh_holes_tree()
        try:
            self.holes_tree.selection_set(str(new_index))
            self.holes_tree.focus(str(new_index))
            self.holes_tree.see(str(new_index))
            self.set_hole_fields(self.holes[new_index])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        self.write_log(f"Przeniesiono otwór {'wyżej' if direction < 0 else 'niżej'} na liście.")

    def duplicate_selected_holes(self):
        """W1745A: duplikuje otwory jako niezależne egzemplarze/grupy."""
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (duplicate selected holes).")
            return
        indices = self.get_selected_hole_indices()
        if not indices:
            index = self.get_selected_hole_index()
            indices = [index] if index is not None else []

        if not indices:
            messagebox.showwarning("Brak zaznaczenia", "Zaznacz co najmniej jeden otwór w tabeli.")
            return

        if not self.prepare_pending_editors_for_mutation("duplikowanie otworów", parent=self):
            return
        self.push_undo_state("duplikowanie otworów")
        self.warn_surface_distribution("otwory", indices, self.holes, "duplikowanie otworów")

        copies = []
        for index in indices:
            original = self.holes[index]
            copy_hole = copy.deepcopy(original)
            copy_hole["name"] = f"{original.get('name', 'otwor')}_copy"

            wall = str(copy_hole.get("wall", "front") or "front").lower()
            if wall in ["front", "back", "lid", "front_inside", "back_inside", "lid_inside", "bottom", "bottom_inside", "panel_front", "panel_back"]:
                copy_hole["x"] = float(copy_hole.get("x", 0)) + 5
            elif wall in ["left", "left_inside", "right", "right_inside"]:
                copy_hole["y"] = float(copy_hole.get("y", 0)) + 5
            else:
                copy_hole["x"] = float(copy_hole.get("x", 0)) + 5
            copy_hole["locked"] = False
            copy_hole["enabled"] = True
            copies.append(copy_hole)

        # Klucz W1745A: kopia nie może dzielić group_id, _core_id ani
        # preset_instance_id z oryginałem. Elementy tej samej kopiowanej instancji
        # nadal pozostają razem jako jedna nowa instancja.
        copy_stats = self.project_core.presets.reidentify_copied_holes(copies)
        new_indices = []
        for copy_hole in copies:
            copy_hole = self.clamp_hole_position(copy_hole)
            self.holes.append(copy_hole)
            new_indices.append(len(self.holes) - 1)

        self.refresh_holes_tree()
        self._activate_hole_keyboard_target(new_indices)
        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)
        self.draw_preview()
        self.write_log(
            f"Zduplikowano otwory: {len(new_indices)}; "
            f"nowe instancje={copy_stats['instances']}, nowe grupy={copy_stats['groups']}."
        )
        self.log_batch_operation_details("duplikowanie", "otwory źródłowe", self.holes, indices, f"kopie: {len(new_indices)}")
        try:
            if new_indices:
                self.log_hole_operation_details("ostatnia kopia", self.holes[new_indices[-1]])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.warn_operation_can_be_undone("zduplikowano otwory", f"liczba kopii: {len(new_indices)}")

    def move_selected_holes(self):
        """Przesuwa zaznaczone otwory o DX/DY/DZ."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (move selected holes).")
            return
        indices = self.get_selected_hole_indices()
        if not indices:
            messagebox.showwarning("Brak zaznaczenia", "Zaznacz jeden lub więcej otworów w tabeli.")
            return

        try:
            dx = parse_float(self.move_dx.get() or "0", "DX")
            dy = parse_float(self.move_dy.get() or "0", "DY")
            dz = parse_float(self.move_dz.get() or "0", "DZ")
        except Exception as e:
            messagebox.showerror("Błąd przesunięcia", str(e))
            return

        if dx == 0 and dy == 0 and dz == 0:
            self.write_log("Przesunięcie DX/DY/DZ wynosi 0 — nic nie zmieniono.")
            return

        if not self.prepare_pending_editors_for_mutation("przesuwanie otworów", parent=self):
            return
        self.push_undo_state("przesunięcie otworów DX/DY/DZ")
        self.warn_surface_distribution("otwory", indices, self.holes, "przesunięcie otworów")
        for index in indices:
            hole = self.holes[index]
            hole["x"] = float(hole.get("x", 0)) + dx
            hole["y"] = float(hole.get("y", 0)) + dy
            hole["z"] = float(hole.get("z", 0)) + dz

        self.refresh_holes_tree()
        self._activate_hole_keyboard_target(indices)

        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.draw_preview()
        self.write_log(f"Przesunięto {len(indices)} otw. o DX={dx:g}, DY={dy:g}, DZ={dz:g}")
        self.log_batch_operation_details("przesunięcie", "otwory", self.holes, indices, f"DX={dx:g}, DY={dy:g}, DZ={dz:g}")
        self.warn_operation_can_be_undone("przesunięto otwory", f"{len(indices)} szt., DX={dx:g}, DY={dy:g}, DZ={dz:g}")

    def nudge_selected_holes(self, axis="x", sign=1):
        """Szybko przesuwa zaznaczone otwory o zadany krok w jednej osi."""
        try:
            step = parse_float(self.hole_nudge_step.get() or "0", "Krok")
        except Exception as e:
            messagebox.showerror("Błąd kroku", str(e))
            return

        step = abs(float(step)) * (1 if sign >= 0 else -1)
        if step == 0:
            self.write_log("Krok przesunięcia wynosi 0 — nic nie zmieniono.")
            return

        values = {"x": 0.0, "y": 0.0, "z": 0.0}
        axis = str(axis or "x").lower()
        if axis not in values:
            return
        values[axis] = step

        try:
            self.move_dx.delete(0, "end")
            self.move_dx.insert(0, f"{values['x']:g}")
            self.move_dy.delete(0, "end")
            self.move_dy.insert(0, f"{values['y']:g}")
            self.move_dz.delete(0, "end")
            self.move_dz.insert(0, f"{values['z']:g}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        self.move_selected_holes()

    def mirror_selected_holes(self, axis="x", make_copy=False):
        """Odbija zaznaczone otwory względem osi X albo Y. Może zrobić kopię lustrzaną."""
        # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
        if self._project_edit_is_locked():
            self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (mirror selected holes).")
            return
        indices = self.get_selected_hole_indices()
        if not indices:
            messagebox.showwarning("Brak zaznaczenia", "Zaznacz jeden lub więcej otworów w tabeli.")
            return

        if not self.prepare_pending_editors_for_mutation("odbicie lustrzane otworów", parent=self):
            return
        self.push_undo_state("odbicie lustrzane otworów" if not make_copy else "kopia lustrzana otworów")
        self.warn_surface_distribution("otwory", indices, self.holes, "odbicie lustrzane otworów")
        new_indices = []
        mirrored_copies = []
        for index in indices:
            source = self.holes[index]
            # Z128: kopia lustrzana jest pełnoprawną duplikacją modelowego
            # otworu. Używamy deepcopy, aby zagnieżdżone metadane kopii nie
            # współdzieliły obiektów z oryginałem.
            hole = copy.deepcopy(source) if make_copy else source

            if axis == "x":
                hole["x"] = -float(hole.get("x", 0))
                if make_copy:
                    hole["name"] = f"{source.get('name', 'otwor')}_mirrorX"
            elif axis == "y":
                hole["y"] = -float(hole.get("y", 0))
                if make_copy:
                    hole["name"] = f"{source.get('name', 'otwor')}_mirrorY"
            else:
                return

            if make_copy:
                mirrored_copies.append(hole)
            else:
                new_indices.append(index)

        if make_copy and mirrored_copies:
            # Z128: zwykłe Duplikuj już rozdziela stabilne identyfikatory.
            # Kopia lustrzana musi stosować tę samą regułę, inaczej oryginał
            # i kopia zachowują wspólne _core_id/group_id/preset_instance_id.
            # Całą partię identyfikujemy naraz, aby kopiowane elementy jednej
            # instancji nadal tworzyły jedną, ale NOWĄ instancję/grupę.
            self.project_core.presets.reidentify_copied_holes(mirrored_copies)
            for hole in mirrored_copies:
                hole = self.clamp_hole_position(hole)
                self.holes.append(hole)
                new_indices.append(len(self.holes) - 1)

        self.refresh_holes_tree()

        self._activate_hole_keyboard_target(new_indices)

        if hasattr(self, "preview_draft_hole"):
            self.preview_draft_hole.set(0)

        self.draw_preview()

        action = "Utworzono kopię lustrzaną" if make_copy else "Odbito"
        self.write_log(f"{action} {len(indices)} otw. względem osi {axis.upper()}")
        self.log_batch_operation_details(action.lower(), "otwory", self.holes, new_indices, f"oś={axis.upper()}")
        self.warn_operation_can_be_undone(action.lower(), f"{len(indices)} otw., oś {axis.upper()}")

    def mirror_selected_holes_x(self):
        self.mirror_selected_holes(axis="x", make_copy=False)

    def mirror_selected_holes_y(self):
        self.mirror_selected_holes(axis="y", make_copy=False)

    def copy_mirror_selected_holes_x(self):
        self.mirror_selected_holes(axis="x", make_copy=True)

    def copy_mirror_selected_holes_y(self):
        self.mirror_selected_holes(axis="y", make_copy=True)

    def open_hole_series_wizard(self):
        """Kreator rzędu/serii otworów na podstawie aktualnych pól edycji."""
        win = tk.Toplevel(self)
        win.title("Kreator serii otworów")
        win.transient(self)
        self.setup_child_window_geometry(
            win,
            "hole_series_wizard",
            "460x310",
            min_size=(430, 300)
        )

        frame = self.blue_label_frame(win, text="Seria otworów", padding=8)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        values = {}

        def add_entry(row, label, key, default, width=12):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=3, pady=3)
            e = ttk.Entry(frame, width=width)
            e.grid(row=row, column=1, sticky="w", padx=3, pady=3)
            e.insert(0, str(default))
            values[key] = e
            return e

        add_entry(0, "Liczba otworów", "count", 5)
        add_entry(1, "Rozstaw", "spacing", 5.0)
        add_entry(2, "Nazwa / prefix", "prefix", self.hole_name.get().strip() or "seria", width=18)

        ttk.Label(frame, text="Kierunek").grid(row=3, column=0, sticky="w", padx=3, pady=3)
        axis_combo = ttk.Combobox(frame, values=["X", "Y", "Z"], width=10, state="readonly")
        axis_combo.grid(row=3, column=1, sticky="w", padx=3, pady=3)
        axis_combo.set("X")
        values["axis"] = axis_combo

        ttk.Label(frame, text="Tryb rozmieszczenia").grid(row=4, column=0, sticky="w", padx=3, pady=3)
        mode_combo = ttk.Combobox(frame, values=["środek", "od punktu"], width=12, state="readonly")
        mode_combo.grid(row=4, column=1, sticky="w", padx=3, pady=3)
        mode_combo.set("środek")
        values["mode"] = mode_combo

        info = (
            "Seria bazuje na aktualnych polach otworu.\n"
            "Tryb 'środek' rozstawia otwory symetrycznie względem aktualnej pozycji.\n"
            "Tryb 'od punktu' zaczyna od aktualnej pozycji i dodaje kolejne w wybranym kierunku."
        )
        ttk.Label(frame, text=info, wraplength=320, foreground="#555555").grid(row=5, column=0, columnspan=3, sticky="w", padx=3, pady=(8, 4))

        def create_series():
            try:
                base_hole = self.read_hole_fields()
                count = int(float(values["count"].get().replace(",", ".")))
                spacing = parse_float(values["spacing"].get(), "Rozstaw")
                axis = values["axis"].get()
                mode = values["mode"].get()
                prefix = values["prefix"].get().strip() or base_hole.get("name", "seria")

                if count < 2:
                    raise ValueError("Liczba otworów musi być większa niż 1.")
                if spacing == 0:
                    raise ValueError("Rozstaw nie może być zerowy.")
                if axis not in ["X", "Y", "Z"]:
                    raise ValueError("Wybierz kierunek X, Y albo Z.")
            except Exception as e:
                messagebox.showerror("Błąd serii otworów", str(e))
                return

            new_indices = []
            for i in range(count):
                hole = dict(base_hole)
                hole["name"] = f"{prefix}_{i+1}"

                if mode == "środek":
                    offset = (i - (count - 1) / 2) * spacing
                else:
                    offset = i * spacing

                if axis == "X":
                    hole["x"] = float(base_hole.get("x", 0)) + offset
                elif axis == "Y":
                    hole["y"] = float(base_hole.get("y", 0)) + offset
                elif axis == "Z":
                    hole["z"] = float(base_hole.get("z", 0)) + offset

                self.holes.append(hole)
                new_indices.append(len(self.holes) - 1)

            self.refresh_holes_tree()
            self._activate_hole_keyboard_target(new_indices)

            if hasattr(self, "preview_draft_hole"):
                self.preview_draft_hole.set(0)

            self.draw_preview()
            self.write_log(f"Dodano serię otworów: {count} szt., kierunek {axis}, rozstaw {spacing:g} mm")
            self.save_child_window_geometry(win, "hole_series_wizard")
            win.destroy()

        buttons = ttk.Frame(frame)
        buttons.grid(row=6, column=0, columnspan=3, sticky="w", pady=(12, 0))
        ttk.Button(buttons, text="Dodaj serię", command=create_series).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Anuluj", command=lambda: (self.save_child_window_geometry(win, "hole_series_wizard"), win.destroy())).pack(side="left")

    def get_selected_hole_index(self):
        """Z124: zwraca ten sam aktywny otwór co lista, formularz i Canvas.

        Przy ``selectmode=extended`` pierwszy element ``selection()`` nie musi
        być aktywnym wierszem. Jedynym źródłem prawdy jest
        ``get_active_hole_index()``.
        """
        try:
            return self.get_active_hole_index()
        except Exception:
            return None
