"""Overview figure (proposal Fig. 1 stages): 1 Hypotheses -> 2 Choose experiment -> 3 Run and compare -> 4 Provenance costmap.
Plain academic style: white panels, thin grey outlines, labels on arrows, two lightly filled modules. Real robot data.
Writes stills/00_overview.pdf (report) and .png."""
import os, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Polygon
from scipy.ndimage import gaussian_filter, binary_dilation

HERE = os.path.dirname(os.path.abspath(__file__)); R4 = os.path.join(HERE, "robot_data_20261204")
GL = "glass_d1.00_a+0_bright_20261204_181805"
INK, GREY, LINE = "#222222", "#666666", "#9A9A9A"
TEAL, TEAL_BG = "#2F7F73", "#EEF6F4"
ORANGE, ORANGE_BG = "#D39B45", "#FCF1DE"
GLASS, RED, AMBER = "#2F7F73", "#B03A2E", "#E0A040"
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 6.5, "mathtext.fontset": "custom",
                     "mathtext.it": "Liberation Sans:italic", "mathtext.rm": "Liberation Sans", "pdf.fonttype": 42})

# ------------------------------------------------------------------ data
lg = np.load(os.path.join(R4, "oakd_v0/glass", GL + "_8000.npz")); sh = np.load(os.path.join(R4, "oakd_v0/glass", GL + "_1000.npz"))
on8 = lg["emitter_on"].astype(bool); ion, ioff = np.where(on8)[0][2], np.where(~on8)[0][2]
on1 = sh["emitter_on"].astype(bool)
df = sh["left"][on1].astype(float).mean(0) - sh["left"][~on1].astype(float).mean(0); df[:, :32] = 0
gy, gx = np.unravel_index(df.argmax(), df.shape)
base = lg["left"][ioff].astype(float) / 255
glow = np.clip(gaussian_filter(np.clip(df, 0, None) / 40, 2.5) * 5, 0, 1)
reveal = np.stack([base * 0.5] * 3, -1) * (1 - glow[..., None]) + plt.cm.inferno(glow)[..., :3] * glow[..., None]
t = open(os.path.join(R4, "lidar/glass_d1.0_a0_20261204_181851.txt")).read(); pts = []
for b in t.split("---"):
    if "ranges:" not in b: continue
    amin = float(b.split("angle_min: ")[1].split()[0]); inc = float(b.split("angle_increment: ")[1].split()[0])
    r = np.array([float(v.strip("- ").replace(".inf", "inf").replace(".nan", "nan")) for v in b.split("ranges:")[1].split("intensities:")[0].strip().splitlines()])
    A = amin + np.arange(len(r)) * inc + np.pi / 2; ok = np.isfinite(r); pts.append(np.c_[-r[ok] * np.sin(A[ok]), r[ok] * np.cos(A[ok])])
P = np.concatenate(pts)

# ------------------------------------------------------------------ canvas (inches)
FW, FH = 7.16, 2.7
fig = plt.figure(figsize=(FW, FH), dpi=300)
X = lambda x: x / FW; Y = lambda y: y / FH


def box(x, y, w, h, fc="white", ec=LINE, lw=0.7, ls="-", r=0.05, z=1):
    fig.add_artist(FancyBboxPatch((X(x), Y(y)), X(w), Y(h), boxstyle=f"round,pad=0,rounding_size={r / FW}", fc=fc, ec=ec, lw=lw, ls=ls,
                                  transform=fig.transFigure, zorder=z))


def txt(x, y, s, size=6.5, color=INK, weight="normal", ha="center", va="center", style="normal", z=6):
    fig.text(X(x), Y(y), s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, fontstyle=style, zorder=z)


ARROW = "#4A4A4A"


def arrow(p, q, color=ARROW, lw=1.0, conn="arc3", ls="-"):
    """Straight connector with a solid triangular head, as in Google Drawings."""
    fig.add_artist(FancyArrowPatch((X(p[0]), Y(p[1])), (X(q[0]), Y(q[1])), transform=fig.transFigure,
                                   arrowstyle="-|>,head_length=0.55,head_width=0.3", mutation_scale=7, color=color, lw=lw,
                                   connectionstyle=conn, ls=ls, zorder=6, shrinkA=0, shrinkB=0))


def elbow(points, color=ARROW, lw=1.0):
    """Elbow connector: straight segments through the given points, arrowhead on the last one."""
    from matplotlib.lines import Line2D
    xs_, ys_ = zip(*points[:-1])
    fig.add_artist(Line2D([X(v) for v in xs_], [Y(v) for v in ys_], transform=fig.transFigure, color=color, lw=lw, zorder=6,
                          solid_joinstyle="miter", solid_capstyle="butt"))
    arrow(points[-2], points[-1], color, lw)


