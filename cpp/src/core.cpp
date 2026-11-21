#include "robot/core.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>
#include <utility>

namespace robot {
namespace {
template <class V> double dot(const V& a, const V& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), 0.);
}

template <class V> double norm(const V& a) { return std::sqrt(dot(a, a)); }

template <class V> void subtract(V& a, const V& b, double factor) {
    for (std::size_t i = 0; i < a.size(); ++i) a[i] -= factor * b[i];
}

template <class V> V normalized(V vector, double length) {
    for (auto& value : vector) value /= length;
    return vector;
}

bool bounded(double value, double low, double high) { return low <= value && value <= high; }

Point xy(Pose p) { return {p.x, p.y}; }

Twist solve(const std::array<Twist, 3>& r, Twist values) {
    for (int i = 2; i >= 0; --i) {
        for (int j = i + 1; j < 3; ++j) values[i] -= r[i][j] * values[j];
        values[i] /= r[i][i];
    }
    return values;
}

bool intersects(Point a, Point b, const Rectangle& box, double pad) {
    const Point low{box.x - pad, box.y - pad};
    const Point high{box.x + box.width + pad, box.y + box.height + pad};
    double enter = 0, leave = 1;
    for (std::size_t axis = 0; axis < 2; ++axis) {
        const double delta = b[axis] - a[axis];
        if (std::abs(delta) < 1e-12) {
            if (!bounded(a[axis], low[axis], high[axis])) return false;
            continue;
        }
        const double first = (low[axis] - a[axis]) / delta;
        const double last = (high[axis] - a[axis]) / delta;
        enter = std::max(enter, std::min(first, last));
        leave = std::min(leave, std::max(first, last));
        if (enter > leave) return false;
    }
    return true;
}

// Round ties to even independently of the host floating-point rounding mode.
std::int64_t quantize(double value) {
    const double lower = std::floor(value);
    auto count = static_cast<std::int64_t>(lower);
    const double fraction = value - lower;
    return count + (fraction > .5 || (fraction == .5 && count % 2 != 0));
}
}

Kinematics::Kinematics(const std::array<Wheel, 4>& wheels)
    : condition_(std::numeric_limits<double>::infinity()) {
    for (const auto& wheel : wheels) {
        if (!bounded(wheel.x, -2, 2) || !bounded(wheel.y, -2, 2) ||
            !bounded(wheel.radius, .005, 1) || !bounded(wheel.angle, -360, 360) ||
            !bounded(wheel.ticks_per_rev, 1, 1000000)) {
            throw std::invalid_argument("Wheel values outside simulation limits");
        }
        length_ = std::max({length_, std::hypot(wheel.x, wheel.y), wheel.radius});
    }

    std::array<Rates, 3> columns{};
    int observable = 0;
    for (std::size_t i = 0; i < wheels.size(); ++i) {
        const auto& w = wheels[i];
        const double t = w.angle * pi / 180, x = std::cos(t), y = std::sin(t);
        rows_[i] = {x / w.radius, y / w.radius, (-w.y * x + w.x * y) / (length_ * w.radius)};
        for (int j = 0; j < 3; ++j) columns[j][i] = rows_[i][j];
        Twist residual = normalized(rows_[i], norm(rows_[i]));
        for (int j = 0; j < observable; ++j) subtract(residual, basis_[j], dot(residual, basis_[j]));
        const double size = norm(residual);
        if (observable < 3 && size > 1e-6) basis_[observable++] = normalized(residual, size);
    }
    for (int i = 0; i < 3; ++i) {
        Twist axis{};
        axis[i] = 1;
        for (int j = 0; j < observable; ++j) subtract(axis, basis_[j], dot(axis, basis_[j]));
        axes_[i] = norm(axis) < 1e-6;
    }

    const double cutoff = std::max({norm(columns[0]), norm(columns[1]), norm(columns[2])}) * 1e-7;
    int independent = 0;
    for (const auto& column : columns) {
        Rates residual = column;
        for (int j = 0; j < independent; ++j) subtract(residual, q_[j], dot(q_[j], residual));
        const double size = norm(residual);
        if (size > cutoff) q_[independent++] = normalized(residual, size);
    }
    rank_ = std::min(independent, observable);
    if (rank_ != 3) return;
    double norm_r_sq = 0, norm_inverse_sq = 0;
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) r_[i][j] = dot(q_[i], columns[j]);
        norm_r_sq += dot(r_[i], r_[i]);
    }
    for (int i = 0; i < 3; ++i) {
        Twist unit{};
        unit[i] = 1;
        const auto inverse_column = solve(r_, unit);
        norm_inverse_sq += dot(inverse_column, inverse_column);
    }
    condition_ = std::sqrt(norm_r_sq * norm_inverse_sq);
}

