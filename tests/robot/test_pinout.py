from labview_ai.robot.pinout import pins_for, review_allocations


def test_myrio_physical_pins_and_md2_logical_ids_are_distinct():
    mxp_a = {pin.identifier: pin for pin in pins_for("myrio", "MXP A")}
    assert len(mxp_a) == 34
    assert mxp_a["27"].signal == "DIO8"
    assert mxp_a["27"].interface == "ConnectorA/DIO8"
    assert mxp_a["27"].section == "Figure 3"
    logic = {pin.identifier: pin for pin in pins_for("md2", "MXP functions")}
    assert logic["DIO8"].function == "M0 PWM"
    assert logic["DIO8"].voltage is None
    assert not logic["DIO8"].physical_pin
    assert not pins_for("vnh5019", "MXP functions")


def test_review_flags_channel_conflicts_and_missing_evidence():
    findings = review_allocations(
        ("M0 current sense", "Sharp IR"), motors=4, port_occupied=True
    )
    assert any("AI0" in item for item in findings)
    assert any("two" in item for item in findings)
    assert any("reserved" in item for item in findings)
    assert any("grounding" in item for item in findings)
    assert any("Potential voltage incompatibility" in item for item in
               review_allocations((), motors=2, port_occupied=False, j7_voltage=24))


def test_reference_rejects_unmatched_hardware_revision():
    assert not pins_for("md2", "MXP functions", revision="unrelated-revision")
