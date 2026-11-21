"""Asynchronous local simulation worker with one bounded in-flight command."""

from os import environ
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from labview_ai.robot.cpp_navigation import MAX_FRAME, config_fields, frame, snapshot
from labview_ai.robot.navigation import NavigationError


class CppNavigationProcess(QObject):
    updated = Signal(object)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        # Diagnostics stay in the typed stdout protocol. Discard unrelated stderr.
        self.process.setStandardErrorFile(QProcess.nullDevice())
        env = QProcessEnvironment.systemEnvironment()
        env.remove("LD_PRELOAD")
        env.remove("DYLD_INSERT_LIBRARIES")
        self.process.setProcessEnvironment(env)
        self.process.started.connect(self._configure)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.errorOccurred.connect(self._process_error)
        self.process.finished.connect(self._process_exit)
        self.watchdog = QTimer(self, singleShot=True, interval=2500)
        self.watchdog.timeout.connect(self._timeout)
        self.pending = False
        self.ready = False
        self._active = False
        self._request = 0
        self._buffer = b""

    def start(self, scenario):
        path = Path(environ.get("LABVIEW_AI_CPP_SIM", ""))
        if not path.is_absolute() or not path.is_file():
            self.failed.emit("Set LABVIEW_AI_CPP_SIM to the absolute path of robot_cpp_sim.")
            return
        self._scenario = scenario
        self._active = True
        self.pending = True
        self.watchdog.start()
        self.process.start(str(path), [])

    def _configure(self):
        if self._active:
            self.pending = False
            self.send("CONFIG", config_fields(self._scenario))

    def send(self, command, fields=()):
        if not self._active or self.pending:
            return False
        self._request += 1
        try:
            raw = frame(self._request, command, fields)
        except NavigationError as error:
            self._fail(str(error))
            return False
        self.pending = True
        self.watchdog.start()
        if self.process.write(raw) != len(raw):
            self._fail("Could not send the C++ simulation request.")
            return False
        return True

    def _read(self):
        chunk = bytes(self.process.readAllStandardOutput())
        if not self._active:
            return
        self._buffer += chunk
        payload, newline, rest = self._buffer.partition(b"\n")
        if len(payload) > MAX_FRAME or (newline and (not self.pending or rest)):
            self._fail("C++ worker returned an unexpected protocol frame.")
            return
        if not newline:
            return
        try:
            data = snapshot(payload, self._request)
        except NavigationError as error:
            self._fail(str(error))
            return
        self._buffer = b""
        self.watchdog.stop()
        self.pending = False
        self.ready = True
        self.updated.emit(data)

    def _timeout(self):
        self._fail("C++ simulation worker timed out.")

    def _process_error(self, _):
        self._fail("C++ simulation worker could not start or communicate.")

    def _process_exit(self, code, _):
        self._fail(f"C++ simulation worker exited (code {code}).")

    def _fail(self, reason):
        if self._active:
            self.close()
            self.failed.emit(reason)

    def close(self):
        self._active = self.ready = self.pending = False
        self.watchdog.stop()
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()

    def dispose(self):
        self.close()
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self.deleteLater()
        else:
            self.process.finished.connect(self.deleteLater)
