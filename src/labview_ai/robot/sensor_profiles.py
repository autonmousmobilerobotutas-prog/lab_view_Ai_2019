"""Sensor preparation references. Route choices reserve logical resources only."""

from dataclasses import dataclass

from labview_ai.robot.pinout import MD2_GUIDE, NI_GUIDE, pins_for

NI_TOOLKIT = "https://learn-cf.ni.com/teach/riodevguide/guide/myrio_myrio-toolkit.html"
NAVX_GUIDE = (
    "https://pdocs.kauailabs.com/navx-micro/wp-content/uploads/2019/02/"
    "navx-micro_robotics_navigation_sensor_user_guide.pdf"
)
NI_CAMERA = "https://knowledge.ni.com/KnowledgeArticleDetails?id=kA00Z0000019KYuSAM"
UNSELECTED = "Unassigned"


@dataclass(frozen=True)
class SensorConfig:
    model: str = ""
    revision: str = ""
    route: str = UNSELECTED
    rate: int = 5


@dataclass(frozen=True)
class SensorProfile:
    name: str
    inventory: str
    interface: str
    specification: str
    software: str
    preparation: str
    calibration: str
    channels: tuple[tuple[str, str], ...]
    routes: dict[str, tuple[str, ...]]
    sources: tuple[tuple[str, str], ...]


def _mxp(path: str, *signals: str) -> dict[str, tuple[str, ...]]:
    return {
        f"MXP {side} · {path}": tuple(f"MXP {side}/{signal}" for signal in signals)
        for side in ("A", "B")
    }


_CONTROLLER = ("NI myRIO-1900 specifications", NI_GUIDE)
_TOOLKIT = ("NI myRIO Toolkit function reference", NI_TOOLKIT)
_MD2 = ("Team MD2 datasheet reference", MD2_GUIDE)
PROFILES = {
    "encoder_set": SensorProfile(
        "Wheel encoders",
        "Team reported. Quantity and model unknown.",
        "Candidate digital quadrature; confirm whether the actual encoder supplies A/B.",
        "Sensor connector, supply, signal levels, and counts per revolution are unknown.",
        "For supported quadrature, review the myRIO Toolkit Encoder Express VI and matching FPGA "
        "personality. MD2 encoder inputs use distinct logical channels.",
        "Identify and label each wheel/encoder. Compare the output type and voltage to the receiver. "
        "With drives isolated, prepare a supervised hand-turn check for count direction and repeatability.",
        "Measure counts per wheel revolution and establish the forward sign for each encoder.",
        (("counts", "count"), ("delta", "count/sample")),
        {
            **_mxp("Native encoder", "DIO11", "DIO12"),
            **_mxp("MD2 encoder 0", "DIO1", "DIO2"),
            **_mxp("MD2 encoder 1", "DIO3", "DIO4"),
        },
        (_CONTROLLER, _MD2, _TOOLKIT),
    ),
    "imu_navx": SensorProfile(
        "navX-Micro IMU",
        "navX-Micro family reported. Physical model and revision unconfirmed.",
        "Original navX-Micro family reference: I²C or USB serial.",
        "Original navX-Micro reference: I²C contacts carry power, GND, SDA and SCL. The vendor "
        "documents 3.3 V or 5 V DC supply and a 7-bit address of 0x32. USB Mini-B carries power "
        "and data. Match the exact board and plug orientation to the vendor figure before assigning wires.",
        "Review the NI myRIO I²C functions and Kauai Labs register protocol, or a supported host USB "
        "serial driver/parser. Confirm the bus pull-ups and address occupancy.",
        "Check the board marking, existing I²C devices and board axes. Plan a stationary bias/drift "
        "recording and keep the IMU clear of motor wiring.",
        "Verify body-frame orientation and repeat the stationary bias check.",
        (
            ("accel_x", "m/s²"),
            ("accel_y", "m/s²"),
            ("accel_z", "m/s²"),
            ("gyro_x", "°/s"),
            ("gyro_y", "°/s"),
            ("gyro_z", "°/s"),
        ),
        {**_mxp("I²C", "DIO14", "DIO15"), "Host PC · USB serial": ("Host PC/USB",)},
        (_CONTROLLER, ("Kauai Labs navX-Micro user guide", NAVX_GUIDE), _TOOLKIT),
    ),
    "ultrasonic": SensorProfile(
        "Ultrasonic sensor",
        "Team reported. Model and quantity unknown.",
        "Identify single-line PING, separate trigger/echo or a different interface.",
        "Supply, echo level, connector and timing are unknown without the exact datasheet.",
        "Confirm the model-specific timing and a compatible LabVIEW readout. The MD2 PING route "
        "requires a verified FPGA personality and pulse timing. No trigger is generated here.",
        "Plan a stationary range check against a flat target and record near-field blind zones and "
        "missing echoes. Determine whether any line needs level translation.",
        "Compare against known distances and record no-echo behavior.",
        (("distance", "cm"),),
        _mxp("MD2 PING candidate", "DIO0"),
        (_CONTROLLER, _MD2, _TOOLKIT),
    ),
    "infrared": SensorProfile(
        "Infrared sensor",
        "Team reported. Model and quantity unknown.",
        "Identify analog voltage, digital output or a bus interface before allocating a channel.",
        "Sensor pinout, supply and output transfer curve are unknown. NI documents MXP analog inputs "
        "as 0–5 V referenced to AGND. This is a controller input limit, not a sensor supply rating.",
        "For compatible analog-output sensors, review the myRIO Toolkit Analog Input Express VI. "
        "Convert voltage only with a model-specific calibration.",
        "Compare signal and supply levels, confirm MD2 J12 state and check target reflectivity "
        "and ambient-light effects before a supervised test.",
        "Record voltage versus measured distance for defined targets and light.",
        (("signal", "V"),),
        _mxp("AI0", "AI0"),
        (_CONTROLLER, _MD2, _TOOLKIT),
    ),
    "webcam": SensorProfile(
        "USB webcam",
        "Team reported. Model, USB identifiers and revision unknown.",
        "Candidate USB Video Class (UVC). Confirm the actual model and video formats.",
        "No loose-wire pin map. Check the camera's USB power requirement and the host-port budget "
        "in the vendor documents. NI documents UVC cameras on the myRIO USB host port.",
        "Confirm USB Webcam Support on the actual NI Linux RT image for UVC or a compatible "
        "desktop driver. Check Vision Acquisition/IMAQdx only for a supported camera and target combination.",
        "Distinguish myRIO USB host from the PC-facing USB device port. Plan a consented, stationary "
        "test target, check available formats and verify frame timestamps.",
        "Confirm focus and exposure; use a calibration target if measuring geometry.",
        (("frame_placeholder", "frame marker"),),
        {"myRIO · USB host": ("myRIO/USB host",), "Host PC · USB webcam": ("Host PC/USB",)},
        (_CONTROLLER, ("NI camera support on Linux RT", NI_CAMERA)),
    ),
}

