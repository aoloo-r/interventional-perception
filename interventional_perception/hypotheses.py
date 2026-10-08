"""Surface hypotheses and the interventions that can discriminate them."""

from __future__ import annotations

from enum import Enum


class Surface(str, Enum):
    REAL = "real"
    PICTURE = "picture"
    SCREEN = "screen"
    MIRROR = "mirror"
    GLASS = "glass"


class Experiment(str, Enum):
    DOT_STROBE = "dot_strobe"      # OAK-D Pro laser dot projector, alternate frames
    FLOOD_STROBE = "flood_strobe"  # OAK-D Pro IR flood LED, alternate frames
    SIDESTEP = "sidestep"          # 10-20 cm lateral motion for parallax
    LIDAR = "lidar"                # RPLIDAR range/intensity at the hypothesised surface
    BUMP = "bump"                  # Create 3 bumper IR at contact range


class Provenance(str, Enum):
    MEASURED = "measured"   # direct LiDAR or emitter range
    VERIFIED = "verified"   # learned depth agreed with an experiment
    IMAGINED = "imagined"   # no experiment could reach it


SURFACES: list[Surface] = list(Surface)

# Placeholder costs (seconds of robot time). Replace with measured timings in Phase 2.
DEFAULT_COSTS: dict[Experiment, float] = {
    Experiment.DOT_STROBE: 0.07,    # ~2 frames at 30 FPS
    Experiment.FLOOD_STROBE: 0.07,
    Experiment.LIDAR: 0.15,
    Experiment.SIDESTEP: 4.0,
    Experiment.BUMP: 15.0,
}
