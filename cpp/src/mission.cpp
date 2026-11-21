#include "robot/mission.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace robot::mission {
namespace {
namespace arm = manipulation;
constexpr double route_margin = .085;
constexpr double observe_age = .40;
constexpr double sensitivity_limit = .24;
constexpr double association_limit = .24;
constexpr double arrival_tolerance = .055;
constexpr std::size_t max_acquisitions = 6;

Point xy(Pose pose) { return {pose.x, pose.y}; }
double distance(Point a, Point b) { return std::hypot(a[0] - b[0], a[1] - b[1]); }
bool between(double n, double low, double high) { return low <= n && n <= high; }

robot::Config drivetrain(robot::Config config) {
    config.waypoint_tolerance = .018;
    return config;
}

arm::Config setup_arm(const Scenario& scenario) {
    arm::Config settings;
    if (scenario.balls.size() > 8) throw std::invalid_argument("At most eight virtual balls");
    for (const auto& b : scenario.balls) {
        if (!between(b.radius, .01, .35) ||
            (b.color != vision::Color::red && b.color != vision::Color::green &&
             b.color != vision::Color::blue)) throw std::invalid_argument("Invalid virtual ball");
        const auto id = static_cast<int>(settings.objects.size()) + 1;
        settings.objects.push_back({id, arm::Shape::sphere, 2 * b.radius, b.mass, {b.x, b.y, b.radius}});
    }
    for (const auto& b : scenario.navigation.obstacles) {
        settings.blockers.push_back({b.x, b.y, b.width, b.height, .65});
    }
    return settings;
}

std::uint64_t timeout(Phase phase) {
    switch (phase) {
    case Phase::navigating_pickup: case Phase::navigating_delivery: return 820;
    case Phase::aligning: return 190;
    case Phase::initializing: case Phase::opening: case Phase::grasping:
    case Phase::lifting: case Phase::lowering: case Phase::releasing: return 210;
    default: return 12;
    }
}

bool navigating(Phase phase) {
    return phase == Phase::navigating_pickup || phase == Phase::navigating_delivery || phase == Phase::aligning;
}
}

Scenario demo() {
    Scenario settings;
    settings.navigation.wheels = {{{-.15, .18, .05, 45, 1024}, {.15, .18, .05, 135, 1024},
                                   {-.15, -.18, .05, 135, 1024}, {.15, -.18, .05, 45, 1024}}};
    settings.navigation.start = {.90, .80, 0};
    settings.navigation.obstacles = {{2.65, 0, .80, 2.45}};
    settings.camera = {160, 112, 90, 0, 0, .36, 0, 24};
    settings.balls = {{1.08, 2.03, .13, .18, vision::Color::red},
                      {1.65, 1.97, .13, .18, vision::Color::blue}};
    return settings;
}

std::string_view name(Phase state) {
    switch (state) {
    case Phase::idle: return "IDLE";
    case Phase::initializing: return "INITIALIZING";
    case Phase::searching: return "SEARCHING";
    case Phase::target_detected: return "TARGET_DETECTED";
    case Phase::validating: return "TARGET_VALIDATING";
    case Phase::planning_pickup: return "PLANNING_PICKUP";
    case Phase::navigating_pickup: return "NAVIGATING_TO_PICKUP";
    case Phase::aligning: return "ALIGNING";
    case Phase::verifying_pickup: return "VERIFYING_PICKUP";
    case Phase::opening: return "OPENING";
    case Phase::grasping: return "GRASPING";
    case Phase::verifying_attachment: return "VERIFYING_ATTACHMENT";
    case Phase::lifting: return "LIFTING";
    case Phase::planning_delivery: return "PLANNING_DELIVERY";
    case Phase::navigating_delivery: return "NAVIGATING_TO_DELIVERY";
    case Phase::verifying_placement: return "VERIFYING_PLACEMENT";
    case Phase::lowering: return "LOWERING";
    case Phase::releasing: return "RELEASING";
    case Phase::verifying_release: return "VERIFYING_RELEASE";
    case Phase::completed: return "COMPLETED";
    case Phase::recovery: return "RECOVERY";
    case Phase::stopped: return "STOPPED";
    case Phase::failed: return "FAILED";
    }
    return "FAILED";
}

