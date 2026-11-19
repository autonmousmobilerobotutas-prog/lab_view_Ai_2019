"""Manual release check for the copied Windows application."""
import time

from labview_ai.ui.cad_explorer import CadExplorer
from labview_ai.ui.pinout_viewer import PinoutViewer
from labview_ai.ui.theme import apply_theme


def verify_workspace(app, window, output, model):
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

        window.open_workspace_section("Components")
        panel.search.clear()
        check(panel.select_component("motor_mount"), "62534 catalog record is unavailable")
        panel.cad_button.click()
        viewer = panel.findChild(CadExplorer)
        check(viewer is not None, "3D explorer did not open")
        if model is not None:
            check(viewer.import_path(model), viewer.status.text())
        screenshot(viewer, "cad-mount")
        report.write_text("PASS: six overview renders, MD2, local chat/history, and CAD.\n", encoding="utf-8")
        return 0
    except Exception as exc:
        report.write_text(f"FAIL: {exc}\n", encoding="utf-8")
        return 1
    finally:
        window.close()
        app.processEvents()
