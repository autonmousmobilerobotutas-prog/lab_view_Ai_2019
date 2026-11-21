#include "robot/manipulation.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace robot::manipulation {
namespace {
constexpr double epsilon = 1e-5;
constexpr double finger_radius = .035;
constexpr std::uint64_t phase_timeout = 600, stall_timeout = 20;

bool bounded(double value, double lo, double hi) { return lo <= value && value <= hi; }

bool valid_pose(Pose p) {
    return bounded(p.x, -24, 24) && bounded(p.y, -24, 24) && bounded(p.yaw, -2 * pi, 2 * pi);
}

bool overlap(Vec3 from, Vec3 to, double radius, const vision::Block& b) {
    if (std::max(from[2], to[2]) + radius < 0 || std::min(from[2], to[2]) - radius > b.height) {
        return false;
    }
    return std::max(from[0], to[0]) + radius >= b.x &&
           std::min(from[0], to[0]) - radius <= b.x + b.width &&
           std::max(from[1], to[1]) + radius >= b.y &&
           std::min(from[1], to[1]) - radius <= b.y + b.depth;
}

Vec3 offset(Vec3 a, const Vec3& b, double scale = 1) {
    for (std::size_t i = 0; i < a.size(); ++i) a[i] += scale * b[i];
    return a;
}

void validate(const Config& c, Pose start) {
    if (!valid_pose(start) || !bounded(c.lift_min, 0, .5) ||
        !bounded(c.lift_max, c.lift_min + .04, 1.2) ||
        !bounded(c.initial_lift, c.lift_min, c.lift_max) ||
        !bounded(c.speed, .03, 1) || !bounded(c.acceleration, .05, 4) ||
        !bounded(c.open_min, .005, .4) || !bounded(c.open_max, c.open_min + .02, .7) ||
        !bounded(c.jaw_speed, .04, .8) ||
        !bounded(c.mount[0], -1, 1) || !bounded(c.mount[1], -1, 1) ||
        !bounded(c.mount[2], finger_radius + .005, 1) ||
        !bounded(c.approach_deg, -180, 180) ||
        !bounded(c.lateral, .005, .2) || !bounded(c.approach, .01, .35) ||
        !bounded(c.vertical, .002, .05) || !bounded(c.carry_clearance, .02, .4) ||
        !bounded(c.max_mass, .01, 3) || c.objects.size() > max_objects ||
        c.blockers.size() > max_blockers) {
        throw std::invalid_argument("Invalid hypothetical lift, jaw, tool or tolerance configuration");
    }
    for (std::size_t i = 0; i < c.objects.size(); ++i) {
        const auto& obj = c.objects[i];
        if (!bounded(obj.id, 1, 9999) || (obj.shape != Shape::sphere && obj.shape != Shape::box) ||
            !bounded(obj.diameter, .01, .8) || !bounded(obj.mass, .005, 5) ||
            !bounded(obj.position[0], -24, 24) || !bounded(obj.position[1], -24, 24) ||
            !bounded(obj.position[2], obj.diameter / 2 - epsilon, obj.diameter / 2 + epsilon)) {
            throw std::invalid_argument("Invalid hypothetical object or floor position");
        }
        for (std::size_t j = 0; j < i; ++j) {
            if (c.objects[j].id == obj.id) throw std::invalid_argument("Duplicate virtual object ID");
        }
    }
    for (const auto& b : c.blockers) {
        if (!bounded(b.x, -24, 24) || !bounded(b.y, -24, 24) ||
            !bounded(b.width, .02, 12) || !bounded(b.depth, .02, 12) ||
            !bounded(b.height, .02, 3)) throw std::invalid_argument("Invalid simulated obstruction");
    }
}

double heading(Pose a, Pose b) { return std::remainder(b.yaw - a.yaw, 2 * pi); }
}

Vec3 tool_in_world(const Config& c, Pose base, double lift) {
    const auto mount = body_to_world(c.mount, base.yaw);
    return {base.x + mount[0], base.y + mount[1], c.mount[2] + lift};
}

Vec3 world_to_gripper(const Config& c, Pose base, double lift, Vec3 world) {
    return world_to_body(offset(world, tool_in_world(c, base, lift), -1),
                         base.yaw + c.approach_deg * pi / 180);
}

Vec3 gripper_to_world(const Config& c, Pose base, double lift, Vec3 local) {
    return offset(tool_in_world(c, base, lift), body_to_world(local, base.yaw + c.approach_deg * pi / 180));
}

