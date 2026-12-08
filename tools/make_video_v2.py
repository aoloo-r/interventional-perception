"""Project video in the VAP-TAMP style (1920x1080, 30 fps, ~2:57, silent for voice-over).
White title card -> full-screen robot footage with a speed label, a picture-in-picture inset (top right),
a light-blue 'reasoning' caption (top left) and a light-blue step bar (bottom left) -> results card -> 'Thank you'.
Main view = the robot's own infrared camera (strobing). Run: python make_video_v2.py  (see NARRATION_v2.md)."""
import os, textwrap, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, binary_dilation
import imageio.v2 as imageio

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
R4 = os.path.join(ROOT, "robot_data_20261204")
W, H, FPS = 1920, 1080, 30
CAP_BG = (190, 220, 238, 215)          # light blue, as in the reference video
INK = (25, 30, 35)
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONTB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
F = lambda s, b=False: ImageFont.truetype(FONTB if b else FONT, s)
EDGE = 32
GREEN, AMBER, GREY = "#2F7F73", "#E0A040", "#737373"

# ------------------------------------------------------------------ station data
ST = {
    "glass":   ("glass", "glass_d1.00_a+0_bright_20261204_181805", "glass_d1.0_a0_20261204_181851.txt"),
    "open":    ("real", "real_d1.00_a+0_bright_20261204_182236", "real_d1.0_a0_20261204_182203.txt"),
    "mirror":  ("mirror", "mirror_d1.00_a+0_bright_20261204_180607", "mirror_d1.0_a0_20261204_181006.txt"),
    "screen":  ("screen", "screen_d1.00_a+0_bright_20261204_183221", None),
    "mirror35": ("mirror", "mirror_d1.00_a+35_bright_20261204_181344", "mirror_d1.0_a35_20261204_181314.txt"),
}


def scan_points(fn):
    t = open(os.path.join(R4, "lidar", fn)).read(); pts = []
    for b in t.split("---"):
        if "ranges:" not in b: continue
        amin = float(b.split("angle_min: ")[1].split()[0]); inc = float(b.split("angle_increment: ")[1].split()[0])
        r = np.array([float(v.strip("- ").replace(".inf", "inf").replace(".nan", "nan")) for v in b.split("ranges:")[1].split("intensities:")[0].strip().splitlines()])
        A = amin + np.arange(len(r)) * inc + np.pi / 2; ok = np.isfinite(r); pts.append(np.c_[-r[ok] * np.sin(A[ok]), r[ok] * np.cos(A[ok])])
    return np.concatenate(pts) if pts else np.zeros((0, 2))


def fig_to_img(fig):
    fig.canvas.draw(); im = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy()); plt.close(fig); return im


