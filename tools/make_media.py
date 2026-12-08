"""Build presentation stills and videos from recorded Interventional Perception data.

Reads (read-only) the external drive mounted at /mnt and writes PNGs and MP4s next to this script.
Usage:  python make_media.py [--root /mnt]
"""
import argparse, glob, json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import imageio.v2 as imageio

ap = argparse.ArgumentParser()
ap.add_argument("--root", default="/mnt")
args = ap.parse_args()
OAK = os.path.join(args.root, "interventional-perception-oakd/data")
RS = os.path.join(args.root, "interventional-perception-laptop/data")
OUT = os.path.dirname(os.path.abspath(__file__))
ST, VI = os.path.join(OUT, "stills"), os.path.join(OUT, "videos")

plt.rcParams.update({"font.size": 11, "axes.titlesize": 12, "figure.dpi": 150,
                     "axes.spines.top": False, "axes.spines.right": False})
ON_C, OFF_C = "#d9534f", "#2b6cb0"


def load(p):
    return np.load(p, allow_pickle=True)


def frame_state(frames):
    """Emitter state from image content: a frame is 'on' if brighter than the mean of its two
    neighbours (robust to auto-exposure drift, unlike a global threshold)."""
    m = frames.reshape(len(frames), -1).mean(1)
    p = np.pad(m, 1, mode="reflect")
    return m, m > (p[:-2] + p[2:]) / 2


def save(fig, name):
    fig.savefig(os.path.join(ST, name), bbox_inches="tight")
    fig.savefig(os.path.join(ST, name.rsplit(".", 1)[0] + ".pdf"), bbox_inches="tight")  # vector copy for the report
    plt.close(fig)
    print("still ", name)


def to_rgb(g):
    return np.repeat(g[..., None], 3, -1)


def depth_rgb(d, lo, hi):
    """Metres -> turbo colormap, invalid (0) pixels black."""
    x = np.clip((d - lo) / (hi - lo), 0, 1)
    rgb = (plt.cm.turbo(x)[..., :3] * 255).astype(np.uint8)
    rgb[d <= 0] = 0
    return rgb


def label(img, text, scale=2):
    """Burn a text label into the top-left of an RGB uint8 image (via matplotlib, no cv2)."""
    h, w = img.shape[:2]
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.imshow(img); ax.axis("off")
    ax.text(8, 8, text, color="white", fontsize=6 * scale, va="top", ha="left",
            bbox=dict(facecolor="black", alpha=0.6, pad=3, edgecolor="none"))
    fig.canvas.draw()
    out = np.asarray(fig.canvas.buffer_rgba())[..., :3].copy()
    plt.close(fig)
    return out


def write_video(name, frames, fps):
    path = os.path.join(VI, name)
    with imageio.get_writer(path, fps=fps, codec="libx264", quality=8,
                            macro_block_size=16, ffmpeg_params=["-pix_fmt", "yuv420p"]) as w:
        for f in frames:
            w.append_data(f)
    print("video ", name, f"({len(frames)} frames @ {fps} fps)")


def pad16(img):
    h, w = img.shape[:2]
    return np.pad(img, ((0, (-h) % 16), (0, (-w) % 16), (0, 0)))


# ---------------------------------------------------------------- 1. OAK-D strobe go/no-go
bench = {
    "pattern (dot projector), auto exposure": "oakd_pattern_20261118_174832.npz",
    "flood LED, auto exposure": "oakd_flood_20261118_175127.npz",
    "pattern, 8 ms, ISO 100": "oakd_iso100_pattern_20261118_175349.npz",
}
fig, axes = plt.subplots(len(bench), 2, figsize=(9, 3.0 * len(bench)))
for row, (title, fn) in zip(axes, bench.items()):
    d = load(os.path.join(OAK, "bench", fn)); f = d["frames"]
    m, on = frame_state(f)
    i_on = np.where(on)[0][len(on) // 4]; i_off = np.where(~on)[0][len(on) // 4]
    for ax, i, s in ((row[0], i_on, "emitter ON"), (row[1], i_off, "emitter OFF")):
        ax.imshow(f[i], cmap="gray", vmin=0, vmax=255); ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"{title}\n{s}  (frame {d['frame_numbers'][i]}, mean {m[i]:.0f})")
