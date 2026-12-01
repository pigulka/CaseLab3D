"""R9.7K — regresja protokołu Tk dla kontrolerów runtime używanych jako parent."""
from __future__ import annotations

from caselab_app.runtime_controller_registry import _TkControllerParentProxy


class _Host:
    def __init__(self):
        self.tk = object()
        self._w = "."
        self.children = {}
        self._last_child_ids = None
        self.options_calls = []
        self.register_calls = []

    def _root(self):
        return self

    def _options(self, cnf, kw=None):
        self.options_calls.append((cnf, kw))
        return ("-parent", ".")

    def _register(self, func, subst=None, needcleanup=1):
        self.register_calls.append((func, subst, needcleanup))
        return "pycmd"

    def __str__(self):
        return "."


class _ControllerBase:
    def __init__(self, host):
        self.app = host
        self.normal_value = None


class _SafeController(_TkControllerParentProxy, _ControllerBase):
    pass


def test_proxy_delegates_commondialog_options_to_real_tk_host():
    host = _Host()
    controller = _SafeController(host)
    result = controller._options({"parent": controller})
    assert result == ("-parent", ".")
    assert host.options_calls and host.options_calls[0][0]["parent"] is controller


def test_proxy_exposes_child_bookkeeping_required_by_toplevel_master():
    host = _Host()
    controller = _SafeController(host)
    assert controller.children is host.children
    assert controller._last_child_ids is None
    controller._last_child_ids = {"toplevel": 2}
    assert host._last_child_ids == {"toplevel": 2}


def test_proxy_delegates_callback_registration_without_generic_host_fallback():
    host = _Host()
    controller = _SafeController(host)
    marker = lambda: None
    assert controller._register(marker) == "pycmd"
    assert host.register_calls[0][0] is marker


def test_proxy_keeps_regular_controller_assignment_semantics():
    host = _Host()
    controller = _SafeController(host)
    controller.normal_value = 42
    assert controller.normal_value == 42
    assert not hasattr(host, "normal_value")


def test_real_export_controller_proxy_satisfies_tk_master_protocol():
    import tkinter as tk
    from caselab_app.runtime_controller_registry import RuntimeControllerRegistryMixin
    from caselab_runtime.export_context import ExportExecutionContext, NullExportUI
    from caselab_runtime.export_execution import ExportExecutionController

    root = tk.Tk()
    root.withdraw()
    try:
        safe_cls = RuntimeControllerRegistryMixin._tk_parent_safe_controller_class(
            ExportExecutionController
        )
        controller = safe_cls(ExportExecutionContext.from_host(root, ui=NullExportUI()))

        # To jest dokładnie ścieżka, której brak ujawnił Windows/Python 3.14:
        # commondialog.Message.show() wywołuje master._options(...).
        opts = controller._options({"parent": controller})
        assert "-parent" in opts
        assert str(controller) == str(root)

        # Druga historyczna ścieżka: tk.Toplevel(self). Proxy ma być pełnym
        # minimalnym masterem Tk, a licznik dzieci ma pozostać własnością hosta.
        child = tk.Toplevel(controller)
        child.withdraw()
        assert child.master is controller
        assert child._name in root.children
        child.destroy()
    finally:
        root.destroy()
