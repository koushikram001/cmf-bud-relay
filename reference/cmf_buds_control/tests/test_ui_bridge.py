"""Regression guard: manager callbacks must reach the Qt UI bridge.

The UI showed a permanent CONNECTING screen when the manager callbacks
stopped emitting their Qt signals, even though the protocol session was
healthy. Keep that wiring honest.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from cmf_buds import settings as settings_module


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_manager_callbacks_update_ui(app, monkeypatch):
    # never touch the real per-user settings from a test
    monkeypatch.setattr(settings_module, "save", lambda settings: None)

    from cmf_buds.ui.app import MainWindow

    window = MainWindow()
    try:
        window._manager_status("connected", "CMF Buds 2a")
        app.processEvents()
        assert window.status_text.text() == "CONNECTED"

        window._manager_state("anc", 5)
        app.processEvents()
        assert window.anc_buttons["off"].isChecked()
        assert not window.anc_buttons["nc"].isChecked()

        window._manager_state("battery", None)  # must not raise
    finally:
        window.manager.shutdown()