std::optional<Pose> propose_pickup(const Config& c, const vision::Observation& observation,
                                  double yaw, double limit) {
    if (!observation.world || !observation.sensitivity_m ||
        !bounded(*observation.sensitivity_m, 0, limit) || !bounded(limit, .001, .5) ||
        !bounded(yaw, -2 * pi, 2 * pi)) return std::nullopt;
    const auto mount = body_to_world(c.mount, yaw);
    const Pose proposed{(*observation.world)[0] - mount[0], (*observation.world)[1] - mount[1], yaw};
    return valid_pose(proposed) ? std::optional<Pose>{proposed} : std::nullopt;
}

std::string_view phase_name(Phase phase) {
    switch (phase) {
    case Phase::idle: return "IDLE";
    case Phase::ready: return "READY";
    case Phase::homing: return "HOMING";
    case Phase::moving: return "MOVING";
    case Phase::opening: return "OPENING";
    case Phase::closing: return "CLOSING";
    case Phase::lowering: return "LOWERING";
    case Phase::grasp_closing: return "GRASP_CLOSING";
    case Phase::grasp_check: return "GRASP_CHECK";
    case Phase::holding: return "HOLDING";
    case Phase::lifting: return "LIFTING";
    case Phase::carry_ready: return "CARRY_READY";
    case Phase::lowering_for_release: return "LOWERING_FOR_RELEASE";
    case Phase::releasing: return "RELEASING";
    case Phase::released: return "RELEASED";
    case Phase::fault: return "FAULT";
    case Phase::stopped: return "STOPPED";
    }
    return "FAULT";
}

SimulatedManipulator::SimulatedManipulator(Config config, Pose base) : config_(std::move(config)) {
    validate(config_, base);
    state_.lift = state_.target = config_.initial_lift;
    state_.opening = state_.jaw_target = config_.open_min;
    state_.robot = base;
    switches();
}

double SimulatedManipulator::monotonic_seconds() const { return state_.tick * dt; }

bool SimulatedManipulator::fresh(double t) const {
    return bounded(t, 0, monotonic_seconds() + 1e-7) && monotonic_seconds() - t <= .15 + 1e-7;
}

bool SimulatedManipulator::reject(std::string_view reason) {
    rejection_ = reason;
    return false;
}

bool SimulatedManipulator::fault(std::string_view reason) {
    armed_ = false;
    halt(Phase::fault, reason);
    return false;
}

void SimulatedManipulator::enter(Phase phase, std::string_view reason) {
    rejection_ = {};
    state_.phase = phase;
    state_.reason = reason;
    deadline_ = state_.tick + phase_timeout;
    last_progress_ = state_.tick;
}

void SimulatedManipulator::halt(Phase phase, std::string_view reason) {
    state_.target = state_.lift;
    state_.velocity = 0;
    state_.jaw_target = state_.opening;
    enter(phase, reason);
}

bool SimulatedManipulator::arm(double time) {
    if (!fresh(time) || state_.phase != Phase::idle) return reject("Initialization requires fresh idle state");
    armed_ = true;
    enter(Phase::ready, "Virtual manipulator initialized");
    return true;
}

void SimulatedManipulator::safe_stop() {
    armed_ = false;
    if (!faulted()) halt(Phase::stopped, "Stop latched. Attached payload stays held");
}

std::optional<Sample<robot::Manipulator>> SimulatedManipulator::manipulator() const {
    return Sample<robot::Manipulator>{monotonic_seconds(),
        {(state_.lift - config_.lift_min) / (config_.lift_max - config_.lift_min),
         (config_.open_max - state_.opening) / (config_.open_max - config_.open_min)}};
}

bool SimulatedManipulator::write_lift(double position, double time) {
    if (!bounded(position, 0, 1)) return reject("Normalized lift command outside limits");
    return command(Action::move, config_.lift_min + position * (config_.lift_max - config_.lift_min), 0, time);
}

bool SimulatedManipulator::write_gripper(double closure, double time) {
    if (!bounded(closure, 0, 1)) return reject("Normalized jaw command outside limits");
    return set_jaw(config_.open_max - closure * (config_.open_max - config_.open_min), time);
}

bool SimulatedManipulator::busy() const {
    switch (state_.phase) {
    case Phase::homing: case Phase::moving: case Phase::opening: case Phase::closing:
    case Phase::lowering: case Phase::grasp_closing: case Phase::grasp_check:
    case Phase::lifting: case Phase::lowering_for_release: case Phase::releasing: return true;
    default: return false;
    }
}

