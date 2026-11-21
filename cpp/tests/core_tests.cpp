#include "robot/core.hpp"
#include "robot/hal.hpp"
#include "robot/adapter.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>

using namespace robot;

namespace {
void check(bool condition, const char* description) {
    if (!condition) {
        std::cerr << description << '\n';
        std::exit(EXIT_FAILURE);
    }
}

bool close(double a, double b) { return std::abs(a - b) < 1e-9; }

Config demo() {
    Config c;
    c.wheels = {{{-.15, .18, .05, 45, 1024}, {.15, .18, .05, 135, 1024},
                 {-.15, -.18, .05, 135, 1024}, {.15, -.18, .05, 45, 1024}}};
    c.start = {1, 1, 0};
    return c;
}
}

int main() {
    auto c = demo();
    Kinematics k(c.wheels);
    check(k.rank() == 3 && k.axes()[2] && std::isfinite(k.condition()), "full rank");
    const auto twist = k.forward(k.inverse({.4, -.2, .6}));
    check(close(twist[0], .4) && close(twist[1], -.2) && close(twist[2], .6),
          "inverse and forward round trip");

    auto p = integrate({1, 1, 0}, {1, 0, pi / 2}, 1);
    check(close(p.x, 1 + 2 / pi) && close(p.y, 1 + 2 / pi), "exact circular arc");
    p = integrate({1, 1, pi / 2}, {0, 1, 0}, 1);
    check(close(p.x, 0) && close(p.y, 1), "positive yaw and body forward");

    auto lower = c;
    for (auto& wheel : lower.wheels) wheel.angle = 0;
    check(Kinematics(lower.wheels).rank() == 2 && !Kinematics(lower.wheels).axes()[1],
          "rank and unsupported lateral axis");

    auto invalid = c;
    invalid.start.x = std::numeric_limits<double>::quiet_NaN();
    try {
        Simulator bad(invalid);
        check(false, "reject invalid configuration");
    } catch (const std::invalid_argument&) {}

    c.acceleration = 4;
    Simulator s(c), replay(c);
    s.manual({1, 0, 0});
    replay.manual({1, 0, 0});
    check(s.snapshot().ticks == 1 && std::abs(s.snapshot().rates[0]) <= .2 + 1e-12,
          "wheel acceleration limit");
    check(s.snapshot().counts == replay.snapshot().counts &&
          close(s.snapshot().truth.x, replay.snapshot().truth.x), "deterministic replay");
    for (int i = 0; i < 150; ++i) s.manual({1, 0, 0});
    check(s.snapshot().state == State::collision && s.snapshot().truth.x < 5.71 &&
          s.snapshot().rates == Rates{}, "latched wall collision and zero wheel rates");

    c.acceleration = 0;
    c.obstacles = {{2, 2, .02, 1}};
    Simulator route(c);
    check(!route.route({{{2.5, 2.5}, true}}), "reject obstructed route");
    check(route.route({{{1.5, 1}, true}, {{3, 1}, true}}), "accept clear route");
    for (int i = 0; i < 500 && route.snapshot().state == State::following; ++i) route.follow();
    check(route.snapshot().arrived == 2 && route.snapshot().state == State::reached,
          "waypoint execution");
    check(route.snapshot().rates == Rates{}, "arrival stops all rates");
    route.manual({std::numeric_limits<double>::infinity(), 0, 0});
    route.manual({1, 0, 0});
    check(route.snapshot().state == State::fault && route.snapshot().rates == Rates{},
          "invalid twist latches a simulation fault");

    c.tracking_ticks = 1;
    Simulator timeout(c);
    check(timeout.route({{{3, 1}, true}}), "prepare timeout route");
    timeout.follow();
    timeout.follow();
    check(timeout.snapshot().state == State::timeout && timeout.snapshot().rates == Rates{},
          "tracking timeout safe stop");

    SimulationHal hal;
    check(!hal.write_wheels({1, 0, 0, 0}, 0), "motors disabled by default");
    check(hal.arm(0) && hal.write_wheels({1, 0, 0, 0}, 0), "explicit virtual enable");
    check(hal.write_lift(.25, .1), "virtual lift state");
    hal.update(.21);
    check(hal.wheel_rates() == Rates{} && hal.faulted(), "watchdog stale command");
    hal.observe(route.snapshot(), {{0, 0, 9.81}, {0, 0, .4}}, Range{1.2});
    check(hal.encoders()->value == route.snapshot().counts && close(hal.imu()->value.angular_rate_rad_s[2], .4) &&
          close(hal.distance()->value.metres, 1.2) && !hal.camera()->value.frame_available,
          "simulated readings and camera placeholder");
    DisabledMyrioHal myrio;
    check(!myrio.arm(0) && !myrio.write_wheels({1, 0, 0, 0}, 0), "myRIO disabled");
}
