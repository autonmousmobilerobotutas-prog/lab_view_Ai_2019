"""Asynchronous local simulation worker with one bounded in-flight command."""

from os import environ
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from labview_ai.robot.cpp_navigation import MAX_FRAME, config_fields, frame, snapshot


class LocalJsonProcess(QObject):
    updated = Signal(object)
    failed = Signal(str)
    environment_key = ""
    executable = ""
    display_name = ""
    max_frame = MAX_FRAME
    encode = None
    decode = None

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

    def start(self, config):
        path = Path(environ.get(self.environment_key, ""))
        if not path.is_absolute() or path.drive.startswith("\\\\") or not path.is_file():
            self.failed.emit(f"Set {self.environment_key} to the absolute path of {self.executable}.")
            return
        self._config = config
        self._active = True
        self.pending = True
        self.watchdog.start()
        self.process.start(str(path), [])

    def _configure(self):
        if self._active:
            self.pending = False
            self.send("CONFIG", self._config)

    def send(self, command, fields=()):
        if not self._active or self.pending:
            return False
        self._request += 1
        try:
            raw = self.encode(self._request, command, fields)
        except ValueError as error:
            self._fail(str(error))
            return False
        self.pending = True
        self.watchdog.start()
        if self.process.write(raw) != len(raw):
            self._fail(f"Could not send the {self.display_name} request.")
            return False
        return True

    def _read(self):
        chunk = bytes(self.process.readAllStandardOutput())
        if not self._active:
            return
        self._buffer += chunk
        payload, newline, rest = self._buffer.partition(b"\n")
        if len(payload) > self.max_frame or (newline and (not self.pending or rest)):
            self._fail(f"{self.display_name} worker returned an unexpected protocol frame.")
            return
        if not newline:
            return
        try:
            data = self.decode(payload, self._request)
        except ValueError as error:
            self._fail(str(error))
            return
        self._buffer = b""
        self.watchdog.stop()
        self.pending = False
        self.ready = True
        self.updated.emit(data)

    def _timeout(self):
        self._fail(f"{self.display_name} worker timed out.")

    def _process_error(self, _):
        self._fail(f"{self.display_name} worker could not start or communicate.")

    def _process_exit(self, code, _):
        self._fail(f"{self.display_name} worker exited (code {code}).")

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


class CppNavigationProcess(LocalJsonProcess):
    environment_key = "LABVIEW_AI_CPP_SIM"
    executable = "robot_cpp_sim"
    display_name = "C++ simulation"
    encode = staticmethod(frame)
    decode = staticmethod(snapshot)

    def start(self, scenario):
        super().start(config_fields(scenario))
