from labview_ai.ui.pinout_viewer import PinoutViewer


def test_search_and_select_logical_signal_in_viewer(qapp):
    viewer = PinoutViewer("md2")
    viewer.search.setText("DIO8")
    assert viewer.table.rowCount() == 1
    viewer.table.selectRow(0)
    assert "M0 PWM" in viewer.detail.toPlainText()
    assert "Unknown" in viewer.detail.toPlainText()
    viewer.reference.setCurrentIndex(1)
    assert viewer.table.rowCount() == 0
    assert "selected revision" in viewer.detail.toPlainText()
    viewer.close()


def test_explorer_opens_read_only_pinout(make_window):
    window = make_window()
    assert window.components_panel.select_component("myrio")
    window.components_panel.pinout_button.click()
    viewer = window.components_panel.findChild(PinoutViewer)
    assert viewer is not None and viewer.isVisible()
    viewer.close()
