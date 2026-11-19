from pathlib import Path

from labview_ai.workspace import SessionStore


def test_remote_controls_open_without_connecting_or_losing_local_library(
    make_window, tmp_path: Path
):
    window = make_window(session_store=SessionStore(tmp_path / "history.sqlite3"))
    panel = window.research_panel
    assert panel.drive_button.isEnabled()
    assert panel.public_button.isEnabled()
    assert not panel.sync_button.isEnabled()
    panel.drive_button.click()
    assert panel.drive_browser.isVisible()
    assert not panel.drive_browser.search_button.isEnabled()
    assert "Disconnected" in panel.drive_browser.status.text()
    panel.drive_browser.close()
    assert panel.import_button.isEnabled()
