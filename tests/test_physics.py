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
SPECULAR = {Surface.MIRROR, Surface.GLASS}   # both glint at twice the distance; bench strengths overlap


def groups(experiment, scene):
    return confusable(likelihood(experiment, scene, samples=1000))


@pytest.mark.parametrize("experiment", list(Experiment))
def test_likelihood_rows_are_distributions(experiment):
    L = likelihood(experiment, HEAD_ON, samples=500)
    assert L.shape == (5, 5) and np.allclose(L.sum(1), 1.0)


def test_facing_the_surface_the_pattern_strobe_separates_all_but_mirror_from_glass():
    assert groups(Experiment.PATTERN_STROBE, HEAD_ON) == [
        {Surface.REAL}, {Surface.PICTURE}, {Surface.SCREEN}, SPECULAR]


@pytest.mark.parametrize("scene", [HEAD_ON, OBLIQUE])
def test_no_remote_experiment_separates_mirror_from_glass(scene):
    m, g = SURFACES.index(Surface.MIRROR), SURFACES.index(Surface.GLASS)
    for experiment in Experiment:
        L = likelihood(experiment, scene, samples=2000)
        assert 0.5 * np.abs(L[m] - L[g]).sum() < 0.1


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
    assert t.history[0][0] is Experiment.PATTERN_STROBE
    if truth in SPECULAR:
        # "a specular barrier at the plane" is decided; which one is not
        mass = sum(t.posterior[SURFACES.index(s)] for s in SPECULAR)
        assert mass >= t.threshold and not t.decided
        return
    assert t.leading == truth
    # picture vs screen rests on the return contrast alone, which the placeholder albedos set
    if truth not in FLAT:
        assert t.decided and len(t.history) == 1


@pytest.mark.parametrize("truth", [Surface.MIRROR, Surface.GLASS])
def test_oblique_mirror_and_glass_stay_undecided(truth):
    # even with contact they are only known to be "something at the plane"
    for platform in (TURTLEBOT4, REALSENSE):
        assert not decide(platform, OBLIQUE, truth).decided