def load_station(key):
    folder, stem, lid = ST[key]
    lg = np.load(os.path.join(R4, "oakd_v0", folder, stem + "_8000.npz")); sh = np.load(os.path.join(R4, "oakd_v0", folder, stem + "_1000.npz"))
    on8 = lg["emitter_on"].astype(bool)
    main = [Image.fromarray(f).resize((1920, 1200), Image.LANCZOS).crop((0, 60, 1920, 1140)) for f in lg["left"]]   # 16:9 crop
    on1 = sh["emitter_on"].astype(bool)
    df = sh["left"][on1].astype(float).mean(0) - sh["left"][~on1].astype(float).mean(0); df[:, :EDGE] = 0
    gy, gx = np.unravel_index(df.argmax(), df.shape)
    base = lg["left"][np.where(~on8)[0][0]].astype(float) / 255
    glow = np.clip(gaussian_filter(np.clip(df, 0, None) / 40, 2.5) * 5, 0, 1)
    reveal = np.stack([base * 0.5] * 3, -1) * (1 - glow[..., None]) + plt.cm.inferno(glow)[..., :3] * glow[..., None]
    rev = Image.fromarray((np.clip(reveal, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(rev)
    if df.max() >= 100: d.ellipse((gx - 16, gy - 16, gx + 16, gy + 16), outline=(240, 230, 0), width=4)
    dep = lg["depth"][np.where(on8)[0][0]].astype(float) * float(lg["depth_scale"])
    x = np.clip(dep / 8, 0, 1); drgb = (plt.cm.turbo(x)[..., :3] * 255).astype(np.uint8); drgb[dep <= 0] = 0
    onoff = Image.new("RGB", (1290, 400), (255, 255, 255))
    onoff.paste(Image.fromarray(lg["left"][np.where(on8)[0][0]]).convert("RGB"), (0, 0)); onoff.paste(Image.fromarray(lg["left"][np.where(~on8)[0][0]]).convert("RGB"), (650, 0))
    od = ImageDraw.Draw(onoff); od.rectangle((10, 350, 190, 392), fill=(0, 90, 67)); od.text((22, 356), "emitter ON", font=F(28, True), fill="white")
    od.rectangle((660, 350, 860, 392), fill=(70, 70, 70)); od.text((672, 356), "emitter OFF", font=F(28, True), fill="white")
    return dict(main=main, on=on8, glint=rev, depth=Image.fromarray(drgb), onoff=onoff, peak=df.max(),
                lidar=scan_points(lid) if lid else None)


def lidar_img(P, label):
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=100)
    ax.scatter(P[:, 0], P[:, 1], s=2, color="#333333"); ax.add_patch(Polygon([[-0.15, -0.18], [0.15, -0.18], [0, 0.18]], fc="#C0392B"))
    ax.set_xlim(-3, 3); ax.set_ylim(-0.6, 5.0); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(label, fontsize=15); fig.tight_layout(); return fig_to_img(fig)


def geom_img(ratio, d):
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=100); ax.set_xlim(-0.3, 2.5); ax.set_ylim(-0.9, 0.7); ax.axis("off")
    ax.add_patch(Rectangle((-0.2, -0.1), 0.2, 0.2, fc="#222222")); ax.text(-0.1, 0.18, "robot", ha="center", fontsize=13)
    ax.plot([1, 1], [-0.45, 0.55], color="#5B8FC7", lw=5); ax.text(1.05, 0.55, "surface", fontsize=13, color="#3A6EA5")
    ax.plot([0, 2], [0, 0], color="#888888", ls="--", lw=1.5); ax.plot(2.0, 0, "o", color="#F2E600", ms=14, mec="#222", mew=1.2)
    ax.text(2.0, 0.14, "glint", ha="center", fontsize=13)
    ax.annotate("", xy=(1, -0.42), xytext=(-0.1, -0.42), arrowprops=dict(arrowstyle="<->", lw=1.4)); ax.text(0.45, -0.38, f"d = {d:.2f} m", ha="center", va="bottom", fontsize=14)
    ax.annotate("", xy=(2.0, -0.72), xytext=(-0.1, -0.72), arrowprops=dict(arrowstyle="<->", lw=1.4, color=GREEN)); ax.text(0.95, -0.68, f"glint depth = {ratio:.2f} × d", ha="center", va="bottom", fontsize=15, color=GREEN, fontweight="bold")
    fig.tight_layout(); return fig_to_img(fig)


def map_img(P, kind):
    """kind: 'verified' (green obstacle at the surface), 'free' (no obstacle added), 'imagined' (amber region)."""
    res = 0.08; xs, ys = np.arange(-1.6, 1.6, res), np.arange(-0.4, 2.6, res)
    occ = np.zeros((len(ys), len(xs)), bool)
    for x, y in (P if P is not None else np.zeros((0, 2))):
        i, j = int((y - ys[0]) / res), int((x - xs[0]) / res)
        if 0 <= i < len(ys) and 0 <= j < len(xs): occ[i, j] = True
    rgb = np.ones(occ.shape + (3,)); rgb[binary_dilation(occ, iterations=1) & ~occ] = 0.92; rgb[occ] = 0.45
    row = int((1.0 - ys[0]) / res); c0, c1 = int((-0.5 - xs[0]) / res), int((0.5 - xs[0]) / res)
    if kind == "verified": rgb[row, c0:c1] = matplotlib.colors.to_rgb(GREEN)
    if kind == "imagined": rgb[row - 1:row + 2, c0 - 3:c1 + 3] = matplotlib.colors.to_rgb(AMBER)
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=100)
    ax.imshow(rgb, origin="lower", extent=[xs[0], xs[-1] + res, ys[0], ys[-1] + res], interpolation="nearest")
    ax.add_patch(Polygon([[-0.12, -0.15], [0.12, -0.15], [0, 0.15]], fc="#C0392B")); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title({"verified": "costmap: obstacle, verified", "free": "costmap: free, verified", "imagined": "costmap: imagined (undecided)"}[kind], fontsize=15)
    fig.tight_layout(); return fig_to_img(fig)


def choose_img():
    im = Image.new("RGB", (640, 400), (255, 255, 255)); d = ImageDraw.Draw(im)
    d.text((24, 18), "Choose experiment", font=F(34, True), fill=INK); d.text((24, 62), "information per unit cost", font=F(24), fill=(90, 90, 90))
    for k, (n, c, pick) in enumerate([("pattern strobe", "2 frames", True), ("range scan", "0.15 s", False), ("lateral motion", "4 s", False), ("contact", "15 s", False)]):
        y = 112 + k * 68
        if pick: d.rectangle((16, y - 6, 624, y + 50), fill=(210, 236, 222))
        if pick: d.text((28, y + 2), "✓", font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32), fill=(0, 110, 80))
        d.text((66, y + 4), n, font=F(32, pick), fill=INK); d.text((470, y + 6), c, font=F(28), fill=(90, 90, 90))
    return im


