"""Manual release check for the copied Windows application."""

import time

from PySide6.QtWidgets import QDialog

from labview_ai.ui.cad_explorer import CadExplorer
from labview_ai.ui.pinout_viewer import PinoutViewer
from labview_ai.ui.theme import apply_theme


def _create_pdf(path):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    writer.add_metadata({"/Title": "Offline release test fixture"})
    writer.add_blank_page(width=240, height=240)
    page = writer.add_blank_page(width=240, height=240)
    contents = DecodedStreamObject()
    contents.set_data(b"BT /F1 10 Tf 20 210 Td (Fixture rating: 12 V) Tj ET")
    name = NameObject
    page[name("/Resources")] = DictionaryObject(
        {
            name("/Font"): DictionaryObject(
                {
                    name("/F1"): DictionaryObject(
                        {
                            name("/Type"): name("/Font"),
                            name("/Subtype"): name("/Type1"),
                            name("/BaseFont"): name("/Helvetica"),
                        }
                    )
                }
            ),
        }
    )
    page[name("/Contents")] = writer._add_object(contents)
    writer.write(path)


def _verify_research(window):
    from google_auth_oauthlib.flow import InstalledAppFlow

    from labview_ai.robot.remote_research import DRIVE_SCOPE
    from labview_ai.robot.research import ResearchStore

    # Validate the OAuth library is present without authorizing or contacting Google.
    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": "fixture.apps.googleusercontent.com",
                "client_secret": "fixture",
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=[DRIVE_SCOPE],
    )
    if DRIVE_SCOPE not in flow.oauth2session.scope:
        raise RuntimeError("Drive OAuth dependency could not prepare the read-only scope.")
    panel = window.research_panel
    if panel.store is None or panel.drive_browser.session.connected:
        raise RuntimeError("Research storage or disconnected Drive state is unavailable.")
    path = window._session_store.path.parent / "smoke-fixture.pdf"
    _create_pdf(path)
    source = panel.store.import_pdf(path, component="myrio")
    path.unlink()
    reopened = ResearchStore(panel.store.path)
    answer = reopened.answer("fixture rating", component="myrio")
    if source.page_count != 2 or "12 V" not in answer or "p. 2" not in answer:
        raise RuntimeError("Offline PDF indexing, reopening or page citation failed.")
    panel.open_component("myrio")
    panel.page.setValue(2)
    panel.original_button.click()
    preview = panel.findChild(QDialog, "pdfPreview")
    if preview is None:
        raise RuntimeError("Packaged PDF preview did not open.")
    preview.close()


def _fixture_models(folder, verify_step):
    obj = folder / "fixture.obj"
    obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="ascii")
    stl = folder / "fixture.stl"
    stl.write_text(
        "solid fixture\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\n"
        "vertex 0 1 0\nendloop\nendfacet\nendsolid fixture\n",
        encoding="ascii",
    )
    yield obj
    yield stl
    if verify_step:
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

        step = folder / "fixture.step"
        writer = STEPControl_Writer()
        if (
            writer.Transfer(BRepPrimAPI_MakeBox(1, 2, 3).Shape(), STEPControl_AsIs)
            != IFSelect_RetDone
            or writer.Write(str(step)) != IFSelect_RetDone
        ):
            raise RuntimeError("STEP converter could not write the verification fixture.")
        yield step


def verify_workspace(app, window, output, model, *, verify_step=False):
    output.mkdir(parents=True, exist_ok=True)
    report = output / "result.txt"

    def check(condition, message):
        if not condition:
            raise RuntimeError(message)

    def screenshot(widget, name):
        app.processEvents()
        check(widget.grab().save(str(output / f"{name}.png")), f"Could not save {name}")

    try:
        window.show()
        for width, height in ((1280, 720), (1440, 900), (1920, 1080)):
            window.resize(width, height)
            window.open_workspace_section("Overview")
            for theme in ("light", "dark"):
                apply_theme(window, theme)
                app.processEvents()
                check((window.width(), window.height()) == (width, height), "Window resize failed")
                screenshot(window, f"overview-{width}x{height}-{theme}")

        window.resize(1440, 900)
        window.open_workspace_section("Components")
        panel = window.components_panel
        panel.search.setText("MXP-MD2")
        check(panel.select_component("md2"), "Could not find the MD2 component")
        screenshot(window, "component-md2")
        panel.pinout_button.click()
        pinout = panel.findChild(PinoutViewer)
        check(pinout is not None, "Pinout dialog did not open")
        pinout.search.setText("DIO8")
        check("M0 PWM" in pinout.detail.toPlainText(), "MD2 logical lookup failed")
        screenshot(pinout, "pinout-md2")
        pinout.close()

        panel.ask_button.click()
        deadline = time.monotonic() + 4
        while "robot" in window.active_job_kinds() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        app.processEvents()
        check(window.chat_panel.technical_toggle.isEnabled(), "Offline robot answer failed")
        check(not window.chat_panel.approve_button.isEnabled(), "Robot answer enabled approval")
        saved = window._session_store.list_sessions()
        check(bool(saved), "Conversation was not saved")
        window.restore_session(saved[0].id)
        check(window.chat_panel.transcript.count() > 1, "Saved conversation did not restore")
        screenshot(window, "assistant-restored")

        window.open_workspace_section("Research & Sources")
        _verify_research(window)
        screenshot(window, "research-offline")

        window.open_workspace_section("Components")
        panel.search.clear()
        check(panel.select_component("motor_mount"), "62534 catalog record is unavailable")
        panel.cad_button.click()
        viewer = panel.findChild(CadExplorer)
        check(viewer is not None, "3D explorer did not open")
        for fixture in _fixture_models(window._session_store.path.parent, verify_step):
            check(viewer.import_path(fixture), viewer.status.text())
        if model is not None:
            check(viewer.import_path(model), viewer.status.text())
        screenshot(viewer, "cad-mount")
        formats = "STL/OBJ/STEP" if verify_step else "STL/OBJ"
        report.write_text(
            f"PASS: {app.applicationVersion()}; overview, MD2, chat/history, "
            f"offline PDF, Drive dependency (no sign-in), and {formats}.\n",
            encoding="utf-8",
        )
        return 0
    except Exception as exc:
        report.write_text(f"FAIL: {exc}\n", encoding="utf-8")
        return 1
    finally:
        window.close()
        app.processEvents()
