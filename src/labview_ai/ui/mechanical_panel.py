"""Assembly workspace using the existing local CAD renderer."""

import json
from dataclasses import asdict, fields, replace
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QFileSystemWatcher, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from labview_ai.resources import load_json
from labview_ai.robot.cad import MAX_FACES, CadError
from labview_ai.robot.mechanical import (
    MESH_UNITS,
    REVIEW_STAGES,
    SLOTS,
    AssemblyAsset,
    Corner,
    MassPoint,
    Measurement,
    clearance,
    load_asset,
    mesh_bounds,
    placed_mesh,
    review_corners,
    review_measurements,
    stability,
)
from labview_ai.ui.cad_explorer import MeshCanvas, Part
from labview_ai.ui.workers import FunctionJob

SETTINGS_KEY = "mechanical_engineering/v1"
MAX_ASSETS = 16
MAX_ROWS = 40
TABLES = {
    "measurements": (Measurement, ("Subject", "Basis", "Value (mm)", "Evidence")),
    "corners": (
        Corner,
        (
            "Wheel",
            "Motor label",
            "Motor model",
            "Bracket label",
            "Radius (mm)",
            "Wheel XYZ (mm)",
            "Shaft axis XYZ",
            "Roller direction",
            "Shaft Ø (mm)",
            "Hub bore (mm)",
            "Fasteners / hole dimensions",
            "Frame gap (mm)",
            "Cable gap (mm)",
            "Wrench gap (mm)",
            "Evidence",
        ),
    ),
    "masses": (MassPoint, ("Component", "Mass (kg)", "Center XYZ (mm)", "Evidence")),
}
CATALOG_KEYS = (
    "frame",
    "drive_motors",
    "motor_mount",
    "omni_wheels",
    "axle_hub",
    "gusset_90",
    "inside_corner_brackets",
    "upright_frame",
    "myrio",
    "power_12v",
    "gripper",
)
DEFAULT_MEASUREMENTS = (
    "Chassis width",
    "Chassis length",
    "Chassis height",
    "Bracket thickness",
    "Gantry guide offset",
    "Lift travel",
    "Lift clearance",
    "Gripper reach",
)


def _label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _entry(text):
    edit = QLineEdit()
    edit.setMaxLength(400)
    edit.setPlaceholderText(text)
    return edit


def _texts(row, model):
    return {
        field.name: row[field.name][:400]
        for field in fields(model)
        if isinstance(row.get(field.name), str)
    }


def _assets(rows):
    if not isinstance(rows, list):
        return []
    result = []
    for row in rows[:MAX_ASSETS]:
        if not isinstance(row, dict):
            continue
        strings = _texts(row, AssemblyAsset)
        identity = strings.get("identity")
        if not identity or any(asset.identity == identity for asset in result):
            continue
        if (
            not {"component", "path", "unit", "source", "license_status", "digest"}
            <= strings.keys()
        ):
            continue
        if not strings["digest"] or not strings["source"] or not strings["license_status"]:
            continue
        poses = {}
        for key in ("translation", "rotation"):
            values = row.get(key)
            if (
                isinstance(values, list)
                and len(values) == 3
                and all(type(x) in (int, float) and -1e6 <= x <= 1e6 for x in values)
            ):
                poses[key] = tuple(values)
        if len(poses) == 2:
            result.append(
                AssemblyAsset(**strings, **poses, visible=row.get("visible") is not False)
            )
    return result


def _load_scene(assets, remaining):
    meshes, errors = {}, {}
    for asset in assets:
        try:
            checked, mesh = load_asset(asset)
            if len(mesh.faces) > remaining:
                raise CadError("Assembly exceeds 20,000 triangles. Simplify or remove other parts.")
            remaining -= len(mesh.faces)
            meshes[asset.identity] = (checked, mesh)
        except CadError as exc:
            errors[asset.identity] = str(exc)
    return meshes, errors


