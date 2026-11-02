#!/usr/bin/env python3
"""Phase-1 failure analysis: where depth estimation fails on surfaces whose
appearance and geometry disagree (mirrors, glass, pictures/screens).

Datasets (paths passed as arguments; archives are untrusted, run with `python -I`):
  booster  Booster balanced *train* split (Ramirez et al., CVPR 2022). Material classes
           0..3 (0 = opaque ... 3 = highly transparent/specular: window glass, mirrors).
  3dvi     3D-Visual-Illusion real split (Yao et al., 2025). Binary illusion mask,
           disparity from an Intel RealSense L515.

Models:
  dav2     Depth Anything V2 (HF transformers). Relative inverse depth, aligned per image
           to GT disparity with least-squares scale+shift fitted ONLY on non-class
           (regular/opaque) valid pixels.
  sgbm     OpenCV StereoSGBM (3-way), invalid pixels kept as NaN (= holes).
  raft     RAFT-Stereo, Middlebury checkpoint.

Subcommands:
  predict   run models, cache predictions (.npy) + eval-res GT/masks/RGB
  evaluate  write results.csv
  figures   failure_examples.png and failure_bars.png
"""
import argparse
import csv
import glob
import json
import os
import re
import sys
import time

import cv2
import numpy as np

BOOSTER_CLASS_NAMES = {0: "class0_opaque", 1: "class1", 2: "class2",
                       3: "class3_transparent_mirror"}
THREEDVI_CLASS_NAMES = {0: "regular", 1: "illusion"}
MODEL_NAMES = {"dav2": "Depth Anything V2-L (aligned)", "sgbm": "OpenCV SGBM",
               "raft": "RAFT-Stereo (Middlebury)"}


# --------------------------------------------------------------------------- io
def read_pfm(path):
    with open(path, "rb") as f:
        header = f.readline().decode("latin-1").strip()
        if header not in ("PF", "Pf"):
            raise ValueError(f"not a PFM file: {path}")
        chans = 3 if header == "PF" else 1
        dims = f.readline().decode("latin-1")
        while dims.startswith("#"):
            dims = f.readline().decode("latin-1")
        w, h = map(int, dims.split())
        scale = float(f.readline().decode("latin-1").strip())
        endian = "<" if scale < 0 else ">"
        data = np.fromfile(f, endian + "f4", count=w * h * chans)
    data = data.reshape((h, w, chans) if chans == 3 else (h, w))
    return np.flipud(data).astype(np.float32)


def imread_rgb(path):
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        raise IOError(path)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


# --------------------------------------------------------------------- datasets
def booster_samples(root, scale):
    """Yield samples from Booster train/balanced. `scale` = downsampling factor."""
    scenes = sorted(glob.glob(os.path.join(root, "**", "train", "balanced", "*"), recursive=True))
    scenes = [s for s in scenes if os.path.isdir(s)]
    for sc in scenes:
        name = os.path.basename(sc)
        gt = np.load(os.path.join(sc, "disp_00.npy"), allow_pickle=False).astype(np.float32)
        occ = cv2.imread(os.path.join(sc, "mask_00.png"), cv2.IMREAD_GRAYSCALE)
        cat = cv2.imread(os.path.join(sc, "mask_cat.png"), cv2.IMREAD_GRAYSCALE)
        gt_s = gt[::scale, ::scale] / scale
        valid = (gt_s > 0) & np.isfinite(gt_s) & (occ[::scale, ::scale] > 127)
        cls = cat[::scale, ::scale].astype(np.int16)
        valid &= cls <= 3
        lefts = sorted(glob.glob(os.path.join(sc, "camera_00", "im*.png")))
        for lp in lefts:
            rp = os.path.join(sc, "camera_02", os.path.basename(lp))
            if not os.path.exists(rp):
                continue
            sid = f"{name}_{os.path.splitext(os.path.basename(lp))[0]}"
            yield dict(id=sid, scene=name, left=lp, right=rp, gt=gt_s, valid=valid,
                       cls=cls, scale=scale)


