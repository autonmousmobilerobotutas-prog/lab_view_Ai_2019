"""Explicit Google Drive navigation. Listing does not download documents."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from labview_ai.robot.remote_research import FOLDER, NATIVE, PDF, DriveClient, DriveSession
from labview_ai.ui.workers import FunctionJob


class DriveBrowser(QDialog):
    selected_file = Signal(str)
    busy_changed = Signal()

    def __init__(self, pool, parent=None):
        super().__init__(parent)
        self.pool = pool
        self.session = DriveSession()
        self.client = DriveClient(self.session)
        self.busy = False
        self.folders = [("root", "My Drive")]
        self._next = ""
        self.setWindowTitle("Browse approved Google Drive sources")
        self.resize(760, 490)
        layout = QVBoxLayout(self)
        consent = QLabel(
            "Google sign-in uses read-only Drive access. The account grants browsing permission; "
            "only files you explicitly import are copied. Sign-in stays in memory for this session."
        )
        consent.setWordWrap(True)
        layout.addWidget(consent)
        row = QHBoxLayout()
        self.connect_button = QPushButton("Connect with desktop OAuth JSON")
        self.connect_button.clicked.connect(self._connect)
        row.addWidget(self.connect_button)
        self.disconnect_button = QPushButton("Disconnect and revoke")
        self.disconnect_button.clicked.connect(self._disconnect)
        row.addWidget(self.disconnect_button)
        layout.addLayout(row)
        self.folder = QLabel()
        self.folder.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.folder)
        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setMaxLength(150)
        self.query.setPlaceholderText("Search Drive by file name or indexed text")
        self.query.returnPressed.connect(self._search)
        row.addWidget(self.query, 1)
        self.search_button = QPushButton("Search folder")
        self.search_button.clicked.connect(self._search)
        row.addWidget(self.search_button)
        self.all_button = QPushButton("All authorized files")
        self.all_button.clicked.connect(self._search_all)
        row.addWidget(self.all_button)
        self.back_button = QPushButton("Parent folder")
        self.back_button.clicked.connect(self._back)
        row.addWidget(self.back_button)
        layout.addLayout(row)
        self.items = QListWidget()
        self.items.setAccessibleName("Drive files and folders")
        self.items.currentItemChanged.connect(self._controls)
        self.items.itemActivated.connect(lambda item: self._activate())
        layout.addWidget(self.items, 1)
        row = QHBoxLayout()
        self.open_button = QPushButton("Open folder or import selected file")
        self.open_button.clicked.connect(self._activate)
        row.addWidget(self.open_button)
        self.next_button = QPushButton("Next results")
        self.next_button.clicked.connect(self._next_page)
        row.addWidget(self.next_button)
        layout.addLayout(row)
        self.status = QLabel("Disconnected. Local research remains available.")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self._controls()

    def _controls(self, *_):
        online = self.session.connected and not self.busy
        self.connect_button.setEnabled(not self.busy and not self.session.connected)
        self.disconnect_button.setEnabled(online)
        for control in (self.query, self.search_button, self.all_button):
            control.setEnabled(online)
        self.back_button.setEnabled(online and len(self.folders) > 1)
        self.open_button.setEnabled(online and self.items.currentItem() is not None)
        self.next_button.setEnabled(online and bool(self._next))
        self.folder.setText("Current scope: " + self.folders[-1][1])

    def run(self, task, on_success, message):
        if self.busy:
            return
        self.busy = True
        self.status.setText(message)
        self._controls()
        self.busy_changed.emit()

        self._on_success = on_success
        job = FunctionJob(task, label="Drive operation")
        job.signals.succeeded.connect(self._success)
        job.signals.failed.connect(self._failure)
        self.pool.start(job)

    def _finished(self):
        handler, self._on_success = self._on_success, None
        self.busy = False
        self._controls()
        self.busy_changed.emit()
        return handler

    def _success(self, value):
        self._finished()(value)

    def _failure(self, summary, _details):
        self._finished()
        self.status.setText(summary)

    def _connect(self):
        config, _ = QFileDialog.getOpenFileName(
            self, "Select Google OAuth Desktop client JSON", "", "JSON (*.json)"
        )
        if config:
            self.run(
                lambda: self.session.connect(Path(config)),
                self._connected,
                "Finish the Google consent flow in your browser.",
            )

    def _connected(self, _):
        self.status.setText(
            "Drive connected for this session. Choose a folder or search authorized files."
        )

    def _disconnect(self):
        self.run(self.session.disconnect, self._disconnected, "Revoking Google authorization…")

    def _disconnected(self, revoked):
        self.items.clear()
        self.query.clear()
        self.folders = [("root", "My Drive")]
        self._next = ""
        self._controls()
        self.status.setText(
            "Disconnected. Approved local copies remain in the library."
            if revoked
            else "Disconnected locally. Google revocation could not be confirmed. "
            "Remove access through your Google Account settings when online."
        )

    def _browse(self, folder, query, page=""):
        def received(items):
            self.items.clear()
            for record in items:
                kind = record.get("mimeType")
                if kind not in (*NATIVE, PDF, FOLDER):
                    continue
                title = str(record.get("name", "Untitled"))[:200]
                display = (
                    f"Folder · {title}"
                    if kind == FOLDER
                    else f"{title} · {record.get('modifiedTime', '')}"
                )
                item = QListWidgetItem(display)
                item.setData(Qt.ItemDataRole.UserRole, record)
                self.items.addItem(item)
            self._next = self.client.next_page
            self._request = (folder, query)
            self.status.setText(f"{self.items.count()} supported results on this page.")
            self._controls()

        self.run(
            lambda: self.client.list_files(folder=folder, query=query, page=page),
            received,
            "Looking up Drive metadata…",
        )

    def _search(self):
        self._browse(self.folders[-1][0], self.query.text())

    def _search_all(self):
        self._browse("", self.query.text())

    def _next_page(self):
        self._browse(*self._request, self._next)

    def _back(self):
        if len(self.folders) > 1:
            self.folders.pop()
            self.query.clear()
            self._search()

    def _activate(self):
        item = self.items.currentItem()
        if item is None or self.busy or not self.session.connected:
            return
        record = item.data(Qt.ItemDataRole.UserRole)
        identifier = record.get("id")
        if not isinstance(identifier, str):
            return
        if record.get("mimeType") == FOLDER:
            self.folders.append((identifier, str(record.get("name", "Folder"))[:200]))
            self.query.clear()
            self._search()
        else:
            self.selected_file.emit(identifier)
