"""Importing Rich must survive a cwd that cannot be read.

``rich/__init__.py`` records the cwd at import time so ``rich.traceback`` can turn a
relative filename in a frame back into an absolute one. A deleted cwd was already
handled; a cwd that exists but is unreadable was not, and made ``import rich`` the
thing that failed for any CLI that merely depends on Rich.
"""

import importlib
import os
from unittest import mock

import pytest

import rich


@pytest.fixture(autouse=True)
def _restore_rich():
    """Reloading ``rich`` rebinds its module globals, including the shared console.

    Without this, a reload here would drop the console other tests in the session
    have already configured, and the failure would surface far from this file.
    """
    console = rich._console
    import_cwd = rich._IMPORT_CWD
    yield
    importlib.reload(rich)
    rich._console = console
    rich._IMPORT_CWD = import_cwd


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(FileNotFoundError(2, "No such file or directory"), id="deleted"),
        pytest.param(PermissionError(1, "Operation not permitted"), id="eperm"),
        pytest.param(PermissionError(13, "Permission denied"), id="eacces"),
        pytest.param(OSError(5, "Input/output error"), id="generic-oserror"),
    ],
)
def test_import_survives_an_unreadable_cwd(error: OSError) -> None:
    """macOS raises EPERM for a directory the responsible app lacks access to.

    A Dropbox File Provider path under VS Code is the reported trigger; the process
    can still do everything with absolute paths, so importing Rich has no business
    failing there.
    """
    with mock.patch.object(os, "getcwd", side_effect=error):
        importlib.reload(rich)

    assert rich._IMPORT_CWD == ""


def test_a_readable_cwd_is_still_recorded_absolute() -> None:
    """The control: the fallback must not swallow the case it exists to protect."""
    importlib.reload(rich)

    assert rich._IMPORT_CWD == os.path.abspath(os.getcwd())
    assert os.path.isabs(rich._IMPORT_CWD)