Object* SimulatedManipulator::find(int id) {
    auto it = std::find_if(config_.objects.begin(), config_.objects.end(),
                           [id](const Object& object) { return object.id == id; });
    return it == config_.objects.end() ? nullptr : &*it;
}

void SimulatedManipulator::switches() {
    state_.lower = injection_ != FaultInjection::end_stop && state_.lift <= config_.lift_min + epsilon;
    state_.upper = injection_ != FaultInjection::end_stop && state_.lift >= config_.lift_max - epsilon;
}

void SimulatedManipulator::inject(FaultInjection which) {
    injection_ = which;
    switches();
    if (which != FaultInjection::lose) return;
    if (auto* object = find(state_.held)) {
        Vec3 drop = object->position;
        drop[2] = object->diameter / 2;
        state_.held = 0;
        if (placement_clear(*object, drop)) {
            object->position = drop;
            fault("Injected lost payload. Object settled at last XY");
        } else {
            fault("Injected lost payload. Floor contact unresolved at last known position");
        }
    }
}

bool SimulatedManipulator::command(Action action, double value, int object, double time) {
    if (!fresh(time)) return reject("Stale or future virtual command timestamp");
    if (action == Action::reset) {
        if (!faulted() && state_.phase != Phase::stopped) return reject("Reset requires fault or stop");
        injection_ = FaultInjection::none;
        switches();
        armed_ = true;
        halt(state_.held ? Phase::holding : Phase::ready, "Fault acknowledged. Virtual motion stopped");
        return true;
    }
    if (!armed_ || busy() || !state_.stationary) {
        return reject("Command requires initialized idle manipulator and stationary chassis");
    }
    switch (action) {
    case Action::home:
        if (state_.held) return reject("Release payload before homing");
        state_.target = config_.lift_min;
        enter(Phase::homing, "Homing toward lower virtual end stop");
        return true;
    case Action::move:
    case Action::carry:
        if (!bounded(value, config_.lift_min, config_.lift_max)) return reject("Lift target outside travel limits");
        if (action == Action::carry && !state_.held) return reject("Carry requires confirmed attachment");
        if (state_.held) {
            const auto* payload = find(state_.held);
            const double clearance = config_.mount[2] + value + held_offset_[2] - payload->diameter / 2;
            if (clearance < (action == Action::carry ? config_.carry_clearance : 0)) {
                return reject("Attached payload would be below requested clearance");
            }
        }
        state_.target = value;
        enter(action == Action::carry ? Phase::lifting : Phase::moving, "Lift moving to target");
        return true;
    case Action::open: return set_jaw(config_.open_max, time);
    case Action::close: return set_jaw(config_.open_min, time);
    case Action::grasp: return start_grasp(object);
    case Action::release: return start_release();
    case Action::reset: break;
    }
    return reject("Unknown virtual action");
}

bool SimulatedManipulator::set_jaw(double opening, double time) {
    if (!fresh(time) || !armed_ || busy() || state_.held || !state_.stationary) {
        return reject("Manual jaw command requires fresh stationary state without a held payload");
    }
    if (opening < state_.opening) {
        for (const auto& object : config_.objects) {
            const auto relative = world_to_gripper(config_, state_.robot, state_.lift, object.position);
            const double radius = object.diameter / 2;
            if (std::abs(relative[0]) + radius > opening / 2 &&
                std::abs(relative[0]) < state_.opening / 2 + radius &&
                std::abs(relative[1]) <= radius + finger_radius &&
                std::abs(relative[2]) <= radius + finger_radius) {
                return reject("Object in closing corridor. Use the checked grasp action");
            }
        }
    }
    state_.jaw_target = opening;
    enter(opening >= state_.opening ? Phase::opening : Phase::closing, "Jaws moving to target");
    return true;
}

bool SimulatedManipulator::grasp_geometry(const Object& object, bool closing) const {
    const auto p = world_to_gripper(config_, state_.robot, state_.lift, object.position);
    return std::abs(p[0]) <= config_.lateral && std::abs(p[1]) <= config_.approach &&
           std::abs(p[2]) <= config_.vertical &&
           (closing || state_.opening + epsilon >= object.diameter + 2 * std::abs(p[0]));
}

