#include "robot/mission.hpp"

#include <iomanip>
#include <iostream>
#include <locale>
#include <memory>
#include <sstream>
#include <string>

namespace {
using namespace robot::mission;
constexpr std::size_t max_request = 8192;

template<class... T> void read(std::istream& in, T&... fields) {
    if (!(in >> ... >> fields)) throw std::invalid_argument("Malformed mission request");
}
void end(std::istream& in) {
    in >> std::ws;
    if (!in.eof()) throw std::invalid_argument("Unexpected mission request fields");
}
bool line(std::istream& in, std::string& result, bool& overlong) {
    result.clear();
    overlong = false;
    for (char ch; in.get(ch);) {
        if (ch == '\n') return true;
        if (result.size() < max_request) result.push_back(ch);
        else overlong = true;
    }
    return false;
}

robot::vision::Color color(int code) {
    if (code < 0 || code > 2) throw std::invalid_argument("Invalid mission color");
    return static_cast<robot::vision::Color>(code);
}

auto configure(std::istream& in) {
    auto setup = demo();
    auto& n = setup.navigation;
    int selected, balls, obstacles;
    double height;
    read(in, selected, n.width, n.height, n.start.x, n.start.y, n.start.yaw, setup.destination[0],
         setup.destination[1], setup.placement_tolerance, height, balls, obstacles);
    if (balls < 0 || balls > 8 || obstacles < 0 || obstacles > 20 ||
        !(height == -1 || (0 <= height && height <= 1))) throw std::invalid_argument("Invalid mission scene counts or height");
    setup.detector.color = color(selected);
    if (height < 0) setup.center_height.reset();
    else setup.center_height = height;
    setup.balls.clear();
    n.obstacles.clear();
    for (int i = 0; i < balls; ++i) {
        Ball b{};
        int hue;
        read(in, b.x, b.y, b.radius, b.mass, hue);
        b.color = color(hue);
        setup.balls.push_back(b);
    }
    for (int i = 0; i < obstacles; ++i) {
        robot::Rectangle box{};
        read(in, box.x, box.y, box.width, box.height);
        n.obstacles.push_back(box);
    }
    end(in);
    return std::make_unique<Mission>(std::move(setup));
}

bool run_command(Mission& mission, const std::string& job, std::istream& in) {
    if (job == "REPORT" || job == "STATE" || job == "FRAME" || job == "STOP") {
        end(in);
        if (job == "STOP") mission.stop();
        return true;
    }
    if (job == "RESET") {
        int discard;
        read(in, discard);
        end(in);
        if (discard != 0 && discard != 1) throw std::invalid_argument("Invalid reset confirmation flag");
        return mission.reset(discard == 1);
    }
    long long stamp;
    read(in, stamp);
    if (stamp < 0 || static_cast<std::uint64_t>(stamp) != mission.tick()) {
        throw std::invalid_argument("Stale or future mission command timestamp");
    }
    if (job == "START") {
        end(in);
        return mission.start();
    }
    int count;
    read(in, count);
    end(in);
    if (job == "STEP") {
        if (count < 1 || count > 12) throw std::invalid_argument("Step batch must have 1 to 12 ticks");
        for (int i = 0; i < count && mission.active(); ++i) mission.step();
        return true;
    }
    if (job == "INJECT" && count >= 1 && count <= 8) return mission.inject(static_cast<Fault>(count));
    throw std::invalid_argument("Unknown mission command or invalid injection");
}

void point(std::ostream& out, robot::Point xy) { out << '[' << xy[0] << ',' << xy[1] << ']'; }
void pose(std::ostream& out, robot::Pose p) { out << '[' << p.x << ',' << p.y << ',' << p.yaw << ']'; }

void base64(std::ostream& out, const std::vector<std::uint8_t>& data) {
    constexpr std::string_view alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    for (std::size_t i = 0; i < data.size(); i += 3) {
        const unsigned a = data[i], b = i + 1 < data.size() ? data[i + 1] : 0,
                       c = i + 2 < data.size() ? data[i + 2] : 0;
        out << alphabet[a >> 2] << alphabet[((a & 3) << 4) | (b >> 4)]
            << (i + 1 < data.size() ? alphabet[((b & 15) << 2) | (c >> 6)] : '=')
            << (i + 2 < data.size() ? alphabet[c & 63] : '=');
    }
}

void emit(std::ostream& out, const Mission& m, const std::string& job) {
    const auto& arm = m.manipulator();
    out << ",\"phase\":\"" << name(m.phase()) << "\",\"reason\":\"" << m.reason() << "\",\"tick\":" << m.tick()
        << ",\"active\":" << m.active() << ",\"truth\":";
    pose(out, m.navigation().truth);
    out << ",\"odometry\":";
    pose(out, m.navigation().odometry);
    out << ",\"held\":" << arm.held << ",\"lift\":" << arm.lift << ",\"jaw\":" << arm.opening
        << ",\"arm\":\"" << robot::manipulation::phase_name(arm.phase) << "\",\"stationary\":" << arm.stationary
        << ",\"placement_error\":";
    if (m.placement_error()) out << *m.placement_error();
    else out << "null";
    out << ",\"target\":";
    if (m.selected()) {
        out << "{\"tick\":" << m.selected()->tick << ",\"quality\":" << m.selected()->blob.quality << ",\"map\":";
        point(out, *m.selected()->measurement.world);
        out << '}';
    } else out << "null";
    out << ",\"route_origin\":";
    point(out, m.route_origin());
    out << ",\"route\":[";
    const char* comma = "";
    for (auto xy : m.route()) {
        out << comma;
        point(out, xy);
        comma = ",";
    }
    out << "],\"objects\":[";
    comma = "";
    for (const auto& object : m.objects()) {
        out << comma << '[' << object.id << ',' << object.position[0] << ',' << object.position[1]
            << ',' << object.position[2] << ']';
        comma = ",";
    }
    out << "],\"events\":[";
    comma = "";
    for (const auto& event : m.events()) {
        out << comma << '[' << event.tick << ",\"" << name(event.phase) << "\",\"" << event.reason << "\"]";
        comma = ",";
    }
    out << "],\"frame_id\":" << (m.frame() ? m.frame()->sequence : 0);
    if (job == "FRAME" && m.frame()) {
        const auto& f = *m.frame();
        out << ",\"image\":{\"width\":" << f.width << ",\"height\":" << f.height
            << ",\"time_s\":" << f.time_s << ",\"boxes\":[";
        comma = "";
        for (const auto& blob : m.blobs()) {
            out << comma << '[' << blob.left << ',' << blob.top << ',' << blob.right << ','
                << blob.bottom << ',' << blob.u << ',' << blob.v << ',' << blob.quality << ']';
            comma = ",";
        }
        out << "],\"rgb\":\"";
        base64(out, f.rgb);
        out << "\"}";
    }
    if (job == "REPORT") {
        out << ",\"trajectory\":[";
        comma = "";
        for (const auto& p : m.trajectory()) {
            out << comma << '[' << p.tick << ',';
            pose(out, p.pose);
            out << ',';
            pose(out, p.odometry);
            out << ',' << p.held << ']';
            comma = ",";
        }
        out << "],\"detections\":[";
        comma = "";
        for (const auto& detection : m.detection_log()) {
            out << comma << '[' << detection.sequence << ',' << detection.tick << ',';
            point(out, detection.pixel);
            out << ',';
            point(out, detection.map);
            out << ',' << detection.quality << ']';
            comma = ",";
        }
        out << ']';
    }
}
}