Rates Kinematics::inverse(Twist twist) const {
    for (double value : twist) {
        if (!bounded(value, -1000, 1000)) throw std::invalid_argument("Invalid body twist");
    }
    twist[2] *= length_;
    auto residual = twist;
    for (const auto& axis : basis_) subtract(residual, axis, dot(axis, residual));
    if (norm(residual) > 1e-6 * std::max(1., norm(twist))) {
        throw std::invalid_argument("Unsupported body motion");
    }
    Rates result{};
    for (std::size_t i = 0; i < result.size(); ++i) result[i] = dot(rows_[i], twist);
    return result;
}

Twist Kinematics::forward(Rates rates) const {
    if (rank_ != 3) throw std::invalid_argument("Forward kinematics requires rank three");
    for (double value : rates) {
        if (!bounded(value, -1e8, 1e8)) throw std::invalid_argument("Invalid wheel rates");
    }
    auto twist = solve(r_, {dot(q_[0], rates), dot(q_[1], rates), dot(q_[2], rates)});
    twist[2] /= length_;
    return twist;
}

Twist body_to_world(Twist velocity, double heading) {
    const double c = std::cos(heading), s = std::sin(heading);
    return {c * velocity[0] - s * velocity[1], s * velocity[0] + c * velocity[1], velocity[2]};
}

Twist world_to_body(Twist velocity, double heading) {
    return body_to_world(velocity, -heading);
}

Pose integrate(Pose pose, Twist twist, double interval) {
    const double angle = twist[2] * interval;
    const bool small = std::abs(angle) < 1e-7;
    const double a = small ? interval : std::sin(angle) / twist[2];
    const double sine = std::sin(angle / 2);
    const double b = small ? interval * angle / 2 : 2 * sine * sine / twist[2];
    const auto offset = body_to_world({a * twist[0] - b * twist[1],
                                      b * twist[0] + a * twist[1], 0}, pose.yaw);
    double yaw = std::fmod(pose.yaw + angle + pi, 2 * pi);
    if (yaw < 0) yaw += 2 * pi;
    return {pose.x + offset[0], pose.y + offset[1], yaw - pi};
}

Simulator::Simulator(Config config) : config_(std::move(config)), model_(config_.wheels) {
    const auto& c = config_;
    if (model_.rank() != 3 || model_.condition() > 1e5) {
        throw std::invalid_argument("Rank-deficient or ill-conditioned virtual wheels");
    }
    double minimum = 0;
    for (std::size_t i = 0; i < c.wheels.size(); ++i) {
        const auto& wheel = c.wheels[i];
        minimum = std::max(minimum, std::hypot(wheel.x, wheel.y) + wheel.radius);
        scales_[i] = wheel.ticks_per_rev / (2 * pi);
    }
    if (!bounded(c.width, 1, 12) || !bounded(c.height, 1, 12) ||
        !bounded(c.footprint, minimum - 1e-9, std::min(c.width, c.height) / 2 - .01) ||
        !bounded(c.speed, .02, 1) || !bounded(c.max_rate, 1, 40) ||
        !bounded(c.acceleration, 0, 1000) || !bounded(c.bias_pct, -5, 5) ||
        !bounded(c.start.yaw, -2 * pi, 2 * pi) || c.obstacles.size() > 20 ||
        c.tracking_ticks == 0 || c.tracking_ticks > 24000 ||
        !bounded(c.waypoint_tolerance, .01, .08)) {
        throw std::invalid_argument("Scenario outside simulation limits");
    }
    for (const auto& box : c.obstacles) {
        if (!bounded(box.x, 0, c.width) || !bounded(box.y, 0, c.height) ||
            !bounded(box.width, .02, c.width - box.x + 1e-9) ||
            !bounded(box.height, .02, c.height - box.y + 1e-9)) {
            throw std::invalid_argument("Invalid virtual obstacle");
        }
    }
    if (!clear(xy(c.start), xy(c.start), c.footprint)) {
        throw std::invalid_argument("Start footprint intersects wall or obstacle");
    }
    state_.truth = state_.odometry = c.start;
}

bool Simulator::path_clear(Point a, Point b, double padding) const {
    return bounded(padding, config_.footprint, 10) && clear(a, b, padding);
}

