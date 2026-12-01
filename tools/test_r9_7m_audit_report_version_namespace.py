# -*- coding: utf-8 -*-
"""R9.7M: raport audytu musi mieć jawnie dostępny APP_VERSION_LABEL."""

from pathlib import Path

from caselab_runtime.project_audit import ProjectAuditController


class _DummyApp:
    APP_VERSION_LABEL = "CaseLab 3D TEST"
    current_project_path = "C:/projekty/test.caselab.json"

    def __init__(self):
        self.logs = []

    def write_log(self, text):
        self.logs.append(str(text))


def test_write_audit_report_files_has_version_namespace(tmp_path):
    app = _DummyApp()
    controller = ProjectAuditController(app)
    txt_path, html_path = controller.write_audit_report_files(
        "OK: test raportu",
        report_dir=tmp_path,
        base_name="test",
    )

    assert txt_path is not None
    assert html_path is not None
    assert Path(txt_path).exists()
    assert Path(html_path).exists()

    text = Path(txt_path).read_text(encoding="utf-8")
    # Wersja pochodzi z autorytatywnego modułu version_info, nie z przypadkowego
    # globalnego namespace głównej aplikacji. Najważniejszy kontrakt: brak NameError.
    assert "Wersja programu:" in text
    assert "OK: test raportu" in text


def test_project_audit_imports_version_label_explicitly():
    source = Path('caselab_runtime/project_audit.py').read_text(encoding='utf-8')
    assert 'from caselab_core.version_info import APP_VERSION_LABEL' in source
