"""Prymitywy renderowania obrysu obudowy i otworów na Canvas."""

import math


def draw_case_shape(canvas, x, y, w, h, style, radius, outline, *, rect_from_center, rounded_rect_points, chamfer_rect_points, width=2, dash=None, fill=""):
    """Rysuje obrys obudowy zgodny ze stylem narożników."""
    if style == "round" and radius > 0:
        return canvas.create_polygon(rounded_rect_points(x, y, w, h, radius), outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
    if style == "chamfer" and radius > 0:
        return canvas.create_polygon(chamfer_rect_points(x, y, w, h, radius), outline=outline, fill=fill or "", width=width, dash=dash)
    return canvas.create_rectangle(*rect_from_center(x, y, w, h), outline=outline, fill=fill or "", width=width, dash=dash)


def draw_hole_shape(canvas, x, y, w, h, hole_type, radius, outline, *, rect_from_center, rounded_rect_points, poly_points_from_mm, usb_b_points, trapezoid_points, width=2, dash=None, fill=""):
    """Rysuje obsługiwane kształty otworów bez zależności od CaseLabApp."""
    hole_type = str(hole_type or "rectangle").strip().lower()
    if hole_type == "circle":
        d = w
        return canvas.create_oval(*rect_from_center(x, y, d, d), outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "oval":
        return canvas.create_oval(*rect_from_center(x, y, w, h), outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "slot":
        return canvas.create_polygon(rounded_rect_points(x, y, w, h, min(w, h) / 2), outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
    if hole_type == "rounded" and radius > 0:
        return canvas.create_polygon(rounded_rect_points(x, y, w, h, radius), outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
    if hole_type == "hexagon":
        pts = [x, y-h/2, x+w/2, y-h/4, x+w/2, y+h/4, x, y+h/2, x-w/2, y+h/4, x-w/2, y-h/4]
        return canvas.create_polygon(pts, outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "diamond":
        return canvas.create_polygon([x, y-h/2, x+w/2, y, x, y+h/2, x-w/2, y], outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "cross":
        a = canvas.create_rectangle(*rect_from_center(x, y, w, max(h*0.34, 1)), outline=outline, fill=fill or "", width=width, dash=dash)
        canvas.create_rectangle(*rect_from_center(x, y, max(w*0.34, 1), h), outline=outline, fill=fill or "", width=width, dash=dash)
        return a
    if hole_type == "keyhole":
        d = min(w, h*0.58)
        a = canvas.create_oval(*rect_from_center(x, y-h*0.22, d, d), outline=outline, fill=fill or "", width=width, dash=dash)
        canvas.create_rectangle(*rect_from_center(x, y+h*0.2, max(w*0.38,1), h*0.55), outline=outline, fill=fill or "", width=width, dash=dash)
        return a
    if hole_type in {"fan_post_ring", "fan_support_ring", "fan_air_duct", "fan_filter_frame", "fan_filter_seat"}:
        d = min(w, h); inner = max(radius * 2, d * 0.25)
        a = canvas.create_oval(*rect_from_center(x, y, d, d), outline=outline, fill=fill or "", width=max(width, 2), dash=dash)
        canvas.create_oval(*rect_from_center(x, y, inner, inner), outline=outline, fill="", width=max(width, 2), dash=dash)
        return a
    if hole_type in {"fan_grill_cross", "fan_grill_rings", "fan_grill_honeycomb", "fan_grill_slats"}:
        d = min(w, h)
        result = canvas.create_oval(*rect_from_center(x, y, d, d), outline=outline, fill="", width=max(width,2), dash=dash)
        if hole_type == "fan_grill_cross":
            bar=max(d*0.10,1.2)
            canvas.create_rectangle(*rect_from_center(x,y,bar,d),outline=outline,fill=fill or "",width=width)
            canvas.create_rectangle(*rect_from_center(x,y,d,bar),outline=outline,fill=fill or "",width=width)
            canvas.create_oval(*rect_from_center(x,y,max(d*0.20,4),max(d*0.20,4)),outline=outline,fill=fill or "",width=width)
        elif hole_type == "fan_grill_rings":
            for frac in (0.72,0.43,0.18):
                dd=d*frac; canvas.create_oval(*rect_from_center(x,y,dd,dd),outline=outline,fill="",width=max(width,2))
            canvas.create_line(x,y-d/2,x,y+d/2,fill=outline,width=max(width,2)); canvas.create_line(x-d/2,y,x+d/2,y,fill=outline,width=max(width,2))
        elif hole_type == "fan_grill_honeycomb":
            cell=max(d/6.2,3.2); px0=cell*1.55; py0=cell*1.34
            for row in range(-4,5):
                for col in range(-4,5):
                    cx=x+col*px0+(0 if row%2==0 else px0/2); cy=y+row*py0
                    if (cx-x)**2+(cy-y)**2 <= (d/2-cell/2)**2:
                        pts=[]
                        for k in range(6):
                            a=math.radians(60*k); pts.extend([cx+(cell/2)*math.cos(a),cy+(cell/2)*math.sin(a)])
                        canvas.create_polygon(pts,outline=outline,fill="",width=1)
        else:
            slot_h=max(d*0.095,1.4); pitch=slot_h*2.05; yy=-d/2
            while yy<=d/2:
                half=(max((d/2)**2-yy**2,0))**0.5
                if half>slot_h: canvas.create_line(x-half,y+yy,x+half,y+yy,fill=outline,width=max(int(slot_h),1))
                yy+=pitch
        return result
    if hole_type == "usb_b":
        return canvas.create_polygon(poly_points_from_mm(usb_b_points(x, y, w, h)), outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "mini_usb":
        return canvas.create_polygon(poly_points_from_mm(trapezoid_points(x, y, w, w * 0.82, h)), outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "micro_usb":
        return canvas.create_polygon(poly_points_from_mm(trapezoid_points(x, y, w, w * 0.76, h)), outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type in {"hdmi", "mini_hdmi", "micro_hdmi"}:
        return canvas.create_polygon(poly_points_from_mm(trapezoid_points(x, y, w, w * 0.72, h)), outline=outline, fill=fill or "", width=width, dash=dash)
    if hole_type == "db9":
        return canvas.create_polygon(poly_points_from_mm(trapezoid_points(x, y, w, w * 0.78, h)), outline=outline, fill=fill or "", width=width, dash=dash, smooth=bool(radius > 0))
    if hole_type == "rj45":
        result = canvas.create_polygon(rounded_rect_points(x, y + h * 0.04, w, h * 0.86, min(1.2, min(w, h) / 8)), outline=outline, fill=fill or "", width=width, smooth=True, dash=dash)
        canvas.create_rectangle(*rect_from_center(x, y - h * 0.43, w * 0.42, h * 0.22), outline=outline, width=width, dash=dash)
        return result
    return canvas.create_rectangle(*rect_from_center(x, y, w, h), outline=outline, fill=fill or "", width=width, dash=dash)