bool SimulatedManipulator::start_grasp(int id) {
    if (state_.held) return reject("A virtual payload is already held");
    const auto* object = find(id);
    if (!object) return reject("Select a virtual object ID");
    if (object->diameter > config_.open_max || object->diameter < config_.open_min) {
        return fault("Object size outside jaw limits");
    }
    if (object->mass > config_.max_mass) return fault("Object exceeds hypothetical payload limit");
    const double desired = object->position[2] - config_.mount[2];
    const double lift = std::clamp(desired, config_.lift_min, config_.lift_max);
    const auto p = world_to_gripper(config_, state_.robot, lift, object->position);
    if (std::abs(p[0]) > config_.lateral || std::abs(p[1]) > config_.approach ||
        std::abs(p[2]) > config_.vertical) return fault("Selected object outside gripper reach or alignment");
    if (!placement_clear(*object, object->position)) return fault("Object contacts a virtual obstruction");
    if (state_.opening + epsilon < object->diameter + 2 * std::abs(p[0])) {
        return reject("Open jaws wider before grasping");
    }
    state_.target = lift;
    selected_ = id;
    enter(Phase::lowering, "Aligning lift with selected object");
    return true;
}

bool SimulatedManipulator::placement_clear(const Object& object, Vec3 candidate) const {
    const double half = object.diameter / 2;
    if (candidate[2] < half - epsilon) return false;
    for (const auto& b : config_.blockers) {
        if (overlap(candidate, candidate, half, b)) return false;
    }
    for (const auto& other : config_.objects) {
        if (other.id == object.id) continue;
        const double margin = half + other.diameter / 2;
        if (std::abs(candidate[2] - other.position[2]) < margin - epsilon &&
            std::hypot(candidate[0] - other.position[0], candidate[1] - other.position[1]) < margin - epsilon) {
            return false;
        }
    }
    return true;
}

bool SimulatedManipulator::start_release() {
    const auto* payload = find(state_.held);
    if (!payload) return reject("Release requires a held object");
    const double lift = payload->diameter / 2 - config_.mount[2] - held_offset_[2];
    if (!bounded(lift, config_.lift_min - epsilon, config_.lift_max + epsilon)) {
        return fault("Floor placement outside lift travel");
    }
    state_.target = std::clamp(lift, config_.lift_min, config_.lift_max);
    if (!placement_clear(*payload, gripper_to_world(config_, state_.robot, state_.target, held_offset_))) {
        return fault("Release placement obstructed. Payload retained");
    }
    enter(Phase::lowering_for_release, "Lowering payload to verified virtual floor clearance");
    return true;
}

bool SimulatedManipulator::advance_pose(Pose base, double lift) {
    const auto previous = tool_in_world(config_, state_.robot, state_.lift);
    const auto next = tool_in_world(config_, base, lift);
    const double yaw_change = std::abs(heading(state_.robot, base));
    const double reach = std::hypot(config_.mount[0], config_.mount[1]);
    auto* held = find(state_.held);
    const auto destination = gripper_to_world(config_, base, lift, held_offset_);
    const double jaw_envelope = std::hypot(finger_radius, state_.opening / 2);
    for (const auto& block : config_.blockers) {
        if (overlap(previous, next, jaw_envelope + reach * yaw_change, block) ||
            (held && overlap(held->position, destination, held->diameter / 2 +
                        (reach + std::hypot(held_offset_[0], held_offset_[1])) * yaw_change, block))) {
            return fault("Tool or payload collision. Virtual motion stopped");
        }
    }
    if (held && !placement_clear(*held, destination)) {
        return fault("Payload motion intersects floor or another object");
    }
    if (held) held->position = destination;
    state_.robot = base;
    state_.lift = lift;
    switches();
    return true;
}

bool SimulatedManipulator::lift_step() {
    const double distance = state_.target - state_.lift;
    if (std::abs(distance) <= epsilon && std::abs(state_.velocity) <= config_.acceleration * dt + epsilon) {
        state_.velocity = 0;
        if (!advance_pose(state_.robot, state_.target)) return false;
        if ((state_.target <= config_.lift_min + epsilon && !state_.lower) ||
            (state_.target >= config_.lift_max - epsilon && !state_.upper)) {
            return fault("Virtual end-stop feedback missing at travel limit");
        }
        return true;
    }
    if (injection_ == FaultInjection::stall) {
        state_.velocity = 0;
        if (state_.tick - last_progress_ >= stall_timeout) fault("Lift stalled without simulated position progress");
        return false;
    }
    const double change = config_.acceleration * dt;
    const double braking = std::sqrt(change * change + 2 * config_.acceleration * std::abs(distance)) - change;
    const double requested = std::copysign(std::min(config_.speed, braking), distance);
    state_.velocity += std::clamp(requested - state_.velocity, -change, change);
    const double next = state_.lift + state_.velocity * dt;
    if (!bounded(next, config_.lift_min - epsilon, config_.lift_max + epsilon)) {
        return fault("Lift motion would exceed virtual travel");
    }
    if (advance_pose(state_.robot, std::clamp(next, config_.lift_min, config_.lift_max))) {
        last_progress_ = state_.tick;
    }
    return false;
}

