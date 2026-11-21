#include "robot/vision.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>
#include <tuple>
#include <utility>

namespace robot::vision {
namespace {
constexpr double near_plane = .02;
constexpr double max_range = 20;

bool bounded(double value, double low, double high) { return low <= value && value <= high; }
double dot(const Vector3& a, const Vector3& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), 0.);
}
Vector3 offset(Vector3 a, const Vector3& b, double scale = 1) {
    for (std::size_t i = 0; i < a.size(); ++i) a[i] += scale * b[i];
    return a;
}
bool dimensions(int width, int height) {
    return width >= 80 && width <= max_width && height >= 60 && height <= max_height;
}
bool valid_color(Color color) {
    return color == Color::red || color == Color::green || color == Color::blue;
}

struct View {
    Intrinsics k;
    Vector3 origin, right, down, forward;

    Vector3 direction(Point pixel) const {
        return offset(offset(forward, right, (pixel[0] - k.cx) / k.fx), down,
                      (pixel[1] - k.cy) / k.fy);
    }
};

View view(const Camera& camera, Pose robot) {
    if (!bounded(robot.x, -24, 24) || !bounded(robot.y, -24, 24) ||
        !bounded(robot.yaw, -2 * pi, 2 * pi)) throw std::invalid_argument("Invalid virtual pose");
    const auto k = intrinsics(camera);
    const double yaw = robot.yaw + camera.yaw_deg * pi / 180;
    const double pitch = camera.pitch_down_deg * pi / 180;
    const double c = std::cos(yaw), s = std::sin(yaw);
    const double cp = std::cos(pitch), sp = std::sin(pitch);
    const auto mount = body_to_world({camera.right_m, camera.forward_m, 0}, robot.yaw);
    return {k, {robot.x + mount[0], robot.y + mount[1], camera.height_m},
            {c, s, 0}, {s * sp, -c * sp, -cp}, {-s * cp, c * cp, -sp}};
}

std::optional<Point> plane(const View& lens, Point pixel, double height) {
    if (!std::isfinite(pixel[0]) || !std::isfinite(pixel[1]) ||
        !bounded(height, 0, 3) || height >= lens.origin[2]) return std::nullopt;
    const auto ray = lens.direction(pixel);
    if (ray[2] >= -.025) return std::nullopt;
    const double depth = (height - lens.origin[2]) / ray[2];
    if (!bounded(depth * std::sqrt(dot(ray, ray)), near_plane, max_range)) return std::nullopt;
    const auto point = offset(lens.origin, ray, depth);
    return Point{point[0], point[1]};
}

void validate_scene(const Scene& scene) {
    if (scene.balls.size() + scene.blocks.size() > max_objects ||
        !bounded(scene.light, .25, 1.5) || !bounded(scene.noise, 0, 40)) {
        throw std::invalid_argument("Scene exceeds simulation limits");
    }
    for (const auto& ball : scene.balls) {
        if (!bounded(ball.x, -24, 24) || !bounded(ball.y, -24, 24) ||
            !bounded(ball.radius, .01, .75) || !valid_color(ball.color) ||
            (ball.center_z && !bounded(*ball.center_z, 0, 3))) {
            throw std::invalid_argument("Invalid virtual ball");
        }
    }
    for (const auto& box : scene.blocks) {
        if (!bounded(box.x, -24, 24) || !bounded(box.y, -24, 24) ||
            !bounded(box.width, .02, 12) || !bounded(box.depth, .02, 12) ||
            !bounded(box.height, .02, 3)) throw std::invalid_argument("Invalid virtual obstruction");
    }
}
constexpr double infinity = std::numeric_limits<double>::infinity();

double box_depth(const Block& box, const Vector3& origin, const Vector3& ray) {
    const Vector3 lower{box.x, box.y, 0}, upper{box.x + box.width, box.y + box.depth, box.height};
    double enter = near_plane, leave = max_range;
    for (std::size_t i = 0; i < ray.size(); ++i) {
        if (std::abs(ray[i]) < 1e-12) {
            if (!bounded(origin[i], lower[i], upper[i])) return infinity;
        } else {
            const double a = (lower[i] - origin[i]) / ray[i], b = (upper[i] - origin[i]) / ray[i];
            enter = std::max(enter, std::min(a, b));
            leave = std::min(leave, std::max(a, b));
            if (enter > leave) return infinity;
        }
    }
    return enter;
}

struct RelativeSphere { Vector3 center; double radius; Color color; };

double sphere_depth(const RelativeSphere& sphere, const Vector3& ray, double ray_sq) {
    const double b = dot(ray, sphere.center);
    const double c = dot(sphere.center, sphere.center) - sphere.radius * sphere.radius;
    const double discriminant = b * b - ray_sq * c;
    if (discriminant < 0) return infinity;
    const double root = std::sqrt(discriminant), nearest = (b - root) / ray_sq;
    if (nearest >= near_plane) return nearest;
    return (b + root) / ray_sq >= near_plane ? near_plane : infinity;
}

