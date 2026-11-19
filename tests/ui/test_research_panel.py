from pypdf import PdfWriter
from PySide6.QtWidgets import QDialog
from qtutil import wait_until

from labview_ai.workspace import SessionStore


def test_component_opens_linked_pdf_and_explains_scanned_page(make_window, tmp_path):
    window = make_window(session_store=SessionStore(tmp_path / "history.sqlite3"))
    path = tmp_path / "manual.pdf"
    pdf = PdfWriter()
    pdf.add_blank_page(width=300, height=300)
    pdf.write(path)
    window.research_panel.start_import(path, {"component": "md2", "revision": "A"})
    assert wait_until(lambda: window.research_panel.source is not None)
    window.open_workspace_section("Components")
    assert window.components_panel.select_component("md2")
    window.components_panel.sources_button.click()
    assert window.workspace_tabs.currentWidget() is window.research_panel
    assert "manual" in window.research_panel.metadata.text()
    assert "Unknown" in window.research_panel.metadata.text()
    window.research_panel.explain_button.click()
    assert "no extractable text" in window.research_panel.answer.toPlainText()
    window.research_panel.original_button.click()
    preview = window.research_panel.findChild(QDialog, "pdfPreview")
    assert preview is not None and preview.isVisible()
    assert preview.windowTitle() == "manual"
    preview.close()
    assert window.chat_panel.current_plan() is None
    assert not window.chat_panel.approve_button.isEnabled()


def test_research_chat_turn_does_not_copy_source_into_session_history(make_window, tmp_path):
    history = SessionStore(tmp_path / "history.sqlite3")
    window = make_window(session_store=history)
    before = window.chat_panel.transcript.count()
    window.chat_panel.prompt_edit.setPlainText("Research: rated voltage")
    window.start_robot_question()
    assert wait_until(lambda: "robot" not in window.active_job_kinds())
    assert (
        "no matching local evidence" in window.chat_panel.transcript.item(before + 1).text().lower()
    )
    assert not history.list_sessions()
    assert not window.chat_panel.approve_button.isEnabled()