std::vector<Point> plan_route(const robot::Config& geometry, const Simulator& sim,
                              Point from, Point goal, double padding) {
    if (!sim.path_clear(from, from, padding) || !sim.path_clear(goal, goal, padding)) return {};
    std::vector<Point> nodes{from, goal};
    const double offset = padding + .025;
    for (const auto& b : geometry.obstacles) {
        for (double x : {b.x - offset, b.x + b.width + offset}) {
            for (double y : {b.y - offset, b.y + b.height + offset}) {
                if (sim.path_clear({x, y}, {x, y}, padding)) nodes.push_back({x, y});
            }
        }
    }
    const auto n = nodes.size();
    const double inf = std::numeric_limits<double>::infinity();
    std::vector<double> cost(n, inf);
    std::vector<std::size_t> previous(n, n);
    std::vector<bool> visited(n, false);
    cost[0] = 0;
    for (std::size_t remaining = n; remaining; --remaining) {
        auto current = n;
        double lowest = inf;
        for (std::size_t i = 0; i < n; ++i) {
            if (!visited[i] && cost[i] < lowest) {
                current = i;
                lowest = cost[i];
            }
        }
        if (current == n || current == 1) break;
        visited[current] = true;
        for (std::size_t next = 0; next < n; ++next) {
            const double candidate = lowest + distance(nodes[current], nodes[next]);
            if (!visited[next] && candidate < cost[next] &&
                sim.path_clear(nodes[current], nodes[next], padding)) {
                cost[next] = candidate;
                previous[next] = current;
            }
        }
    }
    if (previous[1] == n) return {};
    std::vector<Point> result;
    for (std::size_t i = 1; i != 0; i = previous[i]) result.push_back(nodes[i]);
    std::reverse(result.begin(), result.end());
    return result;
}

Mission::Mission(Scenario scenario)
    : config_(std::move(scenario)), arm_config_(setup_arm(config_)),
      nav_(drivetrain(config_.navigation)), arm_(arm_config_, config_.navigation.start) {
    if (config_.camera.width > 240 || config_.camera.height > 160 ||
        !between(config_.destination[0], 0, config_.navigation.width) ||
        !between(config_.destination[1], 0, config_.navigation.height) ||
        !between(config_.placement_tolerance, .035, .35) ||
        (config_.center_height && !between(*config_.center_height, 0, 1))) {
        throw std::invalid_argument("Invalid mission frame, destination or metric assumption");
    }
    vision::intrinsics(config_.camera);
    if (config_.detector.color != vision::Color::red &&
        config_.detector.color != vision::Color::green &&
        config_.detector.color != vision::Color::blue) throw std::invalid_argument("Invalid target color");
    enter(Phase::idle, "Ready for supervised simulation");
    route_origin_ = xy(config_.navigation.start);
    trajectory_.push_back({0, navigation().truth, navigation().odometry, 0});
}

bool Mission::active() const {
    return phase_ != Phase::idle && phase_ != Phase::failed && phase_ != Phase::stopped &&
           phase_ != Phase::completed;
}

void Mission::enter(Phase phase, std::string_view reason) {
    phase_ = phase;
    entered_ = tick_;
    deadline_ = tick_ + timeout(phase);
    events_.push_back({tick_, phase, reason});
}

bool Mission::start() {
    if (phase_ != Phase::idle) return false;
    enter(Phase::initializing, "Homing virtual lift before search");
    if (!arm_.arm(0)) fail("Virtual manipulator could not initialize");
    else arm_action(arm::Action::home);
    return active();
}

void Mission::fail(std::string_view reason) {
    nav_.stop();
    arm_.safe_stop();
    enter(Phase::failed, reason);
}

void Mission::stop() {
    if (!active()) return;
    nav_.stop();
    arm_.safe_stop();
    enter(Phase::stopped, "Operator stop. Virtual payload stays attached if held");
}

bool Mission::reset(bool discard_scene) {
    if (active() || (manipulator().held && !discard_scene)) return false;
    *this = Mission(config_);
    return true;
}

bool Mission::inject(Fault fault) {
    if (phase_ != Phase::idle && !active()) return false;
    fault_ = fault;
    arm_.inject(arm::FaultInjection::none);
    if (fault == Fault::occlude) occluded_until_ = tick_ + 46;
    if (fault == Fault::miss) arm_.inject(arm::FaultInjection::miss);
    if (fault == Fault::release) arm_.inject(arm::FaultInjection::release);
    if (fault == Fault::end_stop) arm_.inject(arm::FaultInjection::end_stop);
    return true;
}

