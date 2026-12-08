"""Closed-loop depth-scale sweep on the TurtleBot4: LiDAR is the ground truth for camera-to-wall distance.

    source /opt/ros/jazzy/setup.bash; source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
    python3 scripts/lidar_sweep.py --targets 1.25 1.5 2.0 2.5 3.0

Runs with the turtlebot4 service UP (the OAK-D node is released with oakd/stop_camera, and restarted at
the end; the LiDAR motor is paused during each capture, see capture()). At each target it fits a line to the wall in the LiDAR scan, squares the robot to it, reverses
with drive_distance until the camera is within --tol of the target, then runs oakd_bench.py station wall
with the LiDAR distance as --distance. Non-interactive shells must export ROS_SUPER_CLIENT=True, or the
discovery-server client sees no topics.

Geometry from the robot's TF (Nov 18): rplidar_link at x=-0.040 in base_link, yawed +90 deg;
oakd_left_camera_frame at x=-0.060, y=+0.0375. Distance reported = along the robot's x axis
(the camera's optical axis) from the left camera frame to the wall at the camera's y.
"""

from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import rclpy
from irobot_create_msgs.action import DriveDistance, RotateAngle
from irobot_create_msgs.msg import HazardDetectionVector
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import BatteryState, LaserScan
from std_srvs.srv import Trigger

NS = "/robot1"
LIDAR_X, LIDAR_YAW = -0.040, math.pi / 2
CAM_X, CAM_Y = -0.060, 0.0375
ROBOT_REAR = 0.20          # base_link to the back of the bumper, with margin
ROOT = Path(__file__).resolve().parent.parent


class Sweep(Node):
    def __init__(self):
        super().__init__("lidar_sweep")
        self.scans: list[LaserScan] = []
        self.battery = None
        self.hazards: list[str] = []
        self.create_subscription(LaserScan, f"{NS}/scan", self._scan, qos_profile_sensor_data)
        self.create_subscription(BatteryState, f"{NS}/battery_state", lambda m: setattr(self, "battery", m.percentage),
                                 qos_profile_sensor_data)
        self.create_subscription(HazardDetectionVector, f"{NS}/hazard_detection", self._hazard, qos_profile_sensor_data)
        self.drive = ActionClient(self, DriveDistance, f"{NS}/drive_distance")
        self.rotate = ActionClient(self, RotateAngle, f"{NS}/rotate_angle")
        self.flip = 1.0                 # set to -1 if the scan turns out mirrored

    def _scan(self, m):
        self.scans = (self.scans + [m])[-10:]

    def _hazard(self, m):
        for d in m.detections:
            if d.type not in (0, 5):        # BACKUP_LIMIT (off for the sweep), OBJECT_PROXIMITY (the wall itself)
                self.hazards.append(f"type{d.type}:{d.header.frame_id}")

    def spin_for(self, s):
        end = time.time() + s
        while time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.05)

    def fresh_scans(self, n=5, timeout=10):
        self.scans = []
        end = time.time() + timeout
        while len(self.scans) < n and time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.2)
        if len(self.scans) < n:
            raise RuntimeError("no LiDAR scans")
        return self.scans

    def points(self, lo_deg, hi_deg):
        """Scan points (base_link x, y) with robot-frame bearing in [lo, hi] degrees."""
        pts = []
        for m in self.fresh_scans():
            for i, r in enumerate(m.ranges):
                if not (math.isfinite(r) and m.range_min < r < m.range_max):
                    continue
                a = self.flip * (m.angle_min + i * m.angle_increment) + LIDAR_YAW
                a = math.atan2(math.sin(a), math.cos(a))
                if math.radians(lo_deg) <= a <= math.radians(hi_deg):
                    pts.append((LIDAR_X + r * math.cos(a), r * math.sin(a)))
        return pts

    def wall(self, half_deg=None):
        """Fit x = a + b*y to the wall ahead (robust: two passes, drop >2 cm residuals).
        Returns (camera distance along x, tilt deg [rotate by this to square], rms m, n points)."""
        if half_deg is None:
            # keep the patch ~0.5 m wide whatever the distance
            d0 = self.front_range()
            half_deg = max(5.0, min(25.0, math.degrees(math.atan(0.3 / max(d0, 0.3)))))
        pts = self.points(-half_deg, half_deg)
        keep = pts
        for _ in range(3):
            n = len(keep)
            if n < 10:
                raise RuntimeError(f"too few wall points ({n})")
            my = sum(p[1] for p in keep) / n
            mx = sum(p[0] for p in keep) / n
            syy = sum((p[1] - my) ** 2 for p in keep)
            b = sum((p[1] - my) * (p[0] - mx) for p in keep) / syy
            a = mx - b * my
            res = [p[0] - (a + b * p[1]) for p in pts]
            keep = [p for p, e in zip(pts, res) if abs(e) < 0.02]
        rms = math.sqrt(sum((p[0] - (a + b * p[1])) ** 2 for p in keep) / len(keep))
        return a + b * CAM_Y - CAM_X, -math.degrees(math.atan(b)), rms, len(keep)

    def front_range(self):
        pts = self.points(-3, 3)
        xs = sorted(p[0] for p in pts)
        return xs[len(xs) // 2] - LIDAR_X

    def rear_clearance(self):
        """Smallest distance behind base_link within a 0.45 m wide corridor."""
        pts = [p for p in self.points(-180, 180) if p[0] < 0 and abs(p[1]) < 0.225]
        return min((-p[0] for p in pts), default=float("inf"))

    def _goal(self, client, goal, timeout):
        if not client.wait_for_server(timeout_sec=10):
            raise RuntimeError(f"action server {client._action_name} not available")
        fut = client.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, fut, timeout_sec=10)
        handle = fut.result()
        if handle is None or not handle.accepted:
            raise RuntimeError("goal rejected")
        res = handle.get_result_async()
        rclpy.spin_until_future_complete(self, res, timeout_sec=timeout)
        if not res.done():
            handle.cancel_goal_async()
            self.spin_for(1)
            raise RuntimeError("action timed out")
        return res.result().status

    def move(self, dist, speed=0.08):
        g = DriveDistance.Goal(distance=float(dist), max_translation_speed=float(speed))
        return self._goal(self.drive, g, abs(dist) / speed + 15)

    def turn(self, deg):
        g = RotateAngle.Goal(angle=math.radians(deg), max_rotation_speed=0.3)
        return self._goal(self.rotate, g, 30)


