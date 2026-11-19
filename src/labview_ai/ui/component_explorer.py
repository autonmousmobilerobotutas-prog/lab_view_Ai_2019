"""Offline dashboard and source-linked component explorer."""
from html import escape

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot import load_catalog, load_knowledge
from labview_ai.robot.pinout import CONNECTORS


def _title(text):
    label = QLabel(text)
    label.setObjectName("app_title")
    return label


def _paragraph(text):
    label = QLabel(text)
    label.setWordWrap(True)
    return label


class Dashboard(QWidget):
    open_category = Signal(str)
    open_section = Signal(str)
    open_session = Signal(str)

    def __init__(self, catalog, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.addWidget(_title("Robot project overview"))
        layout.addWidget(_paragraph(
            f"Studica pick-and-carry  ·  {len(catalog['components'])} inventory records"
            f"  ·  {len(catalog['subsystems'])} subsystems"
        ))
        self.device_status = _paragraph(
            "myRIO and peripherals: connection unverified. This workspace has no live device telemetry."
        )
        layout.addWidget(self.device_status)
        cards = QGridLayout()
        for index, subsystem in enumerate(catalog["subsystems"]):
            title = subsystem["name"].replace("&", "&&")
            state = subsystem["state"].replace("_", " ").capitalize()
            button = QPushButton(f"{title}\n{state}")
            button.setObjectName("engineeringCard")
            button.setToolTip(subsystem["next_step"])
            button.clicked.connect(lambda checked=False, key=subsystem["id"]: self.open_category.emit(key))
            cards.addWidget(button, index // 4, index % 4)
        layout.addLayout(cards)
        shortcuts = QHBoxLayout()
        for name in ("Assistant", "Components", "Layout", "History"):
            button = QPushButton(name)
            button.clicked.connect(lambda checked=False, section=name: self.open_section.emit(section))
            shortcuts.addWidget(button)
        layout.addLayout(shortcuts)
        layout.addWidget(_title("Recent conversations"))
        self.recent = QListWidget()
        self.recent.setAccessibleName("Recent conversations")
        self.recent.itemActivated.connect(self._open_recent)
        layout.addWidget(self.recent, 1)

    def _open_recent(self, item):
        identifier = item.data(Qt.ItemDataRole.UserRole)
        if identifier:
            self.open_session.emit(identifier)

    def set_recent(self, sessions):
        self.recent.clear()
        for session in sessions[:5]:
            item = QListWidgetItem(session.title)
            item.setData(Qt.ItemDataRole.UserRole, session.id)
            self.recent.addItem(item)
        if not self.recent.count():
            self.recent.addItem("No saved conversations")


class ComponentExplorer(QWidget):
    ask_component = Signal(str)
    sources_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.catalog = load_catalog()
        self.claims = load_knowledge(catalog=self.catalog)["claims"]
        self.components = {record["id"]: record for record in self.catalog["components"]}
        self.sources = {record["id"]: record for record in self.catalog["sources"]}
        layout = QVBoxLayout(self)
        layout.addWidget(_title("Component explorer"))
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search name, part number, alias or purpose")
        self.search.setAccessibleName("Search robot components")
        filters.addWidget(self.search, 1)
        self.category = QComboBox()
        self.category.setAccessibleName("Component category")
        self.category.addItems(["All categories", *sorted({c["subsystem"] for c in self.components.values()})])
        filters.addWidget(self.category)
        self.evidence = QComboBox()
        self.evidence.setAccessibleName("Component evidence")
        self.evidence.addItems(["All evidence", *sorted({c["state"] for c in self.components.values()})])
        filters.addWidget(self.evidence)
        layout.addLayout(filters)
        split = QSplitter()
        self.cards = QListWidget()
        self.cards.setAccessibleName("Component cards")
        self.cards.setWordWrap(True)
        split.addWidget(self.cards)
        self.details = QTextBrowser()
        self.details.setAccessibleName("Component purpose, specifications and references")
        self.details.setOpenExternalLinks(True)
        split.addWidget(self.details)
        split.setSizes([340, 650])
        layout.addWidget(split, 1)
        actions = QHBoxLayout()
        self.ask_button = QPushButton("Ask about this component")
        self.ask_button.setObjectName("primary")
        self.ask_button.clicked.connect(self._ask)
        self.compare_button = QPushButton("Compare components")
        self.compare_button.clicked.connect(self._compare)
        actions.addWidget(self.ask_button)
        self.pinout_button = QPushButton("View pinout")
        self.pinout_button.clicked.connect(self._pinout)
        actions.addWidget(self.pinout_button)
        self.cad_button = QPushButton("View 3D model")
        self.cad_button.clicked.connect(self._cad)
        actions.addWidget(self.cad_button)
        self.sources_button = QPushButton("Local datasheets")
        self.sources_button.clicked.connect(self._sources)
        actions.addWidget(self.sources_button)
        actions.addWidget(self.compare_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.search.textChanged.connect(self.populate)
        self.category.currentTextChanged.connect(self.populate)
        self.evidence.currentTextChanged.connect(self.populate)
        self.cards.currentItemChanged.connect(self._show)
        self.populate()

    def _related(self, identifier):
        primary = [claim for claim in self.claims if claim["components"][0] == identifier]
        return primary or [claim for claim in self.claims if identifier in claim["components"]][:2]

    def populate(self, *_):
        query = self.search.text().casefold().strip()
        self.cards.clear()
        for key, record in self.components.items():
            if self.category.currentIndex() and record["subsystem"] != self.category.currentText():
                continue
            if self.evidence.currentIndex() and record["state"] != self.evidence.currentText():
                continue
            related = self._related(key)
            purposes = [claim["applications"][0] for claim in related]
            if query not in " ".join([str(record), *purposes]).casefold():
                continue
            parts = ", ".join(p["value"] for p in record.get("part_numbers", []))
            label = f"{record['name']}\n{record['subsystem'].title()} · {record['state'].replace('_', ' ')}"
            if parts:
                label += f" · {parts}"
            if purposes:
                label += f"\n{purposes[0]}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setSizeHint(QSize(0, 71))
            self.cards.addItem(item)
        self.cards.setCurrentRow(0)
        if not self.cards.count():
            self._show(None)

    def select_component(self, identifier):
        for index in range(self.cards.count()):
            item = self.cards.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == identifier:
                self.cards.setCurrentItem(item)
                return True
        return False

    def _show(self, item, previous=None):
        self.ask_button.setEnabled(item is not None)
        self.compare_button.setEnabled(item is not None)
        self.cad_button.setEnabled(item is not None)
        self.sources_button.setEnabled(item is not None)
        identifier = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.pinout_button.setVisible(identifier in CONNECTORS)
        if item is None:
            self.details.setPlainText("No matching components. Change the search or filters.")
            return
        self.details.setHtml(self._detail_html(item.data(Qt.ItemDataRole.UserRole)))

    def _detail_html(self, identifier):
        record = self.components[identifier]
        parts = ", ".join(
            f"{part['value']} ({part['status'].replace('_', ' ')})"
            for part in record.get("part_numbers", [])
        ) or "Exact part number unavailable"
        related = self._related(identifier)
        blocks = [
            f"<h2>{escape(record['name'])}</h2>",
            "<p>Approved component picture unavailable.</p>",
            f"<p>{escape(parts)} · {escape(record['state'].replace('_', ' '))}</p>",
            f"<p>Physical test: {escape(record['test_status'].replace('_', ' '))}</p>",
            f"<p>{escape(record['subsystem'].title())} · "
            f"{escape(str(record['count']) if record['count'] else 'Quantity unknown')}</p>",
        ]
        source_ids = dict.fromkeys(record["evidence"])
        for claim in related:
            source_ids.update(dict.fromkeys(claim["sources"]))
            blocks.append(f"<p><b>{escape(claim['statement'])}</b><br>{escape(claim['condition'])}</p>")
            for label, field in (
                ("Applications", "applications"),
                ("Compatibility", "compatibility"),
                ("Risks", "risks"),
                ("Verification", "next_steps"),
            ):
                blocks.append(f"<p><b>{label}</b> {escape('; '.join(claim[field]))}</p>")
        blocks.append(f"<h3>Next engineering action</h3><p>{escape(record['next_action'])}</p>")
        if identifier not in CONNECTORS:
            blocks.append("<p>Approved pinout unavailable for this component.</p>")
        blocks.append("<p>Open the 3D explorer to import an authorized local model.</p>")
        blocks.append("<h3>Datasheets and references</h3>")
        for source_id in source_ids:
            source = self.sources[source_id]
            blocks.append(f'<p><a href="{escape(source["url"])}">{escape(source["title"])}</a></p>')
        return "".join(blocks)

    def _ask(self):
        item = self.cards.currentItem()
        if item:
            self.ask_component.emit(item.data(Qt.ItemDataRole.UserRole))

    def _sources(self):
        item = self.cards.currentItem()
        if item:
            self.sources_requested.emit(item.data(Qt.ItemDataRole.UserRole))

    def _pinout(self):
        from labview_ai.ui.pinout_viewer import PinoutViewer

        item = self.cards.currentItem()
        if item:
            identifier = item.data(Qt.ItemDataRole.UserRole)
            if identifier in CONNECTORS:
                PinoutViewer(identifier, self).show()

    def _cad(self):
        from labview_ai.ui.cad_explorer import CadExplorer

        item = self.cards.currentItem()
        if not item:
            return
        identifier = item.data(Qt.ItemDataRole.UserRole)
        existing = self.findChild(CadExplorer)
        if existing:
            existing.component.setCurrentIndex(existing.component.findData(identifier))
            existing.show()
            existing.raise_()
            return
        names = {key: record["name"] for key, record in self.components.items()}
        viewer = CadExplorer(identifier, names[identifier], self, components=names)
        viewer.component_requested.connect(lambda key: self._open_from_cad(viewer, key))
        viewer.show()

    def _open_from_cad(self, viewer, identifier):
        self.search.clear()
        self.category.setCurrentIndex(0)
        self.evidence.setCurrentIndex(0)
        self.select_component(identifier)
        viewer.hide()

    def _compare(self):
        selected = self.cards.currentItem().data(Qt.ItemDataRole.UserRole)
        dialog = QDialog(self)
        dialog.setWindowTitle("Compare component evidence")
        dialog.resize(900, 560)
        layout = QVBoxLayout(dialog)
        other = QComboBox()
        other.setAccessibleName("Comparison component")
        for part, record in self.components.items():
            if part != selected:
                other.addItem(record["name"], part)
        layout.addWidget(other)
        split = QSplitter()
        left = QTextBrowser()
        right = QTextBrowser()
        for browser in (left, right):
            browser.setOpenExternalLinks(True)
            split.addWidget(browser)
        left.setHtml(self._detail_html(selected))
        right.setHtml(self._detail_html(other.currentData()))
        other.currentIndexChanged.connect(lambda _: right.setHtml(self._detail_html(other.currentData())))
        layout.addWidget(split)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
