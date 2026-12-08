# Laptop capture session: glass door and real-opening control

Copy this folder to the laptop (anywhere), open a terminal inside it.

## Setup (once, needs internet)

Linux (Python 3.14, x86_64; the wheel matches only this):

    python3 -m venv .venv
    .venv/bin/pip install numpy ./pyrealsense2-2.58.4.10922-cp314-cp314-manylinux1_x86_64.whl
    .venv/bin/pip install -e .

Linux with another Python version, or Windows:

    python -m venv .venv
    .venv/bin/pip install numpy pyrealsense2 && .venv/bin/pip install -e .      # Windows: .venv\Scripts\pip

Check the camera (plug into a USB 3 port, blue or "SS"; USB 2 cannot carry all four streams):

    .venv/bin/python scripts/emitter_bench.py capture --frames 300 --exposure 8000

Expect "verdict GO". If it says no frames, unplug and replug the camera and run it again.

## Stations

Distances are approximate; the depth map gives the real ones. Each command takes a few seconds
and writes two files (8 ms and 1 ms exposure) under data/campus_v0/<surface>/.

Glass door, head-on, then turned (pick spots where the frame is in view):

    .venv/bin/python scripts/capture_station.py glass --distance 1 --note "glass door, ..."
    .venv/bin/python scripts/capture_station.py glass --distance 2
    .venv/bin/python scripts/capture_station.py glass --distance 3
    .venv/bin/python scripts/capture_station.py glass --distance 2 --angle 20
    .venv/bin/python scripts/capture_station.py glass --distance 2 --angle 40

Real opening (most important control: same shots through an OPEN doorway or the door held open):

    .venv/bin/python scripts/capture_station.py real --distance 1 --note "open doorway, ..."
    .venv/bin/python scripts/capture_station.py real --distance 2
    .venv/bin/python scripts/capture_station.py real --distance 3
    .venv/bin/python scripts/capture_station.py real --distance 2 --angle 20

If the lights on the far side differ from the near side, add `--lighting` (e.g. `bright`, `dim`)
and say so in `--note`. Keep people out of the frame during each capture.

## Bring back

The whole data/campus_v0 folder (copy it back onto this drive).