int main() {
    std::locale::global(std::locale::classic());
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout << std::boolalpha << std::setprecision(14);
    std::unique_ptr<Mission> mission;
    bool too_long;
    long long last = 0;
    std::string request;
    while (line(std::cin, request, too_long)) {
        long long id = 0;
        try {
            std::istringstream in(request);
            std::string version, job;
            read(in, version, id, job);
            if (too_long || version != "MISSION1" || id <= last || id > 2147483647) {
                throw std::invalid_argument("Invalid mission protocol version, request ID or frame size");
            }
            last = id;
            bool accepted = true;
            if (job == "CONFIG") {
                if (mission) throw std::invalid_argument("Configure only a new mission process");
                mission = configure(in);
            } else {
                if (!mission) throw std::invalid_argument("Configure the mission first");
                accepted = run_command(*mission, job, in);
            }
            std::cout << "{\"version\":1,\"id\":" << id << ",\"ok\":true,\"mode\":\"SIMULATED\",\"accepted\":" << accepted;
            emit(std::cout, *mission, job);
            std::cout << '}' << std::endl;
        } catch (const std::invalid_argument& error) {
            if (mission) mission->stop();
            std::cout << "{\"version\":1,\"id\":" << id << ",\"ok\":false,\"error\":\""
                      << error.what() << "\"}" << std::endl;
        }
    }
}
