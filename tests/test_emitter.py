import numpy as np
import pytest

from interventional_perception.emitter import alternation_report, split_on_off, strobe_response
from interventional_perception.emitter.synthetic import strobed_sequence

MODES = ["pattern", "flood"]


@pytest.mark.parametrize("mode", MODES)
def test_clean_alternation_is_recovered_from_content(mode):
    seq = strobed_sequence(mode=mode)
    values = strobe_response(seq.frames, mode)
    r = alternation_report(values, seq.timestamps_s, seq.reported_on)
    assert np.array_equal(split_on_off(values).on, seq.actual_on)
    assert r.slips == 0 and r.emitter_slips == 0 and r.dropped_frames == 0 and r.passes()
    assert r.metadata_lag == 0 and r.metadata_mismatch == 0
    assert r.pair_rate_hz == pytest.approx(15.0, rel=0.02)


def test_pattern_response_barely_reacts_to_flood():
    # the dot feature must not fire on a brightness change alone
    seq = strobed_sequence(mode="flood")
    as_pattern = split_on_off(strobe_response(seq.frames, "pattern")).dprime
    assert as_pattern < split_on_off(strobe_response(seq.frames, "flood")).dprime / 5


@pytest.mark.parametrize("mode", MODES)
def test_slips_are_counted(mode):
    seq = strobed_sequence(mode=mode, slip_at=(30, 77))
    values = strobe_response(seq.frames, mode)
    r = alternation_report(values, seq.timestamps_s)
    assert np.array_equal(split_on_off(values).on, seq.actual_on)
    assert r.slips == 2 and r.emitter_slips == 2 and r.usable_pairs == r.n_frames - 3
    assert not r.passes()  # 2 / 119 > 1 %


def test_dropped_frame_is_not_blamed_on_the_emitter():
    seq = strobed_sequence(drop_at=(50,))
    values = strobe_response(seq.frames)
    r = alternation_report(values, seq.timestamps_s)
    assert r.dropped_frames == 1 and r.slips == 1 and r.emitter_slips == 0 and r.slip_rate == 0
    assert alternation_report(values).emitter_slips is None  # cannot tell without timestamps


def test_slip_and_drop_together_are_separated():
    seq = strobed_sequence(drop_at=(50,), slip_at=(90,))
    r = alternation_report(strobe_response(seq.frames), seq.timestamps_s)
    assert r.dropped_frames == 1 and r.slips == 2 and r.emitter_slips == 1


@pytest.mark.parametrize("lag", [1, 2])
def test_metadata_lag_is_measured(lag):
    # an odd lag makes metadata wrong on every frame; content-based state is unaffected
    seq = strobed_sequence(metadata_lag=lag, slip_at=(41,))
    r = alternation_report(strobe_response(seq.frames), seq.timestamps_s, seq.reported_on)
    assert r.metadata_lag == lag
    assert r.metadata_mismatch > 0.9 if lag == 1 else r.metadata_mismatch < 0.1


@pytest.mark.parametrize("mode", MODES)
def test_emitter_that_never_fires_fails(mode):
    seq = strobed_sequence(mode=mode, strength=0.0)
    r = alternation_report(strobe_response(seq.frames, mode), seq.timestamps_s)
    assert r.dprime < 5 and not r.passes()


def test_weak_emitter_still_separates():
    seq = strobed_sequence(strength=0.15)
    assert np.array_equal(split_on_off(strobe_response(seq.frames)).on, seq.actual_on)


@pytest.mark.parametrize("mode", MODES)
def test_scene_drift_larger_than_the_strobe_step_does_not_hide_it(mode):
    # seen on the first D435i capture: a person moving in view outweighed the on/off step
    seq = strobed_sequence(n_frames=300, mode=mode, strength=0.15, drift=0.5)
    values = strobe_response(seq.frames, mode)
    assert np.array_equal(split_on_off(values).on, seq.actual_on)
    assert alternation_report(values, seq.timestamps_s).passes()
