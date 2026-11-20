from dataclasses import replace

from labview_ai.robot.electrical import (
    Connection,
    Driver,
    ElectricalPlan,
    Motor,
    Rail,
    review_plan,
)
from labview_ai.robot.sensor_profiles import SensorConfig


def complete_plan():
    drivers = (
        Driver("B1", "Studica MXP-MD2", "rev 1", "MXP A", "2", "8", "16", "10", "board sheet A"),
        Driver("B2", "Studica MXP-MD2", "rev 1", "MXP B", "2", "8", "16", "10", "board sheet B"),
    )
    motors = tuple(
        Motor(
            slot,
            "M-" + slot,
            "B1" if i < 2 else "B2",
            str(i % 2),
            "",
            "MD2 channel",
            "motor",
            "forward convention noted",
            "13",
            "2",
            "6",
            "matched motor sheet",
        )
        for i, slot in enumerate(("FL", "FR", "RL", "RR"))
    )
    rails = (
        Rail("motor", "bench source", "12", "11", "13", "30", "", "supply record A"),
        Rail("logic", "regulated source", "7", "6", "8", "4", "1.5", "supply record B"),
    )
    return ElectricalPlan(drivers, motors, rails)


def test_four_motor_review_keeps_board_identity_and_power_estimates_separate():
    report = review_plan(complete_plan())
    assert report.assigned_channels == 4
    assert not report.findings
    assert {
        budget.rail: (budget.running_a, budget.running_w, budget.stall_a)
        for budget in report.budgets
    } == {"motor": (8.0, 96.0, 24.0), "logic": (1.5, 10.5, None)}
    assert {"MXP A/DIO8", "MXP B/DIO8"} <= report.resources.keys()


def test_duplicate_channel_and_sensor_reservations_are_visible():
    plan = complete_plan()
    motors = (plan.motors[0], replace(plan.motors[1], channel="0"), *plan.motors[2:])
    report = review_plan(replace(plan, motors=motors), {"MXP A/DIO1": ("Reserved encoder",)})
    assert report.assigned_channels == 2
    assert any("duplicate" in item.lower() and "B1/0" in item for item in report.findings)
    assert any("MXP A/DIO1" in item and "Reserved encoder" in item for item in report.findings)


def test_missing_revision_capacity_and_motor_ratings_block_budget_or_allocation():
    plan = complete_plan()
    changed = replace(
        plan,
        drivers=(replace(plan.drivers[0], revision="", channels="4"), plan.drivers[1]),
        motors=(replace(plan.motors[0], running_a="", source=""), *plan.motors[1:]),
    )
    report = review_plan(changed)
    assert report.assigned_channels == 2
    assert any("revision" in item.lower() for item in report.findings)
    assert any("ratings" in item.lower() for item in report.findings)
    assert report.budgets[0].running_w is None


def test_mismatch_and_unknown_are_distinct_for_wiring_and_power():
    plan = complete_plan()
    wires = (
        Connection(
            "Aux",
            "OUT",
            "Radio",
            "IN",
            "Enable",
            "motor power",
            "logic signal",
            "12",
            "0",
            "5",
            "matched documents",
        ),
        Connection(
            "Radio",
            "OUT",
            "myRIO-1900",
            "MXP A/AI0",
            "Sense",
            "logic signal",
            "logic signal",
            "",
            "0",
            "5",
            "",
        ),
    )
    rails = (replace(plan.rails[0], maximum_v="18"), plan.rails[1])
    report = review_plan(replace(plan, connections=wires, rails=rails))
    assert report.connections == ("Conflict", "Incomplete")
    assert any("8–16 V" in item for item in report.findings)


def test_sensor_reservation_helper_carries_whole_port_and_shared_routes():
    from labview_ai.robot.sensor_profiles import reserved_resources

    reservations = reserved_resources(
        ["MXP A/Entire connector in use", "MXP B/MD2 M0 current sense (J12)"],
        {"infrared": SensorConfig(route="MXP B · AI0")},
    )
    assert reservations["MXP A/*"] == ("Entire connector in use",)
    assert reservations["MXP B/AI0"] == ("MD2 M0 current sense (J12)", "Infrared sensor")


def test_chip_name_alone_cannot_establish_board_capacity_and_md2_overrides_flag_conflicts():
    plan = complete_plan()
    result = review_plan(
        replace(
            plan,
            drivers=(replace(plan.drivers[0], model="VNH5019A-E"), plan.drivers[1]),
            motors=(
                *plan.motors[:2],
                replace(plan.motors[2], control="MXP B/DIO12"),
                plan.motors[3],
            ),
        )
    )
    assert result.assigned_channels == 2
    assert result.motor_states[:3] == ("Needs review",) * 3
    assert any("physical VNH5019 carrier" in finding for finding in result.findings)
    assert any("MD2 reference order" in finding for finding in result.findings)


def test_md2_j8_cannot_be_reviewed_as_motor_supply():
    wire = Connection(
        "Battery",
        "+",
        "B1",
        "J8",
        "Drive motor supply",
        "motor power",
        "motor power",
        "12",
        "8",
        "16",
        "entered source",
    )
    report = review_plan(replace(complete_plan(), connections=(wire,)))
    assert report.connections == ("Conflict",)
    assert any("J8 is the separate servo" in item for item in report.findings)
