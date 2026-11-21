from dataclasses import replace
from math import pi

import pytest

from labview_ai.robot.navigation import (
    NavigationError,
    OmniKinematics,
    Pose,
    Rectangle,
    Simulation,
    demo_scenario,
    scenario_from_json,
    scenario_to_json,
    stage_measurements,
)


def test_inverse_forward_and_rank_deficient_axis_reporting():
    config = demo_scenario()
    model = OmniKinematics(config.wheels)
    assert model.rank == 3 and model.supported_axes == ("X", "Y", "yaw")
    assert model.forward(model.inverse((0.2, -0.35, 0.8))) == pytest.approx((0.2, -0.35, 0.8))
    straight = OmniKinematics(tuple(replace(w, traction_deg=90) for w in config.wheels))
    assert straight.rank == 2 and straight.supported_axes == ("Y", "yaw")
    with pytest.raises(NavigationError, match="unsupported"):
        straight.inverse((0.2, 0, 0))
    with pytest.raises(NavigationError, match="rank"):
        Simulation(replace(config, wheels=straight.wheels))
    with pytest.raises(NavigationError, match="radius"):
        OmniKinematics((replace(config.wheels[0], radius_m=0), *config.wheels[1:]))


def test_simulated_encoders_are_quantized_and_pose_is_deterministic():
    config = replace(demo_scenario(), obstacles=(), encoder_bias_pct=2, start=Pose(1, 1))
    first, second = Simulation(config), Simulation(config)
    for sim in (first, second):
        for _ in range(40):
            assert sim.advance((0, 0.25, pi / 8))
    assert first.truth == second.truth and first.odometry == second.odometry
    assert first.counts == second.counts
    assert any(first.counts) and all(type(tick) is int for tick in first.counts)
    assert first.truth.heading == pytest.approx(pi / 4)
    assert first.odometry != first.truth


def test_saturation_preserves_direction_and_rotates_body_axes_into_world():
    config = replace(demo_scenario(), obstacles=(), max_wheel_rad_s=2, start=Pose(3, 2, pi / 2))
    sim = Simulation(config)
    assert sim.advance((0, 0.75, 0))
    assert max(abs(rate) for rate in sim.rates) == pytest.approx(2)
    assert sim.truth.x < 3 and sim.truth.y == pytest.approx(2)
    assert sim.truth.heading == pytest.approx(pi / 2)


def test_waypoint_follower_routes_around_obstacle_and_reproduces():
    a, b = Simulation(demo_scenario()), Simulation(demo_scenario())
    for sim in (a, b):
        sim.begin_route()
        for _ in range(3000):
            if sim.state != "Following":
                break
            sim.follow_step()
        assert sim.state == "Waypoints reached"
        assert sim.arrived == len(sim.scenario.waypoints)
        point = sim.scenario.waypoints[-1]
        assert (sim.odometry.x, sim.odometry.y) == pytest.approx(point, abs=0.055)
    assert a.truth == b.truth and a.route == b.route and a.counts == b.counts


def test_collision_blocks_motion_and_unreachable_route_reports_failure():
    base = replace(demo_scenario(), start=Pose(1, 1), obstacles=(Rectangle(1.5, 0.3, 0.2, 1.6),))
    sim = Simulation(base)
    for _ in range(60):
        if not sim.advance((0.4, 0, 0)):
            break
    assert sim.state == "Collision stop"
    assert sim.truth.x < 1.5 - base.footprint_m
    assert sim.advance((0.1, 0, 0)) is False
    divided = replace(base, obstacles=(Rectangle(2.5, 0, 0.2, base.height_m),), waypoints=((4, 1),))
    sim = Simulation(divided)
    with pytest.raises(NavigationError, match="No route"):
        sim.begin_route()
    assert sim.state == "Route blocked"


def test_scenario_round_trip_and_measured_import_are_separate():
    virtual = demo_scenario()
    assert scenario_from_json(scenario_to_json(virtual)) == virtual
    packet = {
        "schema": "robot-wheel-measurements/v1",
        "units": "mm",
        "source": "bench log",
        "wheels": [
            {
                "slot": w.slot,
                "x_mm": w.x_m * 1000,
                "y_mm": w.y_m * 1000,
                "radius_mm": w.radius_m * 1000,
                "traction_deg": w.traction_deg,
                "evidence": f"fixture {w.slot}",
            }
            for w in virtual.wheels
        ],
    }
    draft = stage_measurements(packet)
    assert draft.source == "bench log" and draft.wheels[0].radius_m == virtual.wheels[0].radius_m
    packet["wheels"][0]["evidence"] = ""
    with pytest.raises(NavigationError, match="evidence"):
        stage_measurements(packet)