void Mission::arm_action(arm::Action action, double value, int object) {
    if (!arm_.command(action, value, object, arm_.monotonic_seconds())) {
        fail(arm_.rejection().empty() ? manipulator().reason : arm_.rejection());
    }
}

void Mission::capture() {
    vision::Scene scene;
    scene.blocks = arm_config_.blockers;
    for (const auto& object : objects()) {
        const auto& b = config_.balls[static_cast<std::size_t>(object.id - 1)];
        scene.balls.push_back({object.position[0], object.position[1], b.radius, b.color, object.position[2]});
    }
    const auto pose = navigation().truth;
    if (fault_ == Fault::occlude && tick_ < occluded_until_) {
        scene.blocks.push_back({pose.x - 1.2, pose.y - 1.2, 2.4, 2.4, 1.5});
    }
    double stamp = tick_ * dt;
    if (fault_ == Fault::stale) stamp = std::max(0., stamp - 1);
    frame_ = vision::render(config_.camera, pose, scene, ++sequence_, stamp);
    blobs_ = vision::detect(*frame_, config_.detector);
}

bool Mission::fresh() const {
    return selected_ && tick_ >= selected_->tick && (tick_ - selected_->tick) * dt <= observe_age;
}

bool Mission::acquire(bool consistent) {
    capture();
    std::string_view problem = "No eligible target detected";
    std::vector<Selected> possible;
    const auto stamp = static_cast<std::uint64_t>(std::llround(frame_->time_s / dt));
    if (frame_->provenance != vision::Provenance::simulated || stamp > tick_ ||
        (tick_ - stamp) * dt > observe_age) {
        problem = "Stale camera observation";
    } else {
        std::size_t plausible = 0;
        for (const auto& blob : blobs_) {
            if (blob.quality < .64 || blob.clipped) continue;
            ++plausible;
            auto item = vision::observe(config_.camera, navigation().odometry, blob, config_.center_height);
            if (!item.world || !item.sensitivity_m || *item.sensitivity_m > sensitivity_limit) {
                problem = "Detection has no usable metric position";
                continue;
            }
            if (consistent && distance(*item.world, *selected_->measurement.world) > association_limit) {
                problem = "Lost consistent target after navigation";
                continue;
            }
            possible.push_back({blob, item, stamp});
        }
        if (!consistent && plausible > 1) {
            fail("Ambiguous same-color targets. Review the virtual scene");
            return false;
        }
    }
    if (possible.size() > 1) {
        fail("Ambiguous same-color targets. Review the virtual scene");
        return false;
    }
    if (possible.empty()) {
        if (++search_attempts_ >= max_acquisitions) fail(problem);
        else {
            pickup_recovery_ = consistent;
            enter(Phase::recovery, problem);
        }
        return false;
    }
    selected_ = possible.front();
    detection_log_.push_back({frame_->sequence, selected_->tick, {selected_->blob.u, selected_->blob.v},
                              *selected_->measurement.world, selected_->blob.quality});
    search_attempts_ = 0;
    return true;
}

bool Mission::follow_route(Point goal, double padding) {
    route_origin_ = xy(navigation().odometry);
    route_ = plan_route(config_.navigation, nav_, route_origin_, goal, padding);
    if (route_.empty()) return false;
    std::vector<Target> path;
    for (auto point : route_) path.push_back({point, false});
    path.back().waypoint = true;
    goal_ = goal;
    return nav_.route(std::move(path));
}

void Mission::plan_pickup(bool alignment) {
    if (!fresh()) {
        fail("Stale target before pickup planning");
        return;
    }
    const auto pickup = arm::propose_pickup(arm_config_, selected_->measurement,
                                            navigation().odometry.yaw, sensitivity_limit);
    const auto padding = config_.navigation.footprint + route_margin;
    if (!pickup || !follow_route(xy(*pickup), padding)) {
        fail(alignment ? "Pickup alignment route obstructed" : "Blocked pickup route or invalid standoff");
        return;
    }
    enter(alignment ? Phase::aligning : Phase::navigating_pickup,
          alignment ? "Correcting standoff with fresh metric observation" : "Following clearance-checked pickup route");
}

