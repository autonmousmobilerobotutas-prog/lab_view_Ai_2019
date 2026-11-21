#pragma once

#include "robot/core.hpp"

#include <algorithm>
#include <cmath>
#include <optional>
#include <string_view>

namespace robot {
template <class T> struct Sample { double time_s; T value; };
struct Imu { Twist acceleration_mps2, angular_rate_rad_s; };
struct Range { double metres; };
struct Camera { bool frame_available; };
struct Manipulator { double lift_position, gripper_closed_fraction; };

struct Clock {
    virtual ~Clock() = default;
    virtual double monotonic_seconds() const = 0;
};
struct Communications {
    virtual ~Communications() = default;
    virtual bool publish(std::string_view frame) = 0;
    virtual std::optional<std::string_view> receive() = 0;
};
struct Safety {
    virtual ~Safety() = default;
    virtual bool arm(double time_s) = 0;
    virtual void safe_stop() = 0;
    virtual bool faulted() const = 0;
};
struct Actuators {
    virtual ~Actuators() = default;
    virtual bool write_wheels(Rates rates, double time_s) = 0;
    virtual bool write_lift(double position, double time_s) = 0;
    virtual bool write_gripper(double closure, double time_s) = 0;
};
struct Sensors {
    virtual ~Sensors() = default;
    virtual std::optional<Sample<Counts>> encoders() const { return std::nullopt; }
    virtual std::optional<Sample<Imu>> imu() const { return std::nullopt; }
    virtual std::optional<Sample<Range>> distance() const { return std::nullopt; }
    virtual std::optional<Sample<Camera>> camera() const { return std::nullopt; }
    virtual std::optional<Sample<Manipulator>> manipulator() const { return std::nullopt; }
};

class SimulationHal final : public Safety, public Actuators, public Sensors, public Clock {
public:
    bool arm(double time_s) override {
        if (fault_ || armed_ || !std::isfinite(time_s) || time_s < now_) return false;
        now_ = last_wheel_ = last_control_ = time_s;
        armed_ = true;
        return true;
    }

    void safe_stop() override {
        armed_ = false;
        rates_ = {};
    }

    bool faulted() const override { return fault_; }
    Rates wheel_rates() const { return rates_; }
    double monotonic_seconds() const override { return now_; }

    void update(double time_s) {
        if (!std::isfinite(time_s) || time_s < now_ ||
            (armed_ && (time_s - last_control_ > .2 ||
                        (rates_ != Rates{} && time_s - last_wheel_ > .2)))) {
            trip();
            return;
        }
        now_ = time_s;
    }

    bool write_wheels(Rates rates, double time_s) override {
        if (!accept(time_s)) return false;
        if (!std::all_of(rates.begin(), rates.end(), [](double x) { return std::abs(x) <= 40; })) {
            trip();
            return false;
        }
        rates_ = rates;
        last_wheel_ = time_s;
        return true;
    }

    bool write_lift(double position, double time_s) override {
        return write_position(position, time_s, manipulator_.lift_position);
    }
    bool write_gripper(double closure, double time_s) override {
        return write_position(closure, time_s, manipulator_.gripper_closed_fraction);
    }

    void observe(const Snapshot& snapshot, Imu imu, std::optional<Range> range) {
        encoders_ = Sample<Counts>{now_, snapshot.counts};
        const auto finite = [](double value) { return std::isfinite(value); };
        imu_.reset();
        if (std::all_of(imu.acceleration_mps2.begin(), imu.acceleration_mps2.end(), finite) &&
            std::all_of(imu.angular_rate_rad_s.begin(), imu.angular_rate_rad_s.end(), finite)) {
            imu_ = Sample<Imu>{now_, imu};
        }
        range_.reset();
        if (range && finite(range->metres) && range->metres >= 0) {
            range_ = Sample<Range>{now_, *range};
        }
    }
    std::optional<Sample<Counts>> encoders() const override { return encoders_; }
    std::optional<Sample<Imu>> imu() const override { return imu_; }
    std::optional<Sample<Range>> distance() const override { return range_; }
    std::optional<Sample<Camera>> camera() const override {
        return Sample<Camera>{now_, {false}};
    }
    std::optional<Sample<Manipulator>> manipulator() const override {
        return Sample<Manipulator>{now_, manipulator_};
    }

private:
    void trip() {
        fault_ = true;
        safe_stop();
    }

    bool accept(double time_s) {
        if (!armed_) return false;
        update(time_s);
        if (!armed_) return false;
        last_control_ = time_s;
        return true;
    }

    bool write_position(double value, double time_s, double& position) {
        if (!accept(time_s)) return false;
        if (!(0 <= value && value <= 1)) {
            trip();
            return false;
        }
        position = value;
        return true;
    }

    bool armed_ = false, fault_ = false;
    double now_ = 0, last_wheel_ = 0, last_control_ = 0;
    Rates rates_{};
    Manipulator manipulator_{};
    std::optional<Sample<Counts>> encoders_;
    std::optional<Sample<Imu>> imu_;
    std::optional<Sample<Range>> range_;
};

class DisabledMyrioHal final : public Safety, public Actuators, public Sensors {
public:
    bool arm(double) override { return false; }
    void safe_stop() override {}
    bool faulted() const override { return true; }
    bool write_wheels(Rates, double) override { return false; }
    bool write_lift(double, double) override { return false; }
    bool write_gripper(double, double) override { return false; }
};
}
