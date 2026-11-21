# Vision Simulation

Open **Vision Simulation** in the source desktop app. Build the portable
C++17 targets with the same CMake commands as the navigation simulator.
On Windows PowerShell, point the app to the two local workers.

```powershell
$env:LABVIEW_AI_CPP_VISION = (Resolve-Path build/cpp/robot_cpp_vision.exe).Path
$env:LABVIEW_AI_CPP_SIM = (Resolve-Path build/cpp/robot_cpp_sim.exe).Path
.venv/Scripts/python.exe -m labview_ai.ui --skip-probe
```

On Linux or WSL2, use the same environment variables with the absolute native
binary paths, without `.exe`. The navigation worker is needed only when the
C++ navigation backend is selected. The camera worker works with either
navigation backend.

1. Open **Camera view** and select a detection. Its overlay includes the
   bounding box and centroid. **Preview on navigation map** places a
   read-only marker when a map position is available.
2. Open **Camera and detector** to edit resolution, mount, horizontal field
   of view, color thresholds and the optional center-height assumption.
3. Edit balls and obstructions under **Virtual scene**. **Load demo scene**
   restores two red balls and a visual obstruction. **Add demo occluder**
   adds a block that hides the demo balls from the default navigation pose.
   **Capture frame** applies changes. Returning to the camera view after a
   virtual pose change refreshes the view when the refresh option is enabled.
4. **Save setup** stores local settings. **Export scenario** and **Open
   scenario** transfer the versioned JSON. The separately exported
   observation JSON contains the exact capture settings and pose, labeled
   simulated truth and detections, the selected candidate, and a SHA-256
   digest of the packed RGB payload.

## Camera and position model

The scene uses hypothetical geometry in metres. Body +X points right,
+Y forward, and positive yaw rotates left. A forward camera points along
body +Y. Camera mount X/Y offsets follow the robot's heading. Mount yaw is
counterclockwise and positive pitch tilts down. The camera basis is right,
down and forward, so image rows grow downward. Pixel centers are at
`(column + 0.5, row + 0.5)`. With square pixels, `fx = fy =
width / (2 tan(horizontal_fov / 2))`, and the principal point is
`(width/2, height/2)`. [OpenCV pinhole model reference](https://legacy-docs.opencv.org/4.x/d9/d0c/group__calib3d.html).

Each pixel ray selects its nearest sphere or opaque box intersection and
otherwise sees the virtual ground or background. Spheres sit on the ground
and visual obstacles use axis-aligned boxes. Importing navigation obstacles
adds hypothetical 0.65 m heights. The global lighting scale and seeded
per-channel RGB noise are synthetic. The model has no lens distortion,
photometric calibration, motion blur, texture, reflection, or physical
camera evidence.

The C++ detector receives a packed RGB image. It thresholds dominant color,
finds eight-connected components and calculates area, centroid and bounding
box. Minimum area, filled fraction of the box, and short-to-long side ratio
filter unlikely shapes. A normalized ranking combines side ratio, proximity
to the expected circle fill of π/4 and a clipping penalty. It is a heuristic
score. Up to 16 candidates appear, ranked per frame without persistent object
IDs. Same-color clutter, touching objects, and partial occlusion can change
the result. Rendering ground truth supplies a separate comparison reference
and never enters the detector.

The observation derives camera-relative horizontal bearing from the centroid
ray. Positive bearing points right. If a ball's center height is known and
the ray has valid downward intersection geometry, the detector projects the
centroid onto the plane at that height and reports XY in the body and map
frames. A known sphere radius supplies this height only for a sphere resting
on level ground. The rendered image uses simulation ground truth, while
estimated map position uses simulated encoder odometry. A clipped candidate,
missing height, a ray near or above the horizon, or an invalid range returns
bearing only. The displayed metric sensitivity is the largest change under
a ±2 pixel centroid perturbation. It omits pose, size, occlusion and calibration
errors and does not represent a confidence interval. The project includes a
separate floor-plane intersection function for known ground-contact pixels.

## Local process and future camera sources

`robot_cpp_vision` accepts one ASCII `VISION1` request up to 8 KiB. Tokens
carry frame ID, simulation seconds, truth and odometry poses (X/Y/yaw),
width/height/FOV/camera mount, light/noise/seed, detector controls, assumed
height (`-1` for bearing only), ball and block counts, and typed scene
numbers. Color codes are 0 red, 1 green and 2 blue. The reply is one JSON
header line followed by exactly `width × height × 3` bytes in RGB row order.
Errors return a JSON line alone. Native resolution is limited to 80–480 px
wide and 60–360 px tall, with at most 32 scene objects. The Python client
validates frame ID, provenance and payload lengths and stops a worker that
exceeds the 3-second timeout. A new request can start a clean process after
a failure. The navigation protocol remains independent.

`CameraSource` separates timestamped, provenance-labeled frames from pixel
processing. This milestone implements the synthetic source. Prerecorded
and USB sources are interface placeholders. Future real-camera work needs a
verified camera model and supported capture stack, calibrated intrinsics and
mount pose, synchronized frame timestamps, measured target geometry, and a
labeled validation set covering lighting, range, and occlusion. The current
worker accepts no file, camera device or controller address.
