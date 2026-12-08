# Interventional Perception

**Verifying surfaces through the robot's own light, motion and contact.**

Author: Austine Oloo, School of Computing, Binghamton University.
CS 525 Robot Perception, Fall 2026 — final project. Target venue: RSS 2027.

A platform-agnostic perception method: a robot determines what a surface is — real geometry,
flat picture, video screen, or a specular barrier (planar mirror or glass pane) — by running small
physical experiments with its own active illumination, motion, range sensor and contact, and writes
the verified class and its provenance (measured / verified / imagined) into its costmap.

Any robot with a per-frame-switchable emitter (structured light or flood) or a small lateral motion
can run it. The first embodiment is a TurtleBot4 (OAK-D Pro, RPLIDAR, Create 3); a RealSense D435i
is the second sensor.

## Results in brief

| What | Result |
|---|---|
| Per-frame emitter strobe on a stock TurtleBot4 (OAK-D Pro) and a RealSense D435i | 0 state errors in 16,200 frames, 15 on/off pairs per second |
| Paired control, robot not moved: glass door closed vs open | LiDAR 4.40 m vs 4.44 m forward; stereo 6.87 m vs 6.50 m — passive sensing cannot tell them apart |
| Virtual-source test (glint depth ÷ surface distance) on the robot | mirror 2.11, glass door 2.21, glossy screen 1.99; no glint on the open doorway |
| Same test on 27 RealSense stations | 0 / 14 false alarms (doorways, walls, screens); 9 / 13 mirrors and glass detected (all 8 facing the camera) |
| Cost-aware experiment selection (simulation) | within 1% of the exact Bayes-optimal policy; up to 40× cheaper than random order |

Thresholds were set on development stations, so these numbers show separability, not held-out
accuracy. The Nav2 provenance costmap layer and closed-loop runs are designed but not yet implemented.

| | |
|---|---|
| Proposal | [`docs/proposal/`](docs/proposal/) |
| Plan & milestones | [`docs/plan.md`](docs/plan.md) |
| Instructor feedback | [`docs/feedback.md`](docs/feedback.md) |
| Robot capture protocol | [`OAKD.md`](OAKD.md) (TurtleBot4), [`LAPTOP.md`](LAPTOP.md) (RealSense) |

## Layout

```
interventional_perception/   core Python package (numpy only)
  hypotheses.py              surface classes, platform-independent experiments, provenance
  physics.py                 optics-derived outcome model per hypothesis and experiment
  platforms.py               robot profiles: capabilities + costs (turtlebot4, handheld_oakd, realsense)
  sequential_test.py         cost-aware active sequential hypothesis test (+ exact Bayes-optimal policy)
  datasets/                  loaders: 3D-Visual-Illusion, Booster, campus captures
  emitter/                   emitter-state classification from image content; synthetic test sequences
scripts/                     capture and analysis entry points
  oakd_bench.py              OAK-D Pro strobe bench ("bench") and station captures ("station")
  emitter_bench.py           RealSense strobe bench
  capture_station.py         RealSense station capture
  lidar_sweep.py             TurtleBot4 LiDAR-referenced depth-scale sweep
  separability.py, baselines.py, failure_analysis.py, policy_benchmark.py   analyses
robot/station.sh             one robot station over SSH: LiDAR + bumper IR + strobed OAK-D
tools/                       figure, video and slide scripts for the final report
ros2/                        ROS 2 drivers + Nav2 provenance costmap layer (planned)
tests/                       pytest (56 tests)
data/                        git-ignored: datasets, captures, bags
```

## Requirements

- Python ≥ 3.10 and numpy (core package); pytest (tests)
- Captures: `depthai` 2.x (tested 2.30, OAK-D Pro) or `pyrealsense2` (RealSense D4xx)
- Robot: TurtleBot4 Standard with ROS 2 Jazzy
- Figures and video (`tools/`): matplotlib, scipy, imageio + imageio-ffmpeg, Pillow; slides: Node.js + pptxgenjs

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q                      # 56 tests
python scripts/policy_benchmark.py       # experiment-selection policies vs the Bayes-optimal policy
```

## Running on the robot

Follow [`OAKD.md`](OAKD.md). In short, on the TurtleBot4 over SSH:

```bash
python3 scripts/oakd_bench.py bench --mode pattern --exposure 8000 --iso 100   # strobe go/no-go
./robot/station.sh glass 1.0 0 "closed glass door, head-on"                    # one station
```

Notes from the robot sessions: export `ROS_SUPER_CLIENT=True` over SSH; keep the Pi-side wheel folder
(`pylib`) off `PYTHONPATH` when calling the `ros2` CLI; run the dot projector at ≤ 450 mA (500 mA drops
the OAK-D's USB link on the Pi); pause the LiDAR motor (`stop_motor`) during strobed captures.

## Reproducing the report figures

```bash
python tools/make_media.py --root /path/to/captures    # figures, tables and the glint virtual-source ratios
python tools/make_overview.py                          # pipeline / overview figure
python tools/make_video_v2.py                          # 3-minute project video (silent, for voice-over)
```

The scripts expect the capture folders described at the top of each file; raw captures are not
included in the repository.

## Third-party software and prior work

- Luxonis DepthAI and its example `mono_preview_alternate_pro.py` (per-frame emitter alternation)
- Intel librealsense (`RS2_OPTION_EMITTER_ON_OFF`)
- ROS 2, TurtleBot4 and Nav2 (S. Macenski et al., "The Marathon 2: A Navigation System", IROS 2020)
- The selection rule follows M. Naghshvar and T. Javidi, "Active Sequential Hypothesis Testing",
  Annals of Statistics 2013, and N. Atanasov et al., "Hypothesis Testing Framework for Active Object
  Detection", ICRA 2013
- Public datasets used in the failure analysis: Booster (Zama Ramirez et al., TPAMI 2024) and
  3D-Visual-Illusion (Yao et al., NeurIPS 2025)
