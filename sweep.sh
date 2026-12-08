#!/bin/bash
# Depth-scale sweep: reverse in steps, capture wall station at each stop. Lens distance = 0.895 m + odometry.
source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
cd ~/interventional-perception-oakd; export PYTHONPATH=pylib:.
ros2 action list >/dev/null 2>&1; ros2 topic list >/dev/null 2>&1   # warm up discovery
pose1() { timeout 20 ros2 topic echo --once /robot1/_do_not_use/odom 2>/dev/null | python3 -c "
import sys,re,math; t=sys.stdin.read()
p=re.search(r\"position:\s*x: (\S+)\s*y: (\S+)\",t); q=re.search(r\"orientation:\s*x: \S+\s*y: \S+\s*z: (\S+)\s*w: (\S+)\",t)
print(p[1],p[2],2*math.atan2(float(q[1]),float(q[2])))" 2>/dev/null; }
pose() { for i in 1 2 3; do r=$(pose1); [ -n "$r" ] && { echo "$r"; return; }; sleep 2; done; }
read X0 Y0 H0 <<< "$(pose)"; [ -n "$X0" ] || { echo "STOPPING: cannot read odometry"; exit 1; }; echo "start pose x=$X0 y=$Y0 heading=$H0 (lens 0.895 m)"
for STEP in 0.355 0.25 0.50 0.50 0.50; do
  LOG=$(timeout 90 ros2 action send_goal /robot1/_do_not_use/drive_distance irobot_create_msgs/action/DriveDistance "{distance: -$STEP, max_translation_speed: 0.05}" 2>&1); OUT=$(echo "$LOG" | grep -oE "status: [A-Z]+")
  sleep 1; read X Y H <<< "$(pose)"
  D=$(python3 -c "import math; print(f\"{0.895 - ((float(\"$X\")-$X0)*math.cos($H0)+(float(\"$Y\")-$Y0)*math.sin($H0)):.3f}\")")
  echo "--- reverse $STEP m: $OUT | lens-to-wall by odometry: $D m | heading drift $(python3 -c "import math; print(f\"{math.degrees(float(\"$H\")-$H0):+.1f}\")") deg"
  [ "$OUT" = "status: SUCCEEDED" ] || { echo "STOPPING: move did not succeed. Output:"; echo "$LOG" | tail -5; break; }
  sleep 2
  F=$(python3 scripts/oakd_bench.py station wall --distance $D --iso 100 --note "depth scale sweep; lens-to-wall $D m = 0.895 m tape-referenced + odometry" 2>&1 | grep -oE "data/oakd_v0/wall/\S+_8000.npz")
  python3 -c "
import numpy as np; d=np.load(\"$F\",allow_pickle=True)
dep=d[\"depth\"].astype(float)*float(d[\"depth_scale\"]); on=d[\"emitter_on\"].astype(bool)
h,w=dep.shape[-2:]; c=dep[on][:,h//3:2*h//3,w//3:2*w//3]; v=c[c>0]
print(f\"    SWEEP odom=$D depth={np.median(v):.4f} iqr={np.percentile(v,75)-np.percentile(v,25):.3f} valid={100*(c>0).mean():.0f}% file=$F\")"
done
