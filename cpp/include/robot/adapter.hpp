#pragma once

#include "robot/hal.hpp"

#include <optional>

namespace robot {
// Transport-independent contract for a future ROS 2 adapter. Body axes use
// core conventions. An adapter must convert them to its own frame at the boundary.
struct VelocityCommand { Twist body; std::uint64_t sequence; double issued_s; };
enum class DeviceStatus { unavailable, simulated, stale, fault };
struct AdapterTelemetry {
    Snapshot simulation;
    std::optional<Sample<Imu>> imu;
    std::optional<Sample<Range>> range;
    DeviceStatus camera = DeviceStatus::unavailable;
    DeviceStatus encoders = DeviceStatus::simulated;
    bool safety_fault = false;
};
struct SimulationAdapter {
    virtual ~SimulationAdapter() = default;
    virtual bool accept_velocity(const VelocityCommand& velocity) = 0;
    virtual AdapterTelemetry telemetry() const = 0;
};
}
