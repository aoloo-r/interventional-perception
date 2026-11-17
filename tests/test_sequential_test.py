import numpy as np
import pytest

from interventional_perception.hypotheses import SURFACES, Experiment, Surface
from interventional_perception.platforms import PLATFORMS, REALSENSE, TURTLEBOT4, Platform
from interventional_perception.sequential_test import SequentialTest, entropy

# Hypothesis order: real, picture, screen, specular
# Pattern-strobe outcomes: 0 dots at stereo depth, 1 one plane, 2 one plane with low return, 3 glint at 2x
PATTERN = np.array([
    [0.90, 0.05, 0.02, 0.03],
    [0.05, 0.90, 0.04, 0.01],
    [0.02, 0.10, 0.86, 0.02],
    [0.03, 0.02, 0.02, 0.93],
])
# Lateral-motion outcomes: 0 parallax matches depth, 1 homography, 2 far/virtual parallax
MOTION = np.array([
    [0.90, 0.05, 0.05],
    [0.05, 0.90, 0.05],
    [0.05, 0.90, 0.05],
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
def test_converges_to_specular_on_any_platform(platform):
    t = make_test(platform, threshold=0.95)
    for _ in range(5):
        e = t.choose()
        if e is None:
            break
        t.update(e, 3 if e == Experiment.PATTERN_STROBE else 2)
    assert t.decided and t.leading == Surface.SPECULAR


def test_platform_without_active_sensing_is_rejected():
    with pytest.raises(ValueError):
        Platform("passive", "camera only", {Experiment.RANGE_SCAN: 0.1}).validate()


@pytest.mark.parametrize("platform", list(PLATFORMS.values()), ids=list(PLATFORMS))
def test_no_experiment_is_repeated_by_default(platform):
    t = make_test(platform, threshold=0.999)
    for _ in range(10):
        e = t.choose()
        if e is None:
            break
        t.update(e, 3 if e == Experiment.PATTERN_STROBE else 2)
    ran = [e for e, _ in t.history]
    assert ran == [Experiment.PATTERN_STROBE, Experiment.LATERAL_MOTION]
    assert not t.decided  # out of experiments below threshold -> caller labels it imagined


def test_one_strobe_alone_does_not_decide_mirror():
    t = make_test(REALSENSE, threshold=0.95)
    t.update(Experiment.PATTERN_STROBE, 3)
    assert not t.decided and t.choose() == Experiment.LATERAL_MOTION


def test_max_repeats_allows_opt_in_repeats():
    t = make_test(REALSENSE, threshold=0.95, max_repeats=2)
    t.update(Experiment.PATTERN_STROBE, 3)
    assert t.choose() == Experiment.PATTERN_STROBE


def _bayes_risk(test: SequentialTest, choose, lam: float) -> float:
    """Exact expected cost + lam * P(wrong MAP) of a selection/stopping rule, by enumeration."""
    def go(t: SequentialTest) -> float:
        e = choose(t)
        if e is None:
            return lam * (1 - t.posterior.max())
        L = np.asarray(t.likelihoods[e])
        risk = t.costs[e]
        for y, q in enumerate(t.posterior @ L):
            if q > 1e-12:
                nxt = SequentialTest(t.hypotheses, t.likelihoods, t.costs, threshold=t.threshold,
                                     prior=t.posterior, error_cost=t.error_cost)
                nxt.history = list(t.history)
                nxt.update(e, y)
                risk += q * go(nxt)
        return risk
    return go(test)


@pytest.mark.parametrize("lam", [0.05, 1.0, 30.0, 1000.0])
def test_optimal_policy_is_never_worse_than_eq1(lam):
    opt = make_test(TURTLEBOT4, error_cost=lam)
    eq1 = make_test(TURTLEBOT4)
    r_opt = _bayes_risk(opt, lambda t: t.choose(), lam)
    assert np.isclose(r_opt, opt.plan(list(MODELS))[0])
    for th in (0.6, 0.9, 0.95, 0.99):
        eq1.threshold = th
        assert r_opt <= _bayes_risk(eq1, lambda t: t.choose(), lam) + 1e-9


def test_optimal_policy_stops_when_errors_are_cheaper_than_experiments():
    assert make_test(TURTLEBOT4, error_cost=0.01).choose() is None
    assert make_test(TURTLEBOT4, error_cost=100.0).choose() == Experiment.PATTERN_STROBE
