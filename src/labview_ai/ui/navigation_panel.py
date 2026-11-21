"""Desktop workspace for the offline navigation simulator."""

import json
from dataclasses import astuple, replace
from math import degrees, dist, radians
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from labview_ai.robot.cpp_navigation import DEFAULT_ACCELERATION, route_fields
from labview_ai.robot.navigation import (
    DT,
    MAX_FILE,
    MAX_ITEMS,
    NavigationError,
    Pose,
    Rectangle,
    Simulation,
    Wheel,
    demo_scenario,
    scenario_from_json,
    scenario_to_json,
    stage_measurements,
)
from labview_ai.robot.navigation_grid import plan_route
from labview_ai.ui.cpp_navigation_process import CppNavigationProcess
from labview_ai.ui.navigation_map import NavigationMap
from labview_ai.ui.workers import FunctionJob

SETTINGS_KEY = "navigation_simulation/v1"


def _label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _table(headers):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.horizontalHeader().setStretchLastSection(True)
    return widget


def _read_local(path):
    with Path(path).open("rb") as stream:
        content = stream.read(MAX_FILE + 1)
    if len(content) > MAX_FILE:
        raise NavigationError("JSON exceeds 64 KiB.")
    return content.decode("utf-8")


class NavigationPanel(QWidget):
    def __init__(self, settings, pool, electrical_ids, mechanical_ids, parent=None):
        super().__init__(parent)
        self.settings, self.pool = settings, pool
        self.electrical_ids, self.mechanical_ids = electrical_ids, mechanical_ids
        self._job = None
        self._closing = False
        self._dirty = False
        self._worker = None
        self._worker_error = ""
        self._cpp_route = None
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(round(1000 * DT))
        self.timer.timeout.connect(self._tick)
        root = QVBoxLayout(self)
        heading = _label("Navigation Simulation")
        heading.setObjectName("app_title")
        root.addWidget(heading)
        self.banner = _label(
            "SIMULATION ONLY · Hypothetical omni wheels and arena. Physical robot unverified."
        )
        root.addWidget(self.banner)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self._simulation_page()
        self._geometry_page()
        self._arena_page()
        self._evidence_page()
        buttons = QHBoxLayout()
        self.save_button = self._button(buttons, "Save virtual setup", self._save_settings)
        self._button(buttons, "Export scenario", self._export)
        self._button(buttons, "Open scenario", self._open)
        self._button(buttons, "Restore demo", self._restore_demo)
        buttons.addStretch()
        root.addLayout(buttons)
        self.status = _label()
        root.addWidget(self.status)
        self._restore_demo()
        if settings and settings.contains(SETTINGS_KEY):
            try:
                self._new(scenario_from_json(settings.value(SETTINGS_KEY)))
            except (NavigationError, TypeError):
                self.status.setText(
                    "Saved virtual setup is unreadable. The built-in demo is loaded."
                )
        self.refresh_links()

    @staticmethod
    def _button(layout, name, handler):
        button = QPushButton(name)
        button.clicked.connect(handler)
        layout.addWidget(button)
        return button

    def _page(self, name):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.tabs.addTab(page, name)
        return page, layout

    def _simulation_page(self):
        _, layout = self._page("Drive")
        backend_row = QHBoxLayout()
        backend_row.addWidget(_label("Simulation backend"))
        self.backend = QComboBox()
        self.backend.setAccessibleName("Simulation backend")
        self.backend.addItems(("Python", "C++ local process"))
        self.backend.currentIndexChanged.connect(self._change_backend)
        backend_row.addWidget(self.backend)
        self.backend_state = _label()
        backend_row.addWidget(self.backend_state, 1)
        layout.addLayout(backend_row)
        controls = QHBoxLayout()
        self.run_button = self._button(controls, "Run waypoints", self._run)
        self.run_button.setObjectName("primary")
        self.pause_button = self._button(controls, "Pause", self._pause)
        self._button(controls, "Reset pose", self._reset)
        self.map_tool = QComboBox()
        self.map_tool.addItems(
            ("Click map: add waypoint", "Click map: set start", "Click map: add 0.4 m obstacle")
        )
        controls.addWidget(self.map_tool)
        controls.addStretch()
        layout.addLayout(controls)
        area = QHBoxLayout()
        self.map = NavigationMap()
        self.map.selected.connect(self._map_action)
        area.addWidget(self.map, 1)
        side = QVBoxLayout()
        self.telemetry = _label()
        self.telemetry.setMinimumWidth(240)
        side.addWidget(self.telemetry)
        self.encoders = _label()
        side.addWidget(self.encoders)
        side.addStretch()
        area.addLayout(side, 0)
        layout.addLayout(area, 1)
        layout.addWidget(
            _label(
                "Cyan: ground truth   Amber: encoder odometry   Purple: planned path and waypoints"
            )
        )
        jog = QHBoxLayout()
        self.manual = []
        for name in ("Body X (m/s)", "Body Y (m/s)", "Yaw (rad/s)"):
            jog.addWidget(_label(name))
            spin = QDoubleSpinBox()
            spin.setRange(-1, 1)
            spin.setSingleStep(0.1)
            spin.setAccessibleName(name)
            jog.addWidget(spin)
            self.manual.append(spin)
        self.manual_button = self._button(jog, "Step 50 ms", self._manual_step)
        jog.addStretch()
        layout.addLayout(jog)

    def _geometry_page(self):
        self.geometry_page, layout = self._page("Virtual robot")
        layout.addWidget(
            _label(
                "Ideal conventional omni wheels. Body +X right, +Y forward. Positive traction "
                "angle is counterclockwise from +X. Use wheel centers and radii in metres."
            )
        )
        self.wheels = _table(
            ("Wheel", "X (m)", "Y (m)", "Radius (m)", "Traction (°)", "Encoder ticks/rev")
        )
        self.wheels.itemChanged.connect(self._edited)
        layout.addWidget(self.wheels, 1)
        form = QFormLayout()
        self.parameters = {}
        for key, label, low, high in (
            ("footprint_m", "Footprint radius (m)", 0.01, 6),
            ("speed_mps", "Follow speed (m/s)", 0.02, 1),
            ("max_wheel_rad_s", "Wheel limit (rad/s)", 1, 40),
            ("encoder_bias_pct", "Synthetic encoder bias (%)", -5, 5),
        ):
            control = self._spin(form, label, low, high)
            self.parameters[key] = control
        layout.addLayout(form)
        self.geometry_state = _label()
        layout.addWidget(self.geometry_state)
        self._button(layout, "Validate and apply scenario", self._apply)

    def _arena_page(self):
        self.arena_page, layout = self._page("Arena and waypoints")
        layout.addWidget(
            _label(
                "Edit the rectangular obstacles and ordered waypoints in metres. Apply resets the simulated pose."
            )
        )
        self.arena_fields = {}
        form = QHBoxLayout()
        for key, label, low, high in (
            ("width", "Width", 1, 12),
            ("height", "Height", 1, 12),
            ("x", "Start X", 0, 12),
            ("y", "Start Y", 0, 12),
            ("heading", "Heading °", -360, 360),
        ):
            form.addWidget(_label(label))
            self.arena_fields[key] = self._spin(form, label, low, high)
        layout.addLayout(form)
        tables = QHBoxLayout()
        for attr, headers, name in (
            ("obstacles", ("X", "Y", "Width", "Height"), "Obstacle"),
            ("waypoints", ("X", "Y"), "Waypoint"),
        ):
            column = QVBoxLayout()
            table = _table(headers)
            table.itemChanged.connect(self._edited)
            setattr(self, attr, table)
            column.addWidget(table, 1)
            row = QHBoxLayout()
            self._button(row, f"Add {name.lower()}", lambda _, a=attr: self._add_row(a))
            self._button(row, "Remove selected", lambda _, t=table: self._remove_row(t))
            column.addLayout(row)
            tables.addLayout(column, 1)
        layout.addLayout(tables, 1)
        self._button(layout, "Validate and apply scenario", self._apply)

    def _evidence_page(self):
        _, layout = self._page("Identity and measurements")
        layout.addWidget(
            _label(
                "FL/FR/RL/RR link the virtual identifiers to planning labels in the Mechanical "
                "and Electrical Engineering Centers. These links are read-only."
            )
        )
        self.links = QPlainTextEdit()
        self.links.setReadOnly(True)
        layout.addWidget(self.links, 1)
        self._button(layout, "Stage future measurement JSON", self._measurements)
        self.measurement = _label("Future physical measurements have not been staged.")
        layout.addWidget(self.measurement)

    def _spin(self, layout, label, low, high):
        control = QDoubleSpinBox()
        control.setRange(low, high)
        control.setDecimals(4)
        control.setAccessibleName(label)
        control.valueChanged.connect(self._edited)
        if isinstance(layout, QFormLayout):
            layout.addRow(label, control)
        else:
            layout.addWidget(control)
        return control

    def _populate(self, table, rows, lock_first=False):
        table.blockSignals(True)
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                cell = QTableWidgetItem(str(value))
                if lock_first and not c:
                    cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(r, c, cell)
        table.blockSignals(False)

    def _new(self, scenario):
        self.sim = Simulation(scenario)
        self.timer.stop()
        self._close_worker()
        self.map.sim = self.sim
        self.map.vision_preview = None
        self._populate(self.wheels, [astuple(w) for w in scenario.wheels], True)
        self._populate(self.obstacles, [astuple(box) for box in scenario.obstacles])
        self._populate(self.waypoints, scenario.waypoints)
        for key, control in self.parameters.items():
            control.blockSignals(True)
            control.setValue(getattr(scenario, key))
            control.blockSignals(False)
        for control, value in zip(
            self.arena_fields.values(),
            (
                scenario.width_m,
                scenario.height_m,
                *scenario.start.xy,
                degrees(scenario.start.heading),
            ),
            strict=True,
        ):
            control.blockSignals(True)
            control.setValue(value)
            control.blockSignals(False)
        self._dirty = False
        self.geometry_state.setText(
            f"Rank {self.sim.model.rank}/3 · Supported: {', '.join(self.sim.model.supported_axes)}"
        )
        if self.backend.currentIndex() == 1:
            self._worker = CppNavigationProcess(self)
            self._worker.updated.connect(self._cpp_update)
            self._worker.failed.connect(self._cpp_error)
            self._worker.start(scenario)
        self._render()

    def _change_backend(self):
        previous = self.sim
        if self._apply():
            if self.sim is previous:
                self._new(previous.scenario)
        else:
            self.backend.blockSignals(True)
            self.backend.setCurrentIndex(int(self._worker is not None))
            self.backend.blockSignals(False)

    def _close_worker(self):
        if self._worker is not None:
            self._worker.dispose()
            self._worker = None
        self._worker_error = ""
        self._cpp_route = None

    def _cpp_error(self, error):
        self._worker_error = error
        self.sim.rates = (0.0,) * 4
        self.timer.stop()
        self._render()

    def _cpp_update(self, data):
        sim = self.sim
        pending_route, self._cpp_route = self._cpp_route, None
        if pending_route is not None and data.state == "Following":
            sim.use_route(pending_route)
            if not self._dirty:
                self.timer.start()
        elif pending_route is not None:
            sim.route, sim.stops = (), ()
        if data.state == "Manual step":
            sim.route, sim.stops = (), ()
        if data.ticks != sim.ticks:
            sim.truth_trace.append(data.truth.xy)
            sim.odom_trace.append(data.odometry.xy)
        sim.truth, sim.odometry = data.truth, data.odometry
        sim.counts, sim.rates = data.counts, data.rates
        sim.ticks, sim.arrived, sim.state = data.ticks, data.arrived, data.state
        sim.detail = {
            "Collision stop": "Virtual footprint intersects a wall or obstacle. Reset to retry.",
            "Fault": "Simulation input fault. Reset to retry.",
            "Route blocked": "C++ rejected the proposed route.",
            "Tracking timeout": "Check speed, wheel geometry and encoder bias.",
            "Waypoints reached": "Arrival is based on estimated odometry.",
        }.get(data.state, "")
        self.geometry_state.setText(
            f"C++ rank 3/3 · Supported: X, Y, yaw · Scaled condition {data.condition:.2f}"
        )
        if sim.state != "Following":
            self.timer.stop()
        self._render()

    def _edited(self, *_):
        self.timer.stop()
        self._dirty = True
        self._render()
        self.status.setText("Scenario edited. Validate and apply to update the simulation.")

    @staticmethod
    def _rows(table):
        return [
            tuple(table.item(r, c).text() for c in range(table.columnCount()))
            for r in range(table.rowCount())
        ]

    def _apply(self):
        if self._job:
            return False
        if not self._dirty:
            return True
        try:
            data = {key: v.value() for key, v in self.arena_fields.items()}
            next_setup = replace(
                self.sim.scenario,
                wheels=tuple(
                    Wheel(slot, float(x), float(y), float(radius), float(angle), int(ticks))
                    for slot, x, y, radius, angle, ticks in self._rows(self.wheels)
                ),
                width_m=data["width"],
                height_m=data["height"],
                start=Pose(data["x"], data["y"], radians(data["heading"])),
                obstacles=tuple(Rectangle(*map(float, row)) for row in self._rows(self.obstacles)),
                waypoints=tuple(tuple(map(float, row)) for row in self._rows(self.waypoints)),
                **{key: v.value() for key, v in self.parameters.items()},
            )
            self._new(next_setup)
        except NavigationError as error:
            self.geometry_state.setText(str(error))
            self.status.setText(str(error))
            return False
        except ValueError:
            self.status.setText("Use numbers in all geometry cells and whole encoder counts.")
            return False
        return True

    def _add_row(self, attr):
        if self._job:
            return
        table = getattr(self, attr)
        if table.rowCount() >= MAX_ITEMS:
            self.status.setText(f"Maximum {MAX_ITEMS} rows.")
            return
        rows = self._rows(table)
        rows.append((1, 1, 0.4, 0.4) if attr == "obstacles" else (1, 1))
        self._populate(table, rows)
        self._edited()

    def _remove_row(self, table):
        if not self._job and table.currentRow() >= 0:
            table.removeRow(table.currentRow())
            self._edited()

    def _modify(self, **changes):
        try:
            self._new(replace(self.sim.scenario, **changes))
        except NavigationError as error:
            self.status.setText(str(error))

    def add_waypoint(self, x, y):
        if self._apply():
            self._modify(waypoints=(*self.sim.scenario.waypoints, (round(x, 4), round(y, 4))))

    def _map_action(self, x, y):
        if not self._apply():
            return
        if self.map_tool.currentIndex() == 0:
            self.add_waypoint(x, y)
        elif self.map_tool.currentIndex() == 1:
            self._modify(start=Pose(round(x, 4), round(y, 4), self.sim.scenario.start.heading))
        else:
            self._modify(
                obstacles=(
                    *self.sim.scenario.obstacles,
                    Rectangle(round(x - 0.2, 4), round(y - 0.2, 4), 0.4, 0.4),
                )
            )

    def _run(self):
        if not self._apply():
            return
        if self._worker is not None and (not self._worker.ready or self._worker.pending):
            return
        if self.sim.state in ("Collision stop", "Fault"):
            self._render()
            return
        if self.sim.state == "Following":
            self.timer.start()
            self._render()
            return
        request = self.sim.route_request()

        def compute():
            try:
                return plan_route(*request), ""
            except ValueError as error:
                return None, str(error)

        self._job = FunctionJob(compute, label="Virtual route planning")
        self._job.signals.succeeded.connect(self._route_ready)
        self._job.signals.failed.connect(self._route_error)
        self.geometry_page.setEnabled(False)
        self.arena_page.setEnabled(False)
        self._render()
        self.pool.start(self._job)

    def _route_ready(self, result):
        self._job = None
        if self._closing:
            return
        self.geometry_page.setEnabled(True)
        self.arena_page.setEnabled(True)
        route, error = result
        if route is None:
            self.sim.route_failed(error)
        elif self._worker is not None:
            self._cpp_route = route
            self._worker.send("ROUTE", route_fields(*route))
        else:
            self.sim.use_route(route)
            self.timer.start()
        self._render()

    def _route_error(self, *_):
        self._route_ready((None, "Local path planning could not complete."))

    def _manual_step(self):
        if self.timer.isActive() or not self._apply():
            return
        twist = tuple(v.value() for v in self.manual)
        if self._worker is not None:
            if self._worker.ready:
                self._worker.send("STEP", twist)
            self._render()
            return
        if self.sim.advance(twist):
            self.sim.state, self.sim.detail = "Manual step", ""
            self.sim.route, self.sim.stops = (), ()
            self.sim.arrived = 0
        self._render()

    def _tick(self):
        if self._worker is not None:
            if self._worker.ready:
                self._worker.send("FOLLOW")
            return
        self.sim.follow_step()
        if self.sim.state != "Following":
            self.timer.stop()
        self._render()

    def _pause(self):
        self.timer.stop()
        self._render()

    def _reset(self):
        if self._apply():
            self._new(self.sim.scenario)

    def _restore_demo(self):
        if not self._job:
            self._new(demo_scenario())

    def _render(self):
        if not hasattr(self, "sim"):
            return
        sim = self.sim

        def pose(name, p):
            return f"{name}\nX {p.x:.3f} m   Y {p.y:.3f} m   {degrees(p.heading):.1f}°"

        error = dist(sim.truth.xy, sim.odometry.xy)
        self.telemetry.setText(
            pose("Ground truth · virtual", sim.truth)
            + "\n"
            + pose("Odometry · estimated", sim.odometry)
            + f"\nError {error * 1000:.2f} mm   Time {sim.ticks * DT:.2f} s"
        )
        self.encoders.setText(
            "Virtual encoders · counts\n"
            + "   ".join(
                f"{w.slot} {tick:+d}" for w, tick in zip(sim.model.wheels, sim.counts, strict=True)
            )
            + (
                "\nVirtual wheels · rad/s\n" + "   ".join(f"{rate:+.2f}" for rate in sim.rates)
                if self._worker is not None
                else ""
            )
        )
        active = self.timer.isActive()
        available = self._worker is None or (self._worker.ready and not self._worker.pending)
        self.backend.setEnabled(not self._job)
        self.backend_state.setText(
            "Python · in-process simulation"
            if self._worker is None
            else f"C++ · virtual acceleration limit {DEFAULT_ACCELERATION} rad/s²"
            if self._worker.ready
            else "C++ · unavailable"
            if self._worker_error
            else "C++ · connecting"
        )
        self.run_button.setEnabled(not active and not self._job and available)
        self.pause_button.setEnabled(active)
        self.manual_button.setEnabled(not active and not self._job and available)
        state = (
            "Planning virtual route…"
            if self._job
            else ("Paused" if sim.state == "Following" and not active else sim.state)
        )
        self.status.setText(
            self._worker_error
            or (
                f"{state} · {sim.arrived}/{len(sim.scenario.waypoints)} waypoints"
                + (f" · {sim.detail}" if sim.detail else "")
            )
        )
        self.map.update()

    def _save_settings(self):
        if not self._apply():
            return
        if self.settings is None:
            self.status.setText("Local settings storage is unavailable.")
            return
        self.settings.setValue(SETTINGS_KEY, scenario_to_json(self.sim.scenario))
        self.settings.sync()
        self.status.setText(
            "Saved virtual setup locally."
            if self.settings.status() == self.settings.Status.NoError
            else "Could not save local settings."
        )

    def _export(self):
        if not self._apply():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export virtual scenario", "navigation-scenario.json", "JSON (*.json)"
        )
        if not path:
            return
        file = QSaveFile(path)
        data = scenario_to_json(self.sim.scenario).encode("utf-8")
        if not file.open(QIODevice.OpenModeFlag.WriteOnly):
            self.status.setText("Could not open the scenario file for writing.")
        elif file.write(data) != len(data):
            file.cancelWriting()
            self.status.setText("Could not write the scenario file.")
        else:
            self.status.setText(
                "Scenario exported." if file.commit() else "Could not finalize the scenario file."
            )

    def _open(self):
        if self._job:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open virtual scenario", "", "JSON (*.json)")
        if path:
            try:
                self._new(scenario_from_json(_read_local(path)))
            except (OSError, ValueError) as error:
                self.status.setText(f"Could not open scenario. {error}")

    def _measurements(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Stage future wheel measurements", "", "JSON (*.json)"
        )
        if path:
            try:
                draft = stage_measurements(json.loads(_read_local(path)))
            except (OSError, ValueError, RecursionError) as error:
                self.measurement.setText(f"Measurement file could not be staged. {error}")
                return
            summary = " · ".join(f"{w.slot} r={w.radius_m * 1000:g} mm" for w in draft.wheels)
            self.measurement.setText(
                f"Future physical draft from {draft.source}\n{summary}\nVirtual geometry remains hypothetical."
            )

    def refresh_links(self):
        electrical, mechanical = self.electrical_ids(), self.mechanical_ids()
        self.links.setPlainText(
            "\n".join(
                f"{w.slot} · SIM-W-{w.slot} / SIM-M-{w.slot}\n"
                f"  Mechanical: {mechanical.get(w.slot) or 'unrecorded'}"
                f"   Electrical: {electrical.get(w.slot) or 'unrecorded'}"
                for w in self.sim.model.wheels
            )
        )

    def preview_vision_target(self, xy):
        self.tabs.setCurrentIndex(0)
        self.map.vision_preview = xy
        self.map.update()

    def virtual_chassis(self):
        moving = self.timer.isActive() or self._job is not None or (
            self._worker is not None and self._worker.pending
        )
        return self.sim.truth, not moving

    def stop(self):
        self._closing = True
        self.timer.stop()
        self._close_worker()
