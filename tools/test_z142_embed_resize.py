"""Test logiki natywnego resize bez wymagania Windows i uruchamiania Tk."""
import ast
import ctypes
from ctypes import wintypes
from pathlib import Path
from types import SimpleNamespace
import unittest

source = Path(__file__).resolve().parents[1] / 'caselab_ui/embedded_webview2.py'
tree = ast.parse(source.read_text())
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'EmbeddedWebViewer')
methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ('resize', '_host_client_size')]
# R9.12C: resize używa asynchronicznego SetWindowPos (helpery modułu).
helpers = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in ('_set_window_pos_async', '_move_window_async'))
           or (isinstance(n, ast.Assign) and any(getattr(t, 'id', '') in ('SWP_ASYNCWINDOWPOS', '_SWP_NOZORDER', '_SWP_NOACTIVATE') for t in n.targets))]
class Tests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.ok = True
        def rect(hwnd, ptr):
            ptr._obj.right, ptr._obj.bottom = 640, 800
            return True
        def move(*args):
            self.calls.append(args)
            return self.ok
        api = SimpleNamespace(GetClientRect=rect, SetWindowPos=move)
        import logging
        env = dict(ctypes=ctypes, wintypes=wintypes, os=SimpleNamespace(name='nt'), _embedding_user32=lambda: api,
                   _SWALLOWED=logging.getLogger('test'))
        for node in helpers + methods:
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), 'exec'), env)
        T = type('Viewer', (), {n.name: env[n.name] for n in methods})
        self.v = T()
        self.v.host = SimpleNamespace(winfo_id=lambda: 123, winfo_width=lambda: 300, winfo_height=lambda: 400)
        self.v.hwnd = 456
        self.v._destroyed = False
        self.v.restore = lambda: None
    def test_native_size_and_deduplication(self):
        self.v.resize()
        # SetWindowPos(hwnd, after, x, y, w, h, flags): rozmiar to argumenty 4–5,
        # a flagi zawierają SWP_ASYNCWINDOWPOS (R9.12C).
        self.assertEqual(self.calls[0][4:6], (640, 800))
        self.assertTrue(self.calls[0][6] & 0x4000)
        self.v.resize()
        self.assertEqual(len(self.calls), 1)
        self.v.resize(force=True)
        self.assertEqual(len(self.calls), 2)
    def test_failed_resize_retried(self):
        self.ok = False
        self.v.resize()
        self.ok = True
        self.v.resize()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.v._last_embedded_size, (640, 800))
    def test_destroyed_no_native_calls(self):
        self.v._destroyed = True
        self.v.resize()
        self.assertEqual(self.calls, [])
if __name__ == '__main__': unittest.main()