using RGB = std::array<int, 3>;

RGB palette(Color color) {
    switch (color) {
    case Color::red: return {236, 40, 46};
    case Color::green: return {43, 224, 66};
    case Color::blue: return {44, 81, 239};
    }
    return {};
}

RGB background(const View& lens, const Vector3& ray, double depth, int row) {
    if (depth < max_range) {
        const auto ground = offset(lens.origin, ray, depth);
        const bool checker = (static_cast<int>(std::floor(ground[0] * 2)) +
                              static_cast<int>(std::floor(ground[1] * 2))) % 2 == 0;
        return checker ? RGB{60, 67, 75} : RGB{71, 77, 84};
    }
    const int shade = std::min(row / 8, 30);
    return {38 + shade, 48 + shade, 59 + shade};
}

bool matches(const std::uint8_t* rgb, const Detector& detector) {
    const auto primary = static_cast<int>(detector.color);
    const int other_a = rgb[(primary + 1) % 3], other_b = rgb[(primary + 2) % 3];
    return rgb[primary] - std::max(other_a, other_b) >= detector.min_chroma &&
           rgb[primary] >= 68 && 2 * rgb[primary] >= 3 * std::max(other_a, other_b) &&
           std::abs(other_a - other_b) <= 65;
}
}

Intrinsics intrinsics(const Camera& camera) {
    if (!dimensions(camera.width, camera.height) || !bounded(camera.horizontal_fov_deg, 35, 110) ||
        !bounded(camera.right_m, -1, 1) || !bounded(camera.forward_m, -1, 1) ||
        !bounded(camera.height_m, .08, 3) || !bounded(camera.yaw_deg, -180, 180) ||
        !bounded(camera.pitch_down_deg, -35, 70)) {
        throw std::invalid_argument("Invalid virtual camera configuration");
    }
    const double fx = camera.width / (2 * std::tan(camera.horizontal_fov_deg * pi / 360));
    return {fx, fx, camera.width / 2., camera.height / 2.};
}

std::optional<Point> project(const Camera& camera, Pose robot, Vector3 world) {
    const auto lens = view(camera, robot);
    const auto delta = offset(world, lens.origin, -1);
    const double depth = dot(delta, lens.forward);
    if (!std::isfinite(depth) || depth <= near_plane) return std::nullopt;
    return Point{lens.k.cx + lens.k.fx * dot(delta, lens.right) / depth,
                 lens.k.cy + lens.k.fy * dot(delta, lens.down) / depth};
}

std::optional<Point> intersect_plane(const Camera& camera, Pose robot, Point pixel, double height) {
    return plane(view(camera, robot), pixel, height);
}

Frame render(const Camera& camera, Pose robot, const Scene& scene, std::uint64_t sequence, double time_s) {
    const auto lens = view(camera, robot);
    validate_scene(scene);
    if (!bounded(time_s, 0, 1e9)) throw std::invalid_argument("Invalid simulation timestamp");
    std::vector<RelativeSphere> spheres;
    for (const auto& ball : scene.balls) {
        const double z = ball.center_z.value_or(ball.radius);
        spheres.push_back({offset({ball.x, ball.y, z}, lens.origin, -1), ball.radius, ball.color});
    }
    Frame frame{camera.width, camera.height, {}, Provenance::simulated, sequence, time_s};
    frame.rgb.reserve(static_cast<std::size_t>(camera.width * camera.height * 3));
    std::uint32_t rng = scene.seed;
    for (int row = 0; row < camera.height; ++row) {
        for (int col = 0; col < camera.width; ++col) {
            const auto ray = lens.direction({col + .5, row + .5});
            const double ray_sq = dot(ray, ray);
            double closest = ray[2] < 0 ? std::min(max_range, -lens.origin[2] / ray[2]) : max_range;
            RGB rgb = background(lens, ray, closest, row);
            for (const auto& box : scene.blocks) {
                if (const double hit = box_depth(box, lens.origin, ray); hit < closest) {
                    rgb = {98, 105, 111};
                    closest = hit;
                }
            }
            for (const auto& sphere : spheres) {
                if (const double hit = sphere_depth(sphere, ray, ray_sq); hit < closest) {
                    rgb = palette(sphere.color);
                    closest = hit;
                }
            }
            for (int value : rgb) {
                rng = rng * 1664525u + 1013904223u;
                const int span = 2 * scene.noise + 1;
                const int noise = static_cast<int>((rng >> 16) % span) - scene.noise;
                frame.rgb.push_back(static_cast<std::uint8_t>(
                    std::clamp(static_cast<int>(std::lround(value * scene.light)) + noise, 0, 255)));
            }
        }
    }
    return frame;
}

SyntheticSource::SyntheticSource(Camera camera, Pose robot, const Scene& scene,
                                 std::uint64_t sequence, double time_s)
    : frame_(render(camera, robot, scene, sequence, time_s)) {}

