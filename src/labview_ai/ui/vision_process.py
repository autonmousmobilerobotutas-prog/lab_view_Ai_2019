"""Single-request local QProcess with bounded RGB output and a watchdog."""

from os import environ
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from labview_ai.robot.vision import MAX_HEADER, MAX_RGB, VisionError, decode_frame, request_frame


class VisionProcess(QObject):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setStandardErrorFile(QProcess.nullDevice())
        env = QProcessEnvironment.systemEnvironment()
        env.remove("LD_PRELOAD")
        env.remove("DYLD_INSERT_LIBRARIES")
        self.process.setProcessEnvironment(env)
        self.process.started.connect(self._send)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.errorOccurred.connect(self._error)
        self.process.finished.connect(self._finished)
        self.watchdog = QTimer(self, interval=3000, singleShot=True)
        self.watchdog.timeout.connect(self._timeout)
        self.pending = False
        self._output = bytearray()

    def start(self, capture):
        if self.pending or self.process.state() != QProcess.ProcessState.NotRunning:
            return False
        try:
            path = Path(environ.get("LABVIEW_AI_CPP_VISION", ""))
            if not path.is_absolute() or path.drive.startswith("\\\\") or not path.is_file():
                raise VisionError(
                    "Set LABVIEW_AI_CPP_VISION to the absolute local path of robot_cpp_vision."
                )
            self._request = request_frame(capture)
        except (VisionError, OSError) as error:
            self.failed.emit(str(error))
            return False
        self._capture = capture
        self._output.clear()
        self.pending = True
        self.watchdog.start()
        self.process.start(str(path), [])
        return True

    def _send(self):
        if self.pending:
            if self.process.write(self._request) != len(self._request):
                self._fail("Could not send the vision worker request.")
                return
            self.process.closeWriteChannel()

    def _read(self):
        packet = self.process.readAllStandardOutput()
        if not self.pending:
            return
        limit = (
            MAX_HEADER
            + 1
            + min(
                MAX_RGB,
                self._capture.scenario.camera.width * self._capture.scenario.camera.height * 3,
            )
        )
        if len(self._output) + packet.size() > limit:
            self._fail("Vision worker exceeded the frame size limit.")
            return
        self._output.extend(bytes(packet))

    def _finished(self, code, status):
        if not self.pending:
            return
        if code != 0 or status != QProcess.ExitStatus.NormalExit:
            self._fail(f"Vision worker exited unexpectedly (code {code}).")
            return
        self._read()
        if not self.pending:
            return
        try:
            result = decode_frame(bytes(self._output), self._capture)
        except VisionError as error:
            self._fail(str(error))
            return
        self.stop()
        self.completed.emit(result)

    def _error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._fail("Could not start the C++ vision worker.")
        else:
            self._fail("The C++ vision worker stopped or could not communicate.")

    def _timeout(self):
        self._fail("C++ vision worker timed out.")

    def _fail(self, message):
        if self.pending:
            self.stop()
            self.failed.emit(message)

    def stop(self):
        self.pending = False
        self.watchdog.stop()
        self._output.clear()
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
