from dataclasses import replace

import pytest

from labview_ai.robot.cad import CadError
from labview_ai.robot.mechanical import (
    AssemblyAsset,
    Bounds,
    Corner,
    MassPoint,
    Measurement,
    clearance,
    load_asset,
    review_corners,
    review_measurements,
    stability,
    transform_point,
)


def test_artifact_provenance_units_and_hash(tmp_path):
    path = tmp_path / "mount.obj"
    path.write_text("v 0 0 0\nv 1 0 0\nv 0 1 1\nf 1 2 3\n")
    draft = AssemblyAsset("part", "motor_mount", str(path), "in", "team source", "internal-only")
    asset, mesh = load_asset(draft)
    assert (
        asset.digest and asset.source == "team source" and asset.license_status == "internal-only"
    )
    assert mesh.faces[0][1] == (25.4, 0, 0)
    path.write_text("v 0 0 0\nv 2 0 0\nv 0 1 1\nf 1 2 3\n")
    with pytest.raises(CadError, match="changed"):
        load_asset(asset)
    with pytest.raises(CadError, match="unavailable"):
        load_asset(replace(asset, path=str(tmp_path / "missing.obj")))


def test_transform_rotation_then_translation_and_clearance_classification():
    assert transform_point((2, 0, 0), (10, 5, 1), (0, 0, 90)) == pytest.approx((10, 7, 1))
    base = Bounds((0, 0, 0), (10, 10, 10))
    assert clearance(base, Bounds((8, 5, 5), (12, 12, 12))) == ("Possible overlap", 0)
    assert clearance(base, Bounds((10, 0, 0), (12, 4, 4))) == ("Bounds touch", 0)
    result, gap = clearance(base, Bounds((13, 14, 0), (15, 15, 5)))
    assert result == "Bounds separated" and gap == pytest.approx(5)


def test_measurement_requires_evidence_and_flags_conflicting_measured_values():
    data = (
        Measurement("mount gap", "Measured", "3", "caliper log"),
        Measurement("mount gap", "Measured", "4", "second log"),
        Measurement("mount gap", "Reference", "2", "drawing"),
        Measurement("height", "Measured", "20", ""),
    )
    findings = review_measurements(data)
    assert any("conflicting" in note.lower() and "mount gap" in note for note in findings)
    assert any("height" in note and "evidence" in note.lower() for note in findings)


def test_corner_axes_geometry_and_electrical_identity_mismatch():
    row = Corner(
        "FL",
        motor="M1",
        bracket="62534 candidate",
        radius_mm="50",
        wheel_xyz="10, 20, 50",
        shaft_axis="0, 0, 0",
        source="bench notes",
    )
    notes = review_corners((row,), {"FL": "M2"})
    assert any("electrical" in note.lower() for note in notes)
    assert any("shaft axis" in note.lower() for note in notes)
    assert any("FR" in note for note in notes)


def test_stability_uses_cited_mm_and_kg_inputs_and_signed_margin():
    contacts = ("-10,-20", "10,-20", "10,20", "-10,20")
    masses = (
        MassPoint("base", "2", "0,0,0", "scale"),
        MassPoint("payload", "1", "6,0,30", "scale"),
    )
    result = stability(masses, contacts, "measured contacts", True)
    assert result.center == pytest.approx((2, 0, 10))
    assert result.margin_mm == pytest.approx(8)
    assert result.status == "Inside support polygon"
    outside = stability(
        (MassPoint("load", "1", "11,0,30", "scale"),), contacts, "measured contacts", True
    )
    assert outside.status == "Outside support polygon" and outside.margin_mm == -1
    assert stability(masses, contacts, "", True).margin_mm is None
    assert stability(masses, contacts, "measured", False).center is None
    assert stability(masses, ("0,0", "1,0", "2,0", "3,0"), "measured", True).margin_mm is None