fig.suptitle("OAK-D Pro on TurtleBot4: per-frame emitter strobe, matte wall at 1.0 m (Nov 18)", y=1.0)
save(fig, "01_oakd_strobe_on_off.png")

# brightness trace: proves alternation, 0 slips
fig, axes = plt.subplots(len(bench), 1, figsize=(10, 2.2 * len(bench)), sharex=True)
for ax, (title, fn) in zip(axes, bench.items()):
    d = load(os.path.join(OAK, "bench", fn)); f = d["frames"]
    m, on = frame_state(f); t = d["timestamps_s"] - d["timestamps_s"][0]
    slips = int((on[1:] == on[:-1]).sum())
    ax.plot(t, m, color="0.6", lw=0.6)
    ax.scatter(t[on], m[on], s=4, color=ON_C, label="on"); ax.scatter(t[~on], m[~on], s=4, color=OFF_C, label="off")
    ax.set_ylabel("mean px"); ax.set_title(f"{title}: 600 frames, {slips} slips", loc="left")
axes[0].legend(loc="upper right", markerscale=3, frameon=False)
axes[-1].set_xlabel("time (s)")
fig.tight_layout(); save(fig, "02_oakd_strobe_trace.png")

# zoomed trace: first 1 s
d = load(os.path.join(OAK, "bench", bench["pattern (dot projector), auto exposure"]))
m, on = frame_state(d["frames"]); t = d["timestamps_s"] - d["timestamps_s"][0]; k = t < 1.0
fig, ax = plt.subplots(figsize=(8, 2.6))
ax.step(t[k], m[k], where="mid", color="0.4")
ax.scatter(t[k][on[k]], m[k][on[k]], color=ON_C, zorder=3, label="emitter on")
ax.scatter(t[k][~on[k]], m[k][~on[k]], color=OFF_C, zorder=3, label="emitter off")
ax.set_xlabel("time (s)"); ax.set_ylabel("mean pixel")
ax.set_title("Strobe at 30 fps = 15 on/off pairs per second (first second shown)", loc="left")
ax.legend(frameon=False); fig.tight_layout(); save(fig, "03_oakd_strobe_first_second.png")

# Video: strobe playback, real time and 1/6 slow motion
for fn, tag in ((bench["pattern (dot projector), auto exposure"], "pattern"),
                (bench["flood LED, auto exposure"], "flood")):
    d = load(os.path.join(OAK, "bench", fn)); f = d["frames"]; m, on = frame_state(f)
    vids = []
    for i in range(0, 120):  # 4 s of data
        vids.append(pad16(label(to_rgb(f[i]), f"OAK-D {tag} strobe   frame {i:03d}   emitter {'ON ' if on[i] else 'OFF'}")))
    write_video(f"01_oakd_{tag}_strobe_slowmo.mp4", vids, fps=5)
    write_video(f"01_oakd_{tag}_strobe_realtime.mp4", [pad16(to_rgb(x)) for x in f], fps=30)