bool SimulatedManipulator::jaw_step() {
    const double change = config_.jaw_speed * dt;
    const double distance = state_.jaw_target - state_.opening;
    // Test the swept opening against static obstructions before moving jaws.
    const auto tool = tool_in_world(config_, state_.robot, state_.lift);
    const double envelope = std::hypot(finger_radius, std::max(state_.opening, state_.jaw_target) / 2);
    for (const auto& block : config_.blockers) {
        if (overlap(tool, tool, envelope, block)) return fault("Jaw motion collides with obstruction");
    }
    state_.opening += std::clamp(distance, -change, change);
    return std::abs(distance) <= change + epsilon;
}

void SimulatedManipulator::transition() {
    switch (state_.phase) {
    case Phase::homing: case Phase::moving:
        if (lift_step()) enter(state_.held ? Phase::holding : Phase::ready, "Lift target confirmed");
        break;
    case Phase::opening: case Phase::closing:
        if (jaw_step()) enter(Phase::ready, "Jaw position confirmed");
        break;
    case Phase::lowering:
        if (lift_step()) {
            const auto& object = *find(selected_);
            if (!grasp_geometry(object, false)) {
                fault("Grasp missed: object outside alignment or open jaw width");
                break;
            }
            state_.jaw_target = object.diameter;
            enter(Phase::grasp_closing, "Closing jaws at virtual object contact");
        }
        break;
    case Phase::grasp_closing:
        if (jaw_step()) enter(Phase::grasp_check, "Checking virtual attachment");
        break;
    case Phase::grasp_check: {
        const auto& object = *find(selected_);
        if (injection_ == FaultInjection::miss || !grasp_geometry(object, true) ||
            std::abs(state_.opening - object.diameter) > epsilon) {
            fault("Grasp missed: contact feedback did not confirm attachment");
            break;
        }
        held_offset_ = world_to_gripper(config_, state_.robot, state_.lift, object.position);
        state_.held = selected_;
        enter(Phase::holding, "Virtual payload attached");
        break;
    }
    case Phase::lifting:
        if (lift_step()) enter(Phase::carry_ready, "Payload raised with virtual floor clearance");
        break;
    case Phase::lowering_for_release:
        if (lift_step()) {
            if (injection_ == FaultInjection::release) {
                fault("Injected release failure. Payload retained");
                break;
            }
            state_.jaw_target = config_.open_max;
            enter(Phase::releasing, "Payload on virtual floor; opening jaws");
        }
        break;
    case Phase::releasing:
        if (jaw_step()) {
            auto* payload = find(state_.held);
            payload->position[2] = payload->diameter / 2;
            state_.held = 0;
            enter(Phase::released, "Payload released on virtual floor");
        }
        break;
    default: break;
    }
}

void SimulatedManipulator::step(Pose base, bool stationary) {
    if (state_.tick >= 100000000 || !valid_pose(base)) {
        fault("Invalid simulated step or clock limit reached");
        return;
    }
    ++state_.tick;
    const double move = std::hypot(base.x - state_.robot.x, base.y - state_.robot.y);
    const bool changed = move > epsilon || std::abs(heading(state_.robot, base)) > epsilon;
    state_.stationary = stationary && !changed;
    if (!state_.stationary && busy()) {
        fault("Chassis moved during active manipulation. Motion halted");
        return;
    }
    if (changed) {
        if (const auto* held = find(state_.held);
            held && held->position[2] - held->diameter / 2 < config_.carry_clearance - epsilon) {
            fault("Chassis moved without payload carry clearance");
            return;
        }
        if (!advance_pose(base, state_.lift)) return;
    }
    if (!busy() || !armed_) return;
    if (state_.tick >= deadline_) {
        fault("Simulation phase timed out");
        return;
    }
    transition();
}
}