bool Simulator::clear(Point a, Point b, double pad) const {
    for (const auto& point : {a, b}) {
        if (!bounded(point[0], pad, config_.width - pad) ||
            !bounded(point[1], pad, config_.height - pad)) return false;
    }
    return std::none_of(config_.obstacles.begin(), config_.obstacles.end(),
                        [&](const auto& box) { return intersects(a, b, box, pad); });
}

bool Simulator::latched() const {
    return state_.state == State::collision || state_.state == State::fault;
}

void Simulator::halt(State state) {
    state_.rates = {};
    state_.state = state;
}

void Simulator::stop() {
    if (!latched()) halt(State::stopped);
}

bool Simulator::advance(Twist twist) {
    if (latched()) return false;
    if (state_.ticks >= 1000000000) {
        halt(State::fault);
        return false;
    }
    Rates rates;
    try {
        rates = model_.inverse(twist);
    } catch (const std::invalid_argument&) {
        halt(State::fault);
        return false;
    }
    double ratio = 1;
    for (double rate : rates) ratio = std::max(ratio, std::abs(rate) / config_.max_rate);
    for (double& rate : rates) rate /= ratio;
    if (config_.acceleration > 0) {
        double change = config_.acceleration * dt;
        for (std::size_t i = 0; i < rates.size(); ++i) {
            change = std::max(change, std::abs(rates[i] - state_.rates[i]));
        }
        const double fraction = config_.acceleration * dt / change;
        for (std::size_t i = 0; i < rates.size(); ++i) {
            rates[i] = state_.rates[i] + (rates[i] - state_.rates[i]) * fraction;
        }
    }
    const auto motion = model_.forward(rates);
    const auto candidate = integrate(state_.truth, motion, dt);
    const double pad = config_.footprint + std::hypot(motion[0], motion[1]) * dt * std::abs(motion[2]) * dt / 2;
    if (!clear(xy(state_.truth), xy(candidate), pad)) {
        halt(State::collision);
        return false;
    }
    constexpr Rates gains{1, -.5, .75, -1};
    Rates angles{};
    for (std::size_t i = 0; i < rates.size(); ++i) {
        encoder_[i] += rates[i] * dt * scales_[i] * (1 + config_.bias_pct / 100 * gains[i]);
        const auto count = quantize(encoder_[i]);
        angles[i] = static_cast<double>(count - state_.counts[i]) / scales_[i];
        state_.counts[i] = count;
    }
    state_.odometry = integrate(state_.odometry, model_.forward(angles), 1);
    state_.truth = candidate;
    state_.rates = rates;
    ++state_.ticks;
    return true;
}

void Simulator::manual(Twist twist) {
    if (advance(twist)) {
        state_.arrived = 0;
        state_.state = State::manual;
    }
}

bool Simulator::route(std::vector<Target> targets) {
    if (latched()) return false;
    state_.arrived = 0;
    Point origin = xy(state_.odometry);
    const auto waypoints = std::count_if(targets.begin(), targets.end(),
                                         [](const auto& item) { return item.waypoint; });
    if (targets.empty() || targets.size() > 2048 || waypoints > 20 || !targets.back().waypoint) {
        halt(State::blocked);
        return false;
    }
    for (const auto& target : targets) {
        if (!clear(origin, target.point, config_.footprint)) {
            halt(State::blocked);
            return false;
        }
        origin = target.point;
    }
    route_ = std::move(targets);
    target_ = 0;
    route_start_ = state_.ticks;
    state_.state = State::following;
    return true;
}

void Simulator::follow() {
    if (state_.state != State::following) return;
    const auto& pose = state_.odometry;
    while (target_ < route_.size() &&
           std::hypot(route_[target_].point[0] - pose.x, route_[target_].point[1] - pose.y) <=
               config_.waypoint_tolerance) {
        if (route_[target_].waypoint) ++state_.arrived;
        ++target_;
    }
    if (target_ == route_.size()) {
        halt(State::reached);
        return;
    }
    if (state_.ticks - route_start_ >= config_.tracking_ticks) {
        halt(State::timeout);
        return;
    }
    const auto p = route_[target_].point;
    const double dx = p[0] - pose.x, dy = p[1] - pose.y;
    const double gain = std::min(config_.speed / std::hypot(dx, dy), 3.);
    advance(world_to_body({gain * dx, gain * dy, 0}, pose.yaw));
}
}