def threedvi_samples(root, scale):
    """Yield samples from the 3D-Visual-Illusion real split."""
    disp_files = sorted(glob.glob(os.path.join(root, "**", "disp", "*", "*.pfm"), recursive=True))
    for dp in disp_files:
        scene = os.path.basename(os.path.dirname(dp))
        stem = os.path.splitext(os.path.basename(dp))[0]
        base = os.path.dirname(os.path.dirname(os.path.dirname(dp)))
        lp = os.path.join(base, "left", scene, stem + ".png")
        rp = os.path.join(base, "right", scene, stem + ".png")
        mp = os.path.join(base, "mask", scene, stem + "-illusion.jpg")
        if not os.path.exists(mp):
            mp = os.path.join(base, "mask", scene, stem + ".jpg")
        if not (os.path.exists(lp) and os.path.exists(rp)):
            continue
        gt = read_pfm(dp)
        if os.path.exists(mp):
            m = cv2.imread(mp, cv2.IMREAD_GRAYSCALE) > 127
        else:
            m = np.zeros(gt.shape, bool)
        if m.shape != gt.shape:
            m = cv2.resize(m.astype(np.uint8), gt.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
        gt_s = gt[::scale, ::scale] / scale
        valid = (gt_s > 0) & np.isfinite(gt_s)
        cls = m[::scale, ::scale].astype(np.int16)
        yield dict(id=f"{scene}__{stem}", scene=scene, left=lp, right=rp, gt=gt_s,
                   valid=valid, cls=cls, scale=scale, has_mask=os.path.exists(mp))


def load_pair(s):
    L, R = imread_rgb(s["left"]), imread_rgb(s["right"])
    h, w = s["gt"].shape
    if L.shape[:2] != (h, w):
        L = cv2.resize(L, (w, h), interpolation=cv2.INTER_AREA)
        R = cv2.resize(R, (w, h), interpolation=cv2.INTER_AREA)
    return L, R


# ----------------------------------------------------------------------- models
class DAV2:
    def __init__(self, name):
        import torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation
        self.torch = torch
        self.proc = AutoImageProcessor.from_pretrained(name)
        self.model = AutoModelForDepthEstimation.from_pretrained(name).cuda().eval()

    def __call__(self, L, R):
        torch = self.torch
        inp = self.proc(images=L, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = self.model(**inp).predicted_depth  # relative inverse depth
        out = torch.nn.functional.interpolate(out[:, None], size=L.shape[:2], mode="bicubic",
                                              align_corners=False)
        return out[0, 0].float().cpu().numpy()


class SGBM:
    def __init__(self, ndisp, block=5):
        self.ndisp = int(np.ceil(ndisp / 16.0) * 16)
        self.m = cv2.StereoSGBM_create(
            minDisparity=0, numDisparities=self.ndisp, blockSize=block,
            P1=8 * 3 * block ** 2, P2=32 * 3 * block ** 2, disp12MaxDiff=1,
            uniquenessRatio=10, speckleWindowSize=100, speckleRange=2,
            mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)

    def __call__(self, L, R):
        d = self.m.compute(cv2.cvtColor(L, cv2.COLOR_RGB2GRAY),
                           cv2.cvtColor(R, cv2.COLOR_RGB2GRAY)).astype(np.float32) / 16.0
        d[d <= 0] = np.nan  # SGBM marks invalid with (minDisparity-1)*16
        return d


class RAFT:
    def __init__(self, raft_dir, ckpt, iters=32):
        import torch
        sys.path.insert(0, raft_dir)
        sys.path.insert(0, os.path.join(raft_dir, "core"))
        from core.raft_stereo import RAFTStereo
        from core.utils.utils import InputPadder
        self.torch, self.Padder, self.iters = torch, InputPadder, iters
        a = argparse.Namespace(hidden_dims=[128] * 3, corr_implementation="reg",
                               shared_backbone=False, corr_levels=4, corr_radius=4,
                               n_downsample=2, context_norm="batch", slow_fast_gru=False,
                               n_gru_layers=3, mixed_precision=True)
        model = torch.nn.DataParallel(RAFTStereo(a), device_ids=[0])
        model.load_state_dict(torch.load(ckpt, map_location="cuda", weights_only=True))
        self.model = model.module.cuda().eval()

    def __call__(self, L, R):
        torch = self.torch
        t = lambda x: torch.from_numpy(x).permute(2, 0, 1).float()[None].cuda()
        i1, i2 = t(L), t(R)
        pad = self.Padder(i1.shape, divis_by=32)
        i1, i2 = pad.pad(i1, i2)
        with torch.no_grad():
            _, flow = self.model(i1, i2, iters=self.iters, test_mode=True)
        return (-pad.unpad(flow)[0, 0]).float().cpu().numpy()


# ---------------------------------------------------------------------- helpers
def samples_for(args):
    if args.dataset == "booster":
        return booster_samples(args.root, args.scale)
    return threedvi_samples(args.root, args.scale)


def nonplanar_frac(disp, mask, thr=2.0):
    """Fraction of mask pixels deviating > thr px from the least-squares plane
    d = a*x + b*y + c fitted to `disp` on the (eroded) mask. A planar surface has planar
    disparity, so this is ~0 for a model that sees a flat picture/screen as flat, and is
    invariant to any affine disparity alignment up to the scale factor."""
    m = cv2.erode(mask.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    m &= np.isfinite(disp)
    if m.sum() < 1000:
        return None, 0
    yy, xx = np.nonzero(m)
    A = np.stack([xx, yy, np.ones_like(xx)], 1).astype(np.float64)
    coef, *_ = np.linalg.lstsq(A, disp[m].astype(np.float64), rcond=None)
    res = np.abs(A @ coef - disp[m])
    return int((res > thr).sum()), int(m.sum())


def fit_scale_shift(pred, gt, mask):
    """Least squares gt ~ a*pred + b on mask pixels (disparity space)."""
    p, g = pred[mask].astype(np.float64), gt[mask].astype(np.float64)
    A = np.stack([p, np.ones_like(p)], 1)
    (a, b), *_ = np.linalg.lstsq(A, g, rcond=None)
    return float(a), float(b)


# ---------------------------------------------------------------------- predict
def cmd_predict(args):
    out = os.path.join(args.out, "preds", args.dataset)
    os.makedirs(os.path.join(out, "gt"), exist_ok=True)
    import itertools
    lim = args.limit or None
    maxd = 0.0  # first pass: GT disparity range (used only to size the SGBM search range)
    for s in itertools.islice(samples_for(args), lim):
        maxd = max(maxd, float(np.nanmax(np.where(s["valid"], s["gt"], 0))))
    print(f"max GT disparity at eval res: {maxd:.1f}", flush=True)
    samples = itertools.islice(samples_for(args), lim)
    models = {}
    for m in args.models:
        if m == "dav2":
            models[m] = DAV2(args.dav2)
        elif m == "sgbm":
            models[m] = SGBM(args.sgbm_ndisp or maxd * 1.1)
            print(f"SGBM numDisparities={models[m].ndisp}", flush=True)
        elif m == "raft":
            models[m] = RAFT(args.raft_dir, args.raft_ckpt)
        os.makedirs(os.path.join(out, m), exist_ok=True)
    meta = {}
    timing = {m: 0.0 for m in models}
    for i, s in enumerate(samples):
        L, R = load_pair(s)
        np.savez_compressed(os.path.join(out, "gt", s["id"] + ".npz"), gt=s["gt"],
                            valid=s["valid"], cls=s["cls"])
        cv2.imwrite(os.path.join(out, "gt", s["id"] + "_left.jpg"),
                    cv2.cvtColor(L, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
        for m, f in models.items():
            p = os.path.join(out, m, s["id"] + ".npy")
            if os.path.exists(p) and not args.overwrite:
                continue
            t0 = time.time()
            pred = f(L, R)
            timing[m] += time.time() - t0
            np.save(p, pred.astype(np.float32))
        meta[s["id"]] = dict(scene=s["scene"], left=os.path.relpath(s["left"], args.root),
                             shape=list(s["gt"].shape))
        if i % 20 == 0:
            print(i, s["id"], {k: round(v, 1) for k, v in timing.items()}, flush=True)
    mp = os.path.join(out, "meta.json")
    old = json.load(open(mp)) if os.path.exists(mp) else {}
    old.update(meta)
    old["_info"] = dict(scale=args.scale, max_gt_disp=maxd,
                        sgbm_ndisp=getattr(models.get("sgbm"), "ndisp", None),
                        dav2=args.dav2, raft_ckpt=os.path.basename(args.raft_ckpt or ""))
    json.dump(old, open(mp, "w"), indent=1)


# --------------------------------------------------------------------- evaluate
def iter_cached(out, dataset, model):
    d = os.path.join(out, "preds", dataset)
    for gp in sorted(glob.glob(os.path.join(d, "gt", "*.npz"))):
        sid = os.path.basename(gp)[:-4]
        pp = os.path.join(d, model, sid + ".npy")
        if not os.path.exists(pp):
            continue
        z = np.load(gp, allow_pickle=False)
        yield sid, z["gt"], z["valid"], z["cls"], np.load(pp, allow_pickle=False)


# Alignment pixels for the monocular model: Booster classes 0-1 (opaque / mildly
# specular; class 0 alone has <7k px in Bathroom/Shower/Washer), 3dvi regular (0).
FIT_MAX_CLS = {"booster": 1, "3dvi": 0}


def aligned_pred(model, pred, gt, valid, cls, fit_max_cls=0):
    """Return disparity prediction in GT units. For dav2: per-image scale+shift fitted on
    valid pixels with cls <= fit_max_cls only (never the hard class). None if < 1000 px."""
    if model != "dav2":
        return pred
    fit = valid & (cls <= fit_max_cls) & np.isfinite(pred)
    if fit.sum() < 1000:
        return None
    a, b = fit_scale_shift(pred, gt, fit)
    return a * pred + b


def cmd_evaluate(args):
    names = BOOSTER_CLASS_NAMES if args.dataset == "booster" else THREEDVI_CLASS_NAMES
    rows = []
    for model in args.models:
        acc = {}
        skipped = 0
        for sid, gt, valid, cls, pred in iter_cached(args.out, args.dataset, model):
            pa = aligned_pred(model, pred, gt, valid, cls, FIT_MAX_CLS[args.dataset])
            if pa is None:
                skipped += 1
                continue
            keys = [(int(c), "") for c in np.unique(cls[valid])]
            npl = None
            if args.dataset == "3dvi":
                npl = nonplanar_frac(pa, valid & (cls == 1))
                npl_gt = nonplanar_frac(gt, valid & (cls == 1))
            if args.dataset == "3dvi":  # also split by illusion medium
                grp = "screen" if sid.startswith("video") else "picture"
                keys += [(c, grp) for c, _ in keys]
            for c, grp in keys:
                m = valid & (cls == c)
                g, p = gt[m], pa[m]
                has = np.isfinite(p)
                err = np.abs(p - g)
                bad = ~has | (err > 2)          # holes count as errors
                far = has & (p < g - 2)          # predicted farther than the surface
                near = has & (p > g + 2)
                pv = np.clip(p[has], 1e-3, None)
                absrel = np.abs(g[has] / pv - 1.0)  # |D_pred - D_gt| / D_gt, D = fB/d
                a = acc.setdefault((c, grp), dict(n=0, nimg=0, bad=0, far=0, near=0,
                                                hole=0, absrel=0.0, nvalid=0, bad_valid=0,
                                                       bad5=0, epe=0.0))
                a["n"] += m.sum(); a["nimg"] += 1; a["bad"] += bad.sum()
                a["far"] += far.sum(); a["near"] += near.sum(); a["hole"] += (~has).sum()
                a["absrel"] += absrel.sum(); a["nvalid"] += has.sum()
                a["bad_valid"] += (has & (err > 2)).sum()
                a["bad5"] += (~has | (err > 5)).sum(); a["epe"] += err[has].sum()
                if c == 1 and npl is not None and npl[0] is not None:
                    a["np_bad"] = a.get("np_bad", 0) + npl[0]
                    a["np_n"] = a.get("np_n", 0) + npl[1]
                    a["npgt_bad"] = a.get("npgt_bad", 0) + npl_gt[0]
                    a["npgt_n"] = a.get("npgt_n", 0) + npl_gt[1]
        if skipped:
            print(f"{model}: skipped {skipped} images (too few regular pixels to align)")
        for (c, grp), a in sorted(acc.items()):
            cname = names.get(c, str(c)) + (f"[{grp}_scenes]" if grp else "")
            rows.append(dict(
                dataset=args.dataset, model=model, **{"class": cname},
                n_pixels=int(a["n"]), n_images=int(a["nimg"]),
                bad2=round(a["bad"] / a["n"], 4),
                absrel=round(a["absrel"] / max(a["nvalid"], 1), 4),
                bad2_far=round(a["far"] / a["n"], 4), bad2_near=round(a["near"] / a["n"], 4),
                hole_frac=round(a["hole"] / a["n"], 4),
                bad2_on_predicted=round(a["bad_valid"] / max(a["nvalid"], 1), 4),
                bad5=round(a["bad5"] / a["n"], 4), epe=round(a["epe"] / max(a["nvalid"], 1), 3),
                nonplanar2=round(a["np_bad"] / a["np_n"], 4) if a.get("np_n") else "",
                nonplanar2_gt=round(a["npgt_bad"] / a["npgt_n"], 4) if a.get("npgt_n") else ""))
    path = os.path.join(args.out, "results.csv")
    old = []
    if os.path.exists(path):
        old = [r for r in csv.DictReader(open(path)) if r["dataset"] != args.dataset
               or r["model"] not in args.models]
    allrows = old + rows
    keys = ["dataset", "model", "class", "n_pixels", "n_images", "bad2", "absrel",
            "bad2_far", "bad2_near", "hole_frac", "bad2_on_predicted", "bad5", "epe", "nonplanar2", "nonplanar2_gt"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in allrows:
            w.writerow({k: r.get(k, "") for k in keys})
    for r in rows:
        print(r)


# ---------------------------------------------------------------------- figures
def cmd_figures(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 20, "axes.titlesize": 22, "font.family": "DejaVu Sans"})
    rows = list(csv.DictReader(open(os.path.join(args.out, "results.csv"))))

    # ---- bars: bad-2 inside class vs outside, per model, per dataset
    groups = []  # (dataset, inside class, outside class, label)
    ds_present = sorted({r["dataset"] for r in rows})
    if "booster" in ds_present:
        groups.append(("booster", "class3_transparent_mirror", "class0_opaque", "bad2", 2,
                       "Booster stereo (228 pairs, 1/4 res)\nglass & mirror (class 3) vs opaque (class 0)"))
    if "3dvi" in ds_present:
        # Not bad-2 here: at 2 px the 3D-VI real GT disagrees with two independent stereo
        # methods on 60-74% of pixels (they agree with each other on 75-90%), see README.
        # Instead: alignment-free planarity of the prediction inside the (planar) region.
        groups.append(("3dvi", "illusion", None, "nonplanar2", 2,
                       "3D-Visual-Illusion real (455 pairs, full res)\nflat picture/screen seen as 3D?"))
    models = [m for m in ["sgbm", "raft", "dav2"] if any(r["model"] == m for r in rows)]
    fig, axes = plt.subplots(1, len(groups), figsize=(16, 9), squeeze=False)
    col_in, col_out = "#c0392b", "#7f8c8d"
    for ax, (ds, cin, cout, key, thr, title) in zip(axes[0], groups):
        x = np.arange(len(models))
        get = lambda m, c: next((float(r[key]) * 100 for r in rows if r["dataset"] == ds
                                 and r["model"] == m and r["class"] == c), np.nan)
        vin = [get(m, cin) for m in models]
        if cout is not None:
            vout = [get(m, cout) for m in models]
            b1 = ax.bar(x - 0.2, vout, 0.4, color=col_out, label="opaque (class 0)")
            b2 = ax.bar(x + 0.2, vin, 0.4, color=col_in, label="glass / mirror (class 3)")
            barsets = (b1, b2)
            ax.set_ylabel(f"bad-{thr}: % pixels with |disp. error| > {thr} px")
        else:
            b2 = ax.bar(x, vin, 0.5, color=col_in, label="picture / screen region")
            barsets = (b2,)
            floor = next(float(r["nonplanar2_gt"]) * 100 for r in rows if r["dataset"] == ds
                         and r["class"] == cin and r["nonplanar2_gt"])
            ax.axhline(floor, color="k", ls="--", lw=2,
                       label=f"same measure on ground truth: {floor:.0f}%")
            ax.set_ylabel("% region pixels > 2 px off a flat plane")
        for bars in barsets:
            for b in bars:
                if np.isfinite(b.get_height()):
                    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1,
                            f"{b.get_height():.0f}%", ha="center", va="bottom", fontsize=18)
        ax.set_xticks(x)
        ax.set_xticklabels([MODEL_NAMES[m].replace(" (", "\n(") for m in models], fontsize=17)
        ax.set_ylim(0, 105)
        ax.set_title(title, fontsize=20)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="upper left", fontsize=17)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.text(0.5, 0.01, "SGBM: invalid (hole) pixels count as errors (43% of Booster pixels). "
             "Depth Anything: per-image scale+shift fitted on non-glass/mirror pixels only.",
             ha="center", fontsize=14)
    fig.savefig(os.path.join(args.out, "failure_bars.png"), dpi=120)
    plt.close(fig)

    # ---- examples
    ex = []
    for spec in args.examples:  # dataset:sample_id:model
        ds, sid, m = spec.split(":")
        ex.append((ds, sid, m))
    if not ex:
        return
    fig, axes = plt.subplots(len(ex), 4, figsize=(16, 9), squeeze=False)
    for r, (ds, sid, m) in enumerate(ex):
        d = os.path.join(args.out, "preds", ds)
        z = np.load(os.path.join(d, "gt", sid + ".npz"), allow_pickle=False)
        gt, valid, cls = z["gt"], z["valid"], z["cls"]
        pred = np.load(os.path.join(d, m, sid + ".npy"), allow_pickle=False)
        pa = aligned_pred(m, pred, gt, valid, cls, FIT_MAX_CLS[ds])
        rgb = cv2.cvtColor(cv2.imread(os.path.join(d, "gt", sid + "_left.jpg")), cv2.COLOR_BGR2RGB)
        hard = (cls == 3) if ds == "booster" else (cls == 1)
        vmin, vmax = np.percentile(gt[valid], [2, 98])
        g = np.where(valid, gt, np.nan)
        err = np.where(valid, np.abs(pa - gt), np.nan)
        err = np.where(valid & ~np.isfinite(pa), 10, err)
        cmap = plt.get_cmap("turbo").copy(); cmap.set_bad("black")
        ecm = plt.get_cmap("inferno").copy(); ecm.set_bad("black")
        axes[r, 0].imshow(rgb)
        axes[r, 0].contour(hard, levels=[0.5], colors="cyan", linewidths=1.5)
        axes[r, 1].imshow(g, cmap=cmap, vmin=vmin, vmax=vmax)
        axes[r, 2].imshow(np.where(np.isfinite(pa), pa, np.nan), cmap=cmap, vmin=vmin, vmax=vmax)
        mm = valid & hard
        if ds == "3dvi":  # deviation of the prediction from its best-fit plane in the region
            yy, xx = np.nonzero(mm)
            A = np.stack([xx, yy, np.ones_like(xx)], 1).astype(np.float64)
            coef, *_ = np.linalg.lstsq(A, pa[mm].astype(np.float64), rcond=None)
            dev = np.full(gt.shape, np.nan); dev[mm] = np.abs(A @ coef - pa[mm])
            axes[r, 3].imshow(rgb.mean(2), cmap="gray", alpha=0.35)
            axes[r, 3].imshow(dev, cmap=ecm, vmin=0, vmax=10)
            nb, nn = nonplanar_frac(pa, mm)
            cap = f"off-plane > 2 px: {100 * nb / nn:.0f}%"
        else:
            axes[r, 3].imshow(err, cmap=ecm, vmin=0, vmax=10)
            b2 = np.mean(~np.isfinite(pa[mm]) | (np.abs(pa[mm] - gt[mm]) > 2)) * 100
            cap = f"bad-2 inside cyan: {b2:.0f}%"
        axes[r, 3].contour(hard, levels=[0.5], colors="cyan", linewidths=1.5)
        lab = {"booster": "Booster", "3dvi": "3D-VI real"}[ds]
        scene = sid.split("__")[0] if ds == "3dvi" else sid.rsplit("_", 1)[0]
        scene = scene.replace("PosterAndObject_", "poster: ").replace("PaperOnTable_", "paper: ")
        axes[r, 0].set_ylabel(f"{lab}\n{scene}", fontsize=17)
        axes[r, 2].set_xlabel(MODEL_NAMES[m], fontsize=16)
        axes[r, 3].set_xlabel(cap, fontsize=16)
        for a in axes[r]:
            a.set_xticks([]); a.set_yticks([])
    for a, t in zip(axes[0], ["RGB (cyan = glass/mirror/picture)", "ground-truth disparity",
                              "prediction", "|error| (0-10 px)*"]):
        a.set_title(t, fontsize=18)
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.text(0.5, 0.008, "* Booster rows: |prediction - GT|.  3D-VI row: distance of the prediction "
             "from its own best-fit plane inside the (flat) picture; alignment-free.",
             ha="center", fontsize=14)
    fig.savefig(os.path.join(args.out, "failure_examples.png"), dpi=120)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("predict", "evaluate", "figures"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
        if name != "figures":
            p.add_argument("--dataset", choices=["booster", "3dvi"], required=True)
            p.add_argument("--models", nargs="+", default=["sgbm", "raft", "dav2"])
        if name == "predict":
            p.add_argument("--root", required=True)
            p.add_argument("--scale", type=int, default=4)
            p.add_argument("--limit", type=int, default=0)
            p.add_argument("--dav2", default="depth-anything/Depth-Anything-V2-Large-hf")
            p.add_argument("--raft-dir")
            p.add_argument("--raft-ckpt")
            p.add_argument("--sgbm-ndisp", type=float, default=0)
            p.add_argument("--overwrite", action="store_true")
        if name == "figures":
            p.add_argument("--examples", nargs="*", default=[])
    a = ap.parse_args()
    {"predict": cmd_predict, "evaluate": cmd_evaluate, "figures": cmd_figures}[a.cmd](a)


if __name__ == "__main__":
    main()
