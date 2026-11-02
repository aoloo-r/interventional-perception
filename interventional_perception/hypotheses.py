"""Surface hypotheses, platform-independent interventions, and provenance tags."""

from __future__ import annotations

from enum import Enum


class Surface(str, Enum):
    REAL = "real"
    PICTURE = "picture"
    SCREEN = "screen"
    # planar mirror or glass pane: a solid plane that shows a far scene and reflects the emitter at
    # twice its distance; on the D435i bench no remote experiment told the two apart
    SPECULAR = "specular"


class Experiment(str, Enum):
    """Interventions described by what they do, not by which device does them."""

    PATTERN_STROBE = "pattern_strobe"  # structured-light projector toggled on alternate frames
    FLOOD_STROBE = "flood_strobe"      # active flood illumination toggled on alternate frames
    LATERAL_MOTION = "lateral_motion"  # small base/arm/camera translation for parallax
    RANGE_SCAN = "range_scan"          # LiDAR / ToF return at the hypothesised surface
    CONTACT = "contact"                # bumper, force or touch sensing at contact range


class Provenance(str, Enum):
    MEASURED = "measured"   # direct range or emitter measurement
    VERIFIED = "verified"   # learned depth agreed with an experiment
    IMAGINED = "imagined"   # no experiment could reach it


SURFACES: list[Surface] = list(Surface)
