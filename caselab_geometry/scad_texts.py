"""R3.6 — generator tekstów OpenSCAD.

Wydzielony z ``scad_generation.py`` bez zmiany kontraktu tekstowego SCAD.
"""

def scad_escape_text(value):
    """Bezpieczny tekst do stringa OpenSCAD."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def texts_to_scad(text_items, params=None):
    """Zamienia listę napisów na fragmenty OpenSCAD."""
    params = params or {}
    body_cut = []
    body_raised = []
    bottom_raised = []
    lid_cut = []
    lid_raised = []
    front_panel_cut = []
    front_panel_raised = []
    back_panel_cut = []
    back_panel_raised = []

    for item in text_items or []:
        if not item.get("enabled", True):
            continue

        txt = scad_escape_text(item.get("text", "TEXT"))
        wall = str(item.get("wall", "lid")).strip().lower()
        mode = str(item.get("mode", "raised")).strip().lower()
        if mode not in ["raised", "engraved", "cut"]:
            mode = "raised"

        x = float(item.get("x", 0))
        y = float(item.get("y", 0))
        z = float(item.get("z", 10))
        size = max(float(item.get("size", 6)), 0.1)
        depth = max(float(item.get("depth", 1)), 0.01)
        rot = float(item.get("rotate", 0))
        font = scad_escape_text(item.get("font", "Liberation Sans"))
        align = str(item.get("align", "center")).strip().lower()
        if align not in ["left", "center", "right"]:
            align = "center"

        comment = f'// tekst: {txt} / {mode}'

        if wall == "panel_front":
            if str(params.get("front_panel_mount", "")).strip().lower() == "scalony — udawany panel w ścianie":
                if mode == "raised":
                    body_raised.append(f'{comment} / panel scalony\n    text_raised_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false);')
                else:
                    cut_through = "true" if mode == "cut" else "false"
                    body_cut.append(f'{comment} / panel scalony\n        text_cut_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false, {cut_through});')
            else:
                px = x - float(params.get("front_panel_x", 0))
                pz = z - float(params.get("front_panel_z", 0))
                if mode == "raised":
                    front_panel_raised.append(f'{comment}\n        panel_text_raised("{txt}", {px}, {pz}, {size}, {depth}, {rot}, "{font}", "{align}", false);')
                else:
                    cut_through = "true" if mode == "cut" else "false"
                    front_panel_cut.append(f'{comment}\n            panel_text_cut("{txt}", {px}, {pz}, {size}, {depth}, {rot}, "{font}", "{align}", false, {cut_through});')
            continue

        if wall == "panel_back":
            if str(params.get("back_panel_mount", "")).strip().lower() == "scalony — udawany panel w ścianie":
                if mode == "raised":
                    body_raised.append(f'{comment} / panel scalony\n    text_raised_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true);')
                else:
                    cut_through = "true" if mode == "cut" else "false"
                    body_cut.append(f'{comment} / panel scalony\n        text_cut_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true, {cut_through});')
            else:
                px = x - float(params.get("back_panel_x", 0))
                pz = z - float(params.get("back_panel_z", 0))
                if mode == "raised":
                    back_panel_raised.append(f'{comment}\n        panel_text_raised("{txt}", {px}, {pz}, {size}, {depth}, {rot}, "{font}", "{align}", true);')
                else:
                    cut_through = "true" if mode == "cut" else "false"
                    back_panel_cut.append(f'{comment}\n            panel_text_cut("{txt}", {px}, {pz}, {size}, {depth}, {rot}, "{font}", "{align}", true, {cut_through});')
            continue

        if wall == "front":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false, {cut_through});')
        elif wall == "back":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_front_back("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true, {cut_through});')
        elif wall == "left":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_left_right("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_left_right("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false, {cut_through});')
        elif wall == "right":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_left_right("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_left_right("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true, {cut_through});')
        elif wall == "front_inside":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_front_back_inside("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_front_back_inside("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false, {cut_through});')
        elif wall == "back_inside":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_front_back_inside("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_front_back_inside("{txt}", {x}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true, {cut_through});')
        elif wall == "left_inside":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_left_right_inside("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_left_right_inside("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", false, {cut_through});')
        elif wall == "right_inside":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_left_right_inside("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true);')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_left_right_inside("{txt}", {y}, {z}, {size}, {depth}, {rot}, "{font}", "{align}", true, {cut_through});')
        elif wall == "bottom_inside":
            if mode == "raised":
                body_raised.append(f'{comment}\n    text_raised_bottom_inside("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}");')
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_bottom_inside("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}", {cut_through});')
        elif wall == "lid":
            if mode == "raised":
                lid_raised.append(f'{comment}\n        text_raised_lid("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}");')
            else:
                cut_through = "true" if mode == "cut" else "false"
                lid_cut.append(f'{comment}\n        text_cut_lid("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}", {cut_through});')

        elif wall == "lid_inside":
            # FIX271ZZ: tekst spodniej strony pokrywki nie moze trafiac na zewnetrzny LID.
            if mode == "raised":
                lid_raised.append(f'{comment}\n        text_raised_lid_inside("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}");')
            else:
                cut_through = "true" if mode == "cut" else "false"
                lid_cut.append(f'{comment}\n        text_cut_lid_inside("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}", {cut_through});')
        elif wall == "bottom":
            # FIX239L: tekst na spodzie body musi trafić do SCAD.
            if mode == "raised":
                bottom_line = f'{comment}\n    text_raised_bottom("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}");'
                body_raised.append(bottom_line)
                bottom_raised.append(bottom_line)
            else:
                cut_through = "true" if mode == "cut" else "false"
                body_cut.append(f'{comment}\n        text_cut_bottom("{txt}", {x}, {y}, {size}, {depth}, {rot}, "{font}", "{align}", {cut_through});')

    return {
        "body_text_cut_scad": "\n\n        ".join(body_cut) if body_cut else "// brak tekstów wycinanych/wklęsłych na obudowie",
        "body_text_raised_scad": "\n\n    ".join(body_raised) if body_raised else "// brak tekstów wypukłych na obudowie",
        "bottom_text_raised_scad": "\n\n            ".join(bottom_raised) if bottom_raised else "// brak wypukłych tekstów na zewnętrznym BOTTOM",
        "lid_text_cut_scad": "\n\n        ".join(lid_cut) if lid_cut else "// brak tekstów wycinanych/wklęsłych na pokrywce",
        "lid_text_raised_scad": "\n\n        ".join(lid_raised) if lid_raised else "// brak tekstów wypukłych na pokrywce",
        "front_panel_text_cut_scad": "\n\n            ".join(front_panel_cut) if front_panel_cut else "// brak tekstów wycinanych/wklęsłych w panelu front",
        "front_panel_text_raised_scad": "\n\n        ".join(front_panel_raised) if front_panel_raised else "// brak tekstów wypukłych na panelu front",
        "back_panel_text_cut_scad": "\n\n            ".join(back_panel_cut) if back_panel_cut else "// brak tekstów wycinanych/wklęsłych w panelu back",
        "back_panel_text_raised_scad": "\n\n        ".join(back_panel_raised) if back_panel_raised else "// brak tekstów wypukłych na panelu back",
    }