def image(x, y, w, h, img, cmap=None, **kw):
    ax = fig.add_axes([X(x), Y(y), X(w), Y(h)], zorder=4); ax.imshow(img, cmap=cmap, aspect="auto", **kw); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values(): s.set_color("#BBBBBB"); s.set_linewidth(0.4)
    return ax


def panel(x, w, title):
    box(x, 0.06, w, 2.5, "white", "#B8B8B8", lw=0.8, r=0.08, z=0)
    txt(x + 0.08, 2.43, title, 7.3, GREY, "bold", ha="left")


# ------------------------------------------------------------------ 1 · Hypotheses
panel(0.04, 1.45, "1 · Hypotheses")
txt(0.765, 2.25, "input: robot facing a closed glass door", 5.6, GREY, style="italic")
image(0.13, 1.58, 0.62, 0.6, lg["left"][ioff][30:370, 130:530], "gray"); txt(0.44, 1.49, "infrared camera", 5.8, GREY)
ax = fig.add_axes([X(0.81), Y(1.58), X(0.62), Y(0.6)], zorder=4); ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values(): s.set_color("#BBBBBB"); s.set_linewidth(0.4)
ax.scatter(P[:, 0], P[:, 1], s=0.25, color="#555555", linewidths=0, rasterized=True)
ax.add_patch(Polygon([[-0.2, -0.22], [0.2, -0.22], [0, 0.22]], fc=INK)); ax.set_xlim(-2.4, 2.4); ax.set_ylim(-0.5, 4.8)
txt(1.12, 1.49, "LiDAR, top view", 5.8, GREY)
txt(0.765, 1.3, "both see open space at a closed door", 5.6, RED, style="italic")
box(0.13, 0.12, 1.3, 1.06)
txt(0.21, 1.07, "Surface hypotheses", 6.6, INK, "bold", ha="left")
PH = os.path.join(HERE, "surface_photos")


def picture_icon(ax):
    """Drawn icon for 'flat picture' (no photo captured yet; replace with surface_photos/picture.png when available)."""
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_facecolor("#EFEDE8")
    ax.add_patch(Rectangle((0.14, 0.12), 0.72, 0.78, fc="#8B6B4A", ec="none"))
    ax.add_patch(Rectangle((0.19, 0.18), 0.62, 0.66, fc="#CFE3F2", ec="none"))
    ax.add_patch(Polygon([[0.19, 0.18], [0.42, 0.55], [0.56, 0.38], [0.66, 0.5], [0.81, 0.28], [0.81, 0.18]], fc="#6E9A6A", ec="none"))
    ax.add_patch(plt.Circle((0.66, 0.7), 0.06, fc="#F2C14E", ec="none"))


tiles = [("real", "real"), ("picture", "picture"), ("screen", "screen"), ("mirror", "mirror"), ("glass", "glass")]
pos = [(0.17, 0.63), (0.585, 0.63), (1.0, 0.63), (0.3775, 0.215), (0.7925, 0.215)]
for (key, lab), (tx, ty) in zip(tiles, pos):
    fpath = os.path.join(PH, key + ".png")
    if os.path.exists(fpath):
        image(tx, ty, 0.4, 0.3, plt.imread(fpath))
    else:
        a = fig.add_axes([X(tx), Y(ty), X(0.4), Y(0.3)], zorder=4); picture_icon(a); a.set_xticks([]); a.set_yticks([])
        for sp in a.spines.values(): sp.set_color("#BBBBBB"); sp.set_linewidth(0.4)
    txt(tx + 0.2, ty - 0.06, lab, 5.8, INK)

# ------------------------------------------------------------------ 2 · Choose experiment, 3 · Run and compare
panel(1.64, 4.0, "Interventional test (ours)")
box(2.55, 1.8, 2.25, 0.52, ORANGE_BG, ORANGE, lw=0.8)
txt(3.675, 2.19, "2 · Choose experiment", 6.8, INK, "bold")
txt(3.675, 2.0, "highest expected information per unit cost", 5.9, INK)
txt(3.675, 1.87, "strobe  ·  lateral motion  ·  range scan  ·  contact", 5.6, GREY)

