import numpy as np
import pytest

from interventional_perception.emitter import alternation_report, dot_energy, mean_level, split_on_off
from interventional_perception.emitter.synthetic import strobed_sequence

FEATURE = {"pattern": dot_energy, "flood": mean_level}


def features(seq, mode):
    return np.array([FEATURE[mode](f) for f in seq.frames])


@pytest.mark.parametrize("mode", ["pattern", "flood"])
def test_clean_alternation_is_recovered_from_content(mode):
    seq = strobed_sequence(mode=mode)
    r = alternation_report(features(seq, mode), seq.timestamps_s, seq.reported_on)
    assert np.array_equal(split_on_off(features(seq, mode)).on, seq.actual_on)
    assert r.slips == 0 and r.dropped_frames == 0 and r.passes()
    assert r.metadata_lag == 0 and r.metadata_mismatch == 0
    assert r.pair_rate_hz == pytest.approx(15.0, rel=0.02)


def test_dot_energy_barely_responds_to_flood():
    # the pattern feature must not fire on a brightness change alone
    seq = strobed_sequence(mode="flood")
    assert split_on_off(features(seq, "pattern")).dprime < split_on_off(features(seq, "flood")).dprime / 5


def test_slips_are_counted():
    seq = strobed_sequence(slip_at=(30, 77))
    r = alternation_report(features(seq, "pattern"), seq.timestamps_s)
    assert r.slips == 2 and r.usable_pairs == r.n_frames - 3
    assert not r.passes()  # 2 / 119 > 1 %


def test_dropped_frame_shows_as_slip_and_as_timestamp_gap():
    seq = strobed_sequence(drop_at=(50,))
    r = alternation_report(features(seq, "pattern"), seq.timestamps_s)
    assert r.dropped_frames == 1 and r.slips == 1


@pytest.mark.parametrize("lag", [1, 2])
def test_metadata_lag_is_measured(lag):
    # an odd lag makes metadata wrong on every frame; content-based state is unaffected
    seq = strobed_sequence(metadata_lag=lag, slip_at=(41,))
    r = alternation_report(features(seq, "pattern"), seq.timestamps_s, seq.reported_on)
    assert r.metadata_lag == lag
    assert r.metadata_mismatch > 0.9 if lag == 1 else r.metadata_mismatch < 0.1


@pytest.mark.parametrize("mode", ["pattern", "flood"])
def test_emitter_that_never_fires_fails(mode):
    seq = strobed_sequence(mode=mode, strength=0.0)
    r = alternation_report(features(seq, mode), seq.timestamps_s)
    assert r.dprime < 5 and not r.passes()


def test_weak_emitter_still_separates():
    seq = strobed_sequence(strength=0.15)
    assert np.array_equal(split_on_off(features(seq, "pattern")).on, seq.actual_on)
