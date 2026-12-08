"""OAK-D Pro go/no-go: per-frame strobing of the dot projector or flood LED, and station captures.

    python scripts/oakd_bench.py bench --mode pattern --frames 600     # alternation report, like emitter_bench
    python scripts/oakd_bench.py bench --mode flood --frames 600
    python scripts/oakd_bench.py station mirror --distance 2.0 --angle 0 --lighting bright

Needs depthai 2.x (tested against the 2.30 API; depthai 3 renamed the camera nodes). On a
TurtleBot4 the robot's own OAK-D node holds the camera: stop it before running this.

The OAK-D has no firmware alternation mode. A Script node on the device waits for each left-camera
start-of-frame event and flips the emitter, the same scheme as Luxonis' mono_preview_alternate_pro
example; the LM3644 strobes it to the left exposure. Which frame a command lands on is not
guaranteed, so emitter state is read from image content (interventional_perception.emitter), as
on the RealSense.

``bench`` writes data/bench/oakd_<mode>_<time>.npz in emitter_bench's format and prints its
report. ``station`` writes the same per-exposure files as capture_station.py (rectified left and
right, depth aligned to the rectified left, emitter state) under data/oakd_v0/<surface>/, so
scripts/separability.py --data data/oakd_v0 runs on them once rois.json is drawn.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from emitter_bench import report
from interventional_perception.emitter import split_on_off, strobe_response

MODES = ("pattern", "flood")
SURFACES = ("real", "picture", "screen", "mirror", "glass", "wall")
EXPOSURES_US = (8000, 1000)       # as capture_station.py: dots want a long exposure, the glint a short one
# Luxonis' example uses 500 mA for the dots (they advise staying below 765 mA for duty cycle). On the
# TurtleBot4 (camera powered from the Pi's USB) both mono cameras + dots at 500 mA drop the USB link
# (X_LINK_ERROR); 450 mA ran clean (Nov 18 robot session), so 400 leaves margin for StereoDepth.
DOT_MA, FLOOD_MA = 400, 200

TOGGLE = """
dot, flood = {dot}, {flood}
Device.setIrLaserDotProjectorBrightness(0)
Device.setIrFloodLightBrightness(0)
on = False
while True:
    node.io['event'].get()        # start of a left frame; the setting applies to the next exposure
    on = not on
    Device.setIrLaserDotProjectorBrightness(dot if on else 0)
    Device.setIrFloodLightBrightness(flood if on else 0)
