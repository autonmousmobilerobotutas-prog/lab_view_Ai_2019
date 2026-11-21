#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace robot {
constexpr double pi = 3.14159265358979323846;
constexpr double dt = .05;
using Point = std::array<double, 2>;
using Twist = std::array<double, 3>;
using Rates = std::array<double, 4>;
using Counts = std::array<std::int64_t, 4>;

struct Wheel {
    double x = 0, y = 0, radius = 0, angle = 0;
    int ticks_per_rev = 0;
};
struct Pose { double x = 0, y = 0, yaw = 0; };
struct Rectangle { double x, y, width, height; };
struct Target { Point point; bool waypoint; };

class Kinematics {
public:
    explicit Kinematics(const std::array<Wheel, 4>& wheels);
    int rank() const { return rank_; }
    std::array<bool, 3> axes() const { return axes_; }
    double condition() const { return condition_; }
    Rates inverse(Twist twist) const;
    Twist forward(Rates rates) const;

private:
    std::array<Twist, 4> rows_{};
    std::array<Twist, 3> basis_{}, r_{};
    std::array<Rates, 3> q_{};
    std::array<bool, 3> axes_{};
    int rank_ = 0;
    double length_ = 0, condition_;
};

Pose integrate(Pose pose, Twist twist, double interval);
Twist body_to_world(Twist velocity, double heading);
Twist world_to_body(Twist velocity, double heading);

struct Config {
    std::array<Wheel, 4> wheels{};
    double width = 6, height = 4, footprint = .30;
    Pose start{};
    double speed = .55, max_rate = 16, acceleration = 80, bias_pct = 0;
    std::uint64_t tracking_ticks = 24000;
    std::vector<Rectangle> obstacles;
    double waypoint_tolerance = .035;
};

enum class State { ready, manual, following, blocked, reached, collision, timeout, stopped, fault };

struct Snapshot {
    Pose truth{}, odometry{};
    Counts counts{};
    Rates rates{};
    std::uint64_t ticks = 0;
    std::size_t arrived = 0;
    State state = State::ready;
};

class Simulator {
public:
    explicit Simulator(Config config);
    const Snapshot& snapshot() const { return state_; }
    const Kinematics& model() const { return model_; }
    void manual(Twist twist);
    bool route(std::vector<Target> targets);
    void follow();
    void stop();
    bool path_clear(Point a, Point b, double padding) const;

private:
    bool latched() const;
    bool clear(Point a, Point b, double pad) const;
    bool advance(Twist twist);
    void halt(State state);

    Config config_;
    Kinematics model_;
    Snapshot state_;
    std::vector<Target> route_;
    Rates encoder_{}, scales_{};
    std::size_t target_ = 0;
    std::uint64_t route_start_ = 0;
};
}
