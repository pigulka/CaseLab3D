"""Z150: cykl życia panelu i scalanie zdarzeń bez uruchamiania Windows/Tk."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

path = Path(__file__).resolve().parents[1] / 'caselab_ui/embedded_webview2.py'
tree = ast.parse(path.read_text())
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'EmbeddedWebViewer')
methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ('request_resize','_flush_resize','_on_map','_on_configure','stop')]
env = {'os': SimpleNamespace(name='test')}
for n in methods:
    exec(compile(ast.Module(body=[n], type_ignores=[]), str(path), 'exec'), env)
Viewer = type('Viewer', (), {n.name: env[n.name] for n in methods})

class PanelRestoreTests(unittest.TestCase):
    def setUp(self):
        self.v = Viewer()
        self.v.hwnd = 4
        self.v.ready = True
        self.v._destroyed = False
        self.v._resize_after = None
        self.jobs = {}
        self.resizes = []
        self.unbound = []
        self.serial = 0
        def after(delay, callback):
            self.serial += 1
            self.jobs[self.serial] = callback
            return self.serial
        self.v.app = SimpleNamespace(after=after, after_cancel=lambda key: self.jobs.pop(key, None))
        self.v.host = SimpleNamespace(unbind=lambda *args: self.unbound.append(args))
        self.v.resize = lambda **kwargs: self.resizes.append(kwargs['force'])
    def flush(self):
        jobs = list(self.jobs.values()); self.jobs.clear()
        for job in jobs: job()
    def test_map_force_survives_configure_burst(self):
        self.v._on_map(SimpleNamespace(widget=self.v.host))
        for _ in range(20): self.v._on_configure()
        self.assertEqual(len(self.jobs), 1)
        self.flush()
        self.assertEqual(self.resizes, [True])
        self.v._on_configure(); self.flush()
        self.assertEqual(self.resizes, [True, False])
    def test_other_widget_map_ignored(self):
        self.v._on_map(SimpleNamespace(widget=object()))
        self.assertFalse(self.jobs)
    def test_schedule_failure_keeps_force(self):
        def fail(*args): raise RuntimeError('scheduler unavailable')
        self.v.app.after = fail
        self.v.request_resize(force=True)
        self.assertEqual(self.resizes, [True])
        self.assertFalse(self.v._resize_force_pending)
    def test_stop_cancels_pending_job_and_unbinds(self):
        self.v._bind_id, self.v._map_bind_id = 'configure-id', 'map-id'
        self.v._poll_after = self.v._health_after = self.v._server_after = None
        self.v.process = None
        self.v.request_resize(force=True)
        self.v.stop()
        self.assertFalse(self.jobs)
        self.assertEqual(self.unbound, [('<Configure>', 'configure-id'), ('<Map>', 'map-id')])
        self.v._on_map(); self.v._on_configure()
        self.assertFalse(self.jobs)
        self.assertFalse(self.resizes)
if __name__ == '__main__': unittest.main()
