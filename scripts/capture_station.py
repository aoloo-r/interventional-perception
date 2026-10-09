"""Dataset capture for one station: strobed stereo IR, depth and colour from a RealSense D4xx.

    python scripts/capture_station.py mirror --distance 2.0 --angle 0 --lighting bright

Writes one file per exposure under data/campus_v0/<surface>/ (git-ignored). Two exposures are
taken because the projected dots need a long one and the emitter's own reflection a short one.

With --approach SECONDS the camera is rolled slowly toward the surface while recording, once per
exposure (the script waits for Enter before each pass); distance then comes from the depth of the
opaque surround, frame by frame, so --distance is only the starting distance.
Surfaces: real, picture, screen, mirror, glass, wall (plain-wall control).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from interventional_perception.emitter import split_on_off, strobe_response

SURFACES = ("real", "picture", "screen", "mirror", "glass", "wall")
EXPOSURES_US = (8000, 1000)   # None = auto; auto clipped 63% of a white surface at 1 m and biased depth by 20%


def capture(exposure_us: int | None, n_frames: int, width: int, height: int, fps: int, color_stride: int = 1) -> dict:
    import pyrealsense2 as rs

    devices = rs.context().query_devices()
    if len(devices) == 0:
        raise SystemExit("no RealSense device found")
    dev = devices[0]
    sensor = dev.first_depth_sensor()
    # see scripts/emitter_bench.py for why the toggle is cleared while idle and exposure set first
    if sensor.get_option(rs.option.emitter_on_off) != 0:
        sensor.set_option(rs.option.emitter_on_off, 0)

    cfg = rs.config()
    cfg.enable_device(dev.get_info(rs.camera_info.serial_number))
    cfg.enable_stream(rs.stream.depth, width, height, rs.format.z16, fps)
    cfg.enable_stream(rs.stream.infrared, 1, width, height, rs.format.y8, fps)
    cfg.enable_stream(rs.stream.infrared, 2, width, height, rs.format.y8, fps)
    cfg.enable_stream(rs.stream.color, width, height, rs.format.rgb8, fps)
    pipe = rs.pipeline()
    profile = pipe.start(cfg)
    try:
        pipe.wait_for_frames()
        live = profile.get_device().first_depth_sensor()
        live.set_option(rs.option.enable_auto_exposure, 1 if exposure_us is None else 0)
        if exposure_us is not None:
            live.set_option(rs.option.exposure, exposure_us)
            live.set_option(rs.option.gain, 16)
        live.set_option(rs.option.emitter_on_off, 1)
        for _ in range(fps):
            pipe.wait_for_frames()

        ir = profile.get_stream(rs.stream.infrared, 1).as_video_stream_profile()
        k = ir.get_intrinsics()
        baseline = abs(ir.get_extrinsics_to(profile.get_stream(rs.stream.infrared, 2)).translation[0])
        actual = rs.frame_metadata_value.actual_exposure
        left, right, depth, color, stamps, exposures = [], [], [], [], [], []
        for i in range(n_frames):
            f = pipe.wait_for_frames()
            l = f.get_infrared_frame(1)
            left.append(np.asanyarray(l.get_data()).copy())
            right.append(np.asanyarray(f.get_infrared_frame(2).get_data()).copy())
            depth.append(np.asanyarray(f.get_depth_frame().get_data()).copy())
            if i % color_stride == 0:
                color.append(np.asanyarray(f.get_color_frame().get_data()).copy())
            stamps.append(l.get_timestamp() / 1000.0)
            exposures.append(l.get_frame_metadata(actual) if l.supports_frame_metadata(actual) else -1)
    finally:
        pipe.stop()

    left = np.stack(left)
    # far, dim scenes at the short exposure show too few dots for the pattern response, but the
    # mean still steps; keep whichever separates the two states better
    split = max((split_on_off(strobe_response(left, mode)) for mode in ("pattern", "flood")), key=lambda s: s.dprime)
    return {
        "left": left, "right": np.stack(right), "depth": np.stack(depth), "color": np.stack(color),
        "color_stride": color_stride, "emitter_on": split.on, "timestamps_s": np.array(stamps), "exposure_us": np.array(exposures),
        "fx": k.fx, "fy": k.fy, "ppx": k.ppx, "ppy": k.ppy, "baseline_m": baseline,
        "depth_scale": live.get_depth_scale(), "dprime": split.dprime,
        "camera": f"{dev.get_info(rs.camera_info.name)} fw {dev.get_info(rs.camera_info.firmware_version)}",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("surface", choices=SURFACES)
    ap.add_argument("--distance", type=float, required=True, help="tape-measured distance to the surface, m")
    ap.add_argument("--angle", type=float, default=0.0, help="angle off the surface normal, degrees")
    ap.add_argument("--lighting", default="bright", help="e.g. bright, dim")
    ap.add_argument("--note", default="")
    ap.add_argument("--frames", type=int, default=40)
    ap.add_argument("--approach", type=float, default=0.0, metavar="SECONDS",
                    help="record this long per exposure while the camera is rolled toward the surface")
    ap.add_argument("--out", type=Path, default=Path("data/campus_v0"))
    args = ap.parse_args()

    folder = args.out / args.surface
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{args.surface}_d{args.distance:.2f}_a{args.angle:+.0f}_{args.lighting}_{time.strftime('%Y%m%d_%H%M%S')}"
    moving = args.approach > 0
    stem += "_approach" if moving else ""
    for exposure in EXPOSURES_US:
        if moving:
            input(f"back at the start for the {'auto' if exposure is None else exposure} us exposure pass? press Enter, then roll in ")
        n = int(args.approach * 30) if moving else args.frames
        rec = capture(exposure, n, 848, 480, 30, color_stride=6 if moving else 1)
        meta = {k: getattr(args, k) for k in ("surface", "distance", "angle", "lighting", "note", "approach")}
        meta["exposure_setting"] = "auto" if exposure is None else exposure
        path = folder / f"{stem}_{meta['exposure_setting']}.npz"
        np.savez_compressed(path, meta=json.dumps(meta), **rec)
        on = rec["emitter_on"]
        print(f"saved {path}  on/off {int(on.sum())}/{int((~on).sum())}  dprime {rec['dprime']:.0f}  "
              f"exposure {int(np.median(rec['exposure_us']))} us  saturated {(rec['left'] == 255).mean():.1%}")


if __name__ == "__main__":
    main()
