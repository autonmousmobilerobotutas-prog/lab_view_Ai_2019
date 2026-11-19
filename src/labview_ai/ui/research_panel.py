"""Local source library and PDF evidence viewer."""

from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PySide6.QtGui import QColor, QPixmap, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.remote_research import PUBLIC_REFERENCES, PublicResearch
from labview_ai.robot.research import search_words
from labview_ai.ui.drive_browser import DriveBrowser
from labview_ai.ui.workers import FunctionJob


class ResearchPanel(QWidget):
    def __init__(self, store, components, pool, parent=None):
        super().__init__(parent)
        self.store, self.components, self.pool = store, components, pool
        self.source = None
        self._importing = False
        self._records = {}
        self.drive_browser = DriveBrowser(pool, self)
        self.drive_browser.selected_file.connect(self._import_drive)
        self.drive_browser.busy_changed.connect(self._remote_controls)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        title = QLabel("Research & Sources")
        title.setObjectName("app_title")
        header.addWidget(title, 1)
        self.import_button = QPushButton("Import approved PDF")
        self.import_button.setObjectName("primary")
        self.import_button.clicked.connect(self._choose_pdf)
        header.addWidget(self.import_button)
        self.drive_button = QPushButton("Google Drive")
        self.drive_button.clicked.connect(self.drive_browser.show)
        header.addWidget(self.drive_button)
        self.public_button = QPushButton("Public sources")
        self.public_button.clicked.connect(self._choose_public)
        header.addWidget(self.public_button)
        layout.addLayout(header)

        filters = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setMaxLength(500)
        self.query.setPlaceholderText("Search PDF text, source ID or ask a question")
        self.component = self._component_combo()
        self.revision = QLineEdit()
        self.revision.setMaxLength(200)
        self.revision.setPlaceholderText("Exact revision (optional)")
        search = QPushButton("Search")
        search.clicked.connect(self.refresh)
        self.query.returnPressed.connect(self.refresh)
        for control in (self.query, self.component, self.revision, search):
            filters.addWidget(control, 2 if control is self.query else 1)
        layout.addLayout(filters)

        split = QSplitter()
        self.sources = QListWidget()
        self.sources.setAccessibleName("Local sources and matching pages")
        self.sources.setWordWrap(True)
        self.sources.currentItemChanged.connect(self._select)
        split.addWidget(self.sources)
        detail = QWidget()
        right = QVBoxLayout(detail)
        self.metadata = QLabel()
        self.metadata.setTextFormat(Qt.TextFormat.PlainText)
        self.metadata.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.metadata.setWordWrap(True)
        right.addWidget(self.metadata)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Page"))
        self.page = QSpinBox()
        self.page.setRange(1, 1)
        self.page.valueChanged.connect(self._show_page)
        controls.addWidget(self.page)
        self.original_button = QPushButton("Open original PDF")
        self.original_button.clicked.connect(self._open_original)
        controls.addWidget(self.original_button)
        self.delete_button = QPushButton("Remove source")
        self.delete_button.clicked.connect(self._delete)
        controls.addWidget(self.delete_button)
        self.sync_button = QPushButton("Sync selected Drive source")
        self.sync_button.clicked.connect(self._sync_drive)
        controls.addWidget(self.sync_button)
        controls.addStretch()
        right.addLayout(controls)
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        self.body.setAccessibleName("Extracted document page")
        right.addWidget(self.body, 2)
        questions = QHBoxLayout()
        self.explain_button = QPushButton("Explain this section")
        self.explain_button.clicked.connect(self._explain)
        self.ask_button = QPushButton("Answer from matching sources")
        self.ask_button.clicked.connect(self._answer)
        questions.addWidget(self.explain_button)
        questions.addWidget(self.ask_button)
        right.addLayout(questions)
        self.answer = QPlainTextEdit()
        self.answer.setReadOnly(True)
        self.answer.setAccessibleName("Page-cited explanation")
        right.addWidget(self.answer, 1)
        split.addWidget(detail)
        split.setSizes([325, 720])
        layout.addWidget(split, 1)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.component.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def _component_combo(self):
        combo = QComboBox()
        combo.addItem("All / unlinked components", "")
        for key, record in self.components.items():
            combo.addItem(record["name"], key)
        return combo

    def open_component(self, identifier):
        self.query.clear()
        self.revision.clear()
        self.component.setCurrentIndex(max(0, self.component.findData(identifier)))
        self.refresh()

    def _choose_pdf(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select an approved local PDF", "", "PDF (*.pdf)"
        )
        if not path:
            return
        metadata = self._source_metadata(
            "Import local source", ("title", "publisher", "model", "revision")
        )
        if metadata is not None:
            self.start_import(Path(path), metadata)

    def _source_metadata(self, title, keys):
        form_dialog = QDialog(self)
        form_dialog.setWindowTitle(title)
        form = QFormLayout(form_dialog)
        note = QLabel(
            "A private offline copy will be stored. Enter publisher, model and revision only if supported by the document."
        )
        note.setWordWrap(True)
        form.addRow(note)
        fields = {}
        for key in keys:
            fields[key] = QLineEdit()
            fields[key].setMaxLength(200)
            form.addRow(key.capitalize(), fields[key])
        component = self._component_combo()
        component.setCurrentIndex(self.component.currentIndex())
        form.addRow("Link component", component)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(form_dialog.accept)
        buttons.rejected.connect(form_dialog.reject)
        form.addRow(buttons)
        result = None
        if form_dialog.exec():
            result = {
                **{key: edit.text() for key, edit in fields.items()},
                "component": component.currentData(),
            }
        form_dialog.deleteLater()
        return result

    def _choose_public(self):
        options = [*PUBLIC_REFERENCES, "Enter an approved publisher PDF URL"]
        choice, approved = QInputDialog.getItem(
            self, "Public technical references", "Select an official source", options, 0, False
        )
        if not approved:
            return
        url = PUBLIC_REFERENCES.get(choice)
        if url is None:
            url, approved = QInputDialog.getText(self, "Public PDF", "Official HTTPS PDF URL")
            if not approved or not url.strip():
                return
        metadata = self._source_metadata("Approve public download", ("model", "revision"))
        if metadata is not None:
            store = self.store
            self._run_import(
                lambda: PublicResearch().import_url(store, url, **metadata),
                "Downloading and indexing the approved public PDF…",
            )

    def _import_drive(self, identifier):
        if self.store is None or self.drive_browser.busy:
            return
        metadata = self._source_metadata(
            "Approve selected Drive file import", ("publisher", "model", "revision")
        )
        if metadata is not None:
            store, client = self.store, self.drive_browser.client
            self.drive_browser.run(
                lambda: client.import_file(store, identifier, **metadata),
                self._drive_imported,
                "Importing the selected Drive file…",
            )

    def _drive_imported(self, source):
        self.drive_browser.status.setText(
            "Approved copy indexed in the local Research & Sources library."
        )
        self._imported(source)

    def _sync_drive(self):
        if self.source is None or not self.sync_button.isEnabled():
            return
        source, store, client = self.source, self.store, self.drive_browser.client
        self.drive_browser.show()
        self.drive_browser.run(
            lambda: client.import_file(store, source.origin["file_id"], sync_id=source.id),
            self._drive_imported,
            "Synchronizing the selected cached copy…",
        )

    def _remote_controls(self):
        self.drive_button.setEnabled(self.store is not None)
        self.public_button.setEnabled(self.store is not None and not self._importing)
        self.sync_button.setEnabled(
            self.source is not None
            and self.source.origin.get("provider") == "drive"
            and self.drive_browser.session.connected
            and not self.drive_browser.busy
        )

    def start_import(self, path, metadata):
        store = self.store
        self._run_import(lambda: store.import_pdf(path, **metadata), "Indexing the local PDF…")

    def _run_import(self, task, message):
        if self.store is None or self._importing:
            return
        self._importing = True
        self.import_button.setEnabled(False)
        self._remote_controls()
        self.status.setText(message)
        job = FunctionJob(task, label="PDF import")
        job.signals.succeeded.connect(self._imported)
        job.signals.failed.connect(self._import_failed)
        self.pool.start(job)

    def _imported(self, source):
        self._importing = False
        self.open_component(source.component)
        for index in range(self.sources.count()):
            if self.sources.item(index).data(Qt.ItemDataRole.UserRole)[0] == source.id:
                self.sources.setCurrentRow(index)
                break
        self.status.setText(
            f"Imported {source.text_pages} of {source.page_count} pages with extractable text."
        )

    def _import_failed(self, summary, _details):
        self._importing = False
        self.import_button.setEnabled(True)
        self._remote_controls()
        self.status.setText(summary)

    def refresh(self, *_):
        self.sources.clear()
        self.answer.clear()
        self.import_button.setEnabled(self.store is not None and not self._importing)
        self.ask_button.setEnabled(self.store is not None)
        if self.store is None:
            self.status.setText("Local source storage is unavailable in this workspace.")
            self._select(None)
            return
        records = self.store.list_sources()
        self._records = {source.id: source for source in records}
        query = self.query.text().strip()
        scope = {
            "component": self.component.currentData(),
            "revision": self.revision.text().strip(),
        }
        if query:
            results = [(hit.source, hit.page) for hit in self.store.search(query, **scope)]
            seen = {source.id for source, _ in results}
        else:
            results, seen = [], set()
        for source in records:
            if source.id in seen:
                continue
            if scope["component"] and source.component != scope["component"]:
                continue
            if scope["revision"] and source.revision.casefold() != scope["revision"].casefold():
                continue
            if (
                query
                and query.casefold()
                not in f"{source.title} {source.publisher} {source.model} {source.id}".casefold()
            ):
                continue
            results.append((source, 1))
        for source, page in results:
            item = QListWidgetItem(
                f"{source.title}\n{source.publisher or 'Publisher unknown'} · page {page}"
            )
            item.setData(Qt.ItemDataRole.UserRole, (source.id, page))
            self.sources.addItem(item)
        self.status.setText(f"{len(results)} local results. PDF pages are numbered from 1.")
        self.sources.setCurrentRow(0)
        if not results:
            self._select(None)

    def _select(self, item, *_):
        identity = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.source = self._records.get(identity[0]) if identity else None
        self._remote_controls()
        self.answer.clear()
        for button in (self.original_button, self.delete_button, self.explain_button, self.page):
            button.setEnabled(self.source is not None)
        if self.source is None:
            self.metadata.setText("Select a local document or import an approved PDF.")
            self.body.clear()
            return
        source = self.source
        component = self.components.get(source.component, {})
        self.metadata.setText(
            f"{source.title}\nPublisher: {source.publisher or 'Unknown'} · "
            f"Model: {source.model or 'Unknown'} · Revision: {source.revision or 'Unknown'}\n"
            f"{component.get('name', 'Unlinked')} · {source.evidence}\n"
            f"Imported {source.imported_at[:10]} · Source {source.id[:8]} · SHA-256 {source.sha256}"
        )
        origin = source.origin
        if origin:
            self.metadata.setText(
                self.metadata.text() + f"\n{origin['url']}\nCached {origin['provider']} snapshot · "
                f"Provider version: {origin.get('version') or 'Unknown'} · "
                f"Modified: {origin.get('modified') or 'Unknown'} · {origin['access']}"
            )
        self.page.setRange(1, source.page_count)
        self.page.setValue(identity[1])
        self._show_page()

    def _show_page(self, *_):
        if self.source is None:
            return
        text = self.store.page(self.source.id, self.page.value())
        self.body.setPlainText(text or "No extractable text on this page. Open the original PDF.")
        selections = []
        fmt = QTextCharFormat()
        fmt.setBackground(QColor("#dabc50"))
        fmt.setForeground(QColor("#172033"))
        for word in search_words(self.query.text()):
            cursor = QTextCursor(self.body.document())
            while len(selections) < 200:
                cursor = self.body.document().find(word, cursor)
                if cursor.isNull():
                    break
                mark = QTextEdit.ExtraSelection()
                mark.cursor, mark.format = cursor, fmt
                selections.append(mark)
        self.body.setExtraSelections(selections)

    def _explain(self):
        if self.source:
            query = self.body.textCursor().selectedText() or self.query.text()
            result = self.store.answer(query, source_id=self.source.id, page=self.page.value())
            component = self.components.get(self.source.component)
            if component:
                result += f"\n\nFor {component['name']} on this robot: {component['next_action']}"
            self.answer.setPlainText(result)

    def _answer(self):
        if self.store:
            self.answer.setPlainText(
                self.store.answer_question(
                    self.query.text(),
                    component=self.component.currentData(),
                    revision=self.revision.text().strip(),
                )
            )

    def _open_original(self):
        if not self.source:
            return
        try:
            from PySide6.QtPdf import QPdfDocument
        except ImportError:
            self.status.setText("Qt PDF preview is unavailable in this installation.")
            return
        data = self.store.original(self.source.id)
        if not data:
            self.status.setText("The local PDF is unavailable.")
            return
        buffer = QBuffer()
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        document = QPdfDocument()
        document.load(buffer)
        page = self.page.value() - 1
        size = document.pagePointSize(page)
        if size.isEmpty():
            document.close()
            self.status.setText("The selected PDF page could not be rendered.")
            return
        scale = 1050 / max(size.width(), size.height())
        rendered = document.render(
            page, QSize(max(1, round(size.width() * scale)), max(1, round(size.height() * scale)))
        )
        document.close()
        buffer.close()
        if rendered.isNull():
            self.status.setText("The selected PDF page could not be rendered.")
            return
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setObjectName("pdfPreview")
        dialog.setWindowTitle(self.source.title)
        dialog.resize(800, 650)
        layout = QVBoxLayout(dialog)
        image = QLabel()
        image.setPixmap(QPixmap.fromImage(rendered))
        scroll = QScrollArea()
        scroll.setWidget(image)
        layout.addWidget(scroll)
        dialog.show()

    def _delete(self):
        if not self.source:
            return
        confirmed = QMessageBox.question(
            self,
            "Remove local source",
            "Remove the private imported copy and its searchable pages? The original file is kept.",
        )
        if confirmed == QMessageBox.StandardButton.Yes:
            self.store.delete(self.source.id)
            self.refresh()
            self.status.setText("Removed the stored PDF and index entries.")
