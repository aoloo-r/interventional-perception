"""Baselines and AUROC on dataset v0: does a cue rank the target surfaces above everything else?

    .venv-fa/bin/python scripts/baselines.py              # needs torch + transformers for Depth Anything V2
    .venv-fa/bin/python scripts/baselines.py --no-dav2    # numpy only

Each method gives one score per station (higher = more likely the target class); AUROC is the
chance that a random target station outranks a random other one, with a station-bootstrap 95%
interval. Single-cue scores have no fitted parameters, so they need no held-out split; the
two-feature logistic models are scored leave-one-station-out.

    passive IR       emitter-off brightness, region over reference (what a camera sees unaided);
                     for screens, the region's absolute brightness (walls and screens have no reference)
    stereo depth     z_roi / z_ref: region deeper than the plane it sits in
    stereo invalid   fraction of the region with no stereo depth
    Depth Anything   Depth Anything V2-L on the emitter-off left IR frame (no registration to the
                     colour camera needed): median relative disparity of reference over region
    strobe glint     log glint SNR, gated by the frozen 2x-depth rule (separability.py); 0 if gated out
    strobe glow      range-normalised ambient over active return (separability.py)

Tasks: specular (mirror + glass) vs all others, vs open doorways only (the claim that matters),
and facing only (turned specular stations removed: the method should abstain on them, not
detect); screen vs all others, and vs walls.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from separability import GLINT_AT_2X, _box, station  # noqa: E402

FACING_DEG = 20                      # as on the slides: 20 deg or more counts as turned


def auroc(score: np.ndarray, pos: np.ndarray) -> float:
    s, p = np.asarray(score, float), np.asarray(pos, bool)
    a, b = s[p][:, None], s[~p][None, :]
    return float(((a > b) + 0.5 * (a == b)).mean())


def boot_ci(score, pos, n=4000, seed=0) -> tuple[float, float]:
    """Resample stations within each class."""
    rng = np.random.default_rng(seed)
    s, p = np.asarray(score, float), np.asarray(pos, bool)
    ip, ineg = np.flatnonzero(p), np.flatnonzero(~p)
    vals = [auroc(s[np.r_[rng.choice(ip, ip.size), rng.choice(ineg, ineg.size)]],
                  np.r_[np.ones(ip.size, bool), np.zeros(ineg.size, bool)]) for _ in range(n)]
    return tuple(np.percentile(vals, [2.5, 97.5]))


def logistic_loso(X: np.ndarray, pos: np.ndarray, l2: float = 1.0) -> np.ndarray:
    """Out-of-sample probability for each station from a ridge logistic fit on all the others."""
    X = np.asarray(X, float)
    out = np.empty(len(X))
    for i in range(len(X)):
        tr = np.arange(len(X)) != i
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        A = np.c_[np.ones(tr.sum()), (X[tr] - mu) / sd]
        y = pos[tr].astype(float)
        w = np.zeros(A.shape[1])
        for _ in range(100):                                  # Newton steps
            q = 1 / (1 + np.exp(-A @ w))
            reg = l2 * np.r_[0, w[1:]]
            H = A.T @ (A * (q * (1 - q))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)])
            w -= np.linalg.solve(H, A.T @ (q - y) + reg)
        out[i] = 1 / (1 + np.exp(-np.r_[1, (X[i] - mu) / sd] @ w))
    return out


def dav2_scores(data: Path, rois: dict, model: str) -> dict[str, float]:
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    proc = AutoImageProcessor.from_pretrained(model)
    net = AutoModelForDepthEstimation.from_pretrained(model).cuda().eval()
    out = {}
    for stem, b in rois.items():
        rec = np.load(data / stem.split("_")[0] / f"{stem}_8000.npz")
        off = rec["left"][~rec["emitter_on"]].astype(np.float32).mean(0)
        img = np.repeat(off.clip(0, 255).astype(np.uint8)[..., None], 3, axis=2)
        with torch.no_grad():
            pred = net(**proc(images=img, return_tensors="pt").to("cuda")).predicted_depth
            disp = torch.nn.functional.interpolate(pred[None], size=off.shape, mode="bicubic")[0, 0].cpu().numpy()
        roi, ref = b["roi"], b["ref"] or b["roi"]
        out[stem] = float(np.median(_box(disp, ref)) / max(np.median(_box(disp, roi)), 1e-6))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=Path("data/campus_v0"))
    ap.add_argument("--no-dav2", action="store_true")
    ap.add_argument("--dav2", default="depth-anything/Depth-Anything-V2-Large-hf")
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--shrink", type=float, default=0.0,
                    help="pull each region in by this fraction per side (robustness to how the boxes were drawn)")
    args = ap.parse_args()

    rois = {k: v for k, v in json.loads((args.data / "rois.json").read_text()).items() if not k.startswith("_")}
    for b in rois.values():
        x0, y0, x1, y1 = b["roi"]
        dx, dy = int((x1 - x0) * args.shrink), int((y1 - y0) * args.shrink)
        b["roi"] = [x0 + dx, y0 + dy, x1 - dx, y1 - dy]
    rows = []
    for stem, b in rois.items():
        r = station(args.data / stem.split("_")[0], stem, b)
        rec = np.load(args.data / stem.split("_")[0] / f"{stem}_8000.npz")
        off = rec["left"][~rec["emitter_on"]].astype(np.float32).mean(0)
        r["passive"] = float(_box(off, b["roi"]).mean() / max(_box(off, b["ref"] or b["roi"]).mean(), 1e-3))
        r["brightness"] = float(_box(off, b["roi"]).mean())
        rows.append(r)
    dav2 = {} if args.no_dav2 else dav2_scores(args.data, rois, args.dav2)

    surf = np.array([r["surface"] for r in rows])
    angle = np.array([abs(r["angle"]) for r in rows])
    specular = np.isin(surf, ("mirror", "glass"))
    ratio = np.array([r["glint_z"] / r["z_ref"] for r in rows])
    gated = np.where(np.abs(ratio - 2) < GLINT_AT_2X, np.log10(np.maximum([r["glint_snr"] for r in rows], 1)), 0.0)
    scores = {
        "passive IR": np.array([r["passive"] for r in rows]),
        "stereo depth": np.array([r["z_roi"] / r["z_ref"] for r in rows]),
        "stereo invalid": 1 - np.array([r["valid"] for r in rows]),
        "strobe glint": gated,
        "strobe glow": np.array([r["glow"] for r in rows]),
    }
    if dav2:
        scores["Depth Anything"] = np.array([dav2[r["stem"]] for r in rows])
    logz = np.log(scores["stereo depth"])
    dev2 = np.nan_to_num(np.abs(np.log2(ratio) - 1), nan=3.0)        # no triangulated glint -> far from 2x
    logsnr = np.log10(np.maximum([r["glint_snr"] for r in rows], 1))

    tasks = {
        "specular vs all":       (specular, np.ones(len(rows), bool)),
        "specular vs doorways":  (specular, specular | (surf == "real")),
        "facing specular vs all": (specular, ~specular | (angle < FACING_DEG)),
        "screen vs all":         (surf == "screen", np.ones(len(rows), bool)),
        "screen vs walls":       (surf == "screen", np.isin(surf, ("screen", "wall"))),
    }
    fitted = {
        "stereo depth + invalid (LOSO)": np.c_[logz, scores["stereo invalid"]],
        "strobe glint SNR + depth (LOSO)": np.c_[logsnr, dev2],
    }
    if dav2:
        fitted["stereo depth + Depth Anything (LOSO)"] = np.c_[logz, np.log(scores["Depth Anything"])]

    print(f"{len(rows)} stations: " + ", ".join(f"{s} {int((surf == s).sum())}" for s in np.unique(surf)))
    table = []
    for task, (pos, keep) in tasks.items():
        p = pos[keep]
        print(f"\n{task}  ({int(p.sum())} vs {int((~p).sum())})")
        cands = dict(scores)
        if task.startswith("screen"):
            # walls and screens have no separate reference box, so region/reference ratios are 1 there
            for name in ("passive IR", "stereo depth", "Depth Anything"):
                cands.pop(name, None)
            cands = {"passive IR brightness": np.array([r["brightness"] for r in rows]), **cands}
        else:
            for name, X in fitted.items():
                full = np.full(len(rows), np.nan)
                full[keep] = logistic_loso(X[keep], p)
                cands[name] = full
        for name, s in cands.items():
            a = auroc(s[keep], p)
            lo, hi = boot_ci(s[keep], p)
            print(f"  {name:38s} AUROC {a:.2f}  [{lo:.2f}, {hi:.2f}]")
            table.append((task, name, a, lo, hi))
    if args.csv:
        args.csv.write_text("task,method,auroc,ci_lo,ci_hi\n" + "".join(f"{t},{m},{a:.3f},{l:.3f},{h:.3f}\n" for t, m, a, l, h in table))


if __name__ == "__main__":
    main()
