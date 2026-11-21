#include "robot/manipulation.hpp"

#include <iomanip>
#include <iostream>
#include <locale>
#include <memory>
#include <sstream>
#include <string>
#include <utility>

namespace {
using robot::Pose;
using namespace robot::manipulation;
constexpr std::size_t max_frame = 8192;

template <class... T> void read(std::istream& in, T&... fields) {
    if (!(in >> ... >> fields)) throw std::invalid_argument("Malformed manipulation request");
}

void end(std::istream& in) {
    in >> std::ws;
    if (!in.eof()) throw std::invalid_argument("Unexpected request fields");
}

bool line(std::istream& in, std::string& content, bool& oversized) {
    content.clear();
    oversized = false;
    for (char byte; in.get(byte);) {
        if (byte == '\n') return true;
        if (content.size() < max_frame) content.push_back(byte);
        else oversized = true;
    }
    return false;
}

auto configuration(std::istream& in) {
    Config c;
    Pose base;
    int n_objects, n_blockers;
    read(in, base.x, base.y, base.yaw, c.lift_min, c.lift_max, c.initial_lift, c.speed,
         c.acceleration, c.open_min, c.open_max, c.jaw_speed, c.mount[0], c.mount[1], c.mount[2],
         c.approach_deg, c.lateral, c.approach, c.vertical, c.carry_clearance, c.max_mass,
         n_objects, n_blockers);
    if (n_objects < 0 || n_objects > static_cast<int>(max_objects) ||
        n_blockers < 0 || n_blockers > static_cast<int>(max_blockers)) {
        throw std::invalid_argument("Scene count exceeds manipulation limits");
    }
    for (int i = 0; i < n_objects; ++i) {
        Object object{};
        int shape;
        read(in, object.id, shape, object.diameter, object.mass, object.position[0], object.position[1]);
        if (shape != 0 && shape != 1) throw std::invalid_argument("Invalid virtual object shape");
        object.position[2] = object.diameter / 2;
        object.shape = static_cast<Shape>(shape);
        c.objects.push_back(object);
    }
    for (int i = 0; i < n_blockers; ++i) {
        robot::vision::Block block{};
        read(in, block.x, block.y, block.width, block.depth, block.height);
        c.blockers.push_back(block);
    }
    end(in);
    return std::make_unique<SimulatedManipulator>(std::move(c), base);
}

void vec(std::ostream& out, const Vec3& xyz) {
    out << '[' << xyz[0] << ',' << xyz[1] << ',' << xyz[2] << ']';
}

void status(std::ostream& out, const SimulatedManipulator& sim) {
    const auto& s = sim.state();
    out << ",\"state\":\"" << phase_name(s.phase) << "\",\"reason\":\"" << s.reason
        << "\",\"rejection\":\"" << sim.rejection() << "\",\"tick\":" << s.tick
        << ",\"lift\":" << s.lift << ",\"target\":" << s.target
        << ",\"velocity\":" << s.velocity << ",\"opening\":" << s.opening
        << ",\"jaw_target\":" << s.jaw_target << ",\"held\":" << s.held
        << ",\"stationary\":" << s.stationary << ",\"lower\":" << s.lower
        << ",\"upper\":" << s.upper << ",\"busy\":" << sim.busy() << ",\"pose\":";
    vec(out, {s.robot.x, s.robot.y, s.robot.yaw});
    out << ",\"attachment\":";
    if (s.held) vec(out, sim.attachment_offset());
    else out << "null";
    out << ",\"objects\":[";
    bool comma = false;
    for (const auto& object : sim.objects()) {
        if (comma) out << ',';
        comma = true;
        out << "{\"id\":" << object.id << ",\"position\":";
        vec(out, object.position);
        out << '}';
    }
    out << ']';
}

bool dispatch(SimulatedManipulator& sim, const std::string& job, std::istream& in) {
    if (job == "STATE" || job == "STOP") {
        end(in);
        if (job == "STOP") sim.safe_stop();
        return true;
    }
    if (job == "STEP") {
        Pose base;
        int still;
        read(in, base.x, base.y, base.yaw, still);
        end(in);
        if (still != 0 && still != 1) throw std::invalid_argument("Invalid stationary flag");
        sim.step(base, still == 1);
        return true;
    }
    double stamp;
    read(in, stamp);
    if (job == "INIT") {
        end(in);
        return sim.arm(stamp);
    }
    if (job == "INJECT") {
        int code;
        read(in, code);
        end(in);
        if (code < 1 || code > 5 || stamp < 0 || stamp > sim.monotonic_seconds() + 1e-7 ||
            sim.monotonic_seconds() - stamp > .15 + 1e-7) {
            throw std::invalid_argument("Invalid virtual fault injection or timestamp");
        }
        sim.inject(static_cast<FaultInjection>(code));
        return true;
    }
    Action action;
    double value = 0;
    int id = 0;
    if (job == "HOME") action = Action::home;
    else if (job == "OPEN") action = Action::open;
    else if (job == "CLOSE") action = Action::close;
    else if (job == "RELEASE") action = Action::release;
    else if (job == "RESET") action = Action::reset;
    else if (job == "GRASP") {
        action = Action::grasp;
        read(in, id);
    } else if (job == "MOVE" || job == "CARRY") {
        action = job == "MOVE" ? Action::move : Action::carry;
        read(in, value);
    } else {
        throw std::invalid_argument("Unknown manipulation command");
    }
    end(in);
    return sim.command(action, value, id, stamp);
}
}

int main() {
    std::locale::global(std::locale::classic());
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout << std::boolalpha << std::setprecision(17);
    std::unique_ptr<SimulatedManipulator> sim;
    std::string content;
    bool oversized;
    long long last = 0;
    while (line(std::cin, content, oversized)) {
        long long id = 0;
        try {
            std::istringstream in(content);
            std::string version, job;
            read(in, version, id, job);
            if (oversized || version != "MANIP1" || id <= last || id > 2147483647) {
                throw std::invalid_argument("Invalid protocol version, frame size or request ID");
            }
            last = id;
            bool accepted = true;
            if (job == "CONFIG") {
                if (sim) throw std::invalid_argument("Configure only an uninitialized worker");
                sim = configuration(in);
            } else {
                if (!sim) throw std::invalid_argument("Configure the worker first");
                accepted = dispatch(*sim, job, in);
            }
            std::cout << "{\"version\":1,\"id\":" << id
                      << ",\"ok\":true,\"mode\":\"SIMULATED\",\"accepted\":" << accepted;
            status(std::cout, *sim);
            std::cout << '}' << std::endl;
        } catch (const std::invalid_argument& error) {
            if (sim) sim->safe_stop();
            // Parser and core errors are fixed JSON-safe strings.
            std::cout << "{\"version\":1,\"id\":" << id << ",\"ok\":false,\"error\":\""
                      << error.what() << "\"}" << std::endl;
        }
    }
}
