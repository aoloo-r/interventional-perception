"""Slide-sized figures for the final presentation (reads robot_data_20261204/, writes slides_figs/)."""
import os, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
R4 = os.path.join(HERE, "robot_data_20261204", "oakd_v0")
OUT = os.path.join(HERE, "slides_figs"); os.makedirs(OUT, exist_ok=True)
EDGE = 32


def st(s, stem):
    sh = np.load(os.path.join(R4, s, stem + "_1000.npz")); lg = np.load(os.path.join(R4, s, stem + "_8000.npz"))
    on = sh["emitter_on"].astype(bool)
    df = sh["left"][on].astype(float).mean(0) - sh["left"][~on].astype(float).mean(0); df[:, :EDGE] = 0
    y, x = np.unravel_index(df.argmax(), df.shape)
    on8 = lg["emitter_on"].astype(bool)
    return dict(ir=lg["left"][np.where(~on8)[0][0]], df=df, peak=df.max(), x=x, y=y,
                dep=lg["depth"][np.where(on8)[0][0]].astype(float) * float(lg["depth_scale"]))


def bare(img, path, cmap="gray", circle=None, vmin=None, vmax=None, w=6.4):
    h = w * img.shape[0] / img.shape[1]
    fig = plt.figure(figsize=(w, h), dpi=200); ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(img, cmap=cmap, vmin=vmin, vmax=vmax); ax.axis("off")
    if circle is not None:
        ax.plot(*circle, "o", mfc="none", mec="#E4F000", ms=26, mew=3)
    fig.savefig(path); plt.close(fig); print(path)


M = st("mirror", "mirror_d1.00_a+0_bright_20261204_180607")
MA = st("mirror", "mirror_d1.00_a+35_bright_20261204_181344")
G = st("glass", "glass_d1.00_a+0_bright_20261204_181805")
O = st("real", "real_d1.00_a+0_bright_20261204_182236")
S = st("screen", "screen_d1.00_a+0_bright_20261204_183221")

# Title / beauty: mirror IR with the glint (on-off) overlaid in hot colours
ir = M["ir"].astype(float) / 255
glow = np.clip(M["df"] / 60, 0, 1)
from scipy.ndimage import gaussian_filter
glow = np.clip(gaussian_filter(glow, 3) * 6, 0, 1)
rgb = np.stack([ir] * 3, -1) * 0.85
hot = plt.cm.inferno(glow)[..., :3]
rgb = rgb * (1 - glow[..., None]) + hot * glow[..., None]
bare(rgb, os.path.join(OUT, "title_mirror_glint.png"), circle=(M["x"], M["y"]))

# IR + depth tiles for each station
for name, d in (("mirror", M), ("mirror35", MA), ("glass", G), ("open", O), ("screen", S)):
    bare(d["ir"], os.path.join(OUT, f"ir_{name}.png"),
         circle=(d["x"], d["y"]) if name in ("mirror", "glass", "screen") else None)
    bare(np.clip(d["df"], 0, 255), os.path.join(OUT, f"glint_{name}.png"), cmap="magma", vmin=0, vmax=255,
         circle=(d["x"], d["y"]) if name in ("mirror", "glass", "screen") else None)
    bare(np.where(d["dep"] > 0, d["dep"], np.nan), os.path.join(OUT, f"depth_{name}.png"), cmap="turbo", vmin=0, vmax=8)

# depth colourbar strip
fig, ax = plt.subplots(figsize=(4, 0.5), dpi=200)
fig.colorbar(plt.cm.ScalarMappable(norm=plt.Normalize(0, 8), cmap="turbo"), cax=ax, orientation="horizontal")
ax.set_xlabel("stereo depth (m)", fontsize=9); ax.tick_params(labelsize=8)
fig.savefig(os.path.join(OUT, "depth_cbar.png"), bbox_inches="tight"); plt.close(fig)
print({k: round(float(v["peak"])) for k, v in (("mirror", M), ("mirror35", MA), ("glass", G), ("open", O), ("screen", S))})
