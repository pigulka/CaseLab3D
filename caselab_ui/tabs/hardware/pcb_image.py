"""Obraz PCB jako podkład w podglądzie (kalibracja, cache, mozaika Tk).

R9.12I: wydzielone z caselab_ui/tabs/hardware_tabs.py bez zmian logiki.
Funkcje z argumentem ``self`` instaluje w CaseLabApp
hardware_tabs.install_hardware_tab_methods.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)

from caselab_ui.tabs.hardware._common import (  # noqa: F401
    Image,
    ImageTk,
    PIL_AVAILABLE,
    Path,
    base64,
    filedialog,
    io,
    math,
    messagebox,
    tk,
    ttk,
)

def reset_pcb_image_fit(self):
    """FIX270ZJ: przywraca bezpieczne dopasowanie obrazu do środka PCB."""
    try:
        self.pcb_image_fit_mode_var.set("Dopasuj do obrysu PCB")
        self.pcb_image_scale_var.set("100")
        self.pcb_image_offset_x_var.set("0")
        self.pcb_image_offset_y_var.set("0")
        self.pcb_image_rotation_var.set("0")
        if hasattr(self, "pcb_image_manual_crop_enabled_var"):
            self.pcb_image_manual_crop_enabled_var.set(0)
        if hasattr(self, "pcb_image_manual_crop_var"):
            self.pcb_image_manual_crop_var.set("")
        self._clear_pcb_image_render_cache()
        self.draw_preview()
        self.write_log("Obraz PCB: dopasowanie wyzerowane i ustawione względem środka płytki.")
    except Exception as e:
        self.log_exception("reset_pcb_image_fit", e)

def choose_pcb_image_file(self):
    """FIX192: wybiera obraz PCB jako pomocniczą nakładkę w podglądzie."""
    try:
        path = filedialog.askopenfilename(
            title="Wybierz obraz PCB",
            filetypes=[
                ("Obrazy", "*.png;*.jpg;*.jpeg;*.bmp;*.gif"),
                ("PNG", "*.png"),
                ("JPG", "*.jpg;*.jpeg"),
                ("Wszystkie pliki", "*.*"),
            ],
        )
        if not path:
            return
        # FIX192B:
        # PNG/GIF działa natywnie przez tk.PhotoImage bez Pillow.
        # Pillow jest potrzebne tylko dla JPG/BMP i płynnego skalowania.
        self.pcb_image_path_var.set(str(path))
        self.pcb_image_enabled_var.set(1)
        self._clear_pcb_image_render_cache()
        if hasattr(self, "pcb_image_fit_mode_var"):
            self.pcb_image_fit_mode_var.set("Dopasuj do obrysu PCB")
            self.pcb_image_scale_var.set("100")
            self.pcb_image_offset_x_var.set("0")
            self.pcb_image_offset_y_var.set("0")
            self.pcb_image_rotation_var.set("0")
            if hasattr(self, "pcb_image_manual_crop_enabled_var"):
                self.pcb_image_manual_crop_enabled_var.set(0)
            if hasattr(self, "pcb_image_manual_crop_var"):
                self.pcb_image_manual_crop_var.set("")
        try:
            self.pcb_board_enabled_var.set(1)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.draw_preview()
        self.write_log(f"OK: wczytano obraz PCB do podglądu: {path}")
    except Exception as e:
        self.log_exception("choose_pcb_image_file", e)
        messagebox.showerror("PCB Image Assistant", str(e))

def clear_pcb_image_file(self):
    """FIX192: usuwa pomocniczy obraz PCB z podglądu."""
    try:
        if hasattr(self, "pcb_image_path_var"):
            self.pcb_image_path_var.set("")
        if hasattr(self, "pcb_image_enabled_var"):
            self.pcb_image_enabled_var.set(0)
        self._clear_pcb_image_render_cache()
        self.draw_preview()
        self.write_log("Usunięto obraz PCB z podglądu.")
    except Exception as e:
        self.log_exception("clear_pcb_image_file", e)

def calibrate_pcb_image_two_points(self):
    """Pozwala wskazać dwa przeciwległe narożniki PCB na obrazie.

    Historycznie: dla PNG/GIF kalibracja działa również bez Pillow, korzystając
    z natywnego tk.PhotoImage. Pillow pozostaje potrzebne tylko dla JPG/BMP.
    """
    try:
        raw = self.pcb_image_path_var.get().strip() if hasattr(self, "pcb_image_path_var") else ""
        if not raw:
            messagebox.showinfo("Kalibracja PCB", "Najpierw wczytaj obraz PCB.")
            return
        path = Path(raw)
        if not path.exists():
            messagebox.showerror("Kalibracja PCB", f"Nie znaleziono obrazu:\n{path}")
            return

        max_w, max_h = 980, 680
        suffix = path.suffix.lower()

        if PIL_AVAILABLE:
            src = Image.open(path).convert("RGBA")
            src_w, src_h = src.width, src.height
            view_scale = min(max_w / max(src_w, 1), max_h / max(src_h, 1), 1.0)
            view_w = max(1, int(round(src_w * view_scale)))
            view_h = max(1, int(round(src_h * view_scale)))
            view_img = src.resize((view_w, view_h), Image.LANCZOS) if view_scale < 0.999 else src.copy()
            tk_img = ImageTk.PhotoImage(view_img)
        else:
            if suffix not in (".png", ".gif"):
                messagebox.showerror(
                    "Kalibracja PCB",
                    "Bez biblioteki Pillow kalibracja działa dla PNG i GIF.\n"
                    "Zapisz obraz jako PNG albo zainstaluj Pillow dla JPG/BMP."
                )
                return
            try:
                src_tk = tk.PhotoImage(file=str(path))
            except Exception as exc:
                messagebox.showerror("Kalibracja PCB", f"Nie można otworzyć obrazu:\n{exc}")
                return
            src_w, src_h = src_tk.width(), src_tk.height()
            # PhotoImage.subsample używa wyłącznie całkowitego dzielnika.
            sample = max(1, int(math.ceil(max(src_w / max_w, src_h / max_h, 1.0))))
            tk_img = src_tk.subsample(sample, sample) if sample > 1 else src_tk
            view_w, view_h = tk_img.width(), tk_img.height()
            view_scale = view_w / max(src_w, 1)

        win = tk.Toplevel(self)
        win.title("Kalibracja obrazu PCB - kliknij 2 narożniki")
        win.transient(self)
        win.geometry(f"{view_w + 24}x{view_h + 92}")

        info_var = tk.StringVar(value="Kliknij pierwszy narożnik PCB na obrazie.")
        ttk.Label(win, textvariable=info_var).pack(anchor="w", padx=10, pady=(8, 4))
        canvas = tk.Canvas(win, width=view_w, height=view_h, bg="#202020", highlightthickness=1, highlightbackground="#888")
        canvas.pack(padx=10, pady=4)
        canvas.create_image(0, 0, image=tk_img, anchor="nw")
        canvas._pcb_calibration_image_ref = tk_img

        clicks = []
        rect_id = None
        point_ids = []

        def redraw_selection():
            nonlocal rect_id
            if rect_id is not None:
                canvas.delete(rect_id)
                rect_id = None
            for pid in point_ids:
                canvas.delete(pid)
            point_ids.clear()
            for x, y in clicks:
                point_ids.append(canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#ef4444", outline="#ffffff"))
            if len(clicks) == 2:
                x0, y0 = clicks[0]
                x1, y1 = clicks[1]
                rect_id = canvas.create_rectangle(x0, y0, x1, y1, outline="#22c55e", width=3)

        def apply_selection():
            if len(clicks) != 2:
                return
            x0, y0 = clicks[0]
            x1, y1 = clicks[1]
            ix0 = int(round(min(x0, x1) / max(view_scale, 1e-9)))
            iy0 = int(round(min(y0, y1) / max(view_scale, 1e-9)))
            ix1 = int(round(max(x0, x1) / max(view_scale, 1e-9)))
            iy1 = int(round(max(y0, y1) / max(view_scale, 1e-9)))
            ix0 = max(0, min(src_w - 1, ix0))
            iy0 = max(0, min(src_h - 1, iy0))
            ix1 = max(ix0 + 2, min(src_w, ix1))
            iy1 = max(iy0 + 2, min(src_h, iy1))
            if ix1 - ix0 < 10 or iy1 - iy0 < 10:
                messagebox.showwarning("Kalibracja PCB", "Zaznaczony obszar jest za mały.")
                return
            self.pcb_image_manual_crop_enabled_var.set(1)
            self.pcb_image_manual_crop_var.set(f"{ix0},{iy0},{ix1},{iy1}")
            if hasattr(self, "pcb_image_auto_crop_var"):
                self.pcb_image_auto_crop_var.set(0)
            if hasattr(self, "pcb_image_fit_mode_var"):
                self.pcb_image_fit_mode_var.set("Dopasuj do obrysu PCB")
            if hasattr(self, "pcb_image_scale_var"):
                self.pcb_image_scale_var.set("100")
            if hasattr(self, "pcb_image_offset_x_var"):
                self.pcb_image_offset_x_var.set("0")
            if hasattr(self, "pcb_image_offset_y_var"):
                self.pcb_image_offset_y_var.set("0")
            self._clear_pcb_image_render_cache()
            self.draw_preview()
            backend = "Pillow" if PIL_AVAILABLE else "Tk/PNG"
            self.write_log(f"OK: skalibrowano obraz PCB dwoma punktami ({backend}): {ix0},{iy0},{ix1},{iy1}")
            win.destroy()

        def on_click(event):
            if len(clicks) >= 2:
                clicks.clear()
            clicks.append((max(0, min(view_w, event.x)), max(0, min(view_h, event.y))))
            redraw_selection()
            if len(clicks) == 1:
                info_var.set("Kliknij drugi, przeciwległy narożnik PCB.")
            else:
                info_var.set("Zaznaczono obszar PCB. Kliknij Zastosuj albo kliknij ponownie, aby wskazać od nowa.")

        canvas.bind("<Button-1>", on_click)
        buttons = ttk.Frame(win)
        buttons.pack(fill="x", padx=10, pady=(6, 10))
        ttk.Button(buttons, text="Zastosuj", command=apply_selection).pack(side="left")
        ttk.Button(buttons, text="Wyczyść", command=lambda: (clicks.clear(), redraw_selection(), info_var.set("Kliknij pierwszy narożnik PCB na obrazie."))).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Anuluj", command=win.destroy).pack(side="right")
    except Exception as e:
        self.log_exception("calibrate_pcb_image_two_points", e)
        messagebox.showerror("Kalibracja PCB", str(e))

def _clear_pcb_image_render_cache(self):
    """Czyści wszystkie cache obrazu PCB i bitmap ekranowych."""
    self._pcb_image_master_cache_key = None
    self._pcb_image_master_cache = None
    self._pcb_bitmap_cache = {}
    self._pcb_native_source_rgb_cache = {}
    self._pcb_mosaic_geometry_cache = {}
    self._pcb_tk_mosaic_geometry_cache = {}

def _auto_crop_pcb_source_image(self, img):
    """Przycina wyłącznie pewne, puste marginesy obrazu bez zmiany kalibracji zoomu."""
    try:
        alpha_bbox = img.getchannel("A").getbbox()
        if alpha_bbox and alpha_bbox != (0, 0, img.width, img.height):
            return img.crop(alpha_bbox)

        rgba = img.load()
        corners = [
            rgba[0, 0], rgba[max(img.width - 1, 0), 0],
            rgba[0, max(img.height - 1, 0)],
            rgba[max(img.width - 1, 0), max(img.height - 1, 0)]
        ]
        bg = tuple(sum(px[i] for px in corners) // len(corners) for i in range(3))
        rgb = img.convert("RGB")
        mask = Image.new("L", rgb.size, 0)
        src = rgb.load()
        dst = mask.load()
        tolerance = 24
        for yy in range(rgb.height):
            for xx in range(rgb.width):
                pr, pg, pb = src[xx, yy]
                if max(abs(pr - bg[0]), abs(pg - bg[1]), abs(pb - bg[2])) > tolerance:
                    dst[xx, yy] = 255
        crop_bbox = mask.getbbox()
        if not crop_bbox:
            return img

        pad_x = max(1, int(img.width * 0.01))
        pad_y = max(1, int(img.height * 0.01))
        x0, y0, x1c, y1c = crop_bbox
        crop_bbox = (
            max(0, x0 - pad_x), max(0, y0 - pad_y),
            min(img.width, x1c + pad_x), min(img.height, y1c + pad_y)
        )
        if (crop_bbox[2] - crop_bbox[0]) >= 10 and (crop_bbox[3] - crop_bbox[1]) >= 10:
            return img.crop(crop_bbox)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return img

def _load_pcb_image_calibrated_source(self, image_path, params):
    """Ładuje źródło obrazu PCB bez skalowania zależnego od podglądu.

    Cache przechowuje wyłącznie obraz po przycięciu, obrocie i zmianie alfa.
    Właściwe dopasowanie do PCB jest wykonywane później jednym przekształceniem
    afinicznym bezpośrednio do aktualnego prostokąta ekranowego PCB.
    """
    path = Path(str(image_path))
    params = params or {}
    try:
        rotation = int(float(params.get("pcb_image_rotation", 0))) % 360
    except Exception:
        rotation = 0
    try:
        opacity = max(0.0, min(100.0, float(params.get("pcb_image_opacity", 70.0)))) / 100.0
    except Exception:
        opacity = 0.70
    auto_crop = bool(params.get("pcb_image_auto_crop", True))
    manual_crop_enabled = bool(params.get("pcb_image_manual_crop_enabled", False))
    manual_crop_raw = params.get("pcb_image_manual_crop", "")
    try:
        stat = path.stat()
        file_stamp = (int(stat.st_mtime_ns), int(stat.st_size))
    except Exception:
        file_stamp = (0, 0)
    cache_key = (
        str(path.resolve()), file_stamp, rotation, round(opacity, 6),
        auto_crop, manual_crop_enabled, str(manual_crop_raw)
    )
    if (
        getattr(self, "_pcb_image_master_cache_key", None) == cache_key
        and getattr(self, "_pcb_image_master_cache", None) is not None
    ):
        return self._pcb_image_master_cache

    img = Image.open(path).convert("RGBA")
    if manual_crop_enabled:
        try:
            if isinstance(manual_crop_raw, str):
                parts = [float(p.strip()) for p in manual_crop_raw.split(",") if p.strip() != ""]
            else:
                parts = [float(p) for p in manual_crop_raw]
            if len(parts) >= 4:
                x0, y0, x1, y1 = parts[:4]
                x0, x1 = sorted([int(round(x0)), int(round(x1))])
                y0, y1 = sorted([int(round(y0)), int(round(y1))])
                x0 = max(0, min(img.width - 1, x0))
                y0 = max(0, min(img.height - 1, y0))
                x1 = max(x0 + 2, min(img.width, x1))
                y1 = max(y0 + 2, min(img.height, y1))
                if x1 - x0 >= 10 and y1 - y0 >= 10:
                    img = img.crop((x0, y0, x1, y1))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    elif auto_crop:
        img = self._auto_crop_pcb_source_image(img)
    if rotation:
        img = img.rotate(-rotation, expand=True, resample=Image.BICUBIC)
    if opacity < 0.999:
        alpha = img.getchannel("A").point(lambda value: int(value * opacity))
        img.putalpha(alpha)

    self._pcb_image_master_cache_key = cache_key
    self._pcb_image_master_cache = img
    return img

def _render_pcb_image_affine(self, image_path, target_w, target_h, params):
    """Renderuje obraz PCB jednym przekształceniem do końcowych pikseli.

    Nie tworzymy pośredniego obrazu 20 px/mm i nie skalujemy go ponownie.
    To usuwa narastające zaokrąglenia po kolejnych poziomach zoomu.
    """
    src = self._load_pcb_image_calibrated_source(image_path, params or {})
    tw = max(2, int(target_w))
    th = max(2, int(target_h))
    sw = max(1.0, float(src.width))
    sh = max(1.0, float(src.height))
    params = params or {}
    fit_mode = str(params.get("pcb_image_fit_mode", "Dopasuj do obrysu PCB"))
    try:
        user_scale = max(0.01, min(5.0, float(params.get("pcb_image_scale", 100.0)) / 100.0))
    except Exception:
        user_scale = 1.0
    try:
        pcb_w_mm = max(0.001, float(params.get("pcb_board_w", 1.0)))
        pcb_l_mm = max(0.001, float(params.get("pcb_board_l", 1.0)))
        offset_x_mm = float(params.get("pcb_image_offset_x", 0.0))
        offset_y_mm = float(params.get("pcb_image_offset_y", 0.0))
    except Exception:
        pcb_w_mm, pcb_l_mm = 1.0, 1.0
        offset_x_mm = offset_y_mm = 0.0

    if fit_mode in ("Dopasuj do obrysu PCB", "Rozciągnij do obrysu PCB"):
        draw_w = float(tw) * user_scale
        draw_h = float(th) * user_scale
    else:
        fit = max(float(tw) / sw, float(th) / sh) if fit_mode == "Wypełnij obrys PCB" else min(float(tw) / sw, float(th) / sh)
        draw_w = sw * fit * user_scale
        draw_h = sh * fit * user_scale

    # Przesunięcie jest przeliczane zawsze z mm na aktualne piksele PCB.
    offset_x_px = offset_x_mm * (float(tw) / pcb_w_mm)
    offset_y_px = -offset_y_mm * (float(th) / pcb_l_mm)
    left = (float(tw) - draw_w) / 2.0 + offset_x_px
    top = (float(th) - draw_h) / 2.0 + offset_y_px

    # PIL AFFINE mapuje piksel wyjściowy na współrzędne źródła.
    # Jeden przebieg resamplingu utrzymuje te same punkty obrazu przy każdym zoomie.
    sx_inv = sw / max(draw_w, 1e-9)
    sy_inv = sh / max(draw_h, 1e-9)
    affine = (sx_inv, 0.0, -left * sx_inv, 0.0, sy_inv, -top * sy_inv)
    try:
        transform_mode = Image.Transform.AFFINE
    except Exception:
        transform_mode = Image.AFFINE
    return src.transform(
        (tw, th), transform_mode, affine,
        resample=Image.BICUBIC,
        fillcolor=(255, 255, 255, 0)
    )

def _build_merged_mosaic_rectangles(index_rows, grid_w, grid_h):
    """Łączy poziome serie także pionowo, ograniczając liczbę obiektów Canvas."""
    active = {}
    finished = []
    for gy, row in enumerate(index_rows):
        runs = []
        gx = 0
        while gx < grid_w:
            color = row[gx]
            run_end = gx + 1
            while run_end < grid_w and row[run_end] == color:
                run_end += 1
            runs.append((gx, run_end, color))
            gx = run_end

        current = set(runs)
        for key in list(active):
            if key not in current:
                y0, y1 = active.pop(key)
                finished.append((key[0], key[1], y0, y1, key[2]))
        for key in runs:
            if key in active:
                active[key][1] = gy + 1
            else:
                active[key] = [gy, gy + 1]

    for key, (y0, y1) in active.items():
        finished.append((key[0], key[1], y0, y1, key[2]))
    return finished


def _render_pcb_image_canvas_mosaic(self, canvas, rendered, left, top, target_w, target_h):
    """Szybki, deterministyczny raster PCB oparty o scalone prostokąty Canvas.

    FIX278W1698G:
    - cache przygotowanej mozaiki dla danego rozmiaru,
    - pionowe łączenie identycznych serii kolorów,
    - adaptacyjny budżet liczby elementów Canvas.
    """
    longest = max(int(target_w), int(target_h), 1)
    desired_cells = min(300, max(140, int(round(longest * 0.72))))
    cache_key = (
        getattr(self, "_pcb_image_master_cache_key", None),
        int(target_w), int(target_h), int(desired_cells),
    )
    cache = getattr(self, "_pcb_mosaic_geometry_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        self._pcb_mosaic_geometry_cache = cache

    cached = cache.get(cache_key)
    if cached is None:
        try:
            resampling = Image.Resampling.LANCZOS
        except Exception:
            resampling = Image.LANCZOS

        max_items = 1800
        cells = desired_cells
        cached = None
        for _attempt in range(6):
            ratio = min(1.0, float(cells) / float(longest))
            grid_w = max(2, int(round(float(target_w) * ratio)))
            grid_h = max(2, int(round(float(target_h) * ratio)))
            sample = rendered.resize((grid_w, grid_h), resample=resampling).convert("RGBA")
            background = Image.new("RGBA", sample.size, (220, 252, 231, 255))
            sample = Image.alpha_composite(background, sample).convert("RGB")
            try:
                quantized = sample.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
            except Exception:
                quantized = sample.quantize(colors=128)
            palette = quantized.getpalette() or []
            px = quantized.load()
            rows = [[int(px[x, y]) for x in range(grid_w)] for y in range(grid_h)]
            rects = _build_merged_mosaic_rectangles(rows, grid_w, grid_h)
            if len(rects) <= max_items or cells <= 48:
                cached = (grid_w, grid_h, palette, rects)
                break
            factor = max(0.55, min(0.90, (max_items / max(len(rects), 1)) ** 0.5 * 0.94))
            cells = max(48, int(cells * factor))

        if cached is None:
            cached = (grid_w, grid_h, palette, rects)
        cache[cache_key] = cached
        if len(cache) > 18:
            for old_key in list(cache)[:-12]:
                cache.pop(old_key, None)

    grid_w, grid_h, palette, rects = cached
    color_cache = {}

    def palette_hex(index):
        if index in color_cache:
            return color_cache[index]
        base = int(index) * 3
        if base + 2 >= len(palette):
            color = "#dcfce7"
        else:
            color = f"#{palette[base]:02x}{palette[base + 1]:02x}{palette[base + 2]:02x}"
        color_cache[index] = color
        return color

    for gx0, gx1, gy0, gy1, color_index in rects:
        x1 = int(round(left + (gx0 * target_w) / grid_w))
        x2 = max(x1 + 1, int(round(left + (gx1 * target_w) / grid_w)))
        y1 = int(round(top + (gy0 * target_h) / grid_h))
        y2 = max(y1 + 1, int(round(top + (gy1 * target_h) / grid_h)))
        canvas.create_rectangle(
            x1, y1, x2, y2,
            fill=palette_hex(color_index), outline="", width=0,
            tags=("pcb_canvas_mosaic",),
        )
    return len(rects)


def _normalize_tk_color(value, default="#dcfce7"):
    """Zamienia wynik PhotoImage.get() na kolor #RRGGBB."""
    if isinstance(value, (tuple, list)) and len(value) >= 3:
        try:
            return f"#{int(value[0]):02x}{int(value[1]):02x}{int(value[2]):02x}"
        except Exception:
            return default
    text = str(value or "").strip()
    if text.startswith("#") and len(text) in (7, 13):
        if len(text) == 13:  # Tk może zwrócić #rrrrggggbbbb
            return f"#{text[1:3]}{text[5:7]}{text[9:11]}"
        return text
    parts = text.replace("{", "").replace("}", "").split()
    if len(parts) >= 3:
        try:
            return f"#{int(parts[0]):02x}{int(parts[1]):02x}{int(parts[2]):02x}"
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return default


