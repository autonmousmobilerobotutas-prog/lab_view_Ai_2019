"""Read-only whole-robot inventory viewer for the existing PySide6 desktop UI.

Displays evidenced component status only. No robot connection, I/O or motor control.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot import load_catalog, status_summary


class RobotKitDialog(QDialog):
    """Evidence-aware read-only kit overview."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Autonomous Robot — kit inventory (read-only)")
        self.setMinimumSize(750, 500)
        data = load_catalog()
        status = status_summary(data)

        layout = QVBoxLayout(self)
        heading = QLabel(
            f"{status['component_records']} kit/software records · "
            f"{status['subsystem_records']} subsystems · "
            f"snapshot {status['snapshot_date']}",
            self,
        )
        heading.setAccessibleName("Robot inventory snapshot")
        layout.addWidget(heading)

        warning = QLabel(
            "Historical/reported evidence only. No connected hardware was inspected, "
            "no motors were powered, and no tests are marked passed.",
            self,
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        self.catalog_tree = QTreeWidget(self)
        self.catalog_tree.setHeaderLabels(["Component / subsystem", "Evidence", "Test"])
        self.catalog_tree.setAccessibleName("Robot kit components")
        groups: dict[str, QTreeWidgetItem] = {}
        for component in data["components"]:
            group_name = component["subsystem"]
            group = groups.get(group_name)
            if group is None:
                group = QTreeWidgetItem(self.catalog_tree, [group_name, "", ""])
                groups[group_name] = group
            item = QTreeWidgetItem(group, [
                component["name"],
                component["state"],
                component["test_status"],
            ])
            item.setToolTip(0, component["next_action"])
        self.catalog_tree.expandAll()
        layout.addWidget(self.catalog_tree, stretch=1)

        self.next_steps = QTreeWidget(self)
        self.next_steps.setHeaderLabels(["Subsystem", "Next safe step"])
        self.next_steps.setAccessibleName("Subsystem next steps")
        for subsystem in data["subsystems"]:
            QTreeWidgetItem(self.next_steps, [subsystem["name"], subsystem["next_step"]])
        layout.addWidget(self.next_steps, stretch=1)

        bottom = QHBoxLayout()
        bottom.addWidget(QLabel(
            "Read full source links and status notes with: python -m labview_ai.robot sources",
            self,
        ))
        bottom.addStretch(1)
        close = QPushButton("Close", self)
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        layout.addLayout(bottom)
