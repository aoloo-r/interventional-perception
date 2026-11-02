# Interventional Perception

A platform-agnostic perception method: a robot determines what a surface is — real geometry,
flat picture, video screen, or a specular barrier (planar mirror or glass pane) — by running small physical experiments
with its own active illumination, motion and contact, and writes the verified class and its
provenance into its costmap.

Any robot with a per-frame-switchable emitter (structured light or flood) or a small lateral motion
can run it. The first embodiment is a TurtleBot4 (OAK-D Pro, RPLIDAR, Create 3); a RealSense-equipped
robot is the second.

Robot Perception course project, Fall 2026 · Binghamton University · target: RSS 2027.

| | |
|---|---|
| Proposal | [`docs/proposal/`](docs/proposal/) |
| Plan & milestones | [`docs/plan.md`](docs/plan.md) |
| Instructor feedback | [`docs/feedback.md`](docs/feedback.md) |

## Layout

```
interventional_perception/   core Python package (numpy only)
  hypotheses.py              surface classes, platform-independent experiments, provenance
  platforms.py               robot profiles: capabilities + costs (turtlebot4, handheld_oakd, realsense)
  sequential_test.py         cost-aware active sequential hypothesis test
  datasets/                  loaders: 3D-Visual-Illusion, Booster, campus captures
  emitter/                   OAK-D Pro / RealSense emitter alternation + state classification
ros2/                        ROS 2 drivers + Nav2 provenance costmap layer (Phase 2)
scripts/                     capture and analysis entry points
tests/                       pytest
data/                        git-ignored: datasets, captures, bags
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
```
