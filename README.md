# Interventional Perception

A low-cost mobile robot (TurtleBot4) that determines what a surface is — real geometry, flat picture,
video screen, planar mirror or glass pane — by running small physical experiments with its own IR
emitters, motion and contact, and writes the verified class and its provenance into the Nav2 costmap.

Robot Perception course project, Fall 2026 · Binghamton University · target: RSS 2027.

| | |
|---|---|
| Proposal | [`docs/proposal/`](docs/proposal/) |
| Plan & milestones | [`docs/plan.md`](docs/plan.md) |
| Instructor feedback | [`docs/feedback.md`](docs/feedback.md) |

## Layout

```
interventional_perception/   core Python package (numpy only)
  hypotheses.py              surface classes, experiments, provenance, cost table
  sequential_test.py         cost-aware active sequential hypothesis test
  datasets/                  loaders: 3D-Visual-Illusion, Booster, campus captures
  emitter/                   OAK-D Pro / RealSense emitter alternation + state classification
ros2/                        Nav2 provenance costmap layer (Phase 2)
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
