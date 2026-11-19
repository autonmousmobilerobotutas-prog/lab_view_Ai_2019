"""Read-only evidence, layout, and local history workspace views."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot import load_catalog, status_summary


class ComponentsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = load_catalog()
        summary = status_summary(self.data)
        layout = QVBoxLayout(self)
        heading = QLabel(
            f"{summary['component_records']} components · {summary['subsystem_records']} systems"
            f" · snapshot {summary['snapshot_date']}", self,
        )
        heading.setAccessibleName("Robot inventory snapshot")
        layout.addWidget(heading)
        note = QLabel("Evidence snapshot — no hardware tests claimed passed.", self)
        layout.addWidget(note)
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("Find a component, model or subsystem…")
        self.search.setAccessibleName("Search robot components")
        layout.addWidget(self.search)
        split = QSplitter(Qt.Orientation.Horizontal, self)
        self.catalog_tree = QTreeWidget(split)
        self.catalog_tree.setHeaderLabels(["Component / subsystem", "Evidence", "Test"])
        self.catalog_tree.setAccessibleName("Robot kit components")
        self.details = QPlainTextEdit(split)
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Component evidence and source details")
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        layout.addWidget(split, 2)
        self.next_steps = QTreeWidget(self)
        self.next_steps.setHeaderLabels(["Subsystem", "Next safe step"])
        for system in self.data["subsystems"]:
            QTreeWidgetItem(self.next_steps, [system["name"], system["next_step"]])
        self.next_steps.setColumnWidth(0, 210)
        layout.addWidget(self.next_steps, 1)
        self.search.textChanged.connect(self.populate)
        self.catalog_tree.currentItemChanged.connect(self.show_component)
        self.populate()

    def populate(self, query=""):
        self.catalog_tree.clear()
        self.details.clear()
        groups = {}
        for component in self.data["components"]:
            if query.casefold() not in " ".join(str(v) for v in component.values()).casefold():
                continue
            group_name = component["subsystem"]
            if group_name not in groups:
                groups[group_name] = QTreeWidgetItem(self.catalog_tree, [group_name, "", ""])
            item = QTreeWidgetItem(groups[group_name], [
                component["name"], component["state"], component["test_status"],
            ])
            item.setData(0, Qt.ItemDataRole.UserRole, component["id"])
        self.catalog_tree.expandAll()
        self.catalog_tree.setColumnWidth(0, 270)
        self.catalog_tree.setColumnWidth(1, 145)

    def show_component(self, current, previous=None):
        if current is None:
            return
        identifier = current.data(0, Qt.ItemDataRole.UserRole)
        component = next((c for c in self.data["components"] if c["id"] == identifier), None)
        if component is None:
            return
        sources = {s["id"]: s for s in self.data["sources"]}
        lines = [component["name"], "", f"Evidence: {component['state']}",
                 f"Testing: {component['test_status']}",
                 f"Quantity: {component['count'] or 'not confirmed'}",
                 f"Identity: {component['model_status']}", "", "Next evidence needed",
                 component["next_action"], "", "Reference links (text only)"]
        for key in component["evidence"]:
            source = sources[key]
            lines.extend([source["title"], source["url"], ""])
        self.details.setPlainText("\n".join(lines))


class LayoutPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        heading = QLabel("Conceptual placement · not measured or approved", self)
        heading.setObjectName("app_title")
        layout.addWidget(heading)
        note = QLabel(
            "Placement zones describe a proposal. Dimensions, clearances, loads and board "
            "identities require measurements before CAD or fabrication approval.", self,
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.tree = QTreeWidget(self)
        self.tree.setHeaderLabels(["Assembly", "Proposed zone", "Required checks"])
        self.tree.setAccessibleName("Conceptual robot placement")
        layout.addWidget(self.tree, 1)
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self._loaded = False

    def load(self):
        if self._loaded:
            return
        try:
            from labview_ai.resources import load_json
            data = load_json("layout_concept.v1.json")
            for part in data["placement_concepts"]:
                QTreeWidgetItem(self.tree, [
                    part["id"], part["zone"].replace("_", " "),
                    ", ".join(part["constraints"]).replace("_", " "),
                ])
            self.tree.setColumnWidth(0, 160)
            self.tree.setColumnWidth(1, 260)
            self.status.setText(data["status"] + " · " + data["geometry"]["warning"])
            self._loaded = True
        except (ImportError, OSError, ValueError, KeyError) as exc:
            self.status.setText(f"Layout resource unavailable: {exc}")


class HistoryPanel(QWidget):
    sessionRequested = Signal(str)
    refreshRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("Saved conversations and build evidence", self))
        refresh = QPushButton("Refresh history", self)
        refresh.clicked.connect(self.refreshRequested.emit)
        row.addWidget(refresh)
        layout.addLayout(row)
        self.sessions = QListWidget(self)
        self.sessions.setAccessibleName("Saved sessions")
        self.sessions.itemDoubleClicked.connect(
            lambda item: self.sessionRequested.emit(item.data(Qt.ItemDataRole.UserRole))
        )
        layout.addWidget(self.sessions, 1)
        layout.addWidget(QLabel("Double-click a session to view its transcript. Approval is never restored."))
        self.builds = QTreeWidget(self)
        self.builds.setHeaderLabels(["VI / job", "State", "Validation", "Created"])
        self.builds.setAccessibleName("Build history")
        layout.addWidget(self.builds, 1)
        self.details = QPlainTextEdit(self)
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Historical build details")
        layout.addWidget(self.details, 1)
        self.builds.currentItemChanged.connect(self._show_build)
        self.note = QLabel("History is stored locally in the selected workspace.", self)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

    def _show_build(self, item, previous=None):
        if item is not None:
            self.details.setPlainText(item.data(0, Qt.ItemDataRole.UserRole) or "")