# ---------------------------------------------------------------- 2. OAK-D depth: dots on vs off
wf = sorted(glob.glob(os.path.join(OAK, "oakd_v0/wall/wall_d1.07*_8000.npz")))[0]
d = load(wf); dep = d["depth"].astype(float) * float(d["depth_scale"]); on = d["emitter_on"].astype(bool)
i_on, i_off = np.where(on)[0][0], np.where(~on)[0][0]
fig, ax = plt.subplots(2, 2, figsize=(9, 6))
for c, i, s in ((0, i_on, "dots ON"), (1, i_off, "dots OFF")):
    ax[0, c].imshow(d["left"][i], cmap="gray"); ax[0, c].set_title(f"left mono, {s}")
    im = ax[1, c].imshow(np.where(dep[i] > 0, dep[i], np.nan), cmap="turbo", vmin=0.8, vmax=1.6)
    h, w = dep.shape[1:]
    ctr = dep[on if c == 0 else ~on][:, h // 3:2 * h // 3, w // 3:2 * w // 3]
    ax[1, c].set_title(f"stereo depth, {s}\nvalid: {100 * (dep[i] > 0).mean():.0f}% frame, "
                       f"{100 * (ctr > 0).mean():.0f}% centre third")
for a in ax.flat: a.set_xticks([]); a.set_yticks([])
fig.colorbar(im, ax=ax[1, :], shrink=0.8, label="depth (m)")
fig.suptitle("Plain wall, 1.07 m (LiDAR): without the dots, stereo has nothing to match")
save(fig, "04_oakd_depth_dots_on_off.png")

# depth-scale check vs LiDAR ground truth
pts = [("1.00 m tape", 1.00, 1.123), ("0.895 m tape+odom", 0.895, 0.997), ("1.066 m LiDAR fit", 1.066, 1.161)]
fig, ax = plt.subplots(figsize=(6, 3.2))
x = np.arange(len(pts))
ax.bar(x - 0.18, [p[1] for p in pts], 0.36, color="0.6", label="reference")
ax.bar(x + 0.18, [p[2] for p in pts], 0.36, color=OFF_C, label="OAK-D stereo median")
for xi, p in zip(x, pts):
    ax.text(xi + 0.18, p[2] + 0.01, f"+{100 * (p[2] / p[1] - 1):.0f}%", ha="center", fontsize=9)
ax.set_xticks(x, [p[0] for p in pts]); ax.set_ylabel("distance (m)"); ax.set_ylim(0, 1.35)
ax.set_title("OAK-D depth reads 9-12% long (to calibrate)", loc="left"); ax.legend(frameon=False, loc="lower right")
fig.tight_layout(); save(fig, "05_oakd_depth_scale.png")

# ---------------------------------------------------------------- 3. RealSense: glass door vs open doorway
def rs_station(surface, dist, ang="+0"):
    fs = sorted(glob.glob(os.path.join(RS, f"campus_v0/{surface}/{surface}_d{dist}_a{ang}_*_8000.npz")))
    return load(fs[-1]), os.path.basename(fs[-1])

pairs = [("glass", "2.00"), ("real", "2.00")]
fig, ax = plt.subplots(len(pairs), 4, figsize=(16, 3.2 * len(pairs)))
for row, (s, dist) in zip(ax, pairs):
    d, fn = rs_station(s, dist); on = d["emitter_on"].astype(bool)
    L = d["left"].astype(float); i_on, i_off = np.where(on)[0][0], np.where(~on)[0][0]
    diff = L[on].mean(0) - L[~on].mean(0)
    dep = d["depth"][i_on].astype(float) * float(d["depth_scale"])
    row[0].imshow(d["color"][i_off]); row[0].set_title(f"{s} @ {dist} m: colour")
    row[1].imshow(L[i_on], cmap="gray", vmin=0, vmax=255); row[1].set_title("IR left, emitter ON")
    row[2].imshow(diff, cmap="magma", vmin=0, vmax=np.percentile(diff, 99.9)); row[2].set_title("ON - OFF (what the emitter adds)")
    row[3].imshow(np.where(dep > 0, dep, np.nan), cmap="turbo", vmin=0, vmax=6); row[3].set_title("stereo depth (0-6 m)")
    for a in row: a.set_xticks([]); a.set_yticks([])
fig.suptitle("RealSense D435i, Nov 2: glass door vs the same doorway open", y=1.0)
fig.tight_layout(); save(fig, "06_realsense_glass_vs_open.png")

# glass at several distances / angles: the emitter's own reflection
specs = [("1.00", "+0"), ("2.00", "+0"), ("3.00", "+0"), ("2.00", "+20"), ("2.00", "+40")]
fig, ax = plt.subplots(1, len(specs), figsize=(4 * len(specs), 3.2))
for a, (dist, ang) in zip(ax, specs):
    d, fn = rs_station("glass", dist, ang); on = d["emitter_on"].astype(bool); L = d["left"].astype(float)
    diff = L[on].mean(0) - L[~on].mean(0)
    a.imshow(diff, cmap="magma", vmin=0, vmax=np.percentile(diff, 99.9))
    a.set_title(f"glass {dist} m, {ang} deg"); a.set_xticks([]); a.set_yticks([])
fig.suptitle("Glass, emitter ON - OFF: look for the emitter's own reflection (expected at 2x the plane distance, head-on only)", y=1.02)
fig.tight_layout(); save(fig, "07_realsense_glass_glint_sweep.png")

# Video: glass station, colour | IR | depth, alternating frames, slow
for s in ("glass", "real"):
    d, fn = rs_station(s, "2.00"); on = d["emitter_on"].astype(bool)
    vids = []
    for i in range(len(on)):
        dep = d["depth"][i].astype(float) * float(d["depth_scale"])
        top = np.concatenate([d["color"][i], to_rgb(d["left"][i]), depth_rgb(dep, 0, 6)], 1)
        top = top[:, ::2][::2]  # half size: 3 x 424 wide
        vids.append(pad16(label(top, f"{s} @ 2 m   colour | IR | depth   emitter {'ON ' if on[i] else 'OFF'}", scale=1.5)))
    write_video(f"02_realsense_{s}_2m_strobe.mp4", vids, fps=4)

# ---------------------------------------------------------------- 4. TurtleBot4 stations, Dec 4 2026
R4 = os.path.join(OUT, "robot_data_20261204")
EDGE = 32  # left columns show the robot's own body; excluded from the glint search
st4 = [("mirror", "mirror_d1.00_a+0_bright_20261204_180607", "mirror, head-on"),
       ("mirror", "mirror_d1.00_a+35_bright_20261204_181344", "mirror, 35 deg"),
       ("glass", "glass_d1.00_a+0_bright_20261204_181805", "glass door, closed"),
       ("real", "real_d1.00_a+0_bright_20261204_182236", "same door, open"),
       ("screen", "screen_d1.00_a+0_bright_20261204_183221", "laptop screen, video on")]
rows = []
fig, ax = plt.subplots(len(st4), 3, figsize=(11, 2.6 * len(st4)))
for row, (s, stem, title) in zip(ax, st4):
    sh = load(os.path.join(R4, "oakd_v0", s, stem + "_1000.npz")); lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz"))
    on = sh["emitter_on"].astype(bool); df = sh["left"][on].astype(float).mean(0) - sh["left"][~on].astype(float).mean(0)
    df[:, :EDGE] = 0
    y, x = np.unravel_index(df.argmax(), df.shape); bg = np.percentile(df[:, EDGE:], 99.9)
    on8 = lg["emitter_on"].astype(bool); dep = lg["depth"].astype(float) * float(lg["depth_scale"])
    h, w = dep.shape[1:]; c = dep[on8][:, h // 3:2 * h // 3, w // 3:2 * w // 3]; v = c[c > 0]
    rows.append((title, df.max(), df.max() / bg, np.median(v)))
    row[0].imshow(lg["left"][np.where(~on8)[0][0]], cmap="gray"); row[0].set_title(f"{title}: left IR")
    row[1].imshow(df, cmap="magma", vmin=0, vmax=255)
    if df.max() / bg > 3: row[1].plot(x, y, "o", mfc="none", mec="cyan", ms=14, mew=1.5)
    row[1].set_title(f"1 ms ON-OFF: peak {df.max():.0f} ({df.max() / bg:.1f}x background)")
    row[2].imshow(np.where(dep[np.where(on8)[0][0]] > 0, dep[np.where(on8)[0][0]], np.nan), cmap="turbo", vmin=0, vmax=8)
    row[2].set_title(f"stereo depth 0-8 m, centre median {np.median(v):.2f} m")
    for a in row: a.axis("off")
fig.suptitle("TurtleBot4 OAK-D Pro, Dec 4: surfaces at ~1 m (cyan = emitter's own reflection)", y=1.0)
fig.tight_layout(); save(fig, "08_robot_stations_dec4.png")
with open(os.path.join(ST, "08_robot_stations_dec4.csv"), "w") as f:
    f.write("station,glint_peak,glint_over_bg,stereo_centre_median_m\n")
    for r in rows: f.write(f"{r[0]},{r[1]:.0f},{r[2]:.1f},{r[3]:.3f}\n")
print("table", rows)


def scan(path):
    """Mean of all scans in a `ros2 topic echo --full-length` dump -> (angles, ranges) in the robot frame."""
    t = open(path).read(); out = []
    for b in t.split("---"):
        if "ranges:" not in b: continue
        amin = float(b.split("angle_min: ")[1].split()[0]); inc = float(b.split("angle_increment: ")[1].split()[0])
        rr = b.split("ranges:")[1].split("intensities:")[0]
        r = np.array([float(x.strip("- ").replace(".inf", "inf").replace(".nan", "nan")) for x in rr.strip().splitlines()])
        out.append((amin + np.arange(len(r)) * inc + np.pi / 2, r))  # rplidar_link yawed: robot forward = -pi/2 in the scan
    n = min(len(r) for _, r in out); A = out[0][0][:n]; R = np.stack([r[:n] for _, r in out])
    R[~np.isfinite(R)] = np.nan
    return A, np.nanmedian(R, 0), np.isfinite(R).mean(0)

import warnings; warnings.filterwarnings("ignore")
lid = [("glass door closed", "glass_d1.0_a0_20261204_181851.txt", ON_C), ("same door open", "real_d1.0_a0_20261204_182203.txt", OFF_C)]
fig, axs = plt.subplots(1, 2, figsize=(11, 4.6))
for name, fn, col in lid:
    A, R, ok = scan(os.path.join(R4, "lidar", fn))
    x, y = R * np.cos(A), R * np.sin(A)
    axs[0].scatter(y * -1, x, s=3, color=col, label=name)
    fw = np.abs(np.remainder(A + np.pi, 2 * np.pi) - np.pi) < np.radians(5)
    print("lidar", name, f"forward +-5 deg median {np.nanmedian(R[fw]):.3f} m, return rate {100 * ok[fw].mean():.0f}%")
    bdeg = np.degrees(np.remainder(A + np.pi, 2 * np.pi) - np.pi); o = np.argsort(bdeg)
    axs[1].plot(bdeg[o], ok[o] * 100, color=col, label=name, lw=1)
axs[0].plot(0, 0, "k^", ms=10); axs[0].axhline(1.0, color="0.5", ls="--", lw=1); axs[0].text(1.6, 1.03, "glass plane ~1 m", color="0.4", fontsize=9)
axs[0].set_xlim(-3, 3); axs[0].set_ylim(-1, 5); axs[0].set_aspect("equal"); axs[0].set_xlabel("left - right (m)"); axs[0].set_ylabel("forward (m)")
axs[0].set_title("RPLIDAR top view (median of ~70 scans)", loc="left"); axs[0].legend(frameon=False, loc="upper left", markerscale=4)
axs[1].set_xlim(-60, 60); axs[1].set_xlabel("bearing (deg, 0 = forward)"); axs[1].set_ylabel("scans with a return (%)")
axs[1].set_title("Return rate by bearing", loc="left")
fig.suptitle("The LiDAR sees through the closed glass door: same range as the open doorway"); fig.tight_layout()
save(fig, "09_lidar_glass_vs_open.png")

# robot videos: IR | depth, alternating, slow
for s, stem, title in st4[:3] + st4[4:]:
    lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz")); on = lg["emitter_on"].astype(bool)
    dep = lg["depth"].astype(float) * float(lg["depth_scale"]); vids = []
    for i in range(len(on)):
        fr = np.concatenate([to_rgb(lg["left"][i]), depth_rgb(dep[i], 0, 8)], 1)
        vids.append(pad16(label(fr, f"TurtleBot4 OAK-D, {title}   IR | depth   emitter {'ON ' if on[i] else 'OFF'}", scale=1.6)))
    write_video(f"03_robot_{s}_{'angled' if '+35' in stem else 'headon'}_dec4.mp4", vids, fps=4)

# ---------------------------------------------------------------- 5. Virtual-source depth of the glint
# A planar reflector at perpendicular distance d images the robot's own emitter as a virtual source at 2d.
# We triangulate the glint from its sub-pixel position in the left and right on-off images and compare
# with the surface distance. DEPTH_BIAS: OAK-D stereo reads 9% long vs the LiDAR wall fit (1.161 / 1.066 m, Nov 18).
DEPTH_BIAS = 1.161 / 1.066
CAM_AHEAD_OF_LIDAR = 0.02  # base_link x: rplidar -0.040, left camera -0.060: the camera sits 2 cm further back, so lens-to-surface = LiDAR range + 0.02


def centroid(img, x, y, r=4):
    w = img[y - r:y + r + 1, x - r:x + r + 1].clip(0); yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return x + (w * xx).sum() / w.sum(), y + (w * yy).sum() / w.sum()


def glint_depths(npz):
    d = load(npz); on = d["emitter_on"].astype(bool); fx = float(d["fx"]); B = float(d["baseline_m"]); zs = []
    for i in np.where(on)[0]:
        j = i + 1 if i + 1 < len(on) and not on[i + 1] else i - 1
        a = d["left"][i].astype(float) - d["left"][j].astype(float); b = d["right"][i].astype(float) - d["right"][j].astype(float)
        a[:, :EDGE] = 0; b[:, :EDGE] = 0
        ya, xa = np.unravel_index(a.argmax(), a.shape); yb, xb = np.unravel_index(b.argmax(), b.shape)
        if abs(ya - yb) < 4 and 0 < xa - xb < 60:  # same epipolar row, plausible disparity
            zs.append(fx * B / (centroid(a, xa, ya)[0] - centroid(b, xb, yb)[0]))
    return np.array(zs)


def lidar_plane(fn):
    A, R, _ = scan(os.path.join(R4, "lidar", fn)); fwd, lat = R * np.cos(A), R * np.sin(A)
    m = (np.abs(lat) < 0.6) & (fwd > 0.5) & (fwd < 1.5)
    return float(np.nanmedian(fwd[m])) + CAM_AHEAD_OF_LIDAR


scr = load(os.path.join(R4, "oakd_v0/screen/screen_d1.00_a+0_bright_20261204_183221_8000.npz"))
sd = scr["depth"].astype(float) * float(scr["depth_scale"]); son = scr["emitter_on"].astype(bool)
ring = sd[son][:, 250 - 40:250 + 41, 357 - 40:357 + 41]; screen_plane = float(np.median(ring[ring > 0])) / DEPTH_BIAS
vs = [("mirror, head-on", "mirror/mirror_d1.00_a+0_bright_20261204_180607_1000.npz", lidar_plane("mirror_d1.0_a0_20261204_181006.txt"), "LiDAR"),
      ("glass door, closed", "glass/glass_d1.00_a+0_bright_20261204_181805_1000.npz", lidar_plane("glass_d1.0_a0_20261204_181851.txt"), "LiDAR"),
      ("glossy laptop screen", "screen/screen_d1.00_a+0_bright_20261204_183221_1000.npz", screen_plane, "stereo (bias-corrected)")]
with open(os.path.join(ST, "10_virtual_source.csv"), "w") as f:
    f.write("station,n_pairs,glint_Z_raw_median,glint_Z_raw_iqr,glint_Z_corrected,surface_d,surface_source,ratio\n")
    for name, p, dplane, src in vs:
        z = glint_depths(os.path.join(R4, "oakd_v0", p)); zc = np.median(z) / DEPTH_BIAS
        row = (name, len(z), np.median(z), np.percentile(z, 75) - np.percentile(z, 25), zc, dplane, src, zc / dplane)
        f.write("%s,%d,%.3f,%.3f,%.3f,%.3f,%s,%.2f\n" % row); print("virtual", row)

# ---------------------------------------------------------------- 6. Beauty figure (report page 1)
bg = [("glass", "glass_d1.00_a+0_bright_20261204_181805", "(a) Closed glass door", "LiDAR 4.40 m  ·  stereo 6.87 m", ON_C),
      ("real", "real_d1.00_a+0_bright_20261204_182236", "(b) Same door, open", "LiDAR 4.44 m  ·  stereo 6.50 m", OFF_C),
      ("glass", "glass_d1.00_a+0_bright_20261204_181805", "(c) Our own light, on $-$ off", "glint: a reflector at 1.0 m", "#2e7d32")]
fig, ax = plt.subplots(1, 3, figsize=(10.5, 2.55))
for a, (s, stem, t, sub, col) in zip(ax, bg):
    if t.startswith("(c)"):
        sh = load(os.path.join(R4, "oakd_v0", s, stem + "_1000.npz")); on = sh["emitter_on"].astype(bool)
        df = sh["left"][on].astype(float).mean(0) - sh["left"][~on].astype(float).mean(0); df[:, :EDGE] = 0
        from scipy.ndimage import gaussian_filter
        lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz"))
        base = lg["left"][np.where(~lg["emitter_on"].astype(bool))[0][0]].astype(float) / 255 * 0.55
        glow = np.clip(gaussian_filter(np.clip(df, 0, None) / 40, 2.5) * 5, 0, 1)
        rgb = np.stack([base] * 3, -1) * (1 - glow[..., None]) + plt.cm.inferno(glow)[..., :3] * glow[..., None]
        a.imshow(rgb); y, x = np.unravel_index(df.argmax(), df.shape)
        a.plot(x, y, "o", mfc="none", mec="#E4F000", ms=18, mew=2)
    else:
        lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz"))
        a.imshow(lg["left"][np.where(~lg["emitter_on"].astype(bool))[0][0]], cmap="gray")
    a.set_title(t, fontsize=11, loc="left"); a.axis("off")
    a.text(0.02, 0.03, sub, transform=a.transAxes, fontsize=10, color="white", fontweight="bold",
           bbox=dict(facecolor=col, alpha=0.85, pad=3, edgecolor="none"))
fig.tight_layout(pad=0.3); save(fig, "00_beauty.png")


def glint_overlay(ax, s, stem):
    from scipy.ndimage import gaussian_filter
    sh = load(os.path.join(R4, "oakd_v0", s, stem + "_1000.npz")); on = sh["emitter_on"].astype(bool)
    df = sh["left"][on].astype(float).mean(0) - sh["left"][~on].astype(float).mean(0); df[:, :EDGE] = 0
    lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz"))
    base = lg["left"][np.where(~lg["emitter_on"].astype(bool))[0][0]].astype(float) / 255 * 0.55
    glow = np.clip(gaussian_filter(np.clip(df, 0, None) / 40, 2.5) * 5, 0, 1)
    ax.imshow(np.stack([base] * 3, -1) * (1 - glow[..., None]) + plt.cm.inferno(glow)[..., :3] * glow[..., None])
    y, x = np.unravel_index(df.argmax(), df.shape); ax.plot(x, y, "o", mfc="none", mec="#E4F000", ms=12, mew=1.6)


def plain(ax, s, stem):
    lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz"))
    ax.imshow(lg["left"][np.where(~lg["emitter_on"].astype(bool))[0][0]], cmap="gray")


# one-column beauty figure for the IEEE template: passive sensors vs. our own light, glass and mirror
GL, OP, MI = "glass_d1.00_a+0_bright_20261204_181805", "real_d1.00_a+0_bright_20261204_182236", "mirror_d1.00_a+0_bright_20261204_180607"
panels = [(lambda a: plain(a, "glass", GL), "(a) Glass door closed", "LiDAR 4.40 m, stereo 6.87 m", ON_C),
          (lambda a: plain(a, "real", OP), "(b) Same door open", "LiDAR 4.44 m, stereo 6.50 m", OFF_C),
          (lambda a: glint_overlay(a, "glass", GL), "(c) Own light on closed door", "glint at 2.2 m = 2 x 1.0 m", "#2e7d32"),
          (lambda a: glint_overlay(a, "mirror", MI), "(d) Own light on a mirror", "stereo 7.07 m; glint at 2.1 x 1.07 m", "#2e7d32")]
fig, ax = plt.subplots(2, 2, figsize=(3.5, 2.55))
for a, (draw, t, sub, col) in zip(ax.flat, panels):
    draw(a); a.axis("off"); a.set_title(t, fontsize=6.5, loc="left", pad=2)
    a.text(0.02, 0.04, sub, transform=a.transAxes, fontsize=5.6, color="white", fontweight="bold",
           bbox=dict(facecolor=col, alpha=0.88, pad=1.5, edgecolor="none"))
fig.subplots_adjust(left=0.005, right=0.995, top=0.94, bottom=0.005, wspace=0.03, hspace=0.14)
save(fig, "00_beauty_col.png")

# compact station grid for the IEEE template (3 rows x 5 stations)
fig, ax = plt.subplots(3, len(st4), figsize=(7.1, 2.75))
for c, (s, stem, title) in enumerate(st4):
    sh = load(os.path.join(R4, "oakd_v0", s, stem + "_1000.npz")); lg = load(os.path.join(R4, "oakd_v0", s, stem + "_8000.npz"))
    on = sh["emitter_on"].astype(bool); df = sh["left"][on].astype(float).mean(0) - sh["left"][~on].astype(float).mean(0); df[:, :EDGE] = 0
    on8 = lg["emitter_on"].astype(bool); dep = lg["depth"].astype(float) * float(lg["depth_scale"])
    y, x = np.unravel_index(df.argmax(), df.shape); bgl = np.percentile(df[:, EDGE:], 99.9)
    ax[0, c].imshow(lg["left"][np.where(~on8)[0][0]], cmap="gray"); ax[0, c].set_title(title, fontsize=7.5, pad=2)
    ax[1, c].imshow(np.clip(df, 0, 255), cmap="magma", vmin=0, vmax=255)
    if df.max() >= 100: ax[1, c].plot(x, y, "o", mfc="none", mec="cyan", ms=9, mew=1.2)
    ax[1, c].text(0.03, 0.06, f"peak {df.max():.0f}", transform=ax[1, c].transAxes, fontsize=7, color="white")
    ax[2, c].imshow(np.where(dep[np.where(on8)[0][0]] > 0, dep[np.where(on8)[0][0]], np.nan), cmap="turbo", vmin=0, vmax=8)
    for r in range(3): ax[r, c].axis("off")
for r, lab in enumerate(["IR image", "on $-$ off, 1 ms", "stereo 0-8 m"]):
    ax[r, 0].text(-0.04, 0.5, lab, transform=ax[r, 0].transAxes, rotation=90, va="center", ha="right", fontsize=7.5)
fig.subplots_adjust(left=0.03, right=0.995, top=0.93, bottom=0.005, wspace=0.03, hspace=0.06)
save(fig, "08b_stations_compact.png")

print("done ->", OUT)
