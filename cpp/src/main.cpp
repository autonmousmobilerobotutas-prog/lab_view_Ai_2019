#include "robot/core.hpp"

#include <iomanip>
#include <iostream>
#include <locale>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>

namespace {
using namespace robot;
constexpr std::size_t max_line = 65536;

template <class... T> void read(std::istream& in, T&... values) {
    if (!(in >> ... >> values)) throw std::invalid_argument("Malformed request");
}
void end(std::istream& in) {
    in >> std::ws;
    if (!in.eof()) throw std::invalid_argument("Trailing request fields");
}

Config configuration(std::istream& in) {
    Config c;
    read(in, c.width, c.height, c.footprint, c.start.x, c.start.y, c.start.yaw,
         c.speed, c.max_rate, c.acceleration, c.bias_pct);
    for (auto& w : c.wheels) read(in, w.x, w.y, w.radius, w.angle, w.ticks_per_rev);
    int count;
    read(in, count);
    if (count < 0 || count > 20) throw std::invalid_argument("Invalid obstacle count");
    for (int i = 0; i < count; ++i) {
        Rectangle box{};
        read(in, box.x, box.y, box.width, box.height);
        c.obstacles.push_back(box);
    }
    end(in);
    return c;
}

std::vector<Target> targets(std::istream& in) {
    int count;
    read(in, count);
    if (count < 1 || count > 2048) throw std::invalid_argument("Invalid route count");
    std::vector<Target> result;
    result.reserve(static_cast<std::size_t>(count));
    for (int i = 0; i < count; ++i) {
        Target target{};
        int stop;
        read(in, target.point[0], target.point[1], stop);
        if (stop != 0 && stop != 1) throw std::invalid_argument("Invalid waypoint marker");
        target.waypoint = stop == 1;
        result.push_back(target);
    }
    end(in);
    return result;
}

template <class T, std::size_t N> void array(std::ostream& out, const std::array<T, N>& values) {
    out << '[';
    for (std::size_t i = 0; i < N; ++i) {
        if (i) out << ',';
        out << values[i];
    }
    out << ']';
}

std::string_view name(State state) {
    switch (state) {
    case State::ready: return "Ready";
    case State::manual: return "Manual step";
    case State::following: return "Following";
    case State::blocked: return "Route blocked";
    case State::reached: return "Waypoints reached";
    case State::collision: return "Collision stop";
    case State::timeout: return "Tracking timeout";
    case State::stopped: return "Stopped";
    case State::fault: return "Fault";
    }
    return "Fault";
}

void snapshot(std::ostream& out, const Simulator& sim) {
    const auto& s = sim.snapshot();
    out << ",\"state\":\"" << name(s.state) << "\",\"ticks\":" << s.ticks
        << ",\"arrived\":" << s.arrived << ",\"rank\":" << sim.model().rank()
        << ",\"condition\":" << sim.model().condition() << ",\"truth\":";
    array(out, Twist{s.truth.x, s.truth.y, s.truth.yaw});
    out << ",\"odometry\":";
    array(out, Twist{s.odometry.x, s.odometry.y, s.odometry.yaw});
    out << ",\"counts\":";
    array(out, s.counts);
    out << ",\"rates\":";
    array(out, s.rates);
}

// Bound storage even when input contains no newline.
bool frame(std::istream& in, std::string& request, bool& overlong) {
    request.clear();
    overlong = false;
    for (char byte; in.get(byte);) {
        if (byte == '\n') return true;
        if (request.size() < max_line) request.push_back(byte);
        else overlong = true;
    }
    return false;
}
}

int main() {
    std::locale::global(std::locale::classic());
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout << std::setprecision(17);
    std::unique_ptr<robot::Simulator> sim;
    std::string request;
    bool overlong;
    while (frame(std::cin, request, overlong)) {
        long long id = 0;
        try {
            std::istringstream input(request);
            std::string version, command;
            read(input, version, id, command);
            if (overlong || version != "V1" || id < 1 || id > 2147483647) {
                throw std::invalid_argument("Invalid protocol frame");
            }
            if (command == "HELLO") {
                end(input);
            } else if (command == "CONFIG") {
                sim = std::make_unique<robot::Simulator>(configuration(input));
            } else {
                if (!sim) throw std::invalid_argument("Configure the simulator first");
                if (command == "STEP") {
                    robot::Twist twist{};
                    read(input, twist[0], twist[1], twist[2]);
                    end(input);
                    sim->manual(twist);
                } else if (command == "ROUTE") {
                    sim->route(targets(input));
                } else if (command == "FOLLOW") {
                    end(input);
                    sim->follow();
                } else if (command == "STOP") {
                    end(input);
                    sim->stop();
                } else {
                    throw std::invalid_argument("Unknown command");
                }
            }
            std::cout << "{\"version\":1,\"id\":" << id << ",\"ok\":true,\"mode\":\"SIMULATED\"";
            if (sim) snapshot(std::cout, *sim);
            std::cout << '}' << std::endl;
        } catch (const std::invalid_argument& error) {
            if (sim) sim->stop();
            // Only static, JSON-safe diagnostics are thrown in parsing and configuration.
            std::cout << "{\"version\":1,\"id\":" << id << ",\"ok\":false,\"error\":\""
                      << error.what() << "\"}" << std::endl;
        }
    }
}
