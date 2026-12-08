# Robot session: OAK-D strobe go/no-go, plus the measurements the reviewers asked for

Everything runs on the robot's Raspberry Pi over SSH. Nothing is unplugged.

Two parts, in this order, because part A needs the robot's ROS software running and part B
needs it stopped (only one program can hold the camera):

- **A. With ROS running (about 30 min):** LiDAR on glass and mirrors, Create 3 IR proximity,
  timing of a sidestep and an approach.
- **B. ROS stopped (about 30 min):** OAK-D strobe go/no-go, then stations.

If time is short, do **B1 and B2 first**: the strobe go/no-go decides the robot plan, and everything else
is secondary.

| Reviewer question | Answered by |
|---|---|
| Can the OAK-D strobe per frame at all? (risk 1 in the plan) | B1 |
| Q2: screen vs picture if the IR cameras filter out a screen's light | B2, the screen on/off pair |
| Q3: concrete mirror test, robust to tilt | B2, mirror at 0, 20, 40 degrees (glint at twice the distance) |
| Q5: real action costs, incl. start-up and switching | B1/B2 print camera start-up time; A3 times the motions |
| Q6: is the sidestep safe near an obstacle? | A3: footprint and duration of a sidestep on a robot that cannot drive sideways |
| Q7: ambient IR and auto-exposure | B1 runs auto vs fixed exposure; B3 near a sunny window |
| Q8: LiDAR on glass and mirrors vs incidence angle | A1 |
| Contact safety / gentler "near-contact" | A2: does the bumper's IR proximity see glass and mirrors? |

Write down, for every step: where (room, which glass door, which mirror), distance, angle, and
the lighting. Photos on your phone of each setup help a lot.

## Setup on the Pi, once, no internet needed (Ubuntu 24.04, Python 3.12)