bool Mission::arrived() const {
    const auto& n = navigation();
    return n.state == State::reached && n.rates == Rates{} && manipulator().stationary &&
           distance(xy(n.odometry), goal_) <= arrival_tolerance &&
           std::abs(std::remainder(n.odometry.yaw - config_.navigation.start.yaw, 2 * pi)) < .12;
}

int Mission::contact_object() const {
    int id = 0;
    for (const auto& o : objects()) {
        const auto relative = arm::world_to_gripper(arm_config_, navigation().truth, 0, o.position);
        if (std::abs(relative[0]) <= arm_config_.lateral && std::abs(relative[1]) <= arm_config_.approach &&
            distance({o.position[0], o.position[1]}, *selected_->measurement.world) <= .13) {
            if (id) return 0;
            id = o.id;
        }
    }
    return id;
}

void Mission::verify_pickup() {
    if (!arrived()) {
        fail("Pickup arrival or stationary feedback invalid");
        return;
    }
    if (!acquire(true)) return;
    const auto estimate = *selected_->measurement.world;
    auto offset = arm::world_to_gripper(arm_config_, navigation().odometry, 0,
                                        {estimate[0], estimate[1], *config_.center_height});
    if (fault_ == Fault::alignment) offset[0] += .25;
    if (std::abs(offset[0]) > .032 || std::abs(offset[1]) > .085) {
        if (corrections_++ < 2 && std::hypot(offset[0], offset[1]) < .16) plan_pickup(true);
        else fail("Pickup alignment outside grasp tolerance");
        return;
    }
    if (manipulator().opening < arm_config_.open_max - 1e-5) {
        enter(Phase::opening, "Opening jaws before a fresh grasp check");
        arm_action(arm::Action::open);
        return;
    }
    expected_ = contact_object();
    if (!expected_) {
        fail("Grasp missed. No unique simulated contact inside eligible geometry");
        return;
    }
    enter(Phase::grasping, "Stationary chassis and fresh alignment verified");
    arm_action(arm::Action::grasp, 0, expected_);
}

const arm::Object* Mission::payload() const {
    if (!expected_) return nullptr;
    return &objects()[static_cast<std::size_t>(expected_ - 1)];
}

void Mission::plan_delivery() {
    if (manipulator().held != expected_ || manipulator().phase != arm::Phase::carry_ready) {
        fail("Delivery requires confirmed carry-ready attachment");
        return;
    }
    const auto offset = arm::gripper_to_world(arm_config_, {0, 0, navigation().odometry.yaw},
                                             manipulator().lift, arm_.attachment_offset());
    const double swept_radius = std::hypot(offset[0], offset[1]) + payload()->diameter / 2;
    const double padding = std::max(config_.navigation.footprint, swept_radius) + route_margin;
    const Point goal{config_.destination[0] - offset[0], config_.destination[1] - offset[1]};
    if (!nav_.path_clear(goal, goal, padding)) {
        fail("Invalid delivery pose for robot and payload clearance");
        return;
    }
    if (!follow_route(goal, padding)) {
        fail("Blocked delivery route with payload clearance");
        return;
    }
    enter(Phase::navigating_delivery, "Following payload-clear route to delivery zone");
}

void Mission::verify_placement() {
    if (!arrived() || manipulator().held != expected_ ||
        distance({payload()->position[0], payload()->position[1]}, config_.destination) >
            config_.placement_tolerance) {
        fail("Invalid delivery pose. Holding payload for operator review");
        return;
    }
    enter(Phase::lowering, "Chassis stationary inside placement tolerance");
    arm_action(arm::Action::release);
}