# Selectable reference owners. These do not assert that an MD2 is installed.
MD2_RESERVATIONS = {
    "MD2 M0 current sense (J12)": ("AI0",),
    "MD2 line sensor board": ("AI0", "AI1", "AI2", "AI3"),
    "MD2 servo PWM": ("DIO10", "DIO11", "DIO12"),
    "MD2 encoder 0 already allocated": ("DIO1", "DIO2"),
    "MD2 encoder 1 already allocated": ("DIO3", "DIO4"),
    "MD2 PING already allocated": ("DIO0",),
    "MD2 I²C already allocated": ("DIO14", "DIO15"),
}


def reserved_resources(checked, configs=None) -> dict[str, tuple[str, ...]]:
    """Resolve planned sensor ownership without asserting anything is wired."""
    owners: dict[str, list[str]] = {}
    for key in checked:
        port, _, owner = key.partition("/")
        if port not in {"MXP A", "MXP B"}:
            continue
        signals = ("*",) if owner == "Entire connector in use" else MD2_RESERVATIONS.get(owner, ())
        for signal in signals:
            owners.setdefault(f"{port}/{signal}", []).append(owner)
    for sensor, config in (configs or {}).items():
        profile = PROFILES.get(sensor)
        if profile:
            for resource in profile.routes.get(config.route, ()):
                owners.setdefault(resource, []).append(profile.name)
    return {resource: tuple(dict.fromkeys(labels)) for resource, labels in owners.items()}


def wiring_review(
    sensor: str,
    config: SensorConfig,
    existing: dict[str, str],
    configs: dict[str, SensorConfig],
) -> tuple[str, ...]:
    profile = PROFILES[sensor]
    findings = []
    if not (config.model.strip() and config.revision.strip()):
        findings.append("Missing exact physical model or board revision.")
    else:
        findings.append(
            "Entered label is a team note. Verify it against the manufacturer's datasheet."
        )
    resources = profile.routes.get(config.route, ())
    if not resources:
        findings.append("No candidate resource selected.")
    for resource in resources:
        connector, signal = resource.split("/", 1)
        pin = next((pin for pin in pins_for("myrio", connector) if pin.signal == signal), None)
        detail = f" (NI controller pin {pin.identifier})" if pin else ""
        findings.append(f"Candidate resource: {resource}{detail}.")
        for reserved in (resource, f"{connector}/*"):
            if reserved in existing:
                findings.append(f"Conflict: {resource} is also reserved for {existing[reserved]}.")
        for other, proposal in configs.items():
            if other != sensor and other in PROFILES:
                if resource in PROFILES[other].routes.get(proposal.route, ()):
                    findings.append(
                        f"Conflict: {resource} is also proposed for {PROFILES[other].name}."
                    )
    if config.route.startswith("MXP"):
        findings.append("Confirm actual MXP side, installed board, jumpers and FPGA personality.")
    if sensor == "infrared":
        findings.append("MD2 AI0 is shared by M0 current sense, Sharp IR and line sensor S1.")
    return tuple(findings)