Copy this folder to the Pi (USB stick, or `scp -r` from a laptop), then inside it:

    python3 -m venv .venv
    .venv/bin/pip install --no-index wheels-pi/*.whl
    .venv/bin/pip install --no-index --no-build-isolation -e .

If the last line complains, skip it and prefix every python command below with `PYTHONPATH=.`
Make the output folders: `mkdir -p data/lidar data/ir data/timing`

Find the topic names (they may carry a namespace, e.g. `/robot1/scan`; use whatever it lists):

    ros2 topic list | grep -E "scan|ir_intensity|hazard"
    ros2 action list | grep -E "drive_distance|rotate_angle|undock"

If the robot is on its dock: `ros2 action send_goal /undock irobot_create_msgs/action/Undock "{}"`

---

## A. With the robot software running

### A1. LiDAR on glass and mirrors (reviewer Q8), about 10 min

Robot facing the surface, about 1 m away. Each command records 3 seconds of scans:

    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/glass_d1_a0.txt
    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/glass_d1_a20.txt    # robot turned ~20 deg
    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/glass_d1_a40.txt
    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/mirror_d1_a0.txt
    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/mirror_d1_a20.txt
    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/mirror_d1_a40.txt
    timeout 3 ros2 topic echo --qos-profile sensor_data /scan > data/lidar/wall_d1_a0.txt       # control

The LiDAR sits on top of the robot: the mirror must be tall or low enough that the laser plane
hits it. Note the height of the laser plane and of the mirror. If a file is empty, run
`ros2 topic echo /scan --once` to check the topic name.

### A2. Bumper IR proximity on glass and mirrors (gentle alternative to contact), about 10 min

The Create 3 has IR proximity sensors behind its front bumper. Put the robot facing the surface,
by hand, at 20, 10 and 5 cm (bumper to surface), and at each:

    timeout 2 ros2 topic echo /ir_intensity > data/ir/glass_20cm.txt
    timeout 2 ros2 topic echo /ir_intensity > data/ir/glass_10cm.txt
    timeout 2 ros2 topic echo /ir_intensity > data/ir/glass_5cm.txt

Repeat for `mirror_*` and `wall_*` (control), and one far reading `nothing_100cm.txt`. If glass
reads like nothing at 5 cm, the proximity sensors cannot replace contact for glass; that is a
result too.

### A3. Timing the motions (reviewer Q5, Q6), about 10 min

Open floor, nothing within 0.5 m. The TurtleBot cannot move sideways, so a "sidestep" is turn 90 deg,
drive 15 cm, turn back. Time each piece:

    time ros2 action send_goal /drive_distance irobot_create_msgs/action/DriveDistance "{distance: 0.0, max_translation_speed: 0.15}"
    time ros2 action send_goal /rotate_angle irobot_create_msgs/action/RotateAngle "{angle: 1.5708, max_rotation_speed: 1.0}"
    time ros2 action send_goal /drive_distance irobot_create_msgs/action/DriveDistance "{distance: 0.15, max_translation_speed: 0.15}"
    time ros2 action send_goal /rotate_angle irobot_create_msgs/action/RotateAngle "{angle: -1.5708, max_rotation_speed: 1.0}"

The first line moves nothing: its time is the command overhead, to subtract from the others.
Do the whole sequence three times. Copy the `real` lines into `data/timing/sidestep.txt`.

Approach to contact, against a **wall or a cardboard box only, never glass or a mirror**,
starting 0.5 m away, slow:

    time ros2 action send_goal /drive_distance irobot_create_msgs/action/DriveDistance "{distance: 0.6, max_translation_speed: 0.05}"

Stand by and lift the robot if it does not stop on the bump. Note whether it stopped on contact,
and the time, in `data/timing/contact.txt`.

---

## B. Robot software stopped

    systemctl list-units | grep -i turtle      # the service name; usually turtlebot4
    sudo systemctl stop turtlebot4

Afterwards: `sudo systemctl start turtlebot4`, or reboot the robot.

### B1. Strobe go/no-go, about 10 min

Robot facing a plain matte wall about 1.5 m away. Keep people and the robot's own parts out of view.

    .venv/bin/python scripts/oakd_bench.py bench --mode pattern
    .venv/bin/python scripts/oakd_bench.py bench --mode pattern --exposure 8000
    .venv/bin/python scripts/oakd_bench.py bench --mode flood
    .venv/bin/python scripts/oakd_bench.py bench --mode flood --exposure 8000

Each takes about 25 s and ends with a report:

| line | GO looks like | means |
|---|---|---|
| `verdict` | GO | the two states separate and alternate |
| `dprime` | 5 or more | on and off frames are clearly different |
| `emitter_slips` | 0 (a few in 600 is tolerable) | frames where the emitter did not flip |
| `dropped_frames` | 0 or small | the Pi or USB too slow; drops are not counted as slips |
| `pair_rate_hz` | about 15 | on/off pairs per second |

The `saved` line also prints how long the camera took to open and settle: that is the start-up
cost of a strobe experiment on this robot.

If it fails, run it once more. Then note which mode failed and how (low `dprime` = the light
barely changes the image; many slips = the toggle misses frames). Errors mentioning
`setIrLaserDotProjectorBrightness` mean the firmware rejected the call: copy the whole error.
Many `dropped_frames` point at the Pi, not the camera; only then is a laptop test worth it.

### B2. Stations (only if pattern mode is GO), about 20 min

Two files per command (8 ms and 1 ms exposure) under data/oakd_v0/<surface>/. Distances are
approximate; the depth map gives the real ones. Keep the frame of the mirror or door in view.

    .venv/bin/python scripts/oakd_bench.py station wall   --distance 1 --note "flat wall, depth scale check"
    .venv/bin/python scripts/oakd_bench.py station wall   --distance 2
    .venv/bin/python scripts/oakd_bench.py station mirror --distance 1 --note "head-on"
    .venv/bin/python scripts/oakd_bench.py station mirror --distance 2
    .venv/bin/python scripts/oakd_bench.py station mirror --distance 2 --angle 20
    .venv/bin/python scripts/oakd_bench.py station mirror --distance 2 --angle 40
    .venv/bin/python scripts/oakd_bench.py station glass  --distance 2 --note "glass door head-on"
    .venv/bin/python scripts/oakd_bench.py station real   --distance 2 --note "same doorway, door open"
    .venv/bin/python scripts/oakd_bench.py station screen --distance 1 --note "monitor, bright video"
    .venv/bin/python scripts/oakd_bench.py station screen --distance 1 --note "same monitor, switched off"
    .venv/bin/python scripts/oakd_bench.py station picture --distance 1 --note "printed photo, if you have one"

Each prints `on/off` counts (about 20/20) and `dprime`.
The screen on/off pair tells us whether the OAK-D's mono cameras see a screen's light at all.
The RealSense does (no infrared filter), and the screen cue relies on that.

These are development data for the OAK-D: its thresholds are not set yet, so this is not the
held-out test.

### B3. If there is time: ambient light (reviewer Q7)

Repeat `bench --mode pattern --exposure 8000` with the robot facing a wall in direct sunlight, or
next to a window, and once in the dimmest room you can find. Add `--label oakd_sun` / `--label oakd_dim`.

---

## Bring back

The whole `data/` folder (copy it onto this drive), your notes and photos, and anything odd
(flicker, the camera resetting, the robot software restarting by itself).
Then restart the robot software (`sudo systemctl start turtlebot4`) and dock the robot.

Return the robot and the WiFi router on Thursday.