def _quantize_hex_color(color, step=16, default="#dcfce7"):
    try:
        text = str(color)
        if not (text.startswith("#") and len(text) == 7):
            return default
        values = [int(text[i:i + 2], 16) for i in (1, 3, 5)]
        values = [min(255, int(round(v / step)) * step) for v in values]
        return "#" + "".join(f"{v:02x}" for v in values)
    except Exception:
        return default


def _get_tk_pcb_decoder_grid(self, image_path):
    """Dekoduje PNG/GIF tylko raz do umiarkowanej siatki kolorów."""
    path = Path(str(image_path))
    try:
        stat = path.stat()
        stamp = (str(path.resolve()), int(stat.st_mtime_ns), int(stat.st_size))
    except Exception:
        stamp = (str(path), 0, 0)
    cache = getattr(self, "_pcb_tk_decoder_grid_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        self._pcb_tk_decoder_grid_cache = cache
    if stamp in cache:
        return cache[stamp]

    source = tk.PhotoImage(file=str(path))
    sw = max(1, int(source.width()))
    sh = max(1, int(source.height()))
    longest = max(sw, sh)
    ratio = min(1.0, 300.0 / float(longest))
    gw = max(2, int(round(sw * ratio)))
    gh = max(2, int(round(sh * ratio)))
    background = "#dcfce7"
    rows = []
    for gy in range(gh):
        sy = min(sh - 1, max(0, int((gy + 0.5) * sh / gh)))
        row = []
        for gx in range(gw):
            sx = min(sw - 1, max(0, int((gx + 0.5) * sw / gw)))
            try:
                if bool(source.transparency_get(sx, sy)):
                    row.append(background)
                    continue
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            color = _normalize_tk_color(source.get(sx, sy), background)
            row.append(_quantize_hex_color(color, 16, background))
        rows.append(row)
    result = (sw, sh, gw, gh, rows)
    cache[stamp] = result
    if len(cache) > 4:
        for old in list(cache)[:-3]:
            cache.pop(old, None)
    return result


def _render_pcb_image_canvas_mosaic_tk(self, canvas, image_path, left, top, target_w, target_h, params=None):
    """Szybki fallback bez Pillow: dekodowanie jest cache'owane między zoomami."""
    sw, sh, src_gw, src_gh, src_rows = _get_tk_pcb_decoder_grid(self, image_path)
    params = params or {}
    fit_mode = str(params.get("pcb_image_fit_mode", "Dopasuj do obrysu PCB"))
    try:
        user_scale = max(0.01, min(5.0, float(params.get("pcb_image_scale", 100.0)) / 100.0))
    except Exception:
        user_scale = 1.0
    try:
        pcb_w_mm = max(0.001, float(params.get("pcb_board_w", 1.0)))
        pcb_l_mm = max(0.001, float(params.get("pcb_board_l", 1.0)))
        offset_x_mm = float(params.get("pcb_image_offset_x", 0.0))
        offset_y_mm = float(params.get("pcb_image_offset_y", 0.0))
    except Exception:
        pcb_w_mm = pcb_l_mm = 1.0
        offset_x_mm = offset_y_mm = 0.0

    if fit_mode in ("Dopasuj do obrysu PCB", "Rozciągnij do obrysu PCB"):
        draw_w = float(target_w) * user_scale
        draw_h = float(target_h) * user_scale
    else:
        fit = max(float(target_w) / sw, float(target_h) / sh) if fit_mode == "Wypełnij obrys PCB" else min(float(target_w) / sw, float(target_h) / sh)
        draw_w = sw * fit * user_scale
        draw_h = sh * fit * user_scale
    offset_x_px = offset_x_mm * (float(target_w) / pcb_w_mm)
    offset_y_px = -offset_y_mm * (float(target_h) / pcb_l_mm)
    image_left = (float(target_w) - draw_w) / 2.0 + offset_x_px
    image_top = (float(target_h) - draw_h) / 2.0 + offset_y_px

    longest = max(int(target_w), int(target_h), 1)
    desired_cells = min(230, max(120, int(round(longest * 0.58))))
    try:
        stat = Path(str(image_path)).stat()
        file_stamp = (str(Path(str(image_path)).resolve()), int(stat.st_mtime_ns), int(stat.st_size))
    except Exception:
        file_stamp = (str(image_path), 0, 0)
    param_key = (fit_mode, round(user_scale, 5), round(offset_x_mm, 5), round(offset_y_mm, 5), round(pcb_w_mm, 5), round(pcb_l_mm, 5))
    key = (file_stamp, int(target_w), int(target_h), desired_cells, param_key)
    cache = getattr(self, "_pcb_tk_mosaic_geometry_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        self._pcb_tk_mosaic_geometry_cache = cache
    cached = cache.get(key)
    background = "#dcfce7"
    if cached is None:
        max_items = 1500
        cells = desired_cells
        for _attempt in range(6):
            ratio = min(1.0, float(cells) / float(longest))
            grid_w = max(2, int(round(float(target_w) * ratio)))
            grid_h = max(2, int(round(float(target_h) * ratio)))
            rows = []
            for gy in range(grid_h):
                sample_y = (gy + 0.5) * target_h / grid_h
                row = []
                for gx in range(grid_w):
                    sample_x = (gx + 0.5) * target_w / grid_w
                    sx = (sample_x - image_left) * sw / max(draw_w, 1e-9)
                    sy = (sample_y - image_top) * sh / max(draw_h, 1e-9)
                    if sx < 0 or sy < 0 or sx >= sw or sy >= sh:
                        row.append(background)
                        continue
                    sgx = min(src_gw - 1, max(0, int(sx * src_gw / sw)))
                    sgy = min(src_gh - 1, max(0, int(sy * src_gh / sh)))
                    row.append(src_rows[sgy][sgx])
                rows.append(row)
            rects = _build_merged_mosaic_rectangles(rows, grid_w, grid_h)
            if len(rects) <= max_items or cells <= 42:
                cached = (grid_w, grid_h, rects)
                break
            factor = max(0.52, min(0.88, (max_items / max(len(rects), 1)) ** 0.5 * 0.93))
            cells = max(42, int(cells * factor))
        if cached is None:
            cached = (grid_w, grid_h, rects)
        cache[key] = cached
        if len(cache) > 18:
            for old in list(cache)[:-12]:
                cache.pop(old, None)

    grid_w, grid_h, rects = cached
    for gx0, gx1, gy0, gy1, color in rects:
        x1 = int(round(left + (gx0 * target_w) / grid_w))
        x2 = max(x1 + 1, int(round(left + (gx1 * target_w) / grid_w)))
        y1 = int(round(top + (gy0 * target_h) / grid_h))
        y2 = max(y1 + 1, int(round(top + (gy1 * target_h) / grid_h)))
        canvas.create_rectangle(
            x1, y1, x2, y2,
            fill=color, outline="", width=0,
            tags=("pcb_canvas_mosaic", "pcb_native_decoder"),
        )
    return len(rects)


def _draw_pcb_image_placeholder(self, canvas, left, top, right, bottom_px):
    """Czytelny fallback dla JPG/BMP bez Pillow — bez komunikatu na BODY."""
    canvas.create_rectangle(
        left, top, right, bottom_px,
        fill="#0b6b45", outline="#064e3b", width=1,
        tags=("pcb_canvas_placeholder",),
    )
    margin = max(3, int(min(right - left, bottom_px - top) * 0.06))
    canvas.create_rectangle(
        left + margin, top + margin, right - margin, bottom_px - margin,
        outline="#86efac", width=1,
        tags=("pcb_canvas_placeholder",),
    )
    canvas.create_text(
        (left + right) / 2, (top + bottom_px) / 2,
        text="PCB", fill="#ecfdf5", font=("Segoe UI", 9, "bold"),
        tags=("pcb_canvas_placeholder",),
    )
    return True


def _parse_ppm_rgb_bytes(data):
    """Czyta prosty PPM P6 generowany przez Tk PhotoImage.data()."""
    if not isinstance(data, (bytes, bytearray)):
        data = bytes(data)
    pos = 0
    tokens = []
    length = len(data)
    while len(tokens) < 4 and pos < length:
        while pos < length and data[pos] in b" \t\r\n":
            pos += 1
        if pos < length and data[pos] == 35:  # komentarz '#'
            while pos < length and data[pos] not in b"\r\n":
                pos += 1
            continue
        begin = pos
        while pos < length and data[pos] not in b" \t\r\n":
            pos += 1
        tokens.append(data[begin:pos])
    while pos < length and data[pos] in b" \t\r\n":
        pos += 1
    if len(tokens) != 4 or tokens[0] != b"P6":
        raise ValueError("Nieobsługiwany format danych obrazu Tk (oczekiwano PPM P6).")
    width = int(tokens[1])
    height = int(tokens[2])
    max_value = int(tokens[3])
    if width <= 0 or height <= 0 or max_value != 255:
        raise ValueError("Nieprawidłowy nagłówek PPM obrazu PCB.")
    expected = width * height * 3
    pixels = bytes(data[pos:pos + expected])
    if len(pixels) != expected:
        raise ValueError("Niepełne dane RGB obrazu PCB.")
    return width, height, pixels


def _get_native_pcb_source_rgb(self, image_path):
    """Dekoduje PNG/GIF natywnym Tk do pełnych danych RGB tylko jeden raz."""
    path = Path(str(image_path))
    stat = path.stat()
    stamp = (str(path.resolve()), int(stat.st_mtime_ns), int(stat.st_size))
    cache = getattr(self, "_pcb_native_source_rgb_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        self._pcb_native_source_rgb_cache = cache
    cached = cache.get(stamp)
    if cached is not None:
        return stamp, cached
    source = tk.PhotoImage(file=str(path))
    ppm = source.data(format="ppm")
    decoded = _parse_ppm_rgb_bytes(ppm)
    cache[stamp] = decoded
    if len(cache) > 4:
        for old_key in list(cache)[:-3]:
            cache.pop(old_key, None)
    return stamp, decoded


def _build_native_pcb_target_ppm(self, image_path, target_w, target_h, params):
    """Buduje dokładną bitmapę PCB bez Pillow i bez tysięcy obiektów Canvas."""
    stamp, (sw, sh, source_rgb) = _get_native_pcb_source_rgb(self, image_path)
    params = params or {}
    fit_mode = str(params.get("pcb_image_fit_mode", "Dopasuj do obrysu PCB"))
    try:
        user_scale = max(0.01, min(5.0, float(params.get("pcb_image_scale", 100.0)) / 100.0))
    except Exception:
        user_scale = 1.0
    try:
        pcb_w_mm = max(0.001, float(params.get("pcb_board_w", 1.0)))
        pcb_l_mm = max(0.001, float(params.get("pcb_board_l", 1.0)))
        offset_x_mm = float(params.get("pcb_image_offset_x", 0.0))
        offset_y_mm = float(params.get("pcb_image_offset_y", 0.0))
        opacity = max(0.0, min(100.0, float(params.get("pcb_image_opacity", 70.0)))) / 100.0
    except Exception:
        pcb_w_mm = pcb_l_mm = 1.0
        offset_x_mm = offset_y_mm = 0.0
        opacity = 0.70

    tw = max(2, int(target_w))
    th = max(2, int(target_h))
    if fit_mode in ("Dopasuj do obrysu PCB", "Rozciągnij do obrysu PCB"):
        draw_w = float(tw) * user_scale
        draw_h = float(th) * user_scale
    else:
        fit = max(float(tw) / sw, float(th) / sh) if fit_mode == "Wypełnij obrys PCB" else min(float(tw) / sw, float(th) / sh)
        draw_w = float(sw) * fit * user_scale
        draw_h = float(sh) * fit * user_scale
    offset_x_px = offset_x_mm * (float(tw) / pcb_w_mm)
    offset_y_px = -offset_y_mm * (float(th) / pcb_l_mm)
    image_left = (float(tw) - draw_w) / 2.0 + offset_x_px
    image_top = (float(th) - draw_h) / 2.0 + offset_y_px

    bg = (220, 252, 231)
    bg_pixel = bytes(bg)
    bg_row = bg_pixel * tw
    x_map = []
    for x in range(tw):
        sx = (x + 0.5 - image_left) * sw / max(draw_w, 1e-9)
        x_map.append(int(sx) if 0.0 <= sx < sw else -1)

    alpha = opacity
    inv_alpha = 1.0 - alpha
    out = bytearray()
    src = memoryview(source_rgb)
    for y in range(th):
        syf = (y + 0.5 - image_top) * sh / max(draw_h, 1e-9)
        if syf < 0.0 or syf >= sh:
            out.extend(bg_row)
            continue
        sy = int(syf)
        row_base = sy * sw * 3
        row = bytearray()
        append = row.extend
        for sx in x_map:
            if sx < 0:
                append(bg_pixel)
                continue
            idx = row_base + sx * 3
            if alpha >= 0.999:
                append(src[idx:idx + 3])
            else:
                append(bytes((
                    int(src[idx] * alpha + bg[0] * inv_alpha + 0.5),
                    int(src[idx + 1] * alpha + bg[1] * inv_alpha + 0.5),
                    int(src[idx + 2] * alpha + bg[2] * inv_alpha + 0.5),
                )))
        out.extend(row)
    ppm = f"P6\n{tw} {th}\n255\n".encode("ascii") + bytes(out)
    param_key = (
        fit_mode, round(user_scale, 5), round(offset_x_mm, 5),
        round(offset_y_mm, 5), round(pcb_w_mm, 5), round(pcb_l_mm, 5),
        round(opacity, 4),
    )
    return stamp, param_key, ppm


def _get_cached_pcb_photoimage(self, canvas, image_path, target_w, target_h, params):
    """Zwraca jedną ostrą bitmapę ekranową PCB, cache'owaną per rozmiar."""
    path = Path(str(image_path))
    tw = max(2, int(target_w))
    th = max(2, int(target_h))
    params = params or {}
    cache = getattr(self, "_pcb_bitmap_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        self._pcb_bitmap_cache = cache

    if PIL_AVAILABLE and Image is not None:
        stat = path.stat()
        stamp = (str(path.resolve()), int(stat.st_mtime_ns), int(stat.st_size))
        param_key = (
            str(params.get("pcb_image_fit_mode", "Dopasuj do obrysu PCB")),
            str(params.get("pcb_image_scale", 100)),
            str(params.get("pcb_image_offset_x", 0)),
            str(params.get("pcb_image_offset_y", 0)),
            str(params.get("pcb_image_rotation", 0)),
            str(params.get("pcb_image_opacity", 70)),
            bool(params.get("pcb_image_auto_crop", True)),
            bool(params.get("pcb_image_manual_crop_enabled", False)),
            str(params.get("pcb_image_manual_crop", "")),
        )
        key = ("pil_bitmap", stamp, tw, th, param_key)
        cached = cache.get(key)
        if cached is None:
            rendered = self._render_pcb_image_affine(path, tw, th, params)
            png_buffer = io.BytesIO()
            rendered.save(png_buffer, format="PNG", compress_level=1)
            png_data = base64.b64encode(png_buffer.getvalue()).decode("ascii")
            photo = tk.PhotoImage(master=canvas, data=png_data, format="png")
            cached = (photo, "pil_lanczos_bitmap")
            cache[key] = cached
    else:
        suffix = path.suffix.lower()
        if suffix not in (".png", ".gif"):
            return None, "placeholder"
        stat = path.stat()
        stamp = (str(path.resolve()), int(stat.st_mtime_ns), int(stat.st_size))
        param_key = (
            str(params.get("pcb_image_fit_mode", "Dopasuj do obrysu PCB")),
            str(params.get("pcb_image_scale", 100)),
            str(params.get("pcb_image_offset_x", 0)),
            str(params.get("pcb_image_offset_y", 0)),
            str(params.get("pcb_image_opacity", 70)),
            str(params.get("pcb_board_w", 1)),
            str(params.get("pcb_board_l", 1)),
        )
        key = ("tk_ppm_bitmap", stamp, tw, th, param_key)
        cached = cache.get(key)
        if cached is None:
            _stamp, _normalized_params, ppm = _build_native_pcb_target_ppm(
                self, path, tw, th, params
            )
            photo = tk.PhotoImage(master=canvas, data=ppm, format="PPM")
            cached = (photo, "tk_native_ppm_bitmap")
            cache[key] = cached

    if len(cache) > 24:
        for old_key in list(cache)[:-18]:
            cache.pop(old_key, None)
    photo, backend = cached
    if int(photo.width()) != tw or int(photo.height()) != th:
        raise RuntimeError(
            f"Niespójny rozmiar bitmapy PCB {photo.width()}x{photo.height()}, "
            f"oczekiwano {tw}x{th}."
        )
    return photo, backend


def draw_pcb_image_overlay(self, canvas, image_path, bbox, params=None):
    """Rysuje ostrą bitmapę PCB jako jeden element Canvas, dokładnie w bboxie PCB.

    FIX278W1698G:
    - jeden obiekt Canvas zamiast setek kafelków,
    - cache bitmap per rozmiar/zoom,
    - bez skalowania już narysowanego elementu,
    - pełna rozdzielczość docelowego bboxu.
    """
    try:
        if not image_path:
            return False
        path = Path(str(image_path))
        if not path.exists():
            canvas.create_text(
                (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2,
                text="brak pliku PCB", fill="#a00000", font=("Segoe UI", 8, "bold")
            )
            return False

        x1, y1, x2, y2 = [float(v) for v in bbox]
        left = int(round(min(x1, x2)))
        top = int(round(min(y1, y2)))
        right = int(round(max(x1, x2)))
        bottom_px = int(round(max(y1, y2)))
        target_w = max(2, right - left)
        target_h = max(2, bottom_px - top)

        photo, backend = _get_cached_pcb_photoimage(
            self, canvas, path, target_w, target_h, params or {}
        )
        if photo is None:
            self._draw_pcb_image_placeholder(canvas, left, top, right, bottom_px)
            return True

        if not hasattr(self, "_preview_image_refs"):
            self._preview_image_refs = []
        self._preview_image_refs.append(photo)
        item_id = canvas.create_image(
            left, top, image=photo, anchor="nw",
            tags=("pcb_bitmap_overlay",),
        )
        try:
            canvas.tag_lower(item_id, "pcb_board_outline")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._last_pcb_bitmap_render = {
            "bbox": (left, top, right, bottom_px),
            "target_size": (target_w, target_h),
            "items": 1,
            "backend": backend,
            "cache_entries": len(getattr(self, "_pcb_bitmap_cache", {}) or {}),
        }
        return True
    except Exception as e:
        try:
            self.log_exception("draw_pcb_image_overlay", e)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False
