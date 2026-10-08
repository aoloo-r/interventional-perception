import numpy as np

from interventional_perception.hypotheses import DEFAULT_COSTS, SURFACES, Experiment, Surface
from interventional_perception.sequential_test import SequentialTest, entropy


def toy_test(**kw):
    # Hypothesis order: real, picture, screen, mirror, glass
    # Dot strobe outcomes: 0 = dots at stereo depth, 1 = dots on one plane, 2 = washed out,
    #                      3 = flipped pattern, 4 = dots pass through
    dot = np.array([
        [0.90, 0.05, 0.01, 0.02, 0.02],
        [0.05, 0.90, 0.02, 0.01, 0.02],
        [0.02, 0.08, 0.86, 0.02, 0.02],
        [0.02, 0.02, 0.02, 0.92, 0.02],
        [0.03, 0.02, 0.02, 0.03, 0.90],
    ])
    # Sidestep outcomes: 0 = parallax matches depth, 1 = homography, 2 = far/virtual parallax
    side = np.array([
        [0.90, 0.05, 0.05],
        [0.05, 0.90, 0.05],
        [0.05, 0.90, 0.05],
        [0.05, 0.05, 0.90],
        [0.05, 0.05, 0.90],
    ])
    return SequentialTest(
        hypotheses=SURFACES,
        likelihoods={Experiment.DOT_STROBE: dot, Experiment.SIDESTEP: side},
        costs={e: DEFAULT_COSTS[e] for e in (Experiment.DOT_STROBE, Experiment.SIDESTEP)},
        **kw,
    )


def test_entropy_uniform():
    assert np.isclose(entropy(np.full(4, 0.25)), 2.0)


def test_prefers_cheap_light_first():
    t = toy_test()
    assert t.choose() == Experiment.DOT_STROBE


def test_converges_to_mirror():
    t = toy_test(threshold=0.95)
    for _ in range(5):
        e = t.choose()
        if e is None:
            break
        t.update(e, 3 if e == Experiment.DOT_STROBE else 2)
    assert t.decided and t.leading == Surface.MIRROR
