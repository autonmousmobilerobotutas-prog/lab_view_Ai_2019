"""Source-scoped, read-only pin references and allocation review."""

from dataclasses import dataclass

NI_GUIDE = "https://download.ni.com/support/manuals/376047c.pdf"
MD2_GUIDE = "https://drive.google.com/file/d/1PYLAjU_R5i64aLm-qFuG2-J5JLqNSj5E/view"
CONNECTORS = {
    "myrio": ("MXP A", "MXP B", "MSP C"),
    "md2": ("MXP functions", "Board connectors"),
}
REFERENCE_REVISIONS = {"myrio": "NI document 376047C", "md2": "Project-reviewed MD2 reference"}


@dataclass(frozen=True)
class Pin:
    identifier: str
    signal: str
    direction: str
    voltage: str | None
    function: str
    interface: str
    source: str
    section: str
    physical_pin: bool
    compatible: str = (
        "Verify the peripheral's electrical specifications and the actual board revision."
    )


# NI 376047C Figures 3 and 4, by physical position in the numbered reference.
_MXP = (
    "+5 V",
    "AO0",
    "AI0",
    "AO1",
    "AI1",
    "AGND",
    "AI2",
    "DGND",
    "AI3",
    "UART.RX",
    "DIO0",
    "DGND",
    "DIO1",
    "UART.TX",
    "DIO2",
    "DGND",
    "DIO3",
    "DIO11",
    "DIO4",
    "DGND",
    "DIO5",
    "DIO12",
    "DIO6",
    "DGND",
    "DIO7",
    "DIO13",
    "DIO8",
    "DGND",
    "DIO9",
    "DGND",
    "DIO10",
    "DIO14",
    "+3.3 V",
    "DIO15",
)
_MSP = (
    "+15 V",
    "-15 V",
    "AGND",
    "AO0",
    "AO1",
    "AGND",
    "AI0-",
    "AI0+",
    "AI1-",
    "AI1+",
    "DIO0",
    "DIO1",
    "DIO2",
    "DIO3",
    "DIO4",
    "DIO5",
    "DIO6",
    "DIO7",
    "DGND",
    "+5 V",
)


def _ni_pin(connector: str, index: int, signal: str) -> Pin:
    msp = connector == "MSP C"
    interface = f"Connector{connector[-1]}/{signal}" if signal[:2] in {"AI", "AO", "DI"} else ""
    if msp and signal.startswith("AI"):
        interface = f"ConnectorC/{signal[:-1]} (differential pair)"
    if signal.startswith(("AI", "AO")):
        direction = "Input" if signal.startswith("AI") else "Output"
        voltage = "±10 V" if msp else "0–5 V"
        function = f"Analog {direction.lower()}"
    elif signal.startswith(("DIO", "UART")):
        direction = {"UART.RX": "Input", "UART.TX": "Output"}.get(signal, "Bidirectional")
        voltage = "3.3 V output / 5 V-compatible input"
        function = "Digital I/O or configured alternate function"
        if signal.startswith("UART"):
            function = "Serial receive" if direction == "Input" else "Serial transmit"
    elif signal.endswith("GND"):
        direction, voltage, function = "Reference", None, "Analog or digital return reference"
    else:
        direction, voltage, function = "Power output", signal, "Documented connector supply rail"
    return Pin(
        str(index),
        signal,
        direction,
        voltage,
        function,
        interface,
        NI_GUIDE,
        "Figure 4" if msp else "Figure 3",
        True,
    )


# Logical port functions from the team-reviewed vendor reference. These are
# neither MD2 header pin numbers nor verified installed pin assignments.
_MD2 = (
    ("DIO0", "Bidirectional", "Ultrasonic PING"),
    ("DIO1", "Input", "Encoder 0 A"),
    ("DIO2", "Input", "Encoder 0 B"),
    ("DIO3", "Input", "Encoder 1 A"),
    ("DIO4", "Input", "Encoder 1 B"),
    ("DIO5", "Output", "M0 enable"),
    ("DIO6", "Output", "M0 direction"),
    ("DIO7", "Output", "M1 enable"),
    ("DIO8", "Output", "M0 PWM"),
    ("DIO9", "Output", "M1 PWM"),
    ("DIO10", "Output", "Servo 0 PWM"),
    ("DIO11", "Output", "Servo 1 PWM"),
    ("DIO12", "Output", "Servo 2 PWM"),
    ("DIO13", "Output", "M1 direction"),
    ("DIO14", "Bidirectional", "I2C SCL"),
    ("DIO15", "Bidirectional", "I2C SDA"),
    ("AI0", "Input", "M0 current sense / Sharp IR / Line sensor S1"),
    ("AI1", "Input", "M1 current sense / Line sensor S2"),
    ("AI2", "Input", "Line sensor S3"),
    ("AI3", "Input", "Line sensor S4"),
)
_HEADERS = (
    ("J7", "Power input", "Motor battery supply", "8–16 V DC (reference)"),
    ("J8", "Power input", "Separate servo supply", None),
    ("J12", "Configuration", "AI0 current-sense jumper", None),
    ("J17", "Configuration", "AI1 current-sense jumper", None),
    ("J22", "Interface", "Encoder port", None),
    ("J23", "Interface", "Encoder port", None),
)
_OWNERS = {
    "AI0": ("M0 current sense", "Sharp IR", "Line sensor S1"),
    "AI1": ("M1 current sense", "Line sensor S2"),
}


def pins_for(device: str, connector: str, *, revision: str | None = None) -> tuple[Pin, ...]:
    """Return reference records for the exact device; never infer a new revision."""
    if connector not in CONNECTORS.get(device, ()):
        return ()
    if revision is not None and revision != REFERENCE_REVISIONS[device]:
        return ()
    if device == "myrio":
        return tuple(
            _ni_pin(connector, index, signal)
            for index, signal in enumerate(_MSP if connector == "MSP C" else _MXP, start=1)
        )
    section = "Project electrical reference §3 (vendor datasheet mapping)"
    if connector == "MXP functions":
        return tuple(
            Pin(
                signal,
                signal,
                direction,
                None,
                function,
                f"Selected MXP A/B · {signal} · FPGA personality unverified",
                MD2_GUIDE,
                section,
                False,
            )
            for signal, direction, function in _MD2
        )
    return tuple(
        Pin(header, header, direction, voltage, function, "", MD2_GUIDE, section, False)
        for header, direction, function, voltage in _HEADERS
    )


def allocation_options() -> tuple[str, ...]:
    return tuple(owner for owners in _OWNERS.values() for owner in owners)


def review_allocations(
    selected: tuple[str, ...], *, motors: int, port_occupied: bool, j7_voltage: float | None = None
) -> tuple[str, ...]:
    findings = [
        "Confirm board revision, MXP side, FPGA personality, and jumper settings.",
        "Independent grounding, protection, and disconnect review is required.",
    ]
    for channel, owners in _OWNERS.items():
        conflict = [owner for owner in owners if owner in selected]
        if len(conflict) > 1:
            findings.append(f"{channel} conflict: {', '.join(conflict)}. Assign one owner.")
    if motors > 2:
        findings.append("One MD2 has two independent motor channels.")
    if port_occupied:
        findings.append("The proposed MXP port is already reserved.")
    if j7_voltage is None:
        findings.append(
            "Motor supply voltage is unknown. Confirm the exact battery and controller."
        )
    elif not 8 <= j7_voltage <= 16:
        findings.append(
            "Potential voltage incompatibility: proposed value is outside the J7 reference."
        )
    return tuple(findings)