class MechanicalPanel(QWidget):
    def __init__(self, settings, catalog, pool, motor_ids, parent=None):
        super().__init__(parent)
        self.settings, self.pool, self.motor_ids = settings, pool, motor_ids
        self.catalog = catalog
        self.assets, self.meshes, self.errors = [], {}, {}
        self._items, self._displayed, self.bounds = {}, [], {}
        self._receipt = {}
        self._restoring = True
        self._loaded = False
        self._job = None
        self._append = False
        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(self._file_changed)
        layout = QVBoxLayout(self)
        heading = _label("Robot Mechanical Engineering Center")
        heading.setObjectName("app_title")
        layout.addWidget(heading)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self._assembly_page()
        self._inventory_page()
        self._records_page(
            "measurements",
            "Measurements and lift",
            "Record actual chassis, mount, gantry alignment, guide/carriage travel, lift clearance "
            "and gripper reach in mm. Use “Measured” or “Reference” and cite the method or drawing.",
        )
        self._records_page(
            "corners",
            "Four wheel mounts",
            "Enter lift-safe wheel centers and shaft directions as comma-separated XYZ in the "
            "robot frame. Confirm roller direction, hub and shaft geometry, hole location, "
            "fasteners and tool/cable access. Record the physical motor label from Electrical Engineering.",
        )
        self._stability_page()
        self._review_page()

        actions = QHBoxLayout()
        self.save_button = QPushButton("Save assembly and records")
        self.save_button.clicked.connect(self._save)
        self.notice = _label()
        actions.addWidget(self.save_button)
        actions.addWidget(self.notice, 1)
        layout.addLayout(actions)
        self._load()
        self._restoring = False
        self._loaded = not self.assets
        self.refresh_review()

    def _page(self, title, note):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_label(note))
        self.tabs.addTab(page, title)
        return layout

    def _assembly_page(self):
        layout = self._page(
            "Assembly",
            "Proposed placements · +X robot right, +Y pickup/front, +Z up. "
            "Origin at lower-deck center. Model coordinates and translations use mm.",
        )
        actions = QHBoxLayout()
        self.component = QComboBox()
        self.component_labels = {}
        components = {item["id"]: item for item in self.catalog["components"]}
        for key in CATALOG_KEYS:
            if item := components.get(key):
                number = next(
                    (
                        part["value"]
                        for part in item.get("part_numbers", ())
                        if part.get("status") == "candidate_reference"
                    ),
                    "",
                )
                label = f"{item['name']} · {number} candidate" if number else item["name"]
                self.component_labels[key] = label
        self.component_labels.update(
            {
                "upright_anchor": "Upright anchor · 62535 candidate",
                "chassis_lift": "User-supplied chassis or lift",
            }
        )
        for key, title in self.component_labels.items():
            self.component.addItem(title, key)
        self.import_button = QPushButton("Import authorized CAD")
        self.import_button.clicked.connect(self._browse)
        self.remove_button = QPushButton("Remove selected")
        self.remove_button.clicked.connect(self._remove)
        self.reload_button = QPushButton("Reload local files")
        self.reload_button.clicked.connect(self._reload)
        for widget in (
            self.component,
            self.import_button,
            self.remove_button,
            self.reload_button,
        ):
            actions.addWidget(widget)
        layout.addLayout(actions)
        split = QSplitter()
        inspector = QWidget()
        inspector_layout = QVBoxLayout(inspector)
        inspector_layout.setContentsMargins(0, 0, 4, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Components / local references"])
        self.tree.setAccessibleName("Assembly components and visibility")
        self.tree.currentItemChanged.connect(self._select)
        self.tree.itemChanged.connect(self._show_part)
        self.canvas = MeshCanvas()
        self.canvas.setMinimumHeight(190)
        self.canvas.show_origin = True
        self.canvas.part_picked.connect(self._pick)
        self.tree.setMinimumHeight(60)
        inspector_layout.addWidget(self.tree, 1)
        coords = QGridLayout()
        self.pose_edits = []
        for i, name in enumerate(("X mm", "Y mm", "Z mm", "Rx °", "Ry °", "Rz °")):
            edit = QDoubleSpinBox()
            edit.setRange(-1e6, 1e6)
            edit.setDecimals(3)
            edit.setAccessibleName(name)
            self.pose_edits.append(edit)
            row, col = divmod(i, 3)
            coords.addWidget(QLabel(name), 2 * row, col)
            coords.addWidget(edit, 2 * row + 1, col)
        self.apply_pose = QPushButton("Apply pose")
        self.apply_pose.clicked.connect(self._apply_pose)
        fit = QPushButton("Fit viewport")
        fit.clicked.connect(self.canvas.fit)
        inspector_layout.addLayout(coords)
        pose_actions = QHBoxLayout()
        pose_actions.addWidget(self.apply_pose)
        pose_actions.addWidget(fit)
        inspector_layout.addLayout(pose_actions)
        split.addWidget(inspector)
        split.addWidget(self.canvas)
        split.setSizes([276, 685])
        layout.addWidget(split, 1)
        self.geometry = _label()
        layout.addWidget(self.geometry)

    def _inventory_page(self):
        layout = self._page(
            "Inventory and sources", "Candidate CAD and project inventory references."
        )
        try:
            facts = load_json("layout_concept.v1.json")["geometry"]["reported_approx_dimensions_mm"]
            reported = " × ".join(str(facts[key]) for key in ("width", "length", "height"))
            layout.addWidget(
                _label(f"Reported chassis W × L × H: {reported} mm. Field measurements pending.")
            )
        except (OSError, ValueError, KeyError):
            layout.addWidget(_label("Reported layout dimensions unavailable."))
        components = {item["id"]: item for item in self.catalog["components"]}
        sources = {item["id"]: item for item in self.catalog["sources"]}
        self.inventory = QTreeWidget()
        self.inventory.setHeaderLabels(["Component / reference", "Evidence state", "Source ID"])
        for key, label in self.component_labels.items():
            record = components.get(key, {})
            state = record.get("model_status", "geometry pending").replace("_", " ")
            parent = QTreeWidgetItem(self.inventory, [label, state])
            for ref in record.get("evidence", ()):
                if item := sources.get(ref):
                    child = QTreeWidgetItem(parent, [item["title"], item["kind"], ref])
                    child.setToolTip(0, item["url"])
                    child.setData(0, Qt.ItemDataRole.UserRole, item["url"])
        self.inventory.setColumnWidth(0, 390)
        self.inventory.itemActivated.connect(self._open_reference)
        layout.addWidget(self.inventory, 1)
        link = QLabel(
            '<a href="https://drive.google.com/file/d/1oilTKXHp9PjOBhDSWJuFiXAVET9YdA96/view">'
            "62535 anchor reference</a> · "
            '<a href="https://drive.google.com/file/d/1TYw3aEu7AzsGssagMSI4OHfs1y3kfRyx/view">'
            "NI myRIO enclosure reference</a>"
        )
        link.setOpenExternalLinks(True)
        layout.addWidget(link)

    def _open_reference(self, item, _):
        text = item.data(0, Qt.ItemDataRole.UserRole)
        if text:
            url = QUrl(text)
            if url.scheme() == "https" and url.host():
                QDesktopServices.openUrl(url)

    def _records_page(self, name, title, note):
        layout = self._page(title, note)
        if name == "corners":
            self.electrical = _label()
            layout.addWidget(self.electrical)
        self._make_table(name, layout)

    def _make_table(self, name, layout):
        model, headers = TABLES[name]
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setStretchLastSection(True)
        table.setAccessibleName(name.capitalize() + " records")
        table.itemChanged.connect(self._edited)
        setattr(self, name, table)
        if name != "corners":
            row = QHBoxLayout()
            for title, action in (
                ("Add row", lambda: self._add_row(name, model())),
                ("Remove selected row", lambda: self._remove_row(name)),
            ):
                button = QPushButton(title)
                button.clicked.connect(action)
                row.addWidget(button)
            row.addStretch()
            layout.addLayout(row)
        layout.addWidget(table, 1)

    def _stability_page(self):
        layout = self._page(
            "Mass and stability",
            "Record all masses for one stationary level-floor scenario, including chassis, battery, "
            "lift, end effector and payload where applicable. Use a separate record for a worst-case pose.",
        )
        self._make_table("masses", layout)
        contacts = QFormLayout()
        self.contacts = []
        for slot in SLOTS:
            edit = _entry("X, Y in mm")
            edit.textChanged.connect(self._edited)
            self.contacts.append(edit)
            contacts.addRow(f"{slot} floor contact", edit)
        self.contact_source = _entry("Measured contact evidence")
        self.contact_source.textChanged.connect(self._edited)
        contacts.addRow("Contact evidence", self.contact_source)
        layout.addLayout(contacts)
        self.complete = QCheckBox("Mass list complete for this static scenario")
        self.complete.toggled.connect(self._edited)
        layout.addWidget(self.complete)
        self.balance = _label()
        layout.addWidget(self.balance)

    def _review_page(self):
        layout = self._page(
            "Review",
            "CAD findings flag bounding-box overlap and separation. Record physical fit, loads "
            "and approvals from human evidence. A reference preview does not certify strength or drivetrain kinematics.",
        )
        self.review_status = _label()
        layout.addWidget(self.review_status)
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        layout.addWidget(self.findings, 1)
        actions = QHBoxLayout()
        self.stage = QComboBox()
        self.stage.addItems(REVIEW_STAGES)
        self.evidence = _entry("Reviewer / inspection evidence reference")
        self.record_button = QPushButton("Record review stage")
        self.record_button.clicked.connect(self._record)
        actions.addWidget(self.stage)
        actions.addWidget(self.evidence, 1)
        actions.addWidget(self.record_button)
        layout.addLayout(actions)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose authorized local geometry", "", "CAD and mesh (*.step *.stp *.stl *.obj)"
        )
        if not path:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Local CAD provenance")
        dialog.setMinimumWidth(470)
        form = QFormLayout(dialog)
        units = QComboBox()
        if Path(path).suffix.casefold() in {".step", ".stp"}:
            units.addItem("STEP file units", "STEP")
        else:
            units.addItem("Select declared file units", "")
            for unit in MESH_UNITS:
                units.addItem(unit, unit)
        source = _entry("Manufacturer link or private catalog reference")
        license_status = _entry("Permission / license status for local use")
        form.addRow("File", _label(Path(path).name))
        form.addRow("Units", units)
        form.addRow("Source", source)
        form.addRow("Permission", license_status)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        go = buttons.button(QDialogButtonBox.StandardButton.Ok)

        def validate():
            go.setEnabled(
                bool(
                    units.currentData() and source.text().strip() and license_status.text().strip()
                )
            )

        units.currentIndexChanged.connect(validate)
        source.textChanged.connect(validate)
        license_status.textChanged.connect(validate)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        validate()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.import_path(
                path,
                self.component.currentData(),
                units.currentData(),
                source.text(),
                license_status.text(),
            )

    def import_path(self, path, component, unit, source, license_status):
        if self._job or not self._loaded:
            self.notice.setText("Wait for the current geometry check to finish.")
            return
        if len(self.assets) >= MAX_ASSETS:
            self.notice.setText(f"An assembly can hold up to {MAX_ASSETS} references.")
            return
        if not all((source.strip(), license_status.strip())):
            self.notice.setText("Enter provenance and local-use permission.")
            return
        item = AssemblyAsset(
            uuid4().hex, component, str(Path(path)), unit, source.strip(), license_status.strip()
        )
        self._load_geometry((item,), append=True)

    def activate(self):
        if not self._loaded and not self._job:
            self._reload()
        else:
            self.refresh_review()

    def _reload(self):
        if not self._job:
            self._load_geometry(tuple(self.assets))

    def _load_geometry(self, assets, *, append=False):
        self._append = append
        remaining = MAX_FACES - (sum(len(m.faces) for m in self.meshes.values()) if append else 0)
        self._job = FunctionJob(lambda: _load_scene(assets, remaining), label="Local CAD import")
        self._job.signals.succeeded.connect(self._geometry_ready)
        self._job.signals.failed.connect(self._geometry_failed)
        self.notice.setText("Checking local geometry…")
        self._busy(True)
        self.pool.start(self._job)

    def _busy(self, busy):
        for control in (
            self.import_button,
            self.reload_button,
            self.remove_button,
            self.save_button,
            self.apply_pose,
            self.tree,
            self.record_button,
        ):
            control.setEnabled(not busy)

    def _geometry_ready(self, result):
        meshes, errors = result
        self._job = None
        self._loaded = True
        self._busy(False)
        selected = self._selected_id()
        if self._append:
            if not meshes:
                self.notice.setText(next(iter(errors.values())))
                return
            for checked, mesh in meshes.values():
                self.assets.append(checked)
                self.meshes[checked.identity] = mesh
                selected = checked.identity
            self._receipt = {}
        else:
            self.assets = [
                meshes[item.identity][0] if item.identity in meshes else item
                for item in self.assets
            ]
            self.meshes = {identity: mesh for identity, (_, mesh) in meshes.items()}
            self.errors = errors
        self.notice.setText(
            "Geometry checked." if not errors else "Some references are unavailable."
        )
        self._rebuild(selected, fit=True)

    def _geometry_failed(self, _summary, _details):
        self._job = None
        self._busy(False)
        self.notice.setText("Local geometry could not be checked.")

    def _selected_id(self):
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def _rebuild(self, selected=None, *, fit=False):
        self._items, groups = {}, {}
        self.tree.blockSignals(True)
        try:
            self.tree.clear()
            for item in self.assets:
                if item.component not in groups:
                    groups[item.component] = QTreeWidgetItem(
                        self.tree, [self.component_labels.get(item.component, item.component)]
                    )
                parent = groups[item.component]
                label = Path(item.path).name + (
                    " · unavailable" if item.identity in self.errors else ""
                )
                row = QTreeWidgetItem(parent, [label])
                row.setData(0, Qt.ItemDataRole.UserRole, item.identity)
                row.setCheckState(
                    0, Qt.CheckState.Checked if item.visible else Qt.CheckState.Unchecked
                )
                self._items[item.identity] = row
                parent.setExpanded(True)
            if selected not in self._items:
                selected = next(iter(self._items), None)
            if selected:
                self.tree.setCurrentItem(self._items[selected])
        finally:
            self.tree.blockSignals(False)
        self._displayed = [item.identity for item in self.assets if item.identity in self.meshes]
        self.canvas.parts = [
            Part(
                Path(item.path),
                item.component,
                placed_mesh(item, self.meshes[item.identity]),
                item.visible,
            )
            for item in self.assets
            if item.identity in self.meshes
        ]
        self.bounds = {
            key: mesh_bounds(part.mesh)
            for key, part in zip(self._displayed, self.canvas.parts, strict=True)
        }
        if fit:
            self.canvas.fit()
        watched = set(self.watcher.files())
        paths = {item.path for item in self.assets if item.identity in self.meshes}
        if watched - paths:
            self.watcher.removePaths(list(watched - paths))
        if paths - watched:
            self.watcher.addPaths(list(paths - watched))
        self._select()
        self.refresh_review()

    def _file_changed(self, path):
        affected = [item.identity for item in self.assets if item.path == path]
        for key in affected:
            self.meshes.pop(key, None)
            self.errors[key] = "Local CAD changed or moved. Reload or reimport before review."
        self._receipt = {}
        self._rebuild(self._selected_id())

    def _select(self, *_):
        key = self._selected_id()
        item = next((item for item in self.assets if item.identity == key), None)
        self.canvas.selected = self._displayed.index(key) if key in self._displayed else -1
        self.remove_button.setEnabled(item is not None and not self._job)
        self.apply_pose.setEnabled(key in self.meshes and not self._job)
        self.canvas.update()
        if item is None:
            self.geometry.setText("Select a local geometry reference to inspect its bounds.")
            return
        for edit, value in zip(self.pose_edits, (*item.translation, *item.rotation), strict=True):
            edit.setValue(value)
        if key in self.meshes:
            sizes = " × ".join(f"{value:.3f}" for value in mesh_bounds(self.meshes[key]).dimensions)
            details = f"Tessellated model bounds: {sizes} mm. SHA-256 {item.digest[:12]}…"
        else:
            details = self.errors.get(key, "Local reference pending.")
        self.geometry.setText(f"{details} · {item.source} · {item.license_status}")

    def _pick(self, index):
        self.tree.setCurrentItem(self._items[self._displayed[index]])

    def _replace(self, key, **changes):
        self.assets = [
            replace(item, **changes) if item.identity == key else item for item in self.assets
        ]
        self._receipt = {}

    def _show_part(self, item, _):
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key:
            visible = item.checkState(0) == Qt.CheckState.Checked
            self._replace(key, visible=visible)
            if key in self._displayed:
                self.canvas.parts[self._displayed.index(key)].visible = visible
                self.canvas.update()
            self.refresh_review()

    def _apply_pose(self):
        key = self._selected_id()
        if key in self.meshes:
            coords = tuple(edit.value() for edit in self.pose_edits)
            self._replace(key, translation=coords[:3], rotation=coords[3:])
            self._rebuild(key)

    def _remove(self):
        key = self._selected_id()
        if key:
            self.assets = [item for item in self.assets if item.identity != key]
            self.meshes.pop(key, None)
            self.errors.pop(key, None)
            self._receipt = {}
            self._rebuild()

    def _add_row(self, name, record):
        table = getattr(self, name)
        row = table.rowCount()
        if row >= MAX_ROWS:
            return
        table.blockSignals(True)
        try:
            table.insertRow(row)
            for col, value in enumerate(vars(record).values()):
                item = QTableWidgetItem(value)
                if name == "corners" and col == 0:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(row, col, item)
        finally:
            table.blockSignals(False)
        self._edited()

    def _remove_row(self, name):
        table = getattr(self, name)
        if table.currentRow() >= 0:
            table.removeRow(table.currentRow())
            self._edited()

    def _read_rows(self, name):
        table = getattr(self, name)
        model, _ = TABLES[name]
        return tuple(
            model(*(table.item(r, c).text().strip()[:400] for c in range(table.columnCount())))
            for r in range(table.rowCount())
        )

    def motor_identities(self):
        """Return mechanical planning labels by corner for the virtual workspace."""
        return {row.slot: row.motor for row in self._read_rows("corners")}

    def _snapshot(self):
        return {
            "assets": [asdict(item) for item in self.assets],
            **{key: [asdict(row) for row in self._read_rows(key)] for key in TABLES},
            "contacts": [item.text().strip() for item in self.contacts],
            "contact_source": self.contact_source.text().strip(),
            "complete": self.complete.isChecked(),
        }

    def _load(self):
        data = {}
        if self.settings is not None:
            try:
                parsed = json.loads(self.settings.value(SETTINGS_KEY, "{}"))
                if isinstance(parsed, dict):
                    data = parsed
            except (TypeError, ValueError):
                self.notice.setText("Saved assembly could not be read.")
        self.assets = _assets(data.get("assets"))
        receipt = data.get("review")
        self._receipt = receipt if isinstance(receipt, dict) else {}
        for name, (model, _) in TABLES.items():
            payload = data.get(name)
            records = (
                [
                    model(**_texts(row, model))
                    for row in payload[:MAX_ROWS]
                    if isinstance(row, dict) and (name != "corners" or row.get("slot") in SLOTS)
                ]
                if isinstance(payload, list)
                else []
            )
            if name == "corners":
                by_slot = {row.slot: row for row in records}
                records = [by_slot.get(slot, Corner(slot)) for slot in SLOTS]
            elif name == "measurements" and payload is None:
                records = [Measurement(subject, "Measured") for subject in DEFAULT_MEASUREMENTS]
            for record in records:
                self._add_row(name, record)
        contacts = data.get("contacts", ())
        if isinstance(contacts, list):
            for edit, value in zip(self.contacts, contacts):
                if isinstance(value, str):
                    edit.setText(value)
        source = data.get("contact_source")
        if isinstance(source, str):
            self.contact_source.setText(source)
        self.complete.setChecked(data.get("complete") is True)
        self._rebuild()

    def _edited(self, *_):
        if not self._restoring:
            self._receipt = {}
            self.refresh_review()

    def refresh_review(self):
        if self._restoring:
            return
        motor_ids = self.motor_ids()
        self.electrical.setText(
            "Electrical motor labels · "
            + "  |  ".join(f"{slot}: {motor_ids.get(slot) or 'unknown'}" for slot in SLOTS)
        )
        fingerprint = json.dumps([self._snapshot(), motor_ids], sort_keys=True).encode()
        self._fingerprint = sha256(fingerprint).hexdigest()
        if self._loaded and (self._receipt.get("fingerprint") != self._fingerprint or self.errors):
            self._receipt = {}
        stage = self._receipt.get("stage")
        self.review_status.setText(
            f"User-recorded · {stage} · {self._receipt.get('evidence', '')}"
            if self._loaded and stage in REVIEW_STAGES
            else "Proposed · physical verification pending"
        )
        self.record_button.setEnabled(self._loaded and not self._job and not self.errors)
        balance = stability(
            self._read_rows("masses"),
            tuple(item.text() for item in self.contacts),
            self.contact_source.text(),
            self.complete.isChecked(),
        )
        text = balance.status
        if balance.center:
            text += (
                " · CoM XYZ "
                + ", ".join(f"{coordinate:.2f}" for coordinate in balance.center)
                + " mm"
            )
        if balance.margin_mm is not None:
            text += f" · signed edge margin {balance.margin_mm:.2f} mm"
            text += "\nSupport hull XY (mm): " + " → ".join(
                f"({x:g}, {y:g})" for x, y in balance.polygon
            )
        self.balance.setText(
            text + "\nStatic projection only. Dynamic margin and structure require separate review."
        )
        notes = ["Geometry clearance (bounds only; includes hidden parts)"]
        notes.extend(
            f"{Path(asset.path).name}: {self.errors[asset.identity]}"
            for asset in self.assets
            if asset.identity in self.errors
        )
        self.canvas.marked.clear()
        names = {item.identity: Path(item.path).name for item in self.assets}
        for first, second in combinations(self.bounds, 2):
            kind, gap = clearance(self.bounds[first], self.bounds[second])
            notes.append(f"{names[first]} / {names[second]} · {kind} · box gap {gap:.3f} mm")
            if kind != "Bounds separated":
                self.canvas.marked.update(
                    (self._displayed.index(first), self._displayed.index(second))
                )
        if len(self.bounds) < 2:
            notes.append("Import a second model to calculate a pairwise gap.")
        self.canvas.update()
        notes.extend(
            (
                "",
                "Measurements",
                *review_measurements(self._read_rows("measurements")),
                "",
                "Motor mounting",
                *review_corners(self._read_rows("corners"), motor_ids),
                "",
                "Static load review",
                text,
            )
        )
        self.findings.setPlainText("\n".join(notes))

    def _record(self):
        stage, evidence = self.stage.currentText(), self.evidence.text().strip()
        if self.errors or not self._loaded or self._job or not evidence:
            self.notice.setText("Check local geometry and enter a reviewer or evidence reference.")
            return
        if stage == "Reference CAD inspected" and not self.meshes:
            self.notice.setText("Import a geometry reference before recording CAD inspection.")
            return
        self.refresh_review()
        self._receipt = {"stage": stage, "evidence": evidence, "fingerprint": self._fingerprint}
        self.refresh_review()
        self.notice.setText("User review recorded in this draft. Save to keep it.")

    def _save(self):
        if self._job or not self._loaded or self.settings is None:
            self.notice.setText(
                "Assembly storage is unavailable or geometry is still being checked."
            )
            return
        self.refresh_review()
        self.settings.setValue(
            SETTINGS_KEY, json.dumps({**self._snapshot(), "review": self._receipt})
        )
        self.settings.sync()
        self.notice.setText(
            "Saved local assembly references and records."
            if self.settings.status() == self.settings.Status.NoError
            else "Could not save local assembly settings."
        )
