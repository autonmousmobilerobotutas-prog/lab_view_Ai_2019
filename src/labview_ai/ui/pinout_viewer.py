"""Interactive electrical references with no hardware I/O."""

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.pinout import (
    CONNECTORS,
    REFERENCE_REVISIONS,
    allocation_options,
    pins_for,
    review_allocations,
)


class PinoutViewer(QDialog):
    def __init__(self, device: str, parent=None):
        super().__init__(parent)
        self.device = device
        self.setWindowTitle(
            "NI myRIO-1900 pinout" if device == "myrio" else "Studica MXP-MD2 reference"
        )
        self.resize(950, 650)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        layout = QVBoxLayout(self)
        warning = QLabel(
            "Physical hardware revision and jumper state are unverified. Reference only."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        view = QWidget()
        tabs.addTab(view, "Connector reference")
        pane = QVBoxLayout(view)
        controls = QHBoxLayout()
        self.connector = QComboBox()
        self.connector.addItems(CONNECTORS[device])
        self.connector.setAccessibleName("Connector")
        controls.addWidget(self.connector)
        self.reference = QComboBox()
        self.reference.setAccessibleName("Reference applicability")
        self.reference.addItem(REFERENCE_REVISIONS[device], REFERENCE_REVISIONS[device])
        self.reference.addItem("Different or unmatched revision", "unmatched")
        controls.addWidget(self.reference)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search pin, signal or function")
        controls.addWidget(self.search, 1)
        pane.addLayout(controls)
        self.diagram = QGridLayout()
        pane.addLayout(self.diagram)
        self.diagram_note = QLabel()
        self.diagram_note.setWordWrap(True)
        pane.addWidget(self.diagram_note)
        row = QHBoxLayout()
        self.table = QTableWidget(0, 3)
        self.table.setAccessibleName("Documented pins and logical functions")
        self.table.setHorizontalHeaderLabels(["Identifier", "Signal", "Function"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        row.addWidget(self.table, 3)
        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(True)
        row.addWidget(self.detail, 2)
        pane.addLayout(row, 1)
        self.connector.currentTextChanged.connect(self.populate)
        self.reference.currentIndexChanged.connect(self.populate)
        self.search.textChanged.connect(self.populate)
        self.table.currentCellChanged.connect(self.show_pin)
        if device == "md2":
            tabs.addTab(self._allocation_panel(), "Proposed allocation")
        self.populate()

    def populate(self, *_):
        while self.diagram.count():
            item = self.diagram.takeAt(0)
            button = item.widget()
            button.hide()
            button.deleteLater()
        connector = self.connector.currentText()
        records = pins_for(self.device, connector, revision=self.reference.currentData())
        query = self.search.text().casefold().strip()
        self.visible_pins = [
            pin
            for pin in records
            if query in f"{pin.identifier} {pin.signal} {pin.function}".casefold()
        ]
        self.diagram_note.setText(
            f"{connector} · numbered reference view"
            if self.device == "myrio"
            else f"{connector} · logical grouping, physical orientation unavailable"
        )
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.visible_pins))
        for index, pin in enumerate(self.visible_pins):
            for column, value in enumerate((pin.identifier, pin.signal, pin.function)):
                self.table.setItem(index, column, QTableWidgetItem(value))
            button = QPushButton(pin.identifier)
            button.setCheckable(True)
            button.setAccessibleName(f"{connector} {pin.identifier} {pin.signal}")
            button.setToolTip(pin.function)
            button.clicked.connect(lambda checked=False, r=index: self.table.selectRow(r))
            if connector.startswith("MXP ") and pin.physical_pin:
                position = int(pin.identifier) - 1
                coordinates = (position % 2, 16 - position // 2)
                button.setMaximumWidth(48)
            else:
                coordinates = divmod(index, 8)
            self.diagram.addWidget(button, *coordinates)
        if self.visible_pins:
            self.table.selectRow(0)
            self.show_pin(0)
        else:
            self.detail.setPlainText(
                "No approved mapping for the selected revision."
                if not records else "No documented pins match this search."
            )

    def show_pin(self, row, *_):
        if not 0 <= row < len(self.visible_pins):
            return
        pin = self.visible_pins[row]
        for i in range(self.diagram.count()):
            button = self.diagram.itemAt(i).widget()
            button.setChecked(button.text() == pin.identifier)
        lines = (
            (
                "Identification",
                "Documented physical pin" if pin.physical_pin else "Logical function or header",
            ),
            ("Signal", pin.signal),
            ("Direction", pin.direction),
            ("Electrical domain", pin.voltage or "Unknown"),
            ("LabVIEW interface", pin.interface or "Not established for this reference"),
            ("Compatibility", pin.compatible),
            ("Document revision", REFERENCE_REVISIONS[self.device]),
            ("Physical revision", "Unknown / unverified on this robot"),
            ("Evidence", "Manufacturer reference" if pin.physical_pin else "Project-reviewed datasheet mapping"),
            ("Publisher", "National Instruments" if pin.physical_pin else "Studica"),
        )
        body = "".join(f"<p><b>{escape(label)}</b> {escape(value)}</p>" for label, value in lines)
        self.detail.setHtml(
            f"<h2>{escape(pin.function)}</h2>{body}"
            f'<p><a href="{escape(pin.source)}">Datasheet</a> · {escape(pin.section)}</p>'
        )

    def _allocation_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        diagram = QLabel(
            "Functional domains: myRIO MXP ⇢ MD2 logic ⇢ M0 / M1. J7 motor and J8 servo supplies are separate."
        )
        diagram.setWordWrap(True)
        layout.addWidget(diagram)
        checks = [QCheckBox(owner) for owner in allocation_options()]
        for checkbox in checks:
            layout.addWidget(checkbox)
        motors = QSpinBox()
        motors.setRange(0, 16)
        motors.setPrefix("Independent motors: ")
        layout.addWidget(motors)
        reserved = QCheckBox("The proposed MXP port is already occupied")
        layout.addWidget(reserved)
        voltage = QLineEdit()
        voltage.setPlaceholderText("Proposed J7 DC voltage, if known")
        layout.addWidget(voltage)
        output = QLabel()
        output.setWordWrap(True)
        layout.addWidget(output)
        layout.addStretch()

        def update(*_):
            try:
                volts = float(voltage.text()) if voltage.text().strip() else None
            except ValueError:
                output.setText("Enter a numeric proposed voltage or leave the field blank.")
                return
            findings = review_allocations(
                tuple(check.text() for check in checks if check.isChecked()),
                motors=motors.value(),
                port_occupied=reserved.isChecked(),
                j7_voltage=volts,
            )
            output.setText("\n".join(findings))

        for check in (*checks, reserved):
            check.toggled.connect(update)
        motors.valueChanged.connect(update)
        voltage.textChanged.connect(update)
        update()
        return panel
