"""Offline electrical planning and evidence checks for the four-wheel drivetrain."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isfinite

from labview_ai.robot.pinout import pins_for
from labview_ai.robot.sensor_profiles import PROFILES

MD2 = "Studica MXP-MD2"
VNH_GUIDE = "https://www.st.com/resource/en/datasheet/vnh5019a-e.pdf"
SLOTS = ("FL", "FR", "RL", "RR")
RAILS = ("motor", "logic")
DOMAINS = ("motor power", "logic power", "auxiliary power", "logic signal", "reference ground")
MAX_PLAN_ROWS = 24
MD2_MXP = {
    pin.function: pin.signal
    for pin in pins_for("md2", "MXP functions")
    if pin.signal.startswith("DIO")
}
ENCODER_ROUTES = PROFILES["encoder_set"].routes


@dataclass(frozen=True)
class Driver:
    identity: str = ""
    model: str = ""
    revision: str = ""
    mxp: str = ""
    channels: str = ""
    minimum_v: str = ""
    maximum_v: str = ""
    continuous_a: str = ""
    source: str = ""


@dataclass(frozen=True)
class Motor:
    slot: str
    identity: str = ""
    board: str = ""
    channel: str = ""
    control: str = ""
    encoder: str = ""
    power: str = ""
    polarity: str = ""
    rated_v: str = ""
    running_a: str = ""
    stall_a: str = ""
    source: str = ""


@dataclass(frozen=True)
class Rail:
    domain: str
    identity: str = ""
    nominal_v: str = ""
    minimum_v: str = ""
    maximum_v: str = ""
    capacity_a: str = ""
    logic_load_a: str = ""
    source: str = ""


@dataclass(frozen=True)
class Connection:
    source_component: str = ""
    source_pin: str = ""
    destination_component: str = ""
    destination_pin: str = ""
    function: str = ""
    source_domain: str = ""
    destination_domain: str = ""
    source_v: str = ""
    minimum_v: str = ""
    maximum_v: str = ""
    evidence: str = ""


@dataclass(frozen=True)
class ElectricalPlan:
    drivers: tuple[Driver, ...] = ()
    motors: tuple[Motor, ...] = tuple(Motor(slot) for slot in SLOTS)
    rails: tuple[Rail, ...] = tuple(Rail(domain) for domain in RAILS)
    connections: tuple[Connection, ...] = ()


@dataclass(frozen=True)
class Budget:
    rail: str
    running_a: float | None
    running_w: float | None
    stall_a: float | None


@dataclass(frozen=True)
class ElectricalReview:
    assigned_channels: int
    findings: tuple[str, ...]
    motors: tuple[str, ...]
    motor_states: tuple[str, ...]
    connections: tuple[str, ...]
    resources: dict[str, tuple[str, ...]]
    budgets: tuple[Budget, ...]


def _number(raw: str, *, signed: bool = False) -> float | None:
    try:
        value = float(raw)
    except (ValueError, TypeError, OverflowError):
        return None
    # Values beyond this bound have no practical meaning in this low-voltage bench model.
    if not isfinite(value) or abs(value) > 1e6 or (not signed and value < 0):
        return None
    return value


def _integer(raw: str, limit: int) -> int | None:
    value = _number(raw)
    return int(value) if value is not None and value.is_integer() and value < limit else None


def _norm(value: str) -> str:
    return " ".join(value.casefold().split())


def _is_md2(board: Driver) -> bool:
    return _norm(board.model) in {_norm(MD2), "mxp-md2", "md2"}


def _controller_resource(raw: str) -> str | None:
    connector, separator, signal = raw.upper().partition("/")
    if not separator:
        return None
    connector, signal = connector.strip(), signal.strip()
    if any(
        pin.signal == signal and signal.startswith(("DIO", "AI", "AO", "UART."))
        for pin in pins_for("myrio", connector)
    ):
        return f"{connector}/{signal}"
    return None


def _driver_findings(board: Driver) -> list[str]:
    prefix = board.identity or "Driver row"
    findings = []
    low, high, current = (
        _number(value) for value in (board.minimum_v, board.maximum_v, board.continuous_a)
    )
    count = _integer(board.channels, MAX_PLAN_ROWS + 1)
    if not all((board.identity, board.model, board.revision, board.source)):
        findings.append(f"{prefix}: missing board label, exact model, revision or evidence.")
    if _norm(board.model) in {"vnh5019", "vnh5019a-e", "vnh5019a", "vnh5019atr-e"}:
        findings.append(
            f"{prefix}: identify the physical VNH5019 carrier; the IC is not a board model."
        )
    if not count or (_is_md2(board) and count != 2):
        findings.append(f"{prefix}: enter documented channel count; the MD2 reference has two.")
    if low is None or high is None or not 0 < low <= high or not current:
        findings.append(f"{prefix}: missing or invalid board operating voltage/current ratings.")
    elif _is_md2(board) and (low < 8 or high > 16):
        findings.append(f"{prefix}: board voltage range exceeds the MD2 J7 reference of 8–16 V.")
    if _is_md2(board) and board.mxp not in {"MXP A", "MXP B"}:
        findings.append(f"{prefix}: select the proposed MD2 MXP A or B connector.")
    return findings


def _rail_findings(rail: Rail) -> list[str]:
    nominal, low, high, limit = (
        _number(value)
        for value in (
            rail.nominal_v,
            rail.minimum_v,
            rail.maximum_v,
            rail.capacity_a,
        )
    )
    if (
        not all((rail.identity, rail.source, nominal, low, high, limit))
        or not low <= nominal <= high
    ):
        return [
            f"{rail.domain} supply: missing or invalid source identity, voltage range, current limit or evidence."
        ]
    return []


def _motor_findings(motor: Motor, board: Driver | None, rails: dict[str, Rail]) -> list[str]:
    prefix = motor.slot + " motor"
    findings = []
    if not (motor.identity and motor.polarity):
        findings.append(f"{prefix}: record the motor identity and intended polarity/direction.")
    if board is None:
        findings.append(f"{prefix}: select one documented physical driver board.")
    rated, run, stall = (_number(x) for x in (motor.rated_v, motor.running_a, motor.stall_a))
    if not motor.source or not rated or run is None or not stall or run > stall:
        findings.append(f"{prefix}: missing or invalid cited ratings (V, running A and stall A).")
    if motor.power != "motor":
        findings.append(f"{prefix}: assign the separate motor power rail.")
    rail = rails.get(motor.power)
    if board and rail and rail.source and board.source:
        low, high = _number(rail.minimum_v), _number(rail.maximum_v)
        board_min, board_max = _number(board.minimum_v), _number(board.maximum_v)
        if low is not None and board_min is not None and low < board_min:
            findings.append(
                f"{prefix}: supply minimum is below the {board.identity} operating range."
            )
        if high is not None and board_max is not None and high > board_max:
            guidance = " (MD2 J7 reference 8–16 V)" if _is_md2(board) else ""
            findings.append(
                f"{prefix}: supply maximum exceeds the {board.identity} operating range{guidance}."
            )
        if motor.source and rated and high is not None and high > rated:
            findings.append(
                f"{prefix}: supply maximum exceeds the cited motor voltage; review drive limits."
            )
        continuous = _number(board.continuous_a)
        if motor.source and run is not None and continuous and run > continuous:
            findings.append(
                f"{prefix}: running current exceeds the cited per-channel continuous rating."
            )
        if motor.source and stall and continuous and stall > continuous:
            findings.append(
                f"{prefix}: stall current exceeds continuous rating; document transient limits and protection."
            )
    return findings


def _motor_resources(
    motor: Motor, board: Driver | None, channel: int | None
) -> tuple[list[str], list[str]]:
    pins, findings = [], []
    md2 = board and _is_md2(board) and board.mxp in {"MXP A", "MXP B"} and channel in (0, 1)
    if md2:
        pins.extend(
            f"{board.mxp}/{MD2_MXP[f'M{channel} {kind}']}"
            for kind in ("PWM", "enable", "direction")
        )
        if (
            motor.control
            and [_controller_resource(pin) for pin in motor.control.split(",")] != pins
        ):
            findings.append(
                f"{motor.slot} motor: control DIO does not match the MD2 reference order."
            )
    else:
        signals = [_controller_resource(pin) for pin in motor.control.split(",")]
        if all(signals) and all(pin.split("/")[1].startswith("DIO") for pin in signals):
            pins.extend(signals)
        else:
            findings.append(f"{motor.slot} motor: record proposed controller DIO resources.")
    if motor.encoder == "MD2 channel" and md2:
        pins.extend(f"{board.mxp}/{MD2_MXP[f'Encoder {channel} {phase}']}" for phase in ("A", "B"))
    elif motor.encoder in ENCODER_ROUTES:
        pins.extend(ENCODER_ROUTES[motor.encoder])
    else:
        findings.append(f"{motor.slot} motor: select a proposed encoder resource.")
    return pins, findings


def _check_connection(wire: Connection, destination_board: Driver | None) -> tuple[str, list[str]]:
    endpoints = (
        wire.source_component,
        wire.source_pin,
        wire.destination_component,
        wire.destination_pin,
    )
    problems = []
    if not all((*endpoints, wire.function, wire.evidence)):
        problems.append("missing endpoint, function or evidence")
    if not {wire.source_domain, wire.destination_domain} <= set(DOMAINS):
        problems.append("missing or unsupported voltage domain")
    if problems:
        return "Incomplete", problems
    if wire.source_domain != wire.destination_domain:
        problems.append("voltage-domain mismatch")
    if (_norm(wire.source_component), _norm(wire.source_pin)) == (
        _norm(wire.destination_component),
        _norm(wire.destination_pin),
    ):
        problems.append("source and destination are identical")
    sending, low, high = (
        _number(x, signed=True) for x in (wire.source_v, wire.minimum_v, wire.maximum_v)
    )
    if None in (sending, low, high) or low > high:
        return ("Conflict" if problems else "Incomplete"), [
            *problems,
            "missing or invalid cited voltage limits",
        ]
    if not low <= sending <= high:
        problems.append("source voltage falls outside the destination range")
    if wire.source_domain == "reference ground" and sending != 0:
        problems.append("ground reference requires a zero-volt reference entry")
    if destination_board and _is_md2(destination_board):
        destination_pin = wire.destination_pin.upper()
        if destination_pin == "J7" and (
            wire.destination_domain != "motor power" or not 8 <= sending <= 16
        ):
            problems.append("MD2 J7 requires a motor power proposal within its 8–16 V reference")
        if destination_pin == "J8" and wire.destination_domain != "auxiliary power":
            problems.append("MD2 J8 is the separate servo supply reference")
    for component, pin, is_source in (
        (wire.source_component, wire.source_pin, True),
        (wire.destination_component, wire.destination_pin, False),
    ):
        if _norm(component) != "myrio-1900":
            continue
        resource = _controller_resource(pin)
        if not resource:
            return "Unsupported", [
                *problems,
                "unknown myRIO signal; use connector/signal from Pinout",
            ]
        port, signal = resource.split("/")
        if wire.source_domain != "logic signal" or wire.destination_domain != "logic signal":
            problems.append("controller signal pins require a signal-domain proposal")
        if (is_source and signal.startswith("AI")) or (not is_source and signal.startswith("AO")):
            problems.append("myRIO analog pin direction conflicts with the proposal")
        if (
            not is_source
            and port.startswith("MXP")
            and signal.startswith(("DIO", "AI"))
            and not 0 <= sending <= 5
        ):
            problems.append("MXP input exceeds the NI reference voltage range")
        if is_source and signal.startswith("DIO") and sending != 3.3:
            problems.append("myRIO DIO has a nominal 3.3 V output")
    return ("Conflict" if problems else "Draft limits match"), problems


def _budgets(plan: ElectricalPlan, findings: list[str]) -> tuple[Budget, ...]:
    results = []
    for rail in plan.rails:
        rail_problems = _rail_findings(rail)
        findings.extend(rail_problems)
        nominal, capacity = _number(rail.nominal_v), _number(rail.capacity_a)
        run = stall = None
        if not rail_problems:
            if rail.domain == "motor":
                if {m.slot for m in plan.motors} == set(SLOTS) and all(
                    m.power == "motor" and m.identity and m.source and _number(m.rated_v)
                    for m in plan.motors
                ):
                    running = [_number(m.running_a) for m in plan.motors]
                    stalls = [_number(m.stall_a) for m in plan.motors]
                    if (
                        None not in running
                        and None not in stalls
                        and all(
                            0 <= measured <= bound and bound > 0
                            for measured, bound in zip(running, stalls, strict=True)
                        )
                    ):
                        run, stall = sum(running), sum(stalls)
            else:
                run = _number(rail.logic_load_a)
        if run is None:
            findings.append(
                f"{rail.domain} supply: budget incomplete; enter all cited load and supply values."
            )
        elif run > capacity:
            findings.append(
                f"{rail.domain} supply: entered running load exceeds the cited current limit."
            )
        if stall is not None and stall > capacity:
            findings.append(
                "motor supply: simultaneous stall scenario exceeds the cited current limit."
            )
        results.append(Budget(rail.domain, run, None if run is None else nominal * run, stall))
    return tuple(results)


def review_plan(
    plan: ElectricalPlan,
    reservations: dict[str, tuple[str, ...]] | None = None,
) -> ElectricalReview:
    """Check proposed allocations and entered evidence. Never infer physical readiness."""
    findings = []
    board_rows = [b for b in plan.drivers if any(vars(b).values())]
    board_ids = Counter(_norm(board.identity) for board in board_rows if board.identity)
    occupied = Counter(board.mxp for board in board_rows if _is_md2(board) and board.mxp)
    boards = {
        _norm(b.identity): b for b in board_rows if b.identity and board_ids[_norm(b.identity)] == 1
    }
    driver_ready = {}
    for board in board_rows:
        issues = _driver_findings(board)
        if board_ids[_norm(board.identity)] > 1:
            issues.append(f"Duplicate physical driver label {board.identity}.")
        if _is_md2(board) and occupied[board.mxp] > 1:
            issues.append(f"Conflict: multiple proposed MD2 boards occupy {board.mxp}.")
        driver_ready[_norm(board.identity)] = not issues
        findings.extend(issues)
    rails = {rail.domain: rail for rail in plan.rails}
    channels = Counter(
        (_norm(m.board), _integer(m.channel, MAX_PLAN_ROWS))
        for m in plan.motors
        if m.board and _integer(m.channel, MAX_PLAN_ROWS) is not None
    )
    known_assignments = 0
    motor_notes = []
    motor_states = {}
    resources: dict[str, list[str]] = defaultdict(list)
    for motor in plan.motors:
        board = boards.get(_norm(motor.board))
        channel = _integer(motor.channel, MAX_PLAN_ROWS)
        problems = _motor_findings(motor, board, rails)
        if channels[_norm(motor.board), channel] > 1:
            problems.append(f"Duplicate channel {motor.board}/{channel} across motors.")
        elif board and (
            channel is None or channel >= (_integer(board.channels, MAX_PLAN_ROWS + 1) or 0)
        ):
            problems.append(
                f"{motor.slot} motor: channel is outside the board's documented range (zero-based)."
            )
        elif board and driver_ready[_norm(motor.board)]:
            known_assignments += 1
        pins, pin_issues = _motor_resources(motor, board, channel)
        problems.extend(pin_issues)
        motor_states[motor.slot] = (
            "Needs review"
            if problems or not board or not driver_ready[_norm(motor.board)]
            else "Entered data documented"
        )
        for pin in pins:
            resources[pin].append(f"{motor.slot} motor")
        if board and pins:
            motor_notes.append(f"{motor.slot} · {board.identity}/{channel} · {', '.join(pins)}")
        findings.extend(problems)

    wire_states = []
    destinations = Counter(
        (_norm(w.destination_component), _norm(w.destination_pin))
        for w in plan.connections
        if w.destination_component and w.destination_pin
    )
    for idx, wire in enumerate(plan.connections, 1):
        state, problems = _check_connection(wire, boards.get(_norm(wire.destination_component)))
        if destinations[_norm(wire.destination_component), _norm(wire.destination_pin)] > 1:
            state = "Conflict"
            problems.append("destination pin appears in multiple proposed rows")
        for component, pin in (
            (wire.source_component, wire.source_pin),
            (wire.destination_component, wire.destination_pin),
        ):
            if _norm(component) == "myrio-1900" and (resource := _controller_resource(pin)):
                resources[resource].append(f"Wiring row {idx}")
        wire_states.append(state)
        findings.extend(f"Wiring row {idx}: {problem}." for problem in problems)
    for resource, owners in (reservations or {}).items():
        resources[resource].extend(owners)
    for resource, owners in tuple(resources.items()):
        if not resource.endswith("/*"):
            owners.extend(resources.get(resource.partition("/")[0] + "/*", ()))
        if len(owners) > 1:
            findings.append(f"Conflict: {resource} claimed by {', '.join(owners)}.")
            for slot in motor_states:
                if f"{slot} motor" in owners:
                    motor_states[slot] = "Pin conflict"
            for idx, state in enumerate(wire_states, 1):
                if f"Wiring row {idx}" in owners:
                    wire_states[idx - 1] = "Conflict"
    for port in occupied:
        if port and resources.get(f"{port}/*"):
            findings.append(f"Conflict: a proposed MD2 occupies reserved connector {port}.")
    budgets = _budgets(plan, findings)
    return ElectricalReview(
        known_assignments,
        tuple(dict.fromkeys(findings)),
        tuple(motor_notes),
        tuple(motor_states[motor.slot] for motor in plan.motors),
        tuple(wire_states),
        {pin: tuple(owners) for pin, owners in sorted(resources.items())},
        budgets,
    )