# ------------------------------------------------------------------ drawing helpers
def wrap(text, font, width, draw):
    out = []
    for para in text.split("\n"):
        line = ""
        for w in para.split(" "):
            t = (line + " " + w).strip()
            if draw.textlength(t, font=font) <= width: line = t
            else: out.append(line); line = w
        out.append(line)
    return out


def caption(cv, text, xy, maxw, size=38, bold_first=False):
    ov = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    lines = wrap(text, F(size), maxw, d); lh = int(size * 1.25)
    w = max(d.textlength(l, font=F(size)) for l in lines) + 28; h = lh * len(lines) + 20
    d.rectangle((xy[0], xy[1], xy[0] + w, xy[1] + h), fill=CAP_BG)
    for i, l in enumerate(lines): d.text((xy[0] + 14, xy[1] + 10 + i * lh), l, font=F(size, bold_first and i == 0), fill=INK)
    return Image.alpha_composite(cv.convert("RGBA"), ov).convert("RGB")


def bottom_bar(cv, text, size=36):
    ov = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    w = d.textlength(text, font=F(size)) + 28; y = H - 74
    d.rectangle((14, y, 14 + w, y + 56), fill=CAP_BG); d.text((28, y + 9), text, font=F(size), fill=INK)
    return Image.alpha_composite(cv.convert("RGBA"), ov).convert("RGB")


def speed_label(cv, text):
    d = ImageDraw.Draw(cv); f = F(56, True)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)): d.text((24 + dx, 470 + dy), text, font=f, fill="white")
    d.text((24, 470), text, font=f, fill=(10, 10, 10)); return cv


def pip(cv, img):
    if img is None: return cv
    w = 704; h = int(img.height * w / img.width); im = img.resize((w, h), Image.LANCZOS)
    x, y = W - w - 0, 0
    cv.paste(Image.new("RGB", (w + 6, h + 6), (255, 255, 255)), (x - 6, y)); cv.paste(im, (x, y)); return cv


def white_card(lines, t, dur):
    cv = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(cv); y = 300
    for text, size, bold, color in lines:
        for l in wrap(text, F(size, bold), 1500, d):
            d.text(((W - d.textlength(l, font=F(size, bold))) / 2, y), l, font=F(size, bold), fill=color); y += int(size * 1.3)
        y += 24
    a = min(1, t / 0.4, (dur - t) / 0.4)
    return Image.blend(Image.new("RGB", (W, H), (255, 255, 255)), cv, max(0.0, a)) if a < 1 else cv


