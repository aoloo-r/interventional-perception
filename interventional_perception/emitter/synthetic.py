"""Synthetic strobed mono sequences for testing the emitter-state code without a camera.

These frames are a software stand-in (textured scene + additive dots or flood + noise), not a
sensor model; they exercise the bookkeeping, not the optics.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Sequence:
    frames: np.ndarray        # (n, h, w) uint8
    actual_on: np.ndarray     # true emitter state per frame
    reported_on: np.ndarray   # state a camera's metadata would claim
    timestamps_s: np.ndarray


def _scene(rng: np.random.Generator, shape: tuple[int, int]) -> np.ndarray:
    h, w = shape
    coarse = rng.uniform(40, 110, (h // 8 + 2, w // 8 + 2))
    return np.kron(coarse, np.ones((8, 8)))[:h, :w]


def _dots(rng: np.random.Generator, shape: tuple[int, int], n: int, amplitude: float) -> np.ndarray:
    h, w = shape
    img = np.zeros(shape)
    ys, xs = rng.integers(1, h - 1, n), rng.integers(1, w - 1, n)
    for dy, dx, g in ((0, 0, 1.0), (0, 1, 0.5), (1, 0, 0.5), (0, -1, 0.5), (-1, 0, 0.5)):
        np.add.at(img, (ys + dy, xs + dx), amplitude * g)
    return img


def strobed_sequence(
    n_frames: int = 120,
    mode: str = "pattern",              # "pattern" (dot projector) or "flood"
    shape: tuple[int, int] = (120, 160),
    fps: float = 30.0,
    slip_at: tuple[int, ...] = (),      # frames where the emitter repeats its previous state
    drop_at: tuple[int, ...] = (),      # frames lost in transport
    metadata_lag: int = 0,              # reported state trails the actual one by this many frames
    strength: float = 1.0,              # 0 = emitter never fires
    drift: float = 0.0,                 # fractional change in scene brightness over the sequence
    noise: float = 2.0,
    seed: int = 0,
) -> Sequence:
    rng = np.random.default_rng(seed)
    scene = _scene(rng, shape)
    dots = _dots(rng, shape, n=shape[0] * shape[1] // 60, amplitude=90.0 * strength)

    total = n_frames + len(drop_at)
    actual = np.zeros(total, bool)
    for t in range(1, total):
        actual[t] = actual[t - 1] if t in slip_at else not actual[t - 1]
    reported = np.roll(actual, metadata_lag)
    reported[:max(metadata_lag, 0)] = False

    frames = np.empty((total, *shape), np.uint8)
    for t in range(total):
        img = scene * (1 + drift * t / total)
        if actual[t]:
            img = img + dots if mode == "pattern" else img * (1 + 0.6 * strength)
        frames[t] = np.clip(img + rng.normal(0, noise, shape), 0, 255)

    keep = np.array([t not in drop_at for t in range(total)])
    stamps = np.arange(total) / fps
    return Sequence(frames[keep], actual[keep], reported[keep], stamps[keep])
