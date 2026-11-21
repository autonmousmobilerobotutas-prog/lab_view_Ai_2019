#include "robot/mission.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>

using namespace robot::mission;
using robot::vision::Color;

namespace {
using robot::mission::Scenario;
void ensure(bool yes, const Mission& mission, const char* message) {
    if (!yes) {
        std::cerr << message << " | " << name(mission.phase()) << " | "
                  << mission.reason() << " @ " << mission.tick() << '\n';
        for (const auto& event : mission.events()) {
            std::cerr << event.tick << " " << name(event.phase) << " " << event.reason << '\n';
        }
        std::exit(EXIT_FAILURE);
    }
}

void run(Mission& mission, Fault injected = Fault::none) {
    ensure(mission.start(), mission, "mission starts from idle");
    if (injected != Fault::none) mission.inject(injected);
    for (int i = 0; i < 3000 && mission.active(); ++i) mission.step();
}

void fails(Scenario scenario, Fault fault, std::string_view expected) {
    Mission mission(scenario);
    run(mission, fault);
    ensure(mission.phase() == Phase::failed && mission.reason().find(expected) != std::string_view::npos,
           mission, expected.data());
    ensure(mission.navigation().rates == robot::Rates{} && mission.manipulator().velocity == 0,
           mission, "all simulated motion stopped after failure");
}

bool visited(const Mission& m, Phase phase) {
    for (const auto& event : m.events()) if (event.phase == phase) return true;
    return false;
}
}

int main() {
    const auto scenario = demo();
    Mission success(scenario);
    run(success);
    ensure(success.phase() == Phase::completed, success, "complete demo");
    ensure(success.selected() && success.placement_error() && *success.placement_error() < .10,
           success, "completion requires verified metric placement");
    ensure(success.objects()[0].position[0] > 5 && success.objects()[0].position[2] == .13 &&
           success.objects()[1].position[0] == scenario.balls[1].x, success, "shared object IDs and floor placement");
    ensure(success.manipulator().held == 0 && visited(success, Phase::verifying_attachment) &&
           visited(success, Phase::navigating_delivery) && visited(success, Phase::verifying_release),
           success, "attachment, transport and detached placement transitions");
    bool routed_above = false;
    for (const auto& p : success.trajectory()) {
        if (p.pose.x > 2.5 && p.pose.x < 3.5 && p.pose.y > 3) routed_above = true;
    }
    ensure(routed_above, success, "delivery detours around the obstacle");
    Mission replay(scenario);
    run(replay);
    ensure(replay.tick() == success.tick() && replay.events().size() == success.events().size() &&
           replay.objects()[0].position == success.objects()[0].position &&
           replay.frame()->rgb == success.frame()->rgb, replay, "exact deterministic replay");
    for (std::size_t i = 0; i < success.events().size(); ++i) {
        const auto& a = success.events()[i];
        const auto& b = replay.events()[i];
        ensure(a.tick == b.tick && a.phase == b.phase && a.reason == b.reason,
               replay, "identical transition timeline");
    }

    auto blue_scene = scenario;
    blue_scene.detector.color = Color::blue;
    Mission blue(blue_scene);
    run(blue);
    ensure(blue.phase() == Phase::completed && blue.objects()[1].position[0] > 5 &&
           blue.objects()[0].position[0] == scenario.balls[0].x, blue, "select blue instead of red from pixels");

    Mission occlusion(scenario);
    run(occlusion, Fault::occlude);
    ensure(occlusion.phase() == Phase::completed && visited(occlusion, Phase::recovery),
           occlusion, "bounded recovery after temporary occlusion");
    auto empty = scenario;
    empty.balls.clear();
    fails(empty, Fault::none, "No eligible target");
    auto no_depth = scenario;
    no_depth.center_height.reset();
    fails(no_depth, Fault::none, "metric");
    auto ambiguous = scenario;
    ambiguous.balls[1].color = Color::red;
    fails(ambiguous, Fault::none, "Ambiguous");
    fails(scenario, Fault::stale, "Stale");
    auto pickup_block = scenario;
    pickup_block.navigation.obstacles.push_back({1.24, 1.35, .32, .20});
    fails(pickup_block, Fault::none, "pickup route");
    fails(scenario, Fault::navigation_stall, "Navigation timeout");
    fails(scenario, Fault::alignment, "alignment");
    fails(scenario, Fault::miss, "Grasp missed");
    fails(scenario, Fault::lost, "Payload lost");
    auto delivery_block = scenario;
    delivery_block.navigation.obstacles = {{2.65, 0, .8, 4}};
    fails(delivery_block, Fault::none, "delivery route");
    auto invalid_drop = scenario;
    invalid_drop.destination = {2.9, 1.5};
    fails(invalid_drop, Fault::none, "Invalid delivery pose");
    fails(scenario, Fault::release, "release failure");
    fails(scenario, Fault::end_stop, "end-stop");

    Mission stopped(scenario);
    ensure(stopped.start(), stopped, "start stop test");
    while (stopped.active() && stopped.phase() != Phase::navigating_delivery) stopped.step();
    ensure(stopped.manipulator().held, stopped, "attachment present before stop");
    stopped.stop();
    const auto at_stop = stopped.tick();
    stopped.step();
    ensure(stopped.tick() == at_stop && stopped.manipulator().held &&
           !stopped.reset(false) && stopped.reset(true) && stopped.phase() == Phase::idle,
           stopped, "stop retains payload and explicit scenario reset clears virtual run");
}
