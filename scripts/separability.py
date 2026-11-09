"""Offline separability on dataset v0: per-station strobe measurements inside the surface region.

    python scripts/separability.py                       # all stations listed in rois.json
    python scripts/separability.py --csv out.csv

Each station is one long-exposure capture (projected dots, stereo depth, glow) and one
short-exposure capture (the emitter's own specular reflection, "glint"). Regions come from
data/campus_v0/rois.json. Measurements:

    z_roi      median stereo depth inside the region (what stereo believes is there)
    z_ref      depth of a coplanar opaque surface (the plane the surface really sits on)
    glint_snr  brightest compact on-minus-off peak in the region over the region's robust spread
    glint_hit  fraction of single on/off pairs whose own peak lands on that same spot
    glint_z    stereo depth of the peak, triangulated from its left and right centroids
    glow       ambient (emitter-off) level over active return (on minus off), long exposure, times
               1/z_roi^2 so that range cancels: for a passive surface it tracks ambient over emitter
               irradiance; a screen adds its own emission over a low infrared albedo

Decision rules are frozen (tag thresholds-v0, 2026-11-09). They were chosen on the 27 v0 stations
themselves, so v0 is not evidence for them; every capture after the tag is held-out and must be
scored with these values unchanged. They are for the D435i at these exposures: SNR and glow
depend on the sensor, so another camera gets its own thresholds, fixed before its held-out set.

    specular   glint_snr > GLINT_SNR and |glint_z / z_ref - 2| < GLINT_AT_2X
    screen     not specular and glow > GLOW_SCREEN (v0 walls 3.6-7.8, screens 14.5-58.6)
    none       neither: opaque, an opening, or a specular surface turned away (unverified)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

GLINT_SNR = 100.0
GLINT_AT_2X = 0.3
GLOW_SCREEN = 10.0


def _blur(img: np.ndarray, r: int = 1) -> np.ndarray:
    """Box blur of radius r, applied twice (cheap stand-in for a small Gaussian)."""
    for _ in range(2):
        p = np.pad(img, r, mode="edge")
        c = p.cumsum(0).cumsum(1)
        c = np.pad(c, ((1, 0), (1, 0)))
        k = 2 * r + 1
        img = (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / k ** 2
    return img


def _pairs(on: np.ndarray) -> list[tuple[int, int]]:
    """Adjacent (on, off) frame indices, non-overlapping."""
    out, i = [], 0
    while i + 1 < len(on):
        if on[i] != on[i + 1]:
            out.append((i, i + 1) if on[i] else (i + 1, i))
            i += 2
        else:
            i += 1
    return out


def _box(a: np.ndarray, b) -> np.ndarray:
    x0, y0, x1, y1 = b
    return a[..., y0:y1, x0:x1]


def _depth(rec, box) -> tuple[float, float]:
    d = _box(rec["depth"].astype(np.float32) * float(rec["depth_scale"]), box)
    valid = d > 0
    return (float(np.median(d[valid])) if valid.any() else float("nan")), float(valid.mean())


def _glint(rec, roi) -> dict:
    on = rec["emitter_on"]
    L, R = rec["left"].astype(np.float32), rec["right"].astype(np.float32)
    dL = _blur(L[on].mean(0) - L[~on].mean(0))
    dR = _blur(R[on].mean(0) - R[~on].mean(0))
    x0, y0, x1, y1 = roi
    inner = dL[y0:y1, x0:x1]
    y, x = np.unravel_index(inner.argmax(), inner.shape)
    y, x = y + y0, x + x0
    peak = float(dL[y, x])
    spread = 1.4826 * float(np.median(np.abs(inner - np.median(inner)))) + 1e-3
    snr = (peak - float(np.median(inner))) / spread

    hits = []
    for i, j in _pairs(on):
        d = _box(_blur(L[i] - L[j]), roi)
        yy, xx = np.unravel_index(d.argmax(), d.shape)
        hits.append(np.hypot(yy + y0 - y, xx + x0 - x) <= 4)

    # triangulate: same row in the rectified right image, search leftwards up to the max disparity
    fx, B = float(rec["fx"]), float(rec["baseline_m"])
    z = float("nan")
    if 4 <= y < dL.shape[0] - 4 and x >= 90:
        xr = x - 85 + int(dR[y - 1:y + 2, x - 85:x + 1].max(0).argmax())

        def centroid(img, xc):
            w = img[y - 4:y + 5, xc - 4:xc + 5].clip(min=0)
            return float((np.arange(xc - 4, xc + 5)[None] * w).sum() / max(w.sum(), 1e-6))

        disp = centroid(dL, x) - centroid(dR, xr)
        z = fx * B / disp if disp > 0.3 else float("nan")
    return {"glint_snr": snr, "glint_hit": float(np.mean(hits)), "glint_z": z, "glint_xy": (int(x), int(y))}


def _glow(rec, roi) -> float:
    on = rec["emitter_on"]
    L = _box(rec["left"].astype(np.float32), roi)
    off, active = L[~on].mean(), L[on].mean() - L[~on].mean()
    return float(off / max(active, 1e-3))  # range is divided out by the caller


def call(r: dict) -> str:
    if r["glint_snr"] > GLINT_SNR and abs(r["glint_z"] / r["z_ref"] - 2) < GLINT_AT_2X:   # nan compares False
        return "specular"
    return "screen" if r["glow"] > GLOW_SCREEN else "none"


def station(folder: Path, stem: str, boxes: dict) -> dict:
    long_ = np.load(folder / f"{stem}_8000.npz")
    short = np.load(folder / f"{stem}_1000.npz")
    roi, ref = boxes["roi"], boxes["ref"] or boxes["roi"]
    z_roi, valid = _depth(long_, roi)
    z_ref, _ = _depth(long_, ref)
    meta = json.loads(str(long_["meta"]))
    return {"stem": stem, "surface": meta["surface"], "angle": meta["angle"], "z_roi": z_roi, "valid": valid,
            "z_ref": z_ref, "glow": _glow(long_, roi) / z_roi ** 2, **_glint(short, roi)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=Path("data/campus_v0"))
    ap.add_argument("--csv", type=Path)
    args = ap.parse_args()
    rois = json.loads((args.data / "rois.json").read_text())
    rows = [station(args.data / stem.split("_")[0], stem, b) for stem, b in rois.items() if not stem.startswith("_")]

    for r in rows:
        r["call"] = call(r)

    cols = ("surface", "angle", "z_ref", "z_roi", "valid", "glow", "glint_snr", "glint_hit", "glint_z", "call")
    print(f"{'station':42s}" + "".join(f"{c:>10s}" for c in cols[1:-1]) + "  z_roi/ref  glint_z/ref  call")
    for r in rows:
        print(f"{r['stem'][:42]:42s}" + "".join(f"{r[c]:10.2f}" for c in cols[1:-1])
              + f"  {r['z_roi'] / r['z_ref']:9.2f}  {r['glint_z'] / r['z_ref']:11.2f}  {r['call']}")
    surfaces = sorted({r["surface"] for r in rows})
    print("\ncalls by surface: " + "; ".join(
        f"{s} " + ", ".join(f"{c} {sum(r['call'] == c for r in rows if r['surface'] == s)}"
                            for c in ("specular", "screen", "none")) for s in surfaces))
    if args.csv:
        args.csv.write_text(",".join(("stem",) + cols) + "\n" + "".join(
            ",".join([r["stem"]] + [str(r[c]) for c in cols]) + "\n" for r in rows))


if __name__ == "__main__":
    main()
