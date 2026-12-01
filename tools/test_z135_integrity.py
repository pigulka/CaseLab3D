"""Z135: regresje danych, formularzy i rzeczywistych procesów eksportu (bez GUI)."""
import copy
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from caselab_core.async_exporter import AsyncExporter, AsyncExportJob, AsyncExportResult
from caselab_core.project_repository import ProjectRepository, ProjectRepositoryError
from caselab_app.foundation import parse_float
from caselab_core.element_edit import merge_element_fields
from caselab_runtime.parameter_edit_history import (
    _impl__get_active_text_editor_index, _impl_collect_pending_element_editor_changes,
    _impl_commit_active_hole_editor_before_save)
from caselab_runtime.preview_state_refresh import _impl_live_update_preview
from caselab_runtime.surface_elements.text_editor import TextEditorMixin
from test_z132_hole_dimensions import make_app

class UI:
    def __init__(self): self.calls = []
    def call_later(self, delay, cb): self.calls.append(cb)

class IntegrityTests(unittest.TestCase):
    def test_numbers(self):
        for value in ('nan', 'NaN', 'inf', '-inf', '1e309', '1e308*10', '1/0'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_float(value, 'W')
        self.assertEqual(parse_float('0-17', 'X'), -17)
        self.assertEqual(parse_float('2,5+1', 'X'), 3.5)

    def test_repository(self):
        repo = ProjectRepository()
        for data in ({'holes':[42]}, {'texts':[None]}, {'a':{'b':[float('nan')]}}, {'x':float('inf')}):
            with self.subTest(data=data), self.assertRaises(ProjectRepositoryError):
                repo.serialize_project_dict(data)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'project.json'
            repo.save_project_dict({'holes':[{'w':6}], 'texts':[]}, p)
            original = p.read_bytes()
            with patch('caselab_core.project_repository.os.replace', side_effect=OSError('disk')):
                with self.assertRaises(OSError): repo.save_project_dict({'holes':[]}, p)
            self.assertEqual(p.read_bytes(), original)
            self.assertEqual(repo.load_project_dict(p)['holes'][0]['w'], 6)
            p.write_text('{"width": NaN}')
            with self.assertRaises(ProjectRepositoryError): repo.load_project_dict(p)

    def test_hole_manual_and_lock(self):
        app = make_app('rect')
        app.holes[0].update(enabled=False, _ui_hidden=True, custom_metadata={'a':1})
        app.hole_w.set('6')
        app.execute_hole_primary_action()
        self.assertEqual(app.holes[0]['w'], 6)
        self.assertFalse(app.holes[0]['enabled'])
        self.assertTrue(app.holes[0]['_ui_hidden'])
        self.assertEqual(app.holes[0]['custom_metadata'], {'a':1})
        app.holes[0]['locked'] = True
        before = copy.deepcopy(app.holes)
        app.hole_w.set('9')
        # R6.3a: runtime UI jest lazy bridge'em; patchujemy resolver zamiast
        # mutować proxy modułu Tkinter.
        fake_messagebox = SimpleNamespace(showerror=lambda *args, **kwargs: None)
        with patch('caselab_runtime.ui_bridge._resolve', return_value=fake_messagebox):
            app.execute_hole_primary_action()
        self.assertEqual(app.holes, before)

    def test_hole_live_and_save(self):
        app = make_app('rect')
        app.live_edit_hole = SimpleNamespace(get=lambda:True)
        app._remember_active_hole_identity = lambda *a:None
        app.holes[0].update(enabled=False, custom_metadata=99)
        app.hole_w.set('7')
        _impl_live_update_preview(app)
        self.assertEqual(app.holes[0]['w'], 7)
        self.assertFalse(app.holes[0]['enabled'])
        app.holes[0]['locked'] = True
        before = copy.deepcopy(app.holes)
        app.hole_w.set('9')
        _impl_live_update_preview(app)
        self.assertEqual(app.holes, before)
        with self.assertRaises(ValueError): _impl_commit_active_hole_editor_before_save(app)
        app.holes[0]['locked'] = False
        self.assertTrue(_impl_commit_active_hole_editor_before_save(app))
        self.assertEqual(app.holes[0]['w'], 9)
        self.assertEqual(app.holes[0]['custom_metadata'], 99)
        self.assertFalse(app.holes[0]['enabled'])

    def test_text_target_metadata_and_reorder(self):
        items = [dict(text='A', wall='lid', _core_id='A'),
                 dict(text='B', wall='lid', _core_id='B', enabled=False, custom=123)]
        app = SimpleNamespace(text_items=items, editing_text_index=1,
            texts_tree=SimpleNamespace(selection=lambda:('0','1')),
            _project_edit_is_locked=lambda:False,
            read_text_fields=lambda:dict(text='B edited', wall='lid', enabled=True),
            normalize_text_wall_name=lambda v:v)
        app._get_active_text_editor_index = lambda:_impl__get_active_text_editor_index(app)
        for name in ('push_undo_state','warn_surface_context_mismatch','warn_projection_context_mismatch',
                     'set_text_fields','apply_text_surface_preview_mode','refresh_texts_tree',
                     'select_text_index','draw_preview','write_log','log_text_operation_details',
                     'warn_operation_can_be_undone'):
            setattr(app, name, lambda *a,**k:None)
        TextEditorMixin.update_selected_text(app)
        self.assertEqual(items[0]['text'], 'A')
        self.assertEqual(items[1]['text'], 'B edited')
        self.assertEqual(items[1]['_core_id'], 'B')
        self.assertEqual(items[1]['custom'], 123)
        self.assertFalse(items[1]['enabled'])
        app._text_editor_identity = dict(ref=items[1], core_id='B', index=1)
        items.reverse()
        self.assertEqual(app._get_active_text_editor_index(), 0)
        items.pop(0)
        self.assertIsNone(app._get_active_text_editor_index())

    def test_pending_and_unlock(self):
        old = dict(text='B', locked=True, enabled=False, custom=9)
        self.assertEqual(merge_element_fields(old, dict(text='B', locked=False, enabled=True), 'text'),
                         dict(old, locked=False))
        with self.assertRaises(ValueError):
            merge_element_fields(old, dict(text='changed', locked=False), 'text')
        app = SimpleNamespace(holes=[dict(w=4, locked=True)], text_items=[],
            _get_active_hole_editor_index=lambda:0, _get_active_text_editor_index=lambda:None,
            read_hole_fields=lambda:dict(w=8, enabled=True))
        pending, errors = _impl_collect_pending_element_editor_changes(app)
        self.assertEqual(pending, [])
        self.assertTrue(errors)

class LifecycleTests(unittest.TestCase):
    def test_close_waits_for_worker_without_blocking_tk(self):
        from caselab_runtime.workspace_lifecycle_shortcuts import _impl_on_close
        state = {"alive":True, "destroyed":False, "shutdown":False}
        callbacks = []
        def shutdown(cancel): state["shutdown"] = cancel
        def destroy(): state["destroyed"] = True
        app = SimpleNamespace(
            commit_active_parameter_edit_for_undo=lambda:None,
            has_unsaved_project_changes=lambda:False,
            update_idletasks=lambda:None, save_window_layout=lambda:None,
            destroy=destroy, after=lambda delay,cb:callbacks.append(cb),
            async_exporter=SimpleNamespace(shutdown=shutdown,
                worker=SimpleNamespace(is_alive=lambda:state["alive"])))
        with patch('caselab_ui.preview.live_mini3d_interaction.shutdown_live_mini3d_interaction'):
            _impl_on_close(app)
        self.assertTrue(state["shutdown"])
        self.assertFalse(state["destroyed"])
        state["alive"] = False
        callbacks.pop()()
        self.assertTrue(state["destroyed"])

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'model.stl'
        self.path.write_text('ORIGINAL')
        self.ui = UI()
        self.exporter = AsyncExporter(self.ui)
    def tearDown(self):
        self.exporter.shutdown()
        self.exporter.worker.join(8)
        self.assertFalse(self.exporter.worker.is_alive())
        self.tmp.cleanup()
    def command(self, script): return [sys.executable, '-S', '-c', script, '-o', str(self.path)]
    def run_job(self, scripts, timeout=8, validator=None):
        job = AsyncExportJob('stl', [self.command(s) for s in scripts], self.path,
                             timeout, lambda r:None, validator=validator)
        self.exporter.submit(job)
        self.exporter.queue.join()
        return self.exporter.stats()['history'][-1]
    def test_failure_timeout_validator_and_success(self):
        write = "import pathlib,sys;pathlib.Path(sys.argv[2]).write_text('NEW')"
        for scripts,timeout,validator in (([write+';sys.exit(1)'],8,None),
                (['import time;time.sleep(2)'],0.1,None),
                ([write],8,lambda p:(False,'invalid'))):
            result = self.run_job(scripts, timeout, validator)
            self.assertFalse(result.success)
            self.assertEqual(self.path.read_text(), 'ORIGINAL')
            self.assertEqual(list(Path(self.tmp.name).iterdir()), [self.path])
        result = self.run_job(['import sys;sys.exit(1)', write])
        self.assertTrue(result.success)
        self.assertEqual(result.command_index, 2)
        self.assertEqual(result.output_path, self.path)
        self.assertEqual(self.path.read_text(), 'NEW')
    def test_callback_exception(self):
        seen = []
        self.exporter._after(lambda:1/0)
        self.exporter._after(lambda:seen.append(True))
        with self.assertLogs('caselab_core.async_exporter', level='ERROR'):
            self.exporter._drain_ui_callbacks()
        self.assertEqual(seen, [True])
        self.assertEqual(len(self.ui.calls), 2)
    def test_shutdown_cancels_queue_and_process(self):
        entered = threading.Event()
        original = self.exporter._run_command
        def run(job, cmd):
            entered.set()
            return original(job, cmd)
        self.exporter._run_command = run
        for script in ('import time;time.sleep(20)', "import pathlib,sys;pathlib.Path(sys.argv[2]).write_text('BAD')"):
            self.exporter.submit(AsyncExportJob('stl', [self.command(script)], self.path, 30, lambda r:None))
        self.assertTrue(entered.wait(2))
        self.exporter.shutdown()
        self.exporter.worker.join(8)
        self.assertFalse(self.exporter.worker.is_alive())
        self.assertEqual(self.path.read_text(), 'ORIGINAL')
        self.assertEqual(self.exporter.stats()['cancelled'], 2)
        with self.assertRaises(RuntimeError):
            self.exporter.submit(AsyncExportJob('stl', [], self.path, 1, lambda r:None))
    def test_cancel_at_validation(self):
        def validator(p):
            self.exporter.cancel_current()
            return True, ''
        result = self.run_job(["import pathlib,sys;pathlib.Path(sys.argv[2]).write_text('NEW')"], validator=validator)
        self.assertTrue(result.cancelled)
        self.assertEqual(self.path.read_text(), 'ORIGINAL')

if __name__ == '__main__': unittest.main(verbosity=2)
