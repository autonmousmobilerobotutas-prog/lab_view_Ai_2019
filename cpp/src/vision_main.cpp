#include "robot/vision.hpp"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <iomanip>
#include <iostream>
#include <limits>
#include <locale>
#include <sstream>
#include <string>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

namespace {
using namespace robot;
using namespace robot::vision;
constexpr std::size_t max_request = 8192;

template <class... T> void read(std::istream& stream, T&... values) {
    if (!(stream >> ... >> values)) throw std::invalid_argument("Malformed vision request");
}
Color color(int code) {
    if (code < 0 || code > 2) throw std::invalid_argument("Invalid color code");
    return static_cast<Color>(code);
}

struct Request {
    Camera camera;
    Pose truth{}, estimate{};
    Scene scene;
    Detector detector;
    double time_s = 0;
    std::optional<double> height;
};

Request parse(std::istream& in) {
    Request request;
    auto& c = request.camera;
    auto& scene = request.scene;
    auto& d = request.detector;
    double assumed_height;
    int hue, n_balls, n_blocks;
    long long seed;
    read(in, request.time_s, request.truth.x, request.truth.y, request.truth.yaw,
         request.estimate.x, request.estimate.y, request.estimate.yaw,
         c.width, c.height, c.horizontal_fov_deg, c.right_m, c.forward_m,
         c.height_m, c.yaw_deg, c.pitch_down_deg, scene.light, scene.noise, seed,
         hue, d.min_area, d.min_fill, d.min_aspect, d.min_chroma, assumed_height, n_balls, n_blocks);
    if (seed < 0 || seed > std::numeric_limits<std::uint32_t>::max() ||
        n_balls < 0 || n_balls > max_objects || n_blocks < 0 || n_blocks > max_objects - n_balls ||
        !(assumed_height == -1 || (0 <= assumed_height && assumed_height <= 3))) {
        throw std::invalid_argument("Invalid seed, plane height or scene count");
    }
    const auto p = request.estimate;
    if (!(std::abs(p.x) <= 24 && std::abs(p.y) <= 24 && std::abs(p.yaw) <= 2 * pi)) {
        throw std::invalid_argument("Invalid virtual odometry pose");
    }
    scene.seed = static_cast<std::uint32_t>(seed);
    d.color = color(hue);
    if (assumed_height >= 0) request.height = assumed_height;
    for (int i = 0; i < n_balls; ++i) {
        Sphere ball{};
        int code;
        read(in, ball.x, ball.y, ball.radius, code);
        ball.color = color(code);
        scene.balls.push_back(ball);
    }
    for (int i = 0; i < n_blocks; ++i) {
        Block block{};
        read(in, block.x, block.y, block.width, block.depth, block.height);
        scene.blocks.push_back(block);
    }
    in >> std::ws;
    if (!in.eof()) throw std::invalid_argument("Unexpected request fields");
    return request;
}

void emit_point(std::ostream& out, const std::optional<Point>& xy) {
    if (xy) out << '[' << (*xy)[0] << ',' << (*xy)[1] << ']';
    else out << "null";
}

void respond(std::ostream& out, const Request& request, std::uint64_t id) {
    using Clock = std::chrono::steady_clock;
    const auto start = Clock::now();
    SyntheticSource source(request.camera, request.truth, request.scene, id, request.time_s);
    auto frame = source.next_frame().value();
    const auto detection_start = Clock::now();
    const auto blobs = detect(frame, request.detector);
    const auto end = Clock::now();
    const auto milliseconds = [](auto interval) { return std::chrono::duration<double, std::milli>(interval).count(); };
    const auto k = intrinsics(request.camera);
    std::ostringstream reply;
    reply << std::setprecision(15)
          << "{\"version\":1,\"ok\":true,\"mode\":\"SIMULATED\",\"id\":" << frame.sequence
          << ",\"time_s\":" << frame.time_s << ",\"width\":" << frame.width
          << ",\"height\":" << frame.height << ",\"rgb_bytes\":" << frame.rgb.size()
          << ",\"render_ms\":" << milliseconds(detection_start - start)
          << ",\"detection_ms\":" << milliseconds(end - detection_start)
          << ",\"intrinsics\":[" << k.fx << ',' << k.fy << ',' << k.cx << ',' << k.cy
          << "],\"status\":\"" << (blobs.empty() ? "NO_DETECTION" : "DETECTED") << "\",\"detections\":[";
    bool comma = false;
    for (const auto& b : blobs) {
        const auto observation = observe(request.camera, request.estimate, b, request.height);
        if (comma) reply << ',';
        comma = true;
        reply << "{\"pixel\":[" << b.u << ',' << b.v << "],\"box\":[" << b.left << ',' << b.top
              << ',' << b.right << ',' << b.bottom << "],\"area\":" << b.area << ",\"quality\":" << b.quality
              << ",\"clipped\":" << (b.clipped ? "true" : "false")
              << ",\"bearing_rad\":" << observation.bearing_rad << ",\"body_m\":";
        emit_point(reply, observation.body);
        reply << ",\"world_m\":";
        emit_point(reply, observation.world);
        reply << ",\"sensitivity_m\":";
        if (observation.sensitivity_m) reply << *observation.sensitivity_m;
        else reply << "null";
        reply << '}';
    }
    reply << "],\"ground_truth\":[";
    comma = false;
    for (const auto& ball : request.scene.balls) {
        if (comma) reply << ',';
        comma = true;
        reply << "{\"world_m\":[" << ball.x << ',' << ball.y << "],\"color\":" << static_cast<int>(ball.color)
              << ",\"projected_center\":";
        emit_point(reply, project(request.camera, request.truth, {ball.x, ball.y, ball.radius}));
        reply << '}';
    }
    reply << "]}\n";
    out << reply.str();
    out.write(reinterpret_cast<const char*>(frame.rgb.data()), static_cast<std::streamsize>(frame.rgb.size()));
}
}

int main() {
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) == -1) return 1;
#endif
    std::locale::global(std::locale::classic());
    long long id = 0;
    try {
        std::string request;
        for (char byte; std::cin.get(byte) && byte != '\n';) {
            if (request.size() == max_request) throw std::invalid_argument("Vision request exceeds 8 KiB");
            request.push_back(byte);
        }
        if (std::cin.fail()) throw std::invalid_argument("Vision request is missing its newline");
        std::istringstream in(request);
        std::string version;
        read(in, version, id);
        if (version != "VISION1" || id < 1 || id > 2147483647) {
            throw std::invalid_argument("Invalid vision protocol version or frame ID");
        }
        respond(std::cout, parse(in), static_cast<std::uint64_t>(id));
    } catch (const std::invalid_argument& error) {
        // Parser and core validation diagnostics are fixed strings.
        std::cout << "{\"version\":1,\"ok\":false,\"id\":" << id << ",\"error\":\""
                  << error.what() << "\"}\n";
    }
}
