"""Emitter state from image content, and alternation statistics for a strobed sequence.

Emitter state is never read from frame metadata: one-frame shifts between the reported and the
actual state are documented on both Luxonis and RealSense. Each frame is instead compared with the
mean of its two neighbours in time (a second temporal difference): under alternation that is
+step for an on frame and -step for an off frame, while the static scene and any steady change
(motion, exposure drift) cancel. The first D435i capture showed why per-frame features are not
enough: a person moving in view changed them more than the projector did.

A frame inside a run of three or more equal states has a response near zero and is ambiguous;
such runs lower ``dprime`` rather than being silently assigned a state.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _box_mean(img: np.ndarray, k: int) -> np.ndarray:
    pad = k // 2
    p = np.pad(img, pad, mode="edge")
    c = np.zeros((p.shape[0] + 1, p.shape[1] + 1))
    c[1:, 1:] = p.cumsum(0).cumsum(1)
    h, w = img.shape
    return (c[k:k + h, k:k + w] - c[:h, k:k + w] - c[k:k + h, :w] + c[:h, :w]) / (k * k)


def _sparse_asymmetry(x: np.ndarray, top_fraction: float) -> float:
    """Brightest tail plus darkest tail: projected dots are one-signed, moving edges are not."""
    x = x.ravel()
    n = max(1, int(top_fraction * x.size))
    return float(np.partition(x, -n)[-n:].mean() + np.partition(x, n)[:n].mean())


def strobe_response(frames: np.ndarray, mode: str = "pattern", window: int = 9, top_fraction: float = 0.01) -> np.ndarray:
    """Signed per-frame response of an ``(n, h, w)`` strobed sequence; positive means emitter on.

    ``pattern`` (dot projector): sparse one-signed energy of the spatially high-passed difference.
    ``flood``: mean of the difference.
    """
    if mode not in ("pattern", "flood"):
        raise ValueError(f"unknown mode {mode!r}")
    n = len(frames)
    if n < 2:
        return np.zeros(n)
    out = np.empty(n)
    for t in range(n):
        before = frames[t - 1] if t > 0 else frames[t + 1]
        after = frames[t + 1] if t < n - 1 else frames[t - 1]
        d = frames[t].astype(float) - (before.astype(float) + after) / 2
        out[t] = d.mean() if mode == "flood" else _sparse_asymmetry(d - _box_mean(d, window), top_fraction)
    return out


@dataclass(frozen=True)
class Split:
    on: np.ndarray        # bool per frame
    threshold: float
    dprime: float         # separation of the two classes in pooled standard deviations


def split_on_off(values: np.ndarray) -> Split:
    """Two-class (Otsu) split of a per-frame response. Low ``dprime`` means nothing toggled."""
    v = np.asarray(values, float)
    cuts = np.unique(v)
    if cuts.size < 2:
        return Split(np.zeros(v.size, bool), float(v.mean()) if v.size else 0.0, 0.0)
    best_t, best_var = cuts[0], -1.0
    for t in (cuts[:-1] + cuts[1:]) / 2:
        hi = v > t
        w = hi.mean()
        between = w * (1 - w) * (v[hi].mean() - v[~hi].mean()) ** 2
        if between > best_var:
            best_t, best_var = t, between
    on = v > best_t
    pooled = np.sqrt(0.5 * (v[on].var() + v[~on].var()))
    gap = v[on].mean() - v[~on].mean()
    dprime = float(gap / pooled) if pooled > 0 else float("inf")
    return Split(on, float(best_t), dprime)


@dataclass(frozen=True)
class AlternationReport:
    n_frames: int
    dprime: float
    slips: int                    # consecutive frames in the same state
    emitter_slips: int | None     # slips not explained by a dropped frame; None without timestamps
    slip_rate: float              # emitter slips (all slips without timestamps) / (n_frames - 1)
    usable_pairs: int             # adjacent on/off frame pairs
    dropped_frames: int | None    # from timestamp gaps; None without timestamps
    pair_rate_hz: float | None
    metadata_lag: int | None      # frames by which reported state trails image content
    metadata_mismatch: float | None   # disagreement with reported state at zero lag

    def passes(self, min_dprime: float = 5.0, max_slip_rate: float = 0.01) -> bool:
        return self.dprime >= min_dprime and self.slip_rate <= max_slip_rate


def alternation_report(
    values: np.ndarray,
    timestamps_s: np.ndarray | None = None,
    reported_on: np.ndarray | None = None,
    max_lag: int = 3,
) -> AlternationReport:
    """Alternation statistics for the ``strobe_response`` ``values`` of a strobed capture.

    ``reported_on`` is the emitter state claimed by frame metadata (or commanded); it is used only
    to measure how far that claim is from the image content.
    """
    split = split_on_off(values)
    on, n = split.on, len(split.on)
    same = on[1:] == on[:-1]
    slips = int(same.sum())

    dropped = rate = emitter_slips = None
    if timestamps_s is not None and n > 1:
        dt = np.diff(np.asarray(timestamps_s, float))
        period = float(np.median(dt))
        missing = (np.round(dt / period) - 1).clip(min=0).astype(int)
        dropped = int(missing.sum())
        # across a gap of k missing frames the state should repeat when k is odd
        emitter_slips = int((same != (missing % 2 == 1)).sum())
        duration = float(dt.sum())
        rate = (n - 1 - slips) / 2 / duration if duration > 0 else None

    lag = mismatch = None
    if reported_on is not None:
        rep = np.asarray(reported_on, bool)
        mismatch = float((rep != on).mean())

        def disagreement(k: int) -> float:   # content[t] vs reported[t + k]
            a, b = (on[:n - k], rep[k:]) if k >= 0 else (on[-k:], rep[:n + k])
            return float((a != b).mean())

        lag = min(range(-max_lag, max_lag + 1), key=lambda k: (disagreement(k), abs(k)))

    return AlternationReport(
        n_frames=n,
        dprime=split.dprime,
        slips=slips,
        emitter_slips=emitter_slips,
        slip_rate=(slips if emitter_slips is None else emitter_slips) / (n - 1) if n > 1 else 0.0,
        usable_pairs=int(n - 1 - slips) if n > 1 else 0,
        dropped_frames=dropped,
        pair_rate_hz=rate,
        metadata_lag=lag,
        metadata_mismatch=mismatch,
    )
