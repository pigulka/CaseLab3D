"""Pomiar dekoracji Chromium bez zmiany stylów, DPI i tożsamości okna."""
import ctypes
from ctypes import wintypes
import os


def content_insets(outer, content):
    """Zwraca marginesy tylko dla dużego obszaru strony wewnątrz okna."""
    left, top, right, bottom = outer
    x1, y1, x2, y2 = content
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0 or x2 <= x1 or y2 <= y1:
        return None
    margins = (x1 - left, y1 - top, right - x2, bottom - y2)
    if any(value < 0 or value > 160 for value in margins):
        return None
    if x2 - x1 < width * 0.6 or y2 - y1 < height * 0.6:
        return None
    return margins


def chromium_content_insets(hwnd):
    """Mierzy widoczny renderer tego HWND, bez szukania innych okien Edge."""
    if os.name != "nt" or not hwnd:
        return None
    try:
        u = ctypes.windll.user32
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        u.EnumChildWindows.argtypes = [wintypes.HWND, callback_type, wintypes.LPARAM]
        u.EnumChildWindows.restype = wintypes.BOOL
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowRect.restype = wintypes.BOOL
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.IsWindowVisible.restype = wintypes.BOOL
        outer = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(outer)):
            return None
        bounds = (outer.left, outer.top, outer.right, outer.bottom)
        candidates = []

        @callback_type
        def visit(child, unused):
            name = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(child, name, 256)
            if name.value != "Chrome_RenderWidgetHostHWND" or not u.IsWindowVisible(child):
                return True
            rect = wintypes.RECT()
            if u.GetWindowRect(child, ctypes.byref(rect)):
                margins = content_insets(bounds, (rect.left, rect.top, rect.right, rect.bottom))
                if margins is not None:
                    candidates.append(((rect.right - rect.left) * (rect.bottom - rect.top), margins))
            return True

        u.EnumChildWindows(hwnd, visit, 0)
        return max(candidates, key=lambda item: item[0])[1] if candidates else None
    except (OSError, ValueError, AttributeError):
        return None
