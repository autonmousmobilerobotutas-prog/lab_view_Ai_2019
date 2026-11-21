#include "robot/vision.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>

using namespace robot;
using namespace robot::vision;

namespace {
void check(bool yes, const char* label) {
    if (!yes) {
        std::cerr << label << '\n';
        std::exit(1);
    }
}

Scene single() {
    Scene scene;
    scene.balls = {{0, 2, .13, Color::red}};
    return scene;
}
}

int main() {
    Scene scene = single();
    Camera camera;
    Detector detector;
    SyntheticSource source(camera, {}, scene, 7, .15);
    CameraSource& input = source;
    auto frame = input.next_frame().value();
    check(frame.provenance == Provenance::simulated && frame.sequence == 7 &&
          frame.time_s == .15 && !input.next_frame(), "simulated source provides one RGB frame");
    auto blobs = detect(frame, detector);
    check(blobs.size() == 1, "one red ball detected from RGB");
    const int centered_area = blobs[0].area;
    const auto projected = project(camera, {}, {0, 2, .13});
    check(projected && std::abs(blobs[0].u - (*projected)[0]) < 1 &&
          std::abs(blobs[0].v - (*projected)[1]) < 3, "pixel centroid accuracy");
    const auto target = observe(camera, Pose{}, blobs[0], .13);
    check(target.world && std::abs((*target.world)[1] - 2) < .10 &&
          std::abs(target.bearing_rad) < .01, "center-height plane estimate");
    check(!observe(camera, Pose{}, blobs[0], std::nullopt).world, "bearing only without height");
    const auto without_pose = observe(camera, {}, blobs[0], .13);
    check(without_pose.body && !without_pose.world, "world pose unavailable without robot pose");
    check(!observe(camera, Pose{}, Blob{camera.width / 2., 0}, .13).world,
          "ray toward the sky has no valid position");
    check(!intersect_plane(camera, {}, {camera.width / 2., 0}, 0),
          "ground-plane intersection refuses an upward ray");
    const auto ground_pixel = project(camera, {}, {0, 2, 0});
    check(ground_pixel.has_value(), "ground point in front of camera");
    const auto ground = intersect_plane(camera, {}, *ground_pixel, 0);
    check(ground && std::abs((*ground)[1] - 2) < 1e-10, "ground-plane intersection");

    const Pose rotated{3, 3, pi / 2};
    const auto left = project(camera, rotated, {1, 3, .13});
    check(left && std::abs((*left)[0] - camera.width / 2.) < 1e-10, "positive yaw turns left");
    const auto world = intersect_plane(camera, rotated, *left, .13);
    check(world && std::abs((*world)[0] - 1) < 1e-10 && std::abs((*world)[1] - 3) < 1e-10,
          "world frame round trip at positive yaw");
    const auto right = observe(camera, {}, Blob{camera.width * .65, camera.height * .55}, .13);
    check(right.bearing_rad > 0 && right.body && (*right.body)[0] > 0, "image right is body right");
    auto yaw_camera = camera;
    yaw_camera.pitch_down_deg = 0;
    yaw_camera.yaw_deg = 30;
    yaw_camera.right_m = .2;
    const auto lens = intrinsics(yaw_camera);
    const auto known = observe(yaw_camera, Pose{}, Blob{lens.cx + lens.fx / 2, lens.cy}, std::nullopt);
    check(std::abs(known.bearing_rad - std::atan(.5)) < 1e-12,
          "calibrated pixel-to-bearing with rotated camera mount");

    scene.balls = {{-.4, 2, .13, Color::red}, {.4, 2, .13, Color::red}};
    check(detect(render(camera, {}, scene), detector).size() == 2, "two red components");
    scene.balls = {{0, 2, .13, Color::blue}};
    check(detect(render(camera, {}, scene), detector).empty(), "reject incorrect hue");
    detector.color = Color::blue;
    check(detect(render(camera, {}, scene), detector).size() == 1, "blue detector");
    detector.color = Color::red;
    scene.balls = {{0, 2, .01, Color::red}};
    check(detect(render(camera, {}, scene), detector).empty(), "reject below minimum area");
    scene.balls = {{1.25, 2, .16, Color::red}};
    blobs = detect(render(camera, {}, scene), detector);
    check(blobs.size() == 1 && blobs[0].clipped &&
          !observe(camera, Pose{}, blobs[0], .16).world, "boundary detection is bearing only");
    scene.balls = {{6, 2, .13, Color::red}};
    check(detect(render(camera, {}, scene), detector).empty(), "out of frame");

    scene = single();
    scene.blocks = {{0, 1, .45, .45, .8}};
    blobs = detect(render(camera, {}, scene), detector);
    check(blobs.size() == 1 && blobs[0].area < centered_area * .8,
          "partial occlusion removes pixels but leaves a detectable blob");
    scene.blocks[0].x = -.225;
    check(detect(render(camera, {}, scene), detector).empty(), "complete occlusion");
    scene.balls.clear();
    check(detect(render(camera, {}, scene), detector).empty(), "missing ball");
    scene = single();
    scene.noise = 24;
    scene.seed = 19;
    scene.light = .65;
    camera.width = 352;
    camera.height = 192;
    frame = render(camera, {}, scene);
    check(frame.rgb.size() == 352 * 192 * 3 &&
          frame.rgb == render(camera, {}, scene).rgb, "variable resolution and seeded reproducibility");
    check(detect(frame, detector).size() == 1, "visible ball under noise and low light");
    ++scene.seed;
    check(frame.rgb != render(camera, {}, scene).rgb, "different seed changes RGB noise");

    Frame patch{80, 60, std::vector<std::uint8_t>(80 * 60 * 3), Provenance::simulated, 0, 0};
    for (int y = 15; y < 30; ++y) {
        for (int x = 20; x < 35; ++x) patch.rgb[3 * (80 * y + x)] = 230;
    }
    check(detect(patch, detector).empty(), "reject a solid rectangular red blob from pixels");

    camera.width = 0;
    try {
        render(camera, {}, scene);
        check(false, "reject zero width");
    } catch (const std::invalid_argument&) {}
    frame.rgb.pop_back();
    try {
        detect(frame, detector);
        check(false, "reject truncated RGB");
    } catch (const std::invalid_argument&) {}
}