def sh(*cmd, **kw):
    print("$", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--targets", type=float, nargs="+", default=[1.25, 1.5, 2.0, 2.5, 3.0],
                    help="camera-to-wall distances, m, increasing (the robot only reverses)")
    ap.add_argument("--here", action="store_true", help="also capture at the starting position")
    ap.add_argument("--tol", type=float, default=0.015)
    ap.add_argument("--max-reverse", type=float, default=2.2)
    ap.add_argument("--min-battery", type=float, default=0.12)
    ap.add_argument("--dry-run", action="store_true", help="measure only: no motion, no capture")
    args = ap.parse_args()

    rclpy.init()
    n = Sweep()
    d, tilt, rms, k = n.wall()
    print(f"START camera-to-wall {d:.3f} m  tilt {tilt:+.1f} deg  fit rms {rms * 1000:.1f} mm ({k} pts)  "
          f"rear clearance {n.rear_clearance():.2f} m", flush=True)
    if args.dry_run:
        return

    env = dict(os.environ, PYTHONPATH=f"{ROOT / 'pylib'}:{ROOT}")
    sh("ros2", "service", "call", f"{NS}/oakd/stop_camera", "std_srvs/srv/Trigger")
    time.sleep(3)
    reversed_total = 0.0
    results = []

    def square():
        for _ in range(3):
            d, tilt, rms, k = n.wall()
            if abs(tilt) < 1.0:
                return
            print(f"  squaring: turn {tilt:+.1f} deg", flush=True)
            n.turn(tilt)
            n.spin_for(1)
            _, after, _, _ = n.wall()
            if abs(after) > abs(tilt):          # scan mirrored: undo and flip the convention
                print("  tilt grew: scan is mirrored, flipping", flush=True)
                n.flip = -n.flip
                n.turn(-tilt)
                n.spin_for(1)

    def capture(d_before):
        # the spinning RPLIDAR + stereo + dots exceed the Pi's USB budget (X_LINK_ERROR): pause it to capture
        sh("ros2", "service", "call", f"{NS}/stop_motor", "std_srvs/srv/Empty", stdout=subprocess.DEVNULL)
        time.sleep(2)
        try:
            sh("python3", str(ROOT / "scripts" / "oakd_bench.py"), "station", "wall",
               "--distance", f"{d_before:.3f}", "--iso", "100", "--note", f"lidar sweep; camera-to-wall {d_before:.4f} m",
               cwd=ROOT, env=env)
        finally:
            sh("ros2", "service", "call", f"{NS}/start_motor", "std_srvs/srv/Empty", stdout=subprocess.DEVNULL)
            time.sleep(4)
        d_after, tilt, rms, k = n.wall()
        results.append((d_before, d_after, tilt))
        print(f"SWEEP lidar_before={d_before:.4f} lidar_after={d_after:.4f} tilt={tilt:+.1f} rms_mm={rms * 1000:.1f} "
              f"battery={n.battery}", flush=True)

    try:
        n.spin_for(2)
        if args.here:
            square()
            capture(n.wall()[0])
        for target in args.targets:
            if n.battery is not None and n.battery < args.min_battery:
                print(f"STOP: battery {n.battery:.0%}", flush=True)
                break
            square()
            for attempt in range(4):
                d, tilt, _, _ = n.wall()
                err = target - d
                if abs(err) <= args.tol:
                    break
                if err < 0:
                    print(f"  overshoot {-err:.3f} m: creeping forward", flush=True)
                step = err
                clear = n.rear_clearance() - ROBOT_REAR
                if step > 0 and (step > clear - 0.25 or reversed_total + step > args.max_reverse):
                    raise RuntimeError(f"unsafe: reverse {step:.2f} m, clearance {clear:.2f} m, "
                                       f"total {reversed_total:.2f}/{args.max_reverse}")
                print(f"  at {d:.3f} m, target {target:.2f}: drive {-step:+.3f} m", flush=True)
                status = n.move(-step)
                reversed_total += step
                n.spin_for(1.5)
                if n.hazards:
                    print("  hazards:", sorted(set(n.hazards)), flush=True)
                    n.hazards.clear()
                if status != 4:     # GoalStatus.STATUS_SUCCEEDED
                    print(f"  drive status {status}", flush=True)
            square()
            capture(n.wall()[0])
    finally:
        print("\nRESULTS (camera-to-wall from LiDAR, before / after capture):")
        for b, a, t in results:
            print(f"  {b:.4f}  {a:.4f}  tilt {t:+.1f}")
        subprocess.run(["ros2", "service", "call", f"{NS}/oakd/start_camera", "std_srvs/srv/Trigger"])
        n.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
