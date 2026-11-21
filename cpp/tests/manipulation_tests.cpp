#include "robot/manipulation.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>

using namespace robot;
using namespace robot::manipulation;

namespace {
void check(bool passed, const char* description) {
    if (!passed) {
        std::cerr << description << '\n';
        std::exit(1);
    }
}
bool close(double a, double b, double tolerance = 1e-7) {
    return std::abs(a - b) < tolerance;
}
robot::manipulation::Config demo() {
    robot::manipulation::Config c;
    c.objects.push_back({1, Shape::sphere, .26, .18, {0, .48, .13}});
    return c;
}
void finish(SimulatedManipulator& sim, Pose pose = {}) {
    for (int i = 0; i < 700 && sim.busy(); ++i) sim.step(pose, true);
    check(!sim.busy(), "action finishes within deadline");
}
void initialize(SimulatedManipulator& sim) {
    check(sim.arm(0), "initialize from idle");
}
void open(SimulatedManipulator& sim) {
    check(sim.command(Action::open, 0, 0, sim.monotonic_seconds()), "open gripper");
    finish(sim);
}
}

int main() {
    auto c = demo();
    const Pose base{2, 3, pi / 2};
    const auto tcp = tool_in_world(c, base, .1);
    check(close(tcp[0], 1.52) && close(tcp[1], 3) && close(tcp[2], .2), "tool world transform");
    c.approach_deg = 30;
    const Vec3 local{.07, -.04, .02};
    const auto world = gripper_to_world(c, base, .1, local);
    const auto recovered = world_to_gripper(c, base, .1, world);
    for (int i = 0; i < 3; ++i) check(close(recovered[i], local[i]), "rigid transform round trip");
    c = demo();

    SimulatedManipulator sim(c);
    check(!sim.write_lift(.5, 0) && !sim.write_wheels({}, 0), "disabled actuators by default");
    initialize(sim);
    check(!sim.command(Action::move, 4, 0, 0), "reject beyond lift travel");
    check(sim.command(Action::home, 0, 0, 0), "request virtual home");
    double last_velocity = 0;
    for (int i = 0; i < 300 && sim.busy(); ++i) {
        sim.step({}, true);
        const auto& s = sim.state();
        check(s.lift >= c.lift_min && s.lift <= c.lift_max &&
              std::abs(s.velocity) <= c.speed + 1e-9 &&
              std::abs(s.velocity - last_velocity) <= c.acceleration * dt + 1e-8,
              "lift position, velocity and acceleration limits");
        last_velocity = s.velocity;
    }
    check(sim.state().lower && sim.state().phase == Phase::ready, "virtual lower end stop confirms home");
    check(!sim.command(Action::open, 0, 0, 0), "reject stale command timestamp");
    check(sim.command(Action::open, 0, 0, sim.monotonic_seconds()), "open takes time");
    sim.step({}, true);
    check(sim.state().opening < c.open_max, "jaw does not jump to target");
    finish(sim);
    check(close(sim.state().opening, c.open_max), "opening limit");
    check(sim.command(Action::grasp, 0, 1, sim.monotonic_seconds()), "start valid grasp");
    check(!sim.state().held, "selection does not attach");
    finish(sim);
    check(sim.state().held == 1 && sim.state().phase == Phase::holding, "grasp confirmed");
    check(close(sim.objects()[0].position[2], .13), "attachment preserves world position");
    check(sim.command(Action::carry, .40, 0, sim.monotonic_seconds()), "carry command");
    finish(sim);
    check(sim.state().phase == Phase::carry_ready && sim.objects()[0].position[2] > .4,
          "payload follows lift");
    sim.step({.1, 0, 0}, false);
    check(close(sim.objects()[0].position[0], .1), "payload follows nav pose");
    sim.safe_stop();
    check(sim.state().phase == Phase::stopped && sim.state().held == 1 && sim.state().velocity == 0,
          "emergency stop retains attachment");
    sim.step({.1, 0, 0}, true);
    check(sim.command(Action::reset, 0, 0, sim.monotonic_seconds()), "acknowledge stopped state");
    check(sim.command(Action::release, 0, 0, sim.monotonic_seconds()), "release lowers before opening");
    finish(sim, {.1, 0, 0});
    check(!sim.state().held && sim.state().phase == Phase::released &&
          close(sim.objects()[0].position[2], .13), "release on the floor");

    auto far = c;
    far.objects[0].position[1] = 1.3;
    SimulatedManipulator unreachable(far);
    initialize(unreachable);
    check(!unreachable.command(Action::grasp, 0, 1, 0) &&
          unreachable.state().phase == Phase::fault && !unreachable.state().held,
          "out-of-reach target is never attached");
    check(unreachable.command(Action::reset, 0, 0, 0), "reset after grasp rejection");
    auto wide = c;
    wide.objects[0].diameter = .4;
    wide.objects[0].position[2] = .2;
    SimulatedManipulator oversized(wide);
    initialize(oversized);
    check(!oversized.command(Action::grasp, 0, 1, 0), "oversize payload rejected");
    auto invalid = c;
    invalid.open_max = invalid.open_min;
    try {
        SimulatedManipulator impossible(invalid);
        check(false, "invalid jaw span rejected");
    } catch (const std::invalid_argument&) {}

    auto occluded = c;
    occluded.blockers.push_back({-.02, .46, .04, .04, .26});
    SimulatedManipulator blocked(occluded);
    initialize(blocked);
    check(blocked.command(Action::home, 0, 0, 0), "start motion before obstruction");
    finish(blocked);
    check(blocked.faulted() && blocked.state().lift > 0 && blocked.state().velocity == 0,
          "swept collision stops before the lift reaches the floor");

    SimulatedManipulator missed(c);
    initialize(missed);
    open(missed);
    missed.inject(FaultInjection::miss);
    check(missed.command(Action::grasp, 0, 1, missed.monotonic_seconds()), "simulate missing contact");
    finish(missed);
    check(missed.faulted() && !missed.state().held, "missed contact check never attaches");

    SimulatedManipulator release(c);
    initialize(release);
    open(release);
    check(release.command(Action::grasp, 0, 1, release.monotonic_seconds()), "grasp for release failure");
    finish(release);
    release.inject(FaultInjection::release);
    check(release.command(Action::release, 0, 0, release.monotonic_seconds()), "attempt floor placement");
    finish(release);
    check(release.faulted() && release.state().held == 1 && close(release.state().opening, .26),
          "release fault preserves attachment and jaw width");
    check(release.command(Action::reset, 0, 0, release.monotonic_seconds()), "reset keeps held object");
    check(release.command(Action::carry, .4, 0, release.monotonic_seconds()), "lift again after reset");
    finish(release);
    release.inject(FaultInjection::lose);
    check(release.faulted() && !release.state().held && close(release.objects()[0].position[2], .13),
          "lost payload updates floor contact and faults");

    const vision::Observation estimated{.1, {}, Point{1, 2}, .03};
    const auto proposed = propose_pickup(c, estimated, 0, .05);
    check(proposed && close(proposed->x, 1) && close(proposed->y, 1.52) &&
          !propose_pickup(c, estimated, 0, .02), "pose proposal respects perception uncertainty");

    SimulatedManipulator collision(c);
    collision.inject(FaultInjection::stall);
    initialize(collision);
    check(collision.command(Action::move, .45, 0, 0), "stall scenario command accepted");
    finish(collision);
    check(collision.faulted() && collision.state().velocity == 0, "stalled lift faults safely");
    check(collision.command(Action::reset, 0, 0, collision.monotonic_seconds()), "clear injected stall");
    collision.inject(FaultInjection::end_stop);
    check(collision.command(Action::home, 0, 0, collision.monotonic_seconds()), "home with injected switch fault");
    finish(collision);
    check(collision.faulted() && !collision.state().lower, "detect missing virtual end-stop feedback");
}
