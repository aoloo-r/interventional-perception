"""Emitter go/no-go bench: capture a strobed IR sequence and report how reliably it alternates.

    python scripts/emitter_bench.py capture --frames 600        # RealSense D4xx on USB
    python scripts/emitter_bench.py report data/bench/<file>.npz

Point the camera at a matte wall 1-2 m away for the reference run, then repeat at other ranges and
lighting levels. Captures are written under data/bench/ (git-ignored).
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np

from interventional_perception.emitter import alternation_report, strobe_response

MODES = ("pattern", "flood")


def capture_realsense(
    n_frames: int, width: int, height: int, fps: int, exposure_us: int | None = None, gain: int = 16
) -> dict[str, np.ndarray]:
    import pyrealsense2 as rs

    cfg = rs.config()
    cfg.enable_stream(rs.stream.depth, width, height, rs.format.z16, fps)
    cfg.enable_stream(rs.stream.infrared, 1, width, height, rs.format.y8, fps)
    devices = rs.context().query_devices()
    if len(devices) == 0:
        raise SystemExit("no RealSense device found")
    dev = devices[0]
    sensor = dev.first_depth_sensor()
    if not sensor.supports(rs.option.emitter_on_off):
        raise SystemExit(f"{dev.get_info(rs.camera_info.name)}: no emitter on/off option")
    print(dev.get_info(rs.camera_info.name), "fw", dev.get_info(rs.camera_info.firmware_version))

    # The toggle persists on the device between runs. On a D435i (fw 5.15) a stream started with
    # it already on delivered no frames, and re-sending the value it already has is rejected, so
    # it is cleared while idle and switched on only once frames are arriving.
    if sensor.get_option(rs.option.emitter_on_off) != 0:
        sensor.set_option(rs.option.emitter_on_off, 0)
    if sensor.get_option(rs.option.emitter_enabled) != 1:
        sensor.set_option(rs.option.emitter_enabled, 1)

    cfg.enable_device(dev.get_info(rs.camera_info.serial_number))
    pipe = rs.pipeline()
    profile = pipe.start(cfg)
    try:
        pipe.wait_for_frames()
        live = profile.get_device().first_depth_sensor()
        # Exposure is always set explicitly so that a run does not inherit the previous one's,
        # and before the toggle: with the toggle on, the D435i refused an exposure change.
        live.set_option(rs.option.enable_auto_exposure, 1 if exposure_us is None else 0)
        if exposure_us is not None:
            live.set_option(rs.option.exposure, exposure_us)
            live.set_option(rs.option.gain, gain)
        live.set_option(rs.option.emitter_on_off, 1)

        for _ in range(fps):  # let exposure settle
            pipe.wait_for_frames()

        laser_mode = rs.frame_metadata_value.frame_laser_power_mode
        actual_exposure = rs.frame_metadata_value.actual_exposure
        frames, stamps, numbers, reported, exposures = [], [], [], [], []
        for _ in range(n_frames):
            ir = pipe.wait_for_frames().get_infrared_frame(1)
            frames.append(np.asanyarray(ir.get_data()).copy())
            stamps.append(ir.get_timestamp() / 1000.0)
            numbers.append(ir.get_frame_number())
            reported.append(ir.get_frame_metadata(laser_mode) if ir.supports_frame_metadata(laser_mode) else -1)
            exposures.append(ir.get_frame_metadata(actual_exposure) if ir.supports_frame_metadata(actual_exposure) else -1)
    finally:
        pipe.stop()
    return {
        "frames": np.stack(frames),
        "timestamps_s": np.array(stamps),
        "frame_numbers": np.array(numbers),
        "reported_on": np.array(reported),
        "exposure_us": np.array(exposures),
    }


def report(path: Path, mode: str) -> None:
    rec = np.load(path)
    values = strobe_response(rec["frames"], mode)
    reported = rec["reported_on"] if "reported_on" in rec and (rec["reported_on"] >= 0).all() else None
    r = alternation_report(values, rec["timestamps_s"], reported)
    print(f"{path.name}  [{mode}]")
    print(f"  saturated_pixels   {(rec['frames'] == 255).mean():.1%}")
    if "exposure_us" in rec:
        print(f"  exposure_us        {rec['exposure_us'].min()}-{rec['exposure_us'].max()}")
    for name in r.__dataclass_fields__:
        value = getattr(r, name)
        print(f"  {name:18s} {value:.4g}" if isinstance(value, float) else f"  {name:18s} {value}")
    print("  verdict            ", "GO" if r.passes() else "NO-GO")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    cap = sub.add_parser("capture")
    cap.add_argument("--frames", type=int, default=600)
    cap.add_argument("--width", type=int, default=848)
    cap.add_argument("--height", type=int, default=480)
    cap.add_argument("--fps", type=int, default=30)
    cap.add_argument("--exposure", type=int, default=None, help="manual exposure in microseconds (default: auto)")
    cap.add_argument("--gain", type=int, default=16)
    cap.add_argument("--label", default="realsense")
    cap.add_argument("--out", type=Path, default=Path("data/bench"))
    rep = sub.add_parser("report")
    rep.add_argument("path", type=Path)
    rep.add_argument("--mode", choices=MODES, default="pattern")
    args = ap.parse_args()

    if args.cmd == "capture":
        rec = capture_realsense(args.frames, args.width, args.height, args.fps, args.exposure, args.gain)
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / f"{args.label}_{time.strftime('%Y%m%d_%H%M%S')}.npz"
        np.savez_compressed(path, **rec)
        print("saved", path)
        report(path, "pattern")
    else:
        report(args.path, args.mode)


if __name__ == "__main__":
    main()