# ------------------------------------------------------------------ script
print("loading stations ..."); S = {k: load_station(k) for k in ST}
GL, OP, MI, SC, M35 = (S[k] for k in ("glass", "open", "mirror", "screen", "mirror35"))
CHOOSE = choose_img()
PIPS = {
    "g_lidar": lidar_img(GL["lidar"], "LiDAR (top view): free for 4.4 m"), "g_depth": GL["depth"], "g_choose": CHOOSE, "g_onoff": GL["onoff"],
    "g_glint": GL["glint"], "g_geom": geom_img(2.21, 1.01), "g_map": map_img(GL["lidar"], "verified"),
    "o_lidar": lidar_img(OP["lidar"], "LiDAR (top view): free for 4.4 m"), "o_glint": OP["glint"], "o_map": map_img(OP["lidar"], "free"),
    "m_depth": MI["depth"], "m_glint": MI["glint"], "m_geom": geom_img(2.11, 1.07), "m_map": map_img(MI["lidar"], "verified"),
    "s_glint": SC["glint"], "s_geom": geom_img(1.99, 0.82), "t_glint": M35["glint"], "t_map": map_img(M35["lidar"], "imagined"),
}
# (station, seconds, pip key, top-left caption, bottom bar)
SCENES = [
    ("glass", 8, "g_lidar", "Checking the path ahead:\nLiDAR: free for 4.4 m. Stereo: 6.9 m.", "Station 1: closed glass door, 1 m ahead"),
    ("glass", 8, "g_depth", "Is it really free? Range and appearance cannot be trusted here.\nHypotheses: real · picture · screen · mirror · glass", "Station 1: closed glass door, 1 m ahead"),
    ("glass", 7, "g_choose", "Choosing experiment:\npattern strobe, the most information per unit cost", "Station 1: closed glass door, 1 m ahead"),
    ("glass", 8, "g_onoff", "Running experiment:\nown infrared emitter ON / OFF on every frame", "Executing experiment 1: pattern strobe"),
    ("glass", 8, "g_glint", "Comparing ON − OFF:\na single point glint on the pane", "Executing experiment 1: pattern strobe"),
    ("glass", 8, "g_geom", "Glint depth = 2.2 × surface distance.\nPredicted only for a mirror or a glass pane.", "Executing experiment 1: pattern strobe"),
    ("glass", 8, "g_map", "Decision: obstacle at 1.0 m, verified.\nCostmap updated: the robot stops here.", "Station 1: done"),
    ("open", 8, "o_lidar", "Same pose, door opened.\nLiDAR: 4.44 m. Stereo: 6.5 m. Almost the same as closed.", "Station 2: same door, open"),
    ("open", 8, "o_glint", "Running the same strobe:\nno glint in the doorway", "Executing experiment 1: pattern strobe"),
    ("open", 9, "o_map", "Decision: real opening, free space, verified.", "Station 2: done"),
    ("mirror", 8, "m_depth", "Stereo: 7.1 m, the room inside the mirror.\nCould the robot drive in?", "Station 3: mirror, 1 m ahead"),
    ("mirror", 9, "m_glint", "Running experiment:\nON − OFF shows a saturated glint", "Executing experiment 1: pattern strobe"),
    ("mirror", 9, "m_geom", "Glint depth = 2.1 × surface distance:\na mirror or a glass pane.", "Executing experiment 1: pattern strobe"),
    ("mirror", 9, "m_map", "Decision: obstacle at 1.07 m, verified.", "Station 3: done"),
    ("screen", 10, "s_glint", "Glossy laptop screen:\nthe glint appears here too.", "Station 4: glossy screen, 0.8 m"),
    ("screen", 10, "s_geom", "Glint depth = 2.0 × surface distance:\na glossy screen behaves like glass. Still an obstacle.", "Station 4: glossy screen, 0.8 m"),
    ("mirror35", 10, "t_glint", "Mirror, robot turned 35°:\nthe glint is out of view.", "Station 5: mirror, robot turned 35°"),
    ("mirror35", 10, "t_map", "Not decisive: the region stays imagined.\nNext experiment: turn back or sidestep.", "Station 5: choosing the next experiment"),
]
TITLE = [("Interventional Perception", 96, False, (20, 20, 20)),
         ("Verifying surfaces through the robot's own light, motion and contact", 46, False, (40, 40, 40)),
         ("Austine Oloo  ·  CS 525 Robot Perception  ·  Binghamton University", 38, False, (90, 90, 90))]
RESULTS = [("Results", 72, True, (20, 20, 20)),
           ("Per-frame strobe on a stock TurtleBot4: 0 errors in 16,200 frames, two cameras", 44, False, (40, 40, 40)),
           ("LiDAR and stereo: a closed glass door looks like an open one", 44, False, (40, 40, 40)),
           ("Own-light glint at about twice the surface distance on every head-on mirror and glass pane", 44, False, (40, 40, 40)),
           ("Second camera, 27 stations: 0 / 14 false alarms, 9 / 13 mirrors and glass detected", 44, False, (40, 40, 40))]
THANKS = [("Thank you", 96, False, (20, 20, 20)), ("Code and data are attached to the report submission.", 40, False, (60, 60, 60))]

PLAY_FPS = 7.5   # 30 fps capture shown at 1/4 speed so the strobe is visible


def scene_frame(st, pkey, cap, bar, t, dur):
    s = S[st]; i = int(t * PLAY_FPS) % len(s["main"])
    cv = s["main"][i].convert("RGB")
    cv = pip(cv, PIPS[pkey]); cv = speed_label(cv, "Speed 0.25X")
    cv = caption(cv, cap, (14, 14), 1080); cv = bottom_bar(cv, bar)
    return cv


if __name__ == "__main__":
    out = os.path.join(HERE, "Interventional_Perception_video_v2.mp4")
    total = 5 + sum(d for _, d, *_ in SCENES) + 12 + 5
    print("total seconds:", total)
    with imageio.get_writer(out, fps=FPS, codec="libx264", quality=7, macro_block_size=8, ffmpeg_params=["-pix_fmt", "yuv420p"]) as wr:
        for i in range(5 * FPS): wr.append_data(np.asarray(white_card(TITLE, i / FPS, 5)))
        for k, (st, dur, pkey, cap, bar) in enumerate(SCENES):
            for i in range(int(dur * FPS)): wr.append_data(np.asarray(scene_frame(st, pkey, cap, bar, i / FPS, dur)))
            print("scene", k + 1, "of", len(SCENES), flush=True)
        for i in range(12 * FPS): wr.append_data(np.asarray(white_card(RESULTS, i / FPS, 12)))
        for i in range(5 * FPS): wr.append_data(np.asarray(white_card(THANKS, i / FPS, 5)))
    print("wrote", out)
