#pragma once

#include "robot/manipulation.hpp"

#include <string_view>

namespace robot::mission {

constexpr std::uint64_t clock_limit = 3000;
enum class Phase {
    idle, initializing, searching, target_detected, validating, planning_pickup,
    navigating_pickup, aligning, verifying_pickup, opening, grasping, verifying_attachment,
    lifting, planning_delivery, navigating_delivery, verifying_placement, lowering,
    releasing, verifying_release, completed, recovery, stopped, failed
};
enum class Fault { none, occlude, stale, navigation_stall, alignment, miss, lost, release, end_stop };

struct Ball { double x, y, radius, mass; vision::Color color; };
struct Scenario {
    robot::Config navigation;
    vision::Camera camera;
    vision::Detector detector;
    std::optional<double> center_height = .13;
    Point destination{5.2, 1.43};
    double placement_tolerance = .10;
    std::vector<Ball> balls;
};

struct Event { std::uint64_t tick; Phase phase; std::string_view reason; };
struct Trace { std::uint64_t tick; Pose pose, odometry; int held; };
struct Detection { std::uint64_t sequence, tick; Point pixel; Point map; double quality; };
struct Selected { vision::Blob blob; vision::Observation measurement; std::uint64_t tick; };

Scenario demo();
std::string_view name(Phase state);
std::vector<Point> plan_route(const robot::Config& geometry, const Simulator& simulator,
                              Point from, Point goal, double padding);

class Mission {
public:
    explicit Mission(Scenario scenario);
    bool active() const;
    bool start();
    void step();
    void stop();
    bool reset(bool discard_scene);
    bool inject(Fault fault);

    Phase phase() const { return phase_; }
    std::string_view reason() const { return events_.back().reason; }
    std::uint64_t tick() const { return tick_; }
    const Snapshot& navigation() const { return nav_.snapshot(); }
    const manipulation::Status& manipulator() const { return arm_.state(); }
    const std::vector<manipulation::Object>& objects() const { return arm_.objects(); }
    const std::vector<Point>& route() const { return route_; }
    Point route_origin() const { return route_origin_; }
    const std::vector<Event>& events() const { return events_; }
    const std::vector<Trace>& trajectory() const { return trajectory_; }
    const std::vector<Detection>& detection_log() const { return detection_log_; }
    const std::optional<vision::Frame>& frame() const { return frame_; }
    const std::vector<vision::Blob>& blobs() const { return blobs_; }
    const std::optional<Selected>& selected() const { return selected_; }
    std::optional<double> placement_error() const { return placement_error_; }

private:
    void enter(Phase phase, std::string_view reason);
    void fail(std::string_view reason);
    void capture();
    bool acquire(bool consistent);
    void transition();
    void plan_pickup(bool alignment);
    void plan_delivery();
    bool follow_route(Point goal, double padding);
    bool arrived() const;
    void verify_pickup();
    void verify_placement();
    int contact_object() const;
    bool fresh() const;
    const manipulation::Object* payload() const;
    void arm_action(manipulation::Action action, double value = 0, int object = 0);

    Scenario config_;
    manipulation::Config arm_config_;
    Simulator nav_;
    manipulation::SimulatedManipulator arm_;
    std::vector<Event> events_;
    std::vector<Trace> trajectory_;
    std::vector<Detection> detection_log_;
    std::vector<Point> route_;
    std::optional<vision::Frame> frame_;
    std::vector<vision::Blob> blobs_;
    std::optional<Selected> selected_;
    std::optional<double> placement_error_;
    Phase phase_ = Phase::idle;
    Fault fault_ = Fault::none;
    Point goal_{}, route_origin_{};
    std::uint64_t tick_ = 0, deadline_ = 0, entered_ = 0, sequence_ = 0, occluded_until_ = 0;
    std::size_t search_attempts_ = 0, corrections_ = 0;
    int expected_ = 0;
    bool pickup_recovery_ = false;
};

}
