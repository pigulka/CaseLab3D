from __future__ import annotations

import os
from pathlib import Path

import pytest

# R9.11B: testy nie mogą zmieniać dostarczanych plików web/runtime/*.json.
# Zmienna jest ustawiana przy imporcie conftest, czyli zanim moduły testów
# zaimportują caselab_web_server (który czyta ją jednorazowo jako RUNTIME).
_TEST_RUNTIME_DIR = None
if not os.environ.get("CASELAB_WEB_RUNTIME_DIR"):
    import tempfile

    _TEST_RUNTIME_DIR = tempfile.TemporaryDirectory(prefix="caselab_test_runtime_")
    os.environ["CASELAB_WEB_RUNTIME_DIR"] = _TEST_RUNTIME_DIR.name


def pytest_unconfigure(config):
    if _TEST_RUNTIME_DIR is not None:
        _TEST_RUNTIME_DIR.cleanup()


@pytest.fixture(autouse=True)
def isolate_process_environment_and_cwd():
    """Prevent one test from contaminating the process state of the next test.

    Tests are allowed to change ``os.environ`` or the working directory while
    they run.  R1.3 restores both pieces of process-global state afterwards so
    direct mutations cannot leak across test boundaries.
    """

    original_env = dict(os.environ)
    original_cwd = Path.cwd()

    # Neutralize external interpreter/test-runner injection for the duration
    # of each test. Child Python processes inherit this sanitized environment.
    blocked_exact = {
        "PYTHONSTARTUP",
        "PYTHONHOME",
        "PYTHONPATH",
        "PYTEST_ADDOPTS",
        "PYTEST_PLUGINS",
    }
    for name in tuple(os.environ):
        if name in blocked_exact or name.startswith("CUA_DD_"):
            os.environ.pop(name, None)

    try:
        yield
    finally:
        # Remove variables introduced by the test, then restore variables that
        # were changed or deleted.  This preserves the os.environ mapping
        # object itself, which is safer for code holding a reference to it.
        for name in tuple(os.environ):
            if name not in original_env:
                os.environ.pop(name, None)
        for name, value in original_env.items():
            if os.environ.get(name) != value:
                os.environ[name] = value

        if Path.cwd() != original_cwd:
            os.chdir(original_cwd)