box(1.74, 0.17, 3.8, 1.42, TEAL_BG, TEAL, lw=0.8)
txt(1.82, 1.47, "3 · Run and compare with the physics prediction", 6.6, INK, "bold", ha="left")
# strobe pair
image(1.84, 0.62, 0.5, 0.58, lg["left"][ion][90:310, 190:480], "gray", vmin=0, vmax=255)
image(2.38, 0.62, 0.5, 0.58, lg["left"][ioff][90:310, 190:480], "gray", vmin=0, vmax=255)
txt(2.09, 0.53, "emitter on", 5.6, GREY); txt(2.63, 0.53, "off", 5.6, GREY)
txt(2.36, 0.33, "pattern strobe,\nevery other frame", 5.6, INK)
# response
ax = image(3.08, 0.62, 0.74, 0.58, reveal[60:340, 170:520]); ax.plot(gx - 170, gy - 60, "o", mfc="none", mec="#F2E600", ms=7, mew=0.9)
txt(3.45, 0.53, "on $-$ off", 5.6, GREY); txt(3.45, 0.33, "a point glint\non the door", 5.6, INK)
# prediction sketch
ax = fig.add_axes([X(4.0), Y(0.68), X(0.75), Y(0.5)], zorder=4); ax.axis("off"); ax.set_xlim(-0.3, 2.4); ax.set_ylim(-0.75, 0.5)
ax.add_patch(Rectangle((-0.2, -0.1), 0.2, 0.2, fc=INK)); ax.plot([1.0, 1.0], [-0.3, 0.42], color="#5B8FC7", lw=1.8)
ax.plot([0.0, 2.17], [0, 0], color=GREY, ls=(0, (2, 2)), lw=0.5); ax.plot(2.17, 0, "o", color="#F2E600", ms=3.2, mec=INK, mew=0.4)
ax.annotate("", xy=(1.0, -0.37), xytext=(-0.1, -0.37), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.4, mutation_scale=4)); ax.text(0.45, -0.34, "$d$", fontsize=6, ha="center", va="bottom")
ax.annotate("", xy=(2.17, -0.66), xytext=(-0.1, -0.66), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.4, mutation_scale=4)); ax.text(1.04, -0.63, "$2d$", fontsize=6, ha="center", va="bottom")
txt(4.38, 0.53, "glint depth", 5.6, GREY); txt(4.38, 0.33, "$2d$: predicted only for\nmirror and glass", 5.6, INK)
# posterior
ax = fig.add_axes([X(5.24), Y(0.62), X(0.24), Y(0.62)], zorder=4); ax.set_facecolor("none")
ax.barh(np.arange(5), [0.004, 0.004, 0.004, 0.5, 0.5], 0.6, color=["#BBBBBB"] * 3 + [TEAL, TEAL])
ax.set_yticks(np.arange(5), ["real", "picture", "screen", "mirror", "glass"], fontsize=5.2); ax.set_xticks([]); ax.set_xlim(0, 1)
ax.tick_params(length=0, pad=1.5); ax.spines[["top", "right", "bottom"]].set_visible(False); ax.spines["left"].set_linewidth(0.4); ax.invert_yaxis()
txt(5.2, 0.53, "posterior", 5.6, GREY)

arrow((2.9, 0.91), (3.06, 0.91)); arrow((3.84, 0.91), (4.0, 0.91)); arrow((4.77, 0.91), (4.86, 0.91))
elbow([(2.55, 2.06), (2.05, 2.06), (2.05, 1.59)]); txt(2.3, 2.14, "run $e^*$", 5.8, INK, style="italic")
elbow([(5.3, 1.59), (5.3, 2.06), (4.8, 2.06)]); txt(5.06, 2.14, "not decisive", 5.8, INK, style="italic")
arrow((1.43, 0.91), (1.74, 0.91))

# ------------------------------------------------------------------ 4 · Provenance costmap (same maps as the video)
def scan_points(fn):
    t_ = open(os.path.join(R4, "lidar", fn)).read(); pts_ = []
    for b_ in t_.split("---"):
        if "ranges:" not in b_: continue
        amin_ = float(b_.split("angle_min: ")[1].split()[0]); inc_ = float(b_.split("angle_increment: ")[1].split()[0])
        r_ = np.array([float(v.strip("- ").replace(".inf", "inf").replace(".nan", "nan")) for v in b_.split("ranges:")[1].split("intensities:")[0].strip().splitlines()])
        A_ = amin_ + np.arange(len(r_)) * inc_ + np.pi / 2; ok_ = np.isfinite(r_); pts_.append(np.c_[-r_[ok_] * np.sin(A_[ok_]), r_[ok_] * np.cos(A_[ok_])])
    return np.concatenate(pts_)