"""


def _pipeline(mode: str, resolution: str, fps: int, exposure_us: int | None, iso: int, stereo: bool):
    import depthai as dai

    p = dai.Pipeline()
    res = getattr(dai.MonoCameraProperties.SensorResolution, f"THE_{resolution}")
    cams = {}
    for side, socket in (("left", dai.CameraBoardSocket.CAM_B), ("right", dai.CameraBoardSocket.CAM_C)):
        cam = p.create(dai.node.MonoCamera)
        cam.setBoardSocket(socket)
        cam.setResolution(res)
        cam.setFps(fps)
        if exposure_us is not None:
            cam.initialControl.setManualExposure(exposure_us, iso)
        cams[side] = cam

    script = p.create(dai.node.Script)
    script.setProcessor(dai.ProcessorType.LEON_CSS)
    dot, flood = (DOT_MA, 0) if mode == "pattern" else (0, FLOOD_MA)
    script.setScript(TOGGLE.format(dot=dot, flood=flood))
    script.inputs["event"].setBlocking(False)
    script.inputs["event"].setQueueSize(1)
    cams["left"].frameEvent.link(script.inputs["event"])

    def out(name, src):
        x = p.create(dai.node.XLinkOut)
        x.setStreamName(name)
        src.link(x.input)

    if not stereo:
        out("left", cams["left"].out)
        return p
    st = p.create(dai.node.StereoDepth)
    st.setDefaultProfilePreset(dai.node.StereoDepth.PresetMode.HIGH_ACCURACY)
    st.setLeftRightCheck(True)
    st.setSubpixel(True)
    st.setDepthAlign(dai.CameraBoardSocket.CAM_B)    # depth on the rectified left grid, as on the D435
    cams["left"].out.link(st.left)
    cams["right"].out.link(st.right)
    out("left", st.rectifiedLeft)
    out("right", st.rectifiedRight)
    out("depth", st.depth)
    return p


def capture(mode: str, n_frames: int, resolution: str = "400_P", fps: int = 30,
            exposure_us: int | None = None, iso: int = 400, stereo: bool = False) -> dict:
    import depthai as dai

    streams = ("left", "right", "depth") if stereo else ("left",)
    t0 = time.monotonic()
    first = None
    with dai.Device(_pipeline(mode, resolution, fps, exposure_us, iso, stereo)) as dev:
        if not dev.getIrDrivers():
            raise SystemExit(f"{dev.getDeviceName()}: no IR drivers (not a Pro model)")
        print(dev.getDeviceName(), "mxid", dev.getMxId(), "IR", dev.getIrDrivers())
        queues = {s: dev.getOutputQueue(s, maxSize=8, blocking=True) for s in streams}

        # frames of one instant share a sequence number across streams
        pending: dict[int, dict] = {}
        rows, skip = [], fps                        # let exposure settle
        while len(rows) < n_frames:
            for s, q in queues.items():
                f = q.get()
                first = first or time.monotonic()
                pending.setdefault(f.getSequenceNum(), {})[s] = f
            for seq in sorted(k for k, v in pending.items() if len(v) == len(streams)):
                group = pending.pop(seq)
                if not rows and not skip:
                    t_ready = time.monotonic()
                if skip:
                    skip -= 1
                else:
                    rows.append((seq, group))
            for seq in [k for k in pending if k < (rows[-1][0] if rows else -1)]:
                pending.pop(seq)                    # a stream dropped this one

        calib = dev.readCalibration()
        name = f"{dev.getDeviceName()} {dev.getMxId()}"

    rows = rows[:n_frames]
    left = np.stack([g["left"].getFrame() for _, g in rows])
    rec = {
        "frames": left,
        "timestamps_s": np.array([g["left"].getTimestamp().total_seconds() for _, g in rows]),
        "frame_numbers": np.array([seq for seq, _ in rows]),
        "reported_on": np.full(len(rows), -1),       # no per-frame emitter metadata on the OAK-D
        "exposure_us": np.array([g["left"].getExposureTime().total_seconds() * 1e6 for _, g in rows]).round().astype(int),
        "camera": name,
        # experiment cost on this host: opening the camera, and until the settled stream starts
        "open_s": first - t0,
        "ready_s": t_ready - t0,
    }
    if stereo:
        h, w = left.shape[1:]
        # rectification reprojects both views with the right camera's intrinsics
        k = np.array(calib.getCameraIntrinsics(dai.CameraBoardSocket.CAM_C, w, h))
        rec.update(
            left=left, right=np.stack([g["right"].getFrame() for _, g in rows]),
            depth=np.stack([g["depth"].getFrame() for _, g in rows]), depth_scale=0.001,
            fx=k[0, 0], fy=k[1, 1], ppx=k[0, 2], ppy=k[1, 2],
            baseline_m=calib.getBaselineDistance(dai.CameraBoardSocket.CAM_B, dai.CameraBoardSocket.CAM_C) / 100,
        )
        del rec["frames"]
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bench")
    b.add_argument("--mode", choices=MODES, default="pattern")
    b.add_argument("--frames", type=int, default=600)
    b.add_argument("--exposure", type=int, default=None, help="manual exposure in microseconds (default: auto)")
    b.add_argument("--label", default="oakd")
    b.add_argument("--out", type=Path, default=Path("data/bench"))
    s = sub.add_parser("station")
    s.add_argument("surface", choices=SURFACES)
    s.add_argument("--distance", type=float, required=True, help="distance to the surface, m")
    s.add_argument("--angle", type=float, default=0.0, help="angle off the surface normal, degrees")
    s.add_argument("--lighting", default="bright")
    s.add_argument("--note", default="")
    s.add_argument("--frames", type=int, default=40)
    s.add_argument("--out", type=Path, default=Path("data/oakd_v0"))
    for x in (b, s):
        x.add_argument("--resolution", choices=("400_P", "720_P", "800_P"), default="400_P")
        x.add_argument("--fps", type=int, default=30)
        x.add_argument("--iso", type=int, default=400, help="sensor gain with a manual exposure, 100-1600")
    args = ap.parse_args()

    if args.cmd == "bench":
        rec = capture(args.mode, args.frames, args.resolution, args.fps, args.exposure, args.iso)
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / f"{args.label}_{args.mode}_{time.strftime('%Y%m%d_%H%M%S')}.npz"
        np.savez_compressed(path, **rec)
        print("saved", path, f" camera open {rec['open_s']:.2f} s, settled stream after {rec['ready_s']:.2f} s")
        report(path, args.mode)
        return

    folder = args.out / args.surface
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{args.surface}_d{args.distance:.2f}_a{args.angle:+.0f}_{args.lighting}_{time.strftime('%Y%m%d_%H%M%S')}"
    for exposure in EXPOSURES_US:
        rec = capture("pattern", args.frames, args.resolution, args.fps, exposure, args.iso, stereo=True)
        split = max((split_on_off(strobe_response(rec["left"], m)) for m in MODES), key=lambda x: x.dprime)
        rec.update(emitter_on=split.on, dprime=split.dprime)
        meta = {k: getattr(args, k) for k in ("surface", "distance", "angle", "lighting", "note", "resolution", "iso")}
        meta["exposure_setting"] = exposure
        path = folder / f"{stem}_{exposure}.npz"
        np.savez_compressed(path, meta=json.dumps(meta), **rec)
        on = rec["emitter_on"]
        print(f"saved {path}  ready after {rec['ready_s']:.2f} s  on/off {int(on.sum())}/{int((~on).sum())}  dprime {split.dprime:.0f}  "
              f"exposure {int(np.median(rec['exposure_us']))} us  saturated {(rec['left'] == 255).mean():.1%}")


if __name__ == "__main__":
    main()
