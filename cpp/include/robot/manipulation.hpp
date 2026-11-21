#pragma once

#include "robot/hal.hpp"
#include "robot/vision.hpp"

namespace robot::manipulation {
using Vec3 = std::array<double, 3>;
constexpr std::size_t max_objects = 16, max_blockers = 24;

enum class Shape { sphere, box };
enum class Phase {
    idle, ready, homing, moving, opening, closing, lowering, grasp_closing,
    grasp_check, holding, lifting, carry_ready, lowering_for_release, releasing,
    released, fault, stopped
};
enum class Action { home, move, open, close, grasp, carry, release, reset };
enum class FaultInjection { none, end_stop, stall, lose, release, miss };

struct Object {
    int id;
    Shape shape;
    double diameter, mass;
    Vec3 position;
};

struct Config {
    double lift_min = 0, lift_max = .65, initial_lift = .30;
    double speed = .28, acceleration = .6;
    double open_min = .02, open_max = .32, jaw_speed = .20;
    Vec3 mount{0, .48, .10};
    double approach_deg = 0;
    double lateral = .04, approach = .10, vertical = .018, carry_clearance = .08;
    double max_mass = .45;
    std::vector<Object> objects;
    std::vector<vision::Block> blockers;
};

struct Status {
    Phase phase = Phase::idle;
    double lift = 0, target = 0, velocity = 0, opening = 0, jaw_target = 0;
    std::uint64_t tick = 0;
    bool lower = false, upper = false, stationary = true;
    Pose robot{};
    int held = 0;
    std::string_view reason = "Awaiting initialization";
};

Vec3 tool_in_world(const Config& config, Pose base, double lift);
Vec3 world_to_gripper(const Config& config, Pose base, double lift, Vec3 world);
Vec3 gripper_to_world(const Config& config, Pose base, double lift, Vec3 local);

// A proposal uses perception only. The simulated mechanism separately checks
// the true pose, clearance, feedback and actual selected object's geometry.
std::optional<Pose> propose_pickup(const Config& config, const vision::Observation& observation,
                                  double pickup_yaw, double maximum_sensitivity_m);
std::string_view phase_name(Phase phase);

class SimulatedManipulator final : public Actuators, public Sensors, public Safety, public Clock {
public:
    explicit SimulatedManipulator(Config config, Pose base = {});
    const Status& state() const { return state_; }
    const std::vector<Object>& objects() const { return config_.objects; }
    const Vec3& attachment_offset() const { return held_offset_; }
    std::string_view rejection() const { return rejection_; }
    bool busy() const;
    bool command(Action action, double value, int object_id, double issued_s);
    void step(Pose base, bool stationary);
    void inject(FaultInjection fault);

    bool arm(double time_s) override;
    void safe_stop() override;
    bool faulted() const override { return state_.phase == Phase::fault; }
    bool write_wheels(Rates, double) override { return false; }
    bool write_lift(double position, double time_s) override;
    bool write_gripper(double closure, double time_s) override;
    double monotonic_seconds() const override;
    std::optional<Sample<robot::Manipulator>> manipulator() const override;

private:
    bool fresh(double issued_s) const;
    bool reject(std::string_view reason);
    bool fault(std::string_view reason);
    void halt(Phase phase, std::string_view reason);
    void enter(Phase phase, std::string_view reason);
    void switches();
    bool set_jaw(double opening, double time_s);
    bool jaw_step();
    bool lift_step();
    bool advance_pose(Pose base, double lift);
    bool placement_clear(const Object& object, Vec3 candidate) const;
    bool grasp_geometry(const Object& object, bool closing) const;
    Object* find(int id);
    bool start_grasp(int object_id);
    bool start_release();
    void transition();

    Config config_;
    Status state_;
    FaultInjection injection_ = FaultInjection::none;
    std::string_view rejection_{};
    Vec3 held_offset_{};
    std::uint64_t deadline_ = 0, last_progress_ = 0;
    int selected_ = 0;
    bool armed_ = false;
};
}