def costmap_rgb(Pts, kind, res=0.08, xr=(-1.6, 1.6), yr=(-0.35, 1.75)):
    """Occupancy from LiDAR (grey) plus the test's verdict at the surface 1 m ahead:
    'verified' = obstacle written by the experiment (green), 'free' = verified free (nothing added), 'imagined' = undecided (amber)."""
    xs_, ys_ = np.arange(*xr, res), np.arange(*yr, res)
    occ_ = np.zeros((len(ys_), len(xs_)), bool)
    for x_, y_ in Pts:
        i_, j_ = int((y_ - ys_[0]) / res), int((x_ - xs_[0]) / res)
        if 0 <= i_ < len(ys_) and 0 <= j_ < len(xs_): occ_[i_, j_] = True
    rgb_ = np.ones(occ_.shape + (3,)); rgb_[binary_dilation(occ_, iterations=1) & ~occ_] = 0.92; rgb_[occ_] = 0.45
    row = int((1.0 - ys_[0]) / res); c0, c1 = int((-0.5 - xs_[0]) / res), int((0.5 - xs_[0]) / res)
    if kind == "verified": rgb_[row, c0:c1] = matplotlib.colors.to_rgb(TEAL)
    if kind == "imagined": rgb_[row - 1:row + 2, c0 - 3:c1 + 3] = matplotlib.colors.to_rgb(AMBER)
    return rgb_, [xs_[0], xs_[-1] + res, ys_[0], ys_[-1] + res]


MAPS = [("glass_d1.0_a0_20261204_181851.txt", "verified", "closed glass: obstacle, verified"),
        ("real_d1.0_a0_20261204_182203.txt", "free", "open door: free, verified"),
        ("mirror_d1.0_a35_20261204_181314.txt", "imagined", "mirror turned: imagined")]
panel(5.74, 1.38, "4 · Provenance costmap")
for k, (fn, kind, lab) in enumerate(MAPS):
    rgb_, ext = costmap_rgb(scan_points(fn), kind)
    y0 = 1.62 - k * 0.72
    ax = fig.add_axes([X(5.86), Y(y0), X(1.14), Y(0.56)], zorder=4)
    ax.imshow(rgb_, origin="lower", extent=ext, interpolation="nearest", aspect="auto")
    ax.add_patch(Polygon([[-0.13, -0.17], [0.13, -0.17], [0, 0.17]], fc="#C0392B", zorder=5)); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_color("#BBBBBB"); sp.set_linewidth(0.4)
    txt(6.43, y0 - 0.075, lab, 5.5, {"verified": TEAL, "free": INK, "imagined": "#B07A20"}[kind])
txt(6.43, 2.3, "grey: LiDAR · red: robot", 5.2, GREY, style="italic")
arrow((5.54, 1.3), (5.84, 1.3))

# standalone three-panel version for the slides
fig2, axs = plt.subplots(1, 3, figsize=(9.6, 2.9), dpi=200)
for a2, (fn, kind, lab) in zip(axs, MAPS):
    rgb_, ext = costmap_rgb(scan_points(fn), kind)
    a2.imshow(rgb_, origin="lower", extent=ext, interpolation="nearest"); a2.set_xticks([]); a2.set_yticks([])
    a2.add_patch(Polygon([[-0.11, -0.14], [0.11, -0.14], [0, 0.14]], fc="#C0392B", zorder=5))
    a2.set_title(lab, fontsize=12, color={"verified": TEAL, "free": INK, "imagined": "#B07A20"}[kind])
    for sp in a2.spines.values(): sp.set_color("#BBBBBB")
fig3, axs3 = plt.subplots(3, 1, figsize=(3.6, 6.4), dpi=200)
for a3, (fn, kind, lab) in zip(axs3, MAPS):
    rgb_, ext = costmap_rgb(scan_points(fn), kind)
    a3.imshow(rgb_, origin="lower", extent=ext, interpolation="nearest"); a3.set_xticks([]); a3.set_yticks([])
    a3.add_patch(Polygon([[-0.11, -0.14], [0.11, -0.14], [0, 0.14]], fc="#C0392B", zorder=5))
    a3.set_title(lab, fontsize=12, color={"verified": TEAL, "free": INK, "imagined": "#B07A20"}[kind])
    for sp in a3.spines.values(): sp.set_color("#BBBBBB")
fig3.tight_layout(); fig3.savefig(os.path.join(HERE, "stills", "10_costmap_vertical.png")); plt.close(fig3)
fig2.tight_layout(); fig2.savefig(os.path.join(HERE, "stills", "10_costmap_three.png")); fig2.savefig(os.path.join(HERE, "stills", "10_costmap_three.pdf")); plt.close(fig2)

out = os.path.join(HERE, "stills", "00_overview")
fig.savefig(out + ".png", dpi=300); fig.savefig(out + ".pdf", dpi=300); print("wrote", out + ".png/.pdf")
