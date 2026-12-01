# -*- coding: utf-8 -*-
"""R9.1B10 — regresja NameError safe_filename w ścieżce eksportu STL."""

from caselab_runtime.export_execution_parts.stl_selection import StlSelectionMixin


class _Entry:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def delete(self, *_args):
        self.value = ""

    def insert(self, *_args):
        self.value = str(_args[-1])


class _Owner:
    pass


def _owner(value):
    obj = _Owner()
    obj.file_name_entry = _Entry(value)
    return obj


def test_get_base_filename_is_defined_and_sanitizes_windows_chars():
    owner = _owner('test:projekt?A')
    assert StlSelectionMixin.get_base_filename(owner) == 'test_projekt_A'


def test_get_base_filename_keeps_default_for_empty_name():
    owner = _owner('')
    assert StlSelectionMixin.get_base_filename(owner) == 'obudowa'


def test_get_base_filename_still_collapses_accidental_double_name():
    owner = _owner('obudowa_v02obudowa_v02')
    assert StlSelectionMixin.get_base_filename(owner) == 'obudowa_v02'
    assert owner.file_name_entry.get() == 'obudowa_v02'
