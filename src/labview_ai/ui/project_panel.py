"""Left pane: project/target navigation with explicit support states."""
from __future__ import annotations

import platform

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.ui.states import platform_native_build_note, target_support_note

TARGET_ROLE = Qt.ItemDataRole.UserRole


class ProjectPanel(QWidget):
    """Target tree: selecting a target node emits :attr:`targetSelected`."""

    targetSelected = Signal(str)  # "host" | "myrio_rt"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAccessibleName("Project navigation")
        self.setAccessibleDescription(
            "Choose the build target and inspect project folders. "
            "Only target nodes change the selected target."
        )

        self._tree = QTreeWidget(self)
        self._tree.setHeaderLabels(["Project / Target", "State"])
        self._tree.setAccessibleName("Project and target tree")
        self._tree.setAccessibleDescription(
            "Select 'My Computer (host)' or 'myRIO RT (myrio_rt)' to change the target."
        )
        self._tree.setUniformRowHeights(True)
        self._tree.setMinimumWidth(240)
        header = self._tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        self._host_item = self._add_target("My Computer (host)", "host", "supported")
        self._myrio_item = self._add_target(
            "myRIO RT (myrio_rt)", "myrio_rt", "build-only"
        )

        project_root = QTreeWidgetItem(self._tree, ["Project folders", "read-only"])
        verified = QTreeWidgetItem(project_root, ["Verified VIs", "none yet"])
        generated = QTreeWidgetItem(project_root, ["Generated VIs", "none yet"])
        verified.setDisabled(True)
        generated.setDisabled(True)
        project_root.setExpanded(True)

        self._note = QWidget(self)
        note_layout = QVBoxLayout(self._note)
        note_layout.setContentsMargins(0, 6, 0, 0)

        self._note_label = QLabel(self._note)
        self._note_label.setWordWrap(True)
        self._note_label.setAccessibleName("Selected target support note")
        note_layout.addWidget(self._note_label)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self._tree, stretch=1)
        layout.addWidget(self._note)

        self._current_target = "host"
        self._native_note = platform_native_build_note(platform.system())
        self._tree.itemSelectionChanged.connect(self._on_selection_changed)
        self._tree.setCurrentItem(self._host_item)
        self._host_item.setSelected(True)
        self.set_target("host")

    # --- public API ---------------------------------------------------------
    def _add_target(self, label: str, target: str, state: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([label, state])
        item.setData(0, TARGET_ROLE, target)
        self._tree.addTopLevelItem(item)
        return item

    def target(self) -> str:
        return self._current_target

    def set_target(self, target: str) -> None:
        item = self._host_item if target == "host" else self._myrio_item
        self._current_target = target
        if self._tree.currentItem() is not item:
            self._tree.setCurrentItem(item)
            item.setSelected(True)
        self._apply_note(target)

    def set_native_build_note(self, system: str) -> None:
        self._native_note = platform_native_build_note(system)
        self._apply_note(self.target())

    def tree(self) -> QTreeWidget:
        return self._tree

    def target_item(self, target: str) -> QTreeWidgetItem:
        return self._host_item if target == "host" else self._myrio_item

    def note_text(self) -> str:
        return self._note_label.text()

    def project_folder_item(self) -> QTreeWidgetItem:
        return self._tree.topLevelItem(2)

    # --- internals ----------------------------------------------------------
    def _apply_note(self, target: str) -> None:
        parts = [target_support_note(target), self._native_note]
        self._note_label.setText(" ".join(parts))

    def _on_selection_changed(self) -> None:
        current = self._tree.currentItem()
        if current is None:
            return
        target = current.data(0, TARGET_ROLE)
        if target is None:
            # Re-select the previous target so read-only folders never change it.
            previous = self._current_target
            item = self._host_item if previous == "host" else self._myrio_item
            self._tree.blockSignals(True)
            self._tree.setCurrentItem(item)
            item.setSelected(True)
            self._tree.blockSignals(False)
            return
        self._current_target = str(target)
        self._apply_note(str(target))
        self.targetSelected.emit(str(target))