void Mission::transition() {
    switch (phase_) {
    case Phase::initializing:
        if (!arm_.busy()) {
            if (manipulator().lower) enter(Phase::searching, "Virtual home feedback confirmed. Searching RGB frames");
            else fail("Homing ended without lower end-stop feedback");
        } break;
    case Phase::searching:
        if (acquire(false)) enter(Phase::target_detected, "One qualified image observation");
        break;
    case Phase::recovery:
        if (tick_ - entered_ >= 4) {
            enter(pickup_recovery_ ? Phase::verifying_pickup : Phase::searching,
                  "Reacquiring within bounded retry budget");
        } break;
    case Phase::target_detected: enter(Phase::validating, "Checking age and metric geometry"); break;
    case Phase::validating:
        if (fresh()) enter(Phase::planning_pickup, "Metric observation accepted");
        else fail("Stale target failed validation");
        break;
    case Phase::planning_pickup: plan_pickup(false); break;
    case Phase::navigating_pickup: case Phase::aligning:
        if (navigation().state == State::reached && manipulator().stationary) {
            enter(Phase::verifying_pickup, "Reacquiring from pickup standoff");
        } break;
    case Phase::verifying_pickup: verify_pickup(); break;
    case Phase::opening:
        if (!arm_.busy()) enter(Phase::verifying_pickup, "Jaw opening confirmed. Refreshing target");
        break;
    case Phase::grasping:
        if (!arm_.busy()) enter(Phase::verifying_attachment, "Checking attachment feedback");
        break;
    case Phase::verifying_attachment:
        if (manipulator().held != expected_ ||
            config_.balls[static_cast<std::size_t>(expected_ - 1)].color != config_.detector.color) {
            fail("Attachment does not match selected target");
        } else {
            enter(Phase::lifting, "Attachment confirmed. Raising payload");
            arm_action(arm::Action::carry, .4);
        } break;
    case Phase::lifting:
        if (!arm_.busy()) enter(Phase::planning_delivery, "Checking carry-ready feedback and payload clearance");
        break;
    case Phase::planning_delivery: plan_delivery(); break;
    case Phase::navigating_delivery:
        if (manipulator().held != expected_) fail("Payload lost during transport");
        else if (navigation().state == State::reached && manipulator().stationary) {
            enter(Phase::verifying_placement, "Checking stop and payload position over destination");
        } break;
    case Phase::verifying_placement: verify_placement(); break;
    case Phase::lowering:
        if (manipulator().phase == arm::Phase::releasing) enter(Phase::releasing, "Floor contact confirmed. Opening jaws");
        break;
    case Phase::releasing:
        if (!arm_.busy()) enter(Phase::verifying_release, "Checking detached object and final floor placement");
        break;
    case Phase::verifying_release: {
        const auto& p = payload()->position;
        placement_error_ = distance({p[0], p[1]}, config_.destination);
        if (manipulator().held || manipulator().phase != arm::Phase::released ||
            *placement_error_ > config_.placement_tolerance ||
            std::abs(p[2] - payload()->diameter / 2) > 1e-5) fail("Release or placement verification failed");
        else {
            nav_.stop();
            capture();
            enter(Phase::completed, "Verified detached payload inside delivery tolerance");
        }
        break;
    }
    default: break;
    }
}

void Mission::step() {
    if (!active()) return;
    ++tick_;
    if (tick_ >= deadline_ || tick_ >= clock_limit) {
        fail(navigating(phase_) ? "Navigation timeout before verified arrival" : "Mission phase timed out");
        return;
    }
    if (navigating(phase_) && fault_ != Fault::navigation_stall) {
        // Commit the chassis step only if the tool and payload can follow it.
        // A manipulation collision leaves both at the last coherent pose.
        auto candidate = nav_;
        candidate.follow();
        const auto& trial = candidate.snapshot();
        arm_.step(trial.truth, trial.rates == Rates{});
        if (!arm_.faulted()) nav_ = std::move(candidate);
    } else {
        arm_.step(navigation().truth, navigation().rates == Rates{});
    }
    const auto& n = navigation();
    if (phase_ == Phase::navigating_delivery && fault_ == Fault::lost && tick_ - entered_ >= 4) {
        arm_.inject(arm::FaultInjection::lose);
        fail("Payload lost during transport");
    } else if (arm_.faulted()) {
        fail(manipulator().reason);
    } else if (n.state == State::collision || n.state == State::fault || n.state == State::timeout) {
        fail("Navigation collision, timeout or invalid drivetrain feedback");
    } else {
        if (tick_ % 14 == 0 && phase_ != Phase::searching && phase_ != Phase::verifying_pickup) capture();
        transition();
    }
    if (tick_ % 4 == 0 || !active() || trajectory_.back().held != manipulator().held) {
        trajectory_.push_back({tick_, n.truth, n.odometry, manipulator().held});
    }
}
}