std::optional<Frame> SyntheticSource::next_frame() { return std::exchange(frame_, std::nullopt); }

std::vector<Blob> detect(const Frame& frame, const Detector& detector) {
    if (!dimensions(frame.width, frame.height) || frame.rgb.size() !=
        static_cast<std::size_t>(frame.width * frame.height * 3)) {
        throw std::invalid_argument("Invalid packed RGB dimensions or length");
    }
    if (!valid_color(detector.color) || !bounded(detector.min_area, 5, 10000) ||
        !bounded(detector.min_fill, .15, .95) || !bounded(detector.min_aspect, .1, 1) ||
        !bounded(detector.min_chroma, 15, 180)) throw std::invalid_argument("Invalid detector thresholds");
    const int width = frame.width, height = frame.height;
    std::vector<std::uint8_t> mask(static_cast<std::size_t>(width * height));
    for (std::size_t i = 0; i < mask.size(); ++i) mask[i] = matches(frame.rgb.data() + 3 * i, detector);
    std::vector<Blob> result;
    std::vector<int> queue;
    for (int index = 0; index < width * height; ++index) {
        if (!mask[index]) continue;
        queue.assign(1, index);
        mask[index] = 0;
        Blob blob{0, 0, width, height, 0, 0};
        for (std::size_t i = 0; i < queue.size(); ++i) {
            const int x = queue[i] % width, y = queue[i] / width;
            blob.u += x + .5;
            blob.v += y + .5;
            blob.left = std::min(blob.left, x);
            blob.right = std::max(blob.right, x);
            blob.top = std::min(blob.top, y);
            blob.bottom = std::max(blob.bottom, y);
            for (int dy = -1; dy <= 1; ++dy) {
                for (int dx = -1; dx <= 1; ++dx) {
                    const int nx = x + dx, ny = y + dy;
                    if (nx < 0 || nx >= width || ny < 0 || ny >= height) continue;
                    const int neighbor = ny * width + nx;
                    if (mask[neighbor]) {
                        mask[neighbor] = 0;
                        queue.push_back(neighbor);
                    }
                }
            }
        }
        blob.area = static_cast<int>(queue.size());
        if (blob.area < detector.min_area || blob.area > width * height / 3) continue;
        const int w = blob.right - blob.left + 1, h = blob.bottom - blob.top + 1;
        const double fill = static_cast<double>(blob.area) / (w * h);
        const double aspect = static_cast<double>(std::min(w, h)) / std::max(w, h);
        if (fill < detector.min_fill || fill > .94 || aspect < detector.min_aspect) continue;
        blob.u /= blob.area;
        blob.v /= blob.area;
        blob.clipped = blob.left == 0 || blob.top == 0 || blob.right == width - 1 || blob.bottom == height - 1;
        const double round_fill = std::max(0., 1 - std::abs(fill - pi / 4) / (pi / 4));
        blob.quality = aspect * round_fill * (blob.clipped ? .65 : 1);
        result.push_back(blob);
    }
    std::sort(result.begin(), result.end(), [](const Blob& a, const Blob& b) {
        return std::make_tuple(-a.quality, -a.area, a.left, a.top) <
               std::make_tuple(-b.quality, -b.area, b.left, b.top);
    });
    if (result.size() > max_candidates) result.resize(max_candidates);
    return result;
}

Observation observe(const Camera& camera, std::optional<Pose> robot, const Blob& blob,
                    std::optional<double> center_height_m) {
    const Pose pose = robot.value_or(Pose{});
    const auto lens = view(camera, pose);
    const auto ray = lens.direction({blob.u, blob.v});
    const auto camera_horizontal = world_to_body({ray[0], ray[1], 0},
                                                 pose.yaw + camera.yaw_deg * pi / 180);
    Observation result{std::atan2(camera_horizontal[0], camera_horizontal[1]), {}, {}, {}};
    if (blob.clipped || !center_height_m || !bounded(blob.u, 0, camera.width) ||
        !bounded(blob.v, 0, camera.height)) return result;
    const auto point = plane(lens, {blob.u, blob.v}, *center_height_m);
    if (!point) return result;
    double sensitivity = 0;
    for (const Point delta : {Point{-2, -2}, Point{-2, 2}, Point{2, -2}, Point{2, 2}}) {
        const auto shifted = plane(lens, {blob.u + delta[0], blob.v + delta[1]}, *center_height_m);
        if (!shifted) return result;
        sensitivity = std::max(sensitivity, std::hypot((*shifted)[0] - (*point)[0], (*shifted)[1] - (*point)[1]));
    }
    const auto relative = world_to_body({(*point)[0] - pose.x, (*point)[1] - pose.y, 0}, pose.yaw);
    result.body = Point{relative[0], relative[1]};
    if (robot) result.world = point;
    result.sensitivity_m = sensitivity;
    return result;
}
}
