import pytest
from PySide6.QtWidgets import QDialog
from qtutil import transcript_text, wait_until

from labview_ai.ui.theme import apply_theme


def test_search_select_and_ask_with_component_context(make_window):
    window = make_window()
    panel = window.components_panel
    window.workspace_tabs.setCurrentWidget(panel)
    for term in ("MD2", "MXP-MD2", "motor driver"):
        panel.search.setText(term)
        assert panel.select_component("md2")
        assert "MXP-MD2" in panel.details.toPlainText()
    panel.ask_button.click()
    assert wait_until(lambda: "two VNH5019" in transcript_text(window))
    window.chat_panel.prompt_edit.setPlainText("What about its motor power?")
    window.start_robot_question()
    assert wait_until(lambda: "J7 motor-battery" in transcript_text(window))
    assert window.chat_panel.technical_toggle.isEnabled()
    assert not window.chat_panel.approve_button.isEnabled()


def test_dashboard_opens_filtered_components(make_window):
    window = make_window()
    window.open_workspace_section("Overview")
    assert window.workspace_tabs.currentWidget() is window.dashboard
    assert "unverified" in window.dashboard.device_status.text().lower()
    window.dashboard.open_category.emit("electrical")
    assert window.workspace_tabs.currentWidget() is window.components_panel
    assert window.components_panel.category.currentText() == "electrical"


def test_component_sources_and_compare(make_window):
    window = make_window()
    panel = window.components_panel
    window.workspace_tabs.setCurrentWidget(panel)
    assert panel.select_component("md2")
    assert "https://" in panel.details.toHtml()
    panel.compare_button.click()
    dialog = panel.findChild(QDialog)
    assert dialog is not None and dialog.isVisible()
    assert "Compare component evidence" in dialog.windowTitle()
    dialog.close()


@pytest.mark.parametrize("size", [(1280, 720), (1440, 900), (1920, 1080)])
def test_workspace_fits_requested_sizes_in_both_themes(make_window, qapp, size):
    window = make_window()
    window.resize(*size)
    for theme in ("dark", "light"):
        apply_theme(window, theme)
        for panel in (window.dashboard, window.components_panel):
            window.workspace_tabs.setCurrentWidget(panel)
            qapp.processEvents()
            assert (window.width(), window.height()) == size
            assert panel.width() > 800
            assert panel.height() > 400
