#pragma once

#include "robot/core.hpp"

#include <optional>

namespace robot::vision {
constexpr int max_width = 480, max_height = 360, max_objects = 32, max_candidates = 16;
using Vector3 = std::array<double, 3>;

enum class Color { red, green, blue };
enum class Provenance { simulated, prerecorded, usb };

struct Camera {
    int width = 320, height = 200;
    double horizontal_fov_deg = 70;
    double right_m = 0, forward_m = .10, height_m = .45;
    double yaw_deg = 0, pitch_down_deg = 12;
};
struct Intrinsics { double fx, fy, cx, cy; };
struct Sphere {
    double x, y, radius;
    Color color;
    std::optional<double> center_z{};
};
struct Block { double x, y, width, depth, height; };
struct Scene {
    std::vector<Sphere> balls;
    std::vector<Block> blocks;
    double light = 1;
    int noise = 0;
    std::uint32_t seed = 17;
};
struct Frame {
    int width, height;
    std::vector<std::uint8_t> rgb;
    Provenance provenance;
    std::uint64_t sequence;
    double time_s;
};

struct CameraSource {
    virtual ~CameraSource() = default;
    virtual std::optional<Frame> next_frame() = 0;
};
struct PrerecordedSource : CameraSource {};
struct UsbSource : CameraSource {};

Frame render(const Camera& camera, Pose robot, const Scene& scene,
             std::uint64_t sequence = 0, double time_s = 0);

class SyntheticSource final : public CameraSource {
public:
    SyntheticSource(Camera camera, Pose robot, const Scene& scene,
                    std::uint64_t sequence, double time_s);
    std::optional<Frame> next_frame() override;

private:
    std::optional<Frame> frame_;
};

struct Detector {
    Color color = Color::red;
    int min_area = 30;
    double min_fill = .43, min_aspect = .38;
    int min_chroma = 40;
};

struct Blob {
    double u, v;
    int left = 0, top = 0, right = 0, bottom = 0;
    int area = 0;
    double quality = 0;
    bool clipped = false;
};

struct Observation {
    double bearing_rad;
    std::optional<Point> body, world;
    std::optional<double> sensitivity_m;
};

Intrinsics intrinsics(const Camera& camera);
std::optional<Point> project(const Camera& camera, Pose robot, Vector3 world);
std::optional<Point> intersect_plane(const Camera& camera, Pose robot, Point pixel, double height);
std::vector<Blob> detect(const Frame& frame, const Detector& detector);
Observation observe(const Camera& camera, std::optional<Pose> robot, const Blob& blob,
                    std::optional<double> center_height_m);
}
