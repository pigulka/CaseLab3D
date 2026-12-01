# -*- coding: utf-8 -*-
"""FIX278W1350 — dokumentacja techniczna projektu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import importlib

from caselab_core.io_port import application_io as io_fs
from caselab_core.display_mode_contract import fixed_display_clamp_active
import csv
import hashlib
import json
import os
import re
import webbrowser
from datetime import datetime
from html import escape as html_escape
from pathlib import Path
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk


class TechnicalDocumentationController:
    """Buduje i zapisuje dokumentację techniczną bieżącego projektu."""

    def __init__(self, app):
        self.app = app

    def __getattr__(self, name):
        return getattr(self.app, name)

    def _app_constant(self, name, default=None):
        module = importlib.import_module(self.app.__class__.__module__)
        return getattr(module, name, default)

    @property
    def APP_VERSION_LABEL(self):
        return self._app_constant("APP_VERSION_LABEL", "FIX278W1350")

    def _tech_num(self, params, key, default=0.0):
        try:
            value = params.get(key, default)
            if hasattr(value, "get"):
                value = value.get()
            return float(str(value).replace(",", "."))
        except Exception:
            return float(default)

    def _technical_bom_rows(self, params):
        parts = []
        def add(category, name, qty=1, material="wydruk 3D", note=""):
            parts.append({"category":category, "name":name, "qty":qty, "material":material, "note":note})
        two_halves = self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID"))
        if two_halves:
            add("Obudowa", "Połówka dolna")
            add("Obudowa", "Połówka górna")
        else:
            add("Obudowa", "BODY")
            add("Obudowa", "LID")
        if bool(params.get("front_panel_enabled", False)):
            add("Panele", "Panel FRONT")
        if bool(params.get("back_panel_enabled", False)):
            add("Panele", "Panel BACK")
        if bool(params.get("lid_display_enabled", False)):
            add("Wyświetlacz", "Ramka / bezel wyświetlacza")
            if fixed_display_clamp_active(params):
                add("Wyświetlacz", "Docisk wyświetlacza")
        if bool(params.get("battery_lipo_enabled", False)):
            add("Elektronika", "Ogniwo LiPo", 1, "element kupowany", f"{self._tech_num(params,'battery_lipo_w',0):.1f} × {self._tech_num(params,'battery_lipo_l',0):.1f} × {self._tech_num(params,'battery_lipo_h',0):.1f} mm")
            if bool(params.get("battery_lipo_hatch_enabled", False)):
                add("Obudowa", "Klapka LiPo")
        if bool(params.get("pcb_enabled", True)):
            add("Elektronika", "PCB", 1, "element kupowany", f"{self._tech_num(params,'pcb_w',0):.1f} × {self._tech_num(params,'pcb_l',0):.1f} mm")
        screw_count = 0
        for key in ("pcb_mount_count", "lid_screw_count", "battery_cover_screw_count"):
            try:
                screw_count += max(0, int(float(params.get(key, 0) or 0)))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if screw_count:
            add("Mocowania", "Śruby montażowe", screw_count, "metal", "Zweryfikuj średnicę i długość według słupków")
        if two_halves and bool(params.get("split_side_snaps_enabled", True)):
            add("Połączenie", "Zatrzaski boczne", 4, "zintegrowane w wydruku", f"Ø {self._tech_num(params,'split_snap_d',1.6):.2f} mm")
        return parts

    def _technical_part_cards(self, params):
        cards = []
        try:
            modes = self.get_print_part_modes(params)
        except Exception:
            modes = []
        friendly = {
            "body":"BODY", "lid":"LID", "half_lower":"Połówka dolna", "half_upper":"Połówka górna",
            "panel_front":"Panel FRONT", "panel_back":"Panel BACK", "display_bezel":"Ramka wyświetlacza",
            "display_clamp":"Docisk wyświetlacza", "battery_cover":"Klapka LiPo"
        }
        cache = getattr(self, "_last_geometry_validation_cache", None)
        geometry = {}
        if isinstance(cache, dict):
            for row in cache.get("results", []) or []:
                if isinstance(row, dict):
                    geometry[str(row.get("mode", ""))] = row
        for mode, label in modes:
            g = geometry.get(mode, {})
            dims = g.get("dimensions") or g.get("dims") or ""
            if isinstance(dims, (tuple, list)) and len(dims) >= 3:
                dims = f"{dims[0]:.2f} × {dims[1]:.2f} × {dims[2]:.2f} mm"
            elif not dims:
                if mode in ("body", "lid", "half_lower", "half_upper"):
                    dims = f"{self._tech_num(params,'case_w',0):.2f} × {self._tech_num(params,'case_l',0):.2f} × {self._tech_num(params,'case_h',0):.2f} mm (obrys projektu)"
                elif mode == "panel_front":
                    dims = f"{self._tech_num(params,'front_panel_w',0):.2f} × {self._tech_num(params,'front_panel_th',0):.2f} × {self._tech_num(params,'front_panel_h',0):.2f} mm"
                elif mode == "panel_back":
                    dims = f"{self._tech_num(params,'back_panel_w',0):.2f} × {self._tech_num(params,'back_panel_th',0):.2f} × {self._tech_num(params,'back_panel_h',0):.2f} mm"
                else:
                    dims = "wg parametrów projektu"
            cards.append({
                "mode": mode,
                "name": friendly.get(mode, label or mode),
                "dims": str(dims),
                "triangles": g.get("triangles", "—"),
                "volume": g.get("volume_cm3", g.get("volume", "—")),
                "status": g.get("status", "brak aktualnej walidacji STL")
            })
        return cards

    def _technical_svg(self, params):
        w = max(1.0, self._tech_num(params, "case_w", 70))
        l = max(1.0, self._tech_num(params, "case_l", 85))
        h = max(1.0, self._tech_num(params, "case_h", 30))
        scale = min(3.2, 260.0 / max(w, l, h, 1.0))
        W, H = 1000, 480
        def rect(x, y, a, b, label):
            return f'<rect x="{x}" y="{y}" width="{a}" height="{b}" rx="4" fill="#f8fafc" stroke="#1f4e79" stroke-width="2"/><text x="{x+a/2}" y="{y+b/2}" text-anchor="middle" dominant-baseline="middle" font-size="16" fill="#1f2937">{html_escape(label)}</text>'
        tw, tl, th = w * scale, l * scale, h * scale
        x1, y1 = 60, 80
        x2, y2 = 390, 80
        x3, y3 = 700, 80
        svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
            '<rect width="100%" height="100%" fill="white"/>',
            '<style>text{font-family:Segoe UI,Arial,sans-serif}.dim{font-size:14px;fill:#374151}.title{font-size:20px;font-weight:700;fill:#111827}</style>',
            '<text x="30" y="35" class="title">CaseLab 3D — rzuty nominalne obudowy</text>',
            rect(x1, y1, tw, tl, "TOP"), rect(x2, y2, tw, th, "FRONT"), rect(x3, y3, tl, th, "SIDE"),
            f'<text x="{x1+tw/2}" y="{y1+tl+28}" text-anchor="middle" class="dim">W={w:.2f} mm × L={l:.2f} mm</text>',
            f'<text x="{x2+tw/2}" y="{y2+th+28}" text-anchor="middle" class="dim">W={w:.2f} mm × H={h:.2f} mm</text>',
            f'<text x="{x3+tl/2}" y="{y3+th+28}" text-anchor="middle" class="dim">L={l:.2f} mm × H={h:.2f} mm</text>',
            '<text x="30" y="450" class="dim">Rysunek poglądowy. Wymiary produkcyjne wynikają z parametrów i eksportowanych STL.</text>',
            '</svg>'
        ]
        return ''.join(svg)

    def _build_technical_documentation(self):
        params = self.get_clean_project_params()
        project_name = str(params.get("project_name") or getattr(self, "project_name_var", tk.StringVar(value="Projekt")).get() or "Projekt")
        assembly_rows = self._assembly_validation_rows(params)
        assembly_report, assembly_status, counts = self._format_assembly_validation_report(assembly_rows)
        cards = self._technical_part_cards(params)
        bom = self._technical_bom_rows(params)
        project_sha = hashlib.sha256(json.dumps(params, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        dimensions = [
            ("Szerokość obudowy", self._tech_num(params, "case_w", 0), "mm"),
            ("Długość obudowy", self._tech_num(params, "case_l", 0), "mm"),
            ("Wysokość obudowy", self._tech_num(params, "case_h", 0), "mm"),
            ("Ściana FRONT", self._tech_num(params, "wall_front", params.get("wall_th", 2)), "mm"),
            ("Ściana BACK", self._tech_num(params, "wall_back", params.get("wall_th", 2)), "mm"),
            ("Ściana LEFT", self._tech_num(params, "wall_left", params.get("wall_th", 2)), "mm"),
            ("Ściana RIGHT", self._tech_num(params, "wall_right", params.get("wall_th", 2)), "mm"),
            ("Dno", self._tech_num(params, "bottom_th", 2), "mm"),
            ("Dach LID", self._tech_num(params, "lid_top_th", params.get("lid_th", 2)), "mm")
        ]
        lines = [
            f"CASELAB 3D {self.APP_VERSION_LABEL}",
            "DOKUMENTACJA TECHNICZNA PROJEKTU",
            "=" * 72,
            f"Data: {datetime.now():%Y-%m-%d %H:%M:%S}",
            f"Projekt: {project_name}",
            f"SHA-256 stanu projektu: {project_sha}",
            f"Status złożenia: {assembly_status}",
            "",
            "WYMIARY GŁÓWNE"
        ]
        for n, v, u in dimensions:
            lines.append(f"- {n}: {v:.2f} {u}")
        lines += ["", "KARTY CZĘŚCI"]
        for c in cards:
            lines.append(f"- {c['name']} [{c['mode']}]: {c['dims']}; status={c['status']}; trójkąty={c['triangles']}; objętość={c['volume']}")
        lines += ["", "BOM MECHANICZNY"]
        for i, b in enumerate(bom, 1):
            lines.append(f"{i}. {b['category']} — {b['name']} | ilość {b['qty']} | {b['material']} | {b['note']}")
        lines += [
            "", "WALIDACJA ZŁOŻENIA", assembly_report,
            "", "UWAGI SERWISOWE",
            "- Przed serwisem odłącz zasilanie i akumulator.",
            "- Zachowaj orientację paneli FRONT/BACK i przewodów.",
            "- Po ponownym montażu wykonaj test funkcjonalny przy otwartej obudowie.",
            "- Dokument jest związany z dokładnym SHA-256 projektu; po zmianach wygeneruj go ponownie."
        ]
        txt = "\n".join(lines)
        svg = self._technical_svg(params)
        rows_html = ''.join(f"<tr><td>{html_escape(n)}</td><td>{v:.2f}</td><td>{u}</td></tr>" for n, v, u in dimensions)
        cards_html = ''.join(f"<tr><td>{html_escape(c['name'])}</td><td><code>{html_escape(c['mode'])}</code></td><td>{html_escape(c['dims'])}</td><td>{html_escape(str(c['status']))}</td><td>{html_escape(str(c['triangles']))}</td><td>{html_escape(str(c['volume']))}</td></tr>" for c in cards)
        bom_html = ''.join(f"<tr><td>{i}</td><td>{html_escape(b['category'])}</td><td>{html_escape(b['name'])}</td><td>{b['qty']}</td><td>{html_escape(b['material'])}</td><td>{html_escape(b['note'])}</td></tr>" for i, b in enumerate(bom, 1))
        ass_html = ''.join(f"<tr class='{('err' if r.get('status') == 'BŁĄD' else 'warn' if r.get('status') == 'UWAGA' else 'ok')}'><td>{html_escape(str(r.get('status','')))}</td><td>{html_escape(str(r.get('area','')))}</td><td>{html_escape(str(r.get('title','')))}</td><td>{html_escape(str(r.get('detail','')))}</td></tr>" for r in assembly_rows)
        html_doc = f"""<!doctype html><html lang='pl'><head><meta charset='utf-8'><title>Dokumentacja techniczna — {html_escape(project_name)}</title><style>
    @page{{size:A4;margin:14mm}} body{{font-family:Segoe UI,Arial,sans-serif;color:#172033;max-width:1100px;margin:auto;padding:24px}} h1{{color:#123f68}} h2{{border-bottom:2px solid #1f6fa8;padding-bottom:5px;margin-top:28px}} table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border:1px solid #cbd5e1;padding:7px;vertical-align:top}} th{{background:#eaf3f9}} .meta{{background:#f8fafc;padding:12px;border-left:5px solid #1f6fa8}} .ok td:first-child{{color:#08783e;font-weight:bold}} .warn td:first-child{{color:#a55b00;font-weight:bold}} .err td:first-child{{color:#b42318;font-weight:bold}} code{{font-size:12px}} .footer{{margin-top:30px;color:#64748b;font-size:12px}} @media print{{button{{display:none}} body{{padding:0}}}}</style></head><body>
    <button onclick='window.print()'>Drukuj / Zapisz jako PDF</button><h1>Dokumentacja techniczna projektu</h1><div class='meta'><b>Projekt:</b> {html_escape(project_name)}<br><b>Data:</b> {datetime.now():%Y-%m-%d %H:%M:%S}<br><b>CaseLab:</b> {html_escape(self.APP_VERSION_LABEL)}<br><b>SHA-256:</b> <code>{project_sha}</code><br><b>Status złożenia:</b> {html_escape(assembly_status)}</div>
    <h2>Widoki nominalne</h2>{svg}<h2>Wymiary główne</h2><table><tr><th>Parametr</th><th>Wartość</th><th>Jednostka</th></tr>{rows_html}</table>
    <h2>Karty części</h2><table><tr><th>Część</th><th>Tryb</th><th>Wymiary</th><th>Status STL</th><th>Trójkąty</th><th>Objętość</th></tr>{cards_html}</table>
    <h2>BOM mechaniczny</h2><table><tr><th>Lp.</th><th>Kategoria</th><th>Element</th><th>Ilość</th><th>Materiał</th><th>Uwagi</th></tr>{bom_html}</table>
    <h2>Walidacja złożenia</h2><table><tr><th>Status</th><th>Obszar</th><th>Test</th><th>Wynik</th></tr>{ass_html}</table>
    <h2>Informacje serwisowe</h2><ul><li>Przed serwisem odłącz zasilanie i akumulator.</li><li>Zachowaj orientację paneli i przewodów.</li><li>Po montażu wykonaj test funkcjonalny przed zamknięciem obudowy.</li><li>Po zmianie projektu wygeneruj dokument ponownie.</li></ul><div class='footer'>Dokument wygenerowany automatycznie przez CaseLab 3D.</div></body></html>"""
        return {"params": params, "name": project_name, "sha": project_sha, "txt": txt, "html": html_doc, "svg": svg, "cards": cards, "bom": bom, "assembly_status": assembly_status, "counts": counts}

    def _write_technical_documentation_files(self, data, out_dir=None):
        out = Path(out_dir or self.get_output_dir_safe()) / "REPORTS"
        io_fs.ensure_directory(out, parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(data.get("name") or "projekt")).strip("_") or "projekt"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = f"{safe}_DOKUMENTACJA_TECHNICZNA_{stamp}"
        txt_path = out / f"{base}.txt"
        html_path = out / f"{base}.html"
        svg_path = out / f"{base}_RZUTY.svg"
        csv_path = out / f"{base}_BOM.csv"
        self._atomic_write_text_file(txt_path, data["txt"])
        self._atomic_write_text_file(html_path, data["html"])
        self._atomic_write_text_file(svg_path, data["svg"])
        tmp = csv_path.with_suffix(csv_path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["Lp.", "Kategoria", "Element", "Ilość", "Materiał", "Uwagi"])
            for i, b in enumerate(data["bom"], 1):
                writer.writerow([i, b["category"], b["name"], b["qty"], b["material"], b["note"]])
        io_fs.atomic_replace(tmp, csv_path)
        return txt_path, html_path, svg_path, csv_path

    def show_technical_documentation_center(self):
        if not self.commit_pending_element_editors("Dokumentacja techniczna", parent=self, interactive=True):
            return
        try:
            data = self._build_technical_documentation()
        except Exception as exc:
            self.log_exception("technical_documentation", exc)
            messagebox.showerror("Dokumentacja techniczna", str(exc), parent=self)
            return
        win = tk.Toplevel(self)
        win.title(f"Dokumentacja techniczna — {self.APP_VERSION_LABEL}")
        win.geometry("1220x800")
        win.transient(self)
        top = ttk.Frame(win, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text=f"Projekt: {data['name']}   |   Złożenie: {data['assembly_status']}   |   SHA: {data['sha'][:16]}...", font=("Segoe UI", 10, "bold")).pack(side="left")
        nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        ftxt = ttk.Frame(nb)
        fparts = ttk.Frame(nb)
        fbom = ttk.Frame(nb)
        nb.add(ftxt, text="Raport")
        nb.add(fparts, text="Karty części")
        nb.add(fbom, text="BOM")
        txt = tk.Text(ftxt, wrap="word", font=("Consolas", 10))
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", data["txt"])
        txt.configure(state="disabled")
        tree = ttk.Treeview(fparts, columns=("part", "mode", "dims", "status", "tri", "vol"), show="headings")
        for c, title, width in [("part", "Część", 180), ("mode", "Tryb", 130), ("dims", "Wymiary", 260), ("status", "Status STL", 220), ("tri", "Trójkąty", 90), ("vol", "Objętość", 100)]:
            tree.heading(c, text=title)
            tree.column(c, width=width, anchor="w")
        tree.pack(fill="both", expand=True)
        for c in data["cards"]:
            tree.insert("", "end", values=(c["name"], c["mode"], c["dims"], c["status"], c["triangles"], c["volume"]))
        btree = ttk.Treeview(fbom, columns=("lp", "cat", "name", "qty", "mat", "note"), show="headings")
        for c, title, width in [("lp", "Lp.", 45), ("cat", "Kategoria", 120), ("name", "Element", 220), ("qty", "Ilość", 60), ("mat", "Materiał", 140), ("note", "Uwagi", 350)]:
            btree.heading(c, text=title)
            btree.column(c, width=width, anchor="w")
        btree.pack(fill="both", expand=True)
        for i, b in enumerate(data["bom"], 1):
            btree.insert("", "end", values=(i, b["category"], b["name"], b["qty"], b["material"], b["note"]))
        bar = ttk.Frame(win, padding=(8, 0, 8, 8))
        bar.pack(fill="x")
        def save_all(open_html=False):
            try:
                paths = self._write_technical_documentation_files(data)
                self.write_log(f"Dokumentacja techniczna: zapisano {paths[0]}")
                if open_html:
                    webbrowser.open(paths[1].resolve().as_uri())
                else:
                    messagebox.showinfo("Dokumentacja techniczna", "Zapisano:\n" + "\n".join(str(p) for p in paths), parent=win)
            except Exception as exc:
                self.log_exception("save_technical_documentation", exc)
                messagebox.showerror("Dokumentacja techniczna", str(exc), parent=win)
        ttk.Button(bar, text="Zapisz komplet", command=save_all).pack(side="left", padx=3)
        ttk.Button(bar, text="Otwórz HTML / drukuj PDF", command=lambda: save_all(True)).pack(side="left", padx=3)
        ttk.Button(bar, text="Kopiuj raport", command=lambda: (self.clipboard_clear(), self.clipboard_append(data["txt"]), self.update())).pack(side="left", padx=3)
        ttk.Button(bar, text="Walidacja złożenia", command=lambda: (win.destroy(), self.after(100, self.run_assembly_validation))).pack(side="left", padx=3)
        ttk.Button(bar, text="Zamknij", command=win.destroy).pack(side="right", padx=3)
