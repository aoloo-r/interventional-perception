import numpy as np
import pytest

from interventional_perception.hypotheses import SURFACES, Experiment, Surface
from interventional_perception.physics import Scene, confusable, likelihood, signature
from interventional_perception.platforms import PLATFORMS, REALSENSE, TURTLEBOT4
from interventional_perception.sequential_test import SequentialTest

HEAD_ON = Scene(plane_distance=2.0, apparent_depth=6.0)
OBLIQUE = Scene(plane_distance=2.0, apparent_depth=6.0, incidence_deg=50.0)
FAR_SCENE = {Surface.REAL, Surface.MIRROR, Surface.GLASS}   # light ends up at the apparent depth
FLAT = {Surface.PICTURE, Surface.SCREEN}


def groups(experiment, scene):
    return confusable(likelihood(experiment, scene, samples=1000))


@pytest.mark.parametrize("experiment", list(Experiment))
def test_likelihood_rows_are_distributions(experiment):
    L = likelihood(experiment, HEAD_ON, samples=500)
    assert L.shape == (5, 5) and np.allclose(L.sum(1), 1.0)


def test_facing_the_surface_the_pattern_strobe_separates_all_five():
    assert len(groups(Experiment.PATTERN_STROBE, HEAD_ON)) == 5


def test_without_the_glint_a_mirror_or_pane_looks_like_an_opening():
    # dots, parallax and range all report the far scene for real, mirror and glass; only the
    # mirror's small reflection loss in the return remains, buried in the unknown albedo
    for experiment in (Experiment.LATERAL_MOTION, Experiment.RANGE_SCAN):
        assert groups(experiment, OBLIQUE) == [FAR_SCENE, FLAT]
    L = likelihood(Experiment.PATTERN_STROBE, OBLIQUE, samples=2000)
    real = SURFACES.index(Surface.REAL)
    for s in (Surface.MIRROR, Surface.GLASS):
        assert L[SURFACES.index(s), real] > 0.3


def test_a_small_mirror_turned_a_few_degrees_loses_the_glint():
    # bench: a 40 cm mirror at 2 m lost its reflection when turned 7 degrees
    facing = Scene(plane_distance=2.0, apparent_depth=6.0, half_extent=0.2)
    turned = Scene(plane_distance=2.0, apparent_depth=6.0, incidence_deg=7.0, half_extent=0.2)
    glint = lambda scene: signature(Surface.MIRROR, Experiment.PATTERN_STROBE, scene)[-1]
    assert glint(facing) > glint(turned) == signature(Surface.REAL, Experiment.PATTERN_STROBE, turned)[-1]


@pytest.mark.parametrize("scene", [HEAD_ON, OBLIQUE])
def test_motion_and_range_never_separate_mirror_or_glass_from_real(scene):
    for experiment in (Experiment.LATERAL_MOTION, Experiment.RANGE_SCAN):
        assert FAR_SCENE in groups(experiment, scene)


def test_contact_separates_real_from_every_surface_at_the_plane():
    assert groups(Experiment.CONTACT, OBLIQUE) == [{Surface.REAL}, set(SURFACES) - {Surface.REAL}]


def test_glint_is_the_only_term_that_changes_with_incidence():
    for surface in SURFACES:
        for experiment in Experiment:
            a, b = signature(surface, experiment, HEAD_ON), signature(surface, experiment, OBLIQUE)
            glint_terms = experiment in (Experiment.PATTERN_STROBE, Experiment.FLOOD_STROBE)
            assert np.allclose(a[:1], b[:1]) and (glint_terms or np.allclose(a, b))


def decide(platform, scene, truth):
    """Run the sequential test feeding each experiment's most likely outcome under ``truth``."""
    Ls = {e: likelihood(e, scene, samples=1000) for e in platform.experiments}
    t = SequentialTest(SURFACES, Ls, platform.costs)
    while (e := t.choose()) is not None:
        t.update(e, int(Ls[e][SURFACES.index(truth)].argmax()))
    return t


@pytest.mark.parametrize("platform", list(PLATFORMS.values()), ids=list(PLATFORMS))
@pytest.mark.parametrize("truth", SURFACES)
def test_head_on_every_platform_leads_with_the_truth_after_one_strobe(platform, truth):
    t = decide(platform, HEAD_ON, truth)
    assert t.leading == truth and t.history[0][0] is Experiment.PATTERN_STROBE
    # picture vs screen rests on the return contrast alone, which the placeholder albedos set
    if truth not in FLAT:
        assert t.decided and len(t.history) == 1


@pytest.mark.parametrize("truth", [Surface.MIRROR, Surface.GLASS])
def test_oblique_mirror_and_glass_stay_undecided(truth):
    # even with contact they are only known to be "something at the plane"
    for platform in (TURTLEBOT4, REALSENSE):
        assert not decide(platform, OBLIQUE, truth).decided
