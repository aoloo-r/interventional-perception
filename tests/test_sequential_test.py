import numpy as np
import pytest

from interventional_perception.hypotheses import SURFACES, Experiment, Surface
from interventional_perception.platforms import PLATFORMS, REALSENSE, TURTLEBOT4, Platform
from interventional_perception.sequential_test import SequentialTest, entropy

# Hypothesis order: real, picture, screen, mirror, glass
# Pattern-strobe outcomes: 0 dots at stereo depth, 1 one plane, 2 washed out, 3 flipped, 4 pass through
PATTERN = np.array([
    [0.90, 0.05, 0.01, 0.02, 0.02],
    [0.05, 0.90, 0.02, 0.01, 0.02],
    [0.02, 0.08, 0.86, 0.02, 0.02],
    [0.02, 0.02, 0.02, 0.92, 0.02],
    [0.03, 0.02, 0.02, 0.03, 0.90],
])
# Lateral-motion outcomes: 0 parallax matches depth, 1 homography, 2 far/virtual parallax
MOTION = np.array([
    [0.90, 0.05, 0.05],
    [0.05, 0.90, 0.05],
    [0.05, 0.90, 0.05],
    [0.05, 0.05, 0.90],
    [0.05, 0.05, 0.90],
])
MODELS = {Experiment.PATTERN_STROBE: PATTERN, Experiment.LATERAL_MOTION: MOTION}


def make_test(platform: Platform, **kw) -> SequentialTest:
    usable = {e: L for e, L in MODELS.items() if platform.supports(e)}
    return SequentialTest(SURFACES, usable, {e: platform.costs[e] for e in usable}, **kw)


def test_entropy_uniform():
    assert np.isclose(entropy(np.full(4, 0.25)), 2.0)


@pytest.mark.parametrize("platform", list(PLATFORMS.values()), ids=list(PLATFORMS))
def test_every_profile_is_valid_and_prefers_light_first(platform):
    platform.validate()
    assert make_test(platform).choose() == Experiment.PATTERN_STROBE


@pytest.mark.parametrize("platform", [TURTLEBOT4, REALSENSE], ids=["turtlebot4", "realsense"])
def test_converges_to_mirror_on_any_platform(platform):
    t = make_test(platform, threshold=0.95)
    for _ in range(5):
        e = t.choose()
        if e is None:
            break
        t.update(e, 3 if e == Experiment.PATTERN_STROBE else 2)
    assert t.decided and t.leading == Surface.MIRROR


def test_platform_without_active_sensing_is_rejected():
    with pytest.raises(ValueError):
        Platform("passive", "camera only", {Experiment.RANGE_SCAN: 0.1}).validate()
