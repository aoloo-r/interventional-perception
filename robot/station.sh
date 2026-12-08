#!/bin/bash
# One station, robot stationary: LiDAR scan (3 s) + bumper IR (2 s) + OAK-D strobe capture (8 ms and 1 ms).
# Usage: ./station.sh <surface> <distance_m> [angle_deg] [note]
SURF=$1; D=$2; A=${3:-0}; NOTE=${4:-}
source /opt/ros/jazzy/setup.bash; source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
cd ~/interventional-perception-oakd; export PYTHONUNBUFFERED=1
NS=/robot1; TAG=${SURF}_d${D}_a${A}_$(date +%Y%m%d_%H%M%S)
mkdir -p data/lidar data/ir
echo "battery: $(timeout -s INT 12 ros2 topic echo --once $NS/battery_state 2>/dev/null | grep -E '^percentage' | awk '{printf "%.0f%%", $2*100}')"
timeout -s INT 12 ros2 topic echo --full-length --qos-profile sensor_data $NS/scan > data/lidar/$TAG.txt 2>/dev/null
timeout -s INT 6 ros2 topic echo --full-length $NS/_do_not_use/ir_intensity > data/ir/$TAG.txt 2>/dev/null
python3 - data/lidar/$TAG.txt <<'EOF'
import sys, re, math
t = open(sys.argv[1]).read()
blocks = t.split("---")
for b in blocks:
    m = re.search(r"angle_min: (\S+).*?angle_increment: (\S+).*?ranges:\n((?:- \S+\n)+)", b, re.S)
    if m: break
else:
    print("lidar: no scan captured"); sys.exit()
amin, inc = float(m[1]), float(m[2]); r = [float(x[2:].replace(".inf", "inf").replace(".nan", "nan")) for x in m[3].splitlines()]
# RPLIDAR on TB4 is mounted rotated: report the beam with the smallest |angle - pi| and |angle| both
def near(a0):
    vals = [ri for i, ri in enumerate(r) if abs(math.remainder(amin + i*inc - a0, 2*math.pi)) < math.radians(5) and math.isfinite(ri) and ri > 0]
    vals.sort(); return f"{vals[len(vals)//2]:.3f} m ({len(vals)} beams)" if vals else "no return"
print(f"lidar: {len(blocks)-1} scans | +/-5deg about 0: {near(0)} | about pi: {near(math.pi)} | about +pi/2: {near(math.pi/2)} | about -pi/2: {near(-math.pi/2)}")
EOF
[ -n "$SKIP_OAK" ] && exit 0
ros2 service call $NS/oakd/stop_camera std_srvs/srv/Trigger >/dev/null 2>&1
ros2 service call $NS/stop_motor std_srvs/srv/Empty >/dev/null 2>&1; sleep 2
PYTHONPATH=pylib:. python3 scripts/oakd_bench.py station $SURF --distance $D --angle $A --iso 100 --note "$NOTE (Dec 4 quick run)" 2>&1 | grep -vE "^\s*$" | tail -8
ros2 service call $NS/start_motor std_srvs/srv/Empty >/dev/null 2>&1
echo "saved: data/lidar/$TAG.txt data/ir/$TAG.txt + data/oakd_v0/$SURF/"
