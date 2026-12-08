// Final presentation deck: node build_deck.js  (needs pptxgenjs; run from this folder)
const path = require("path");
const fs = require("fs");
const pptxgen = require(process.env.PPTXGENJS || "pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const F = (p) => path.join(ROOT, p);
const b64 = (p) => "image/png;base64," + fs.readFileSync(F(p)).toString("base64");
const LOGO = process.env.LOGO;

const THEME = {
  name: "Interventional Perception",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1C2622", lt1: "FFFFFF", dk2: "005A43", lt2: "EEF3F0",
    accent1: "005A43", accent2: "C9D400", accent3: "D9534F", accent4: "2B6CB0",
    accent5: "6B7C75", accent6: "0E2A22", hlink: "005A43", folHlink: "6B7C75",
  },
};
const G = "005A43", LIME = "C9D400", DARK = "0E2A22", MUTED = "5E6E68", LIGHT = "EEF3F0", RED = "D9534F", BLUE = "2B6CB0";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.author = "Austine Oloo";
pres.title = "Interventional Perception — Final Presentation";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  objects: [
    ...(LOGO ? [{ image: { path: LOGO, x: 11.35, y: 0.32, w: 1.5, h: 0.49 } }] : []),
    { placeholder: { options: { name: "title", type: "title", x: 0.55, y: 0.3, w: 10.6, h: 0.75, fontFace: THEME.headFontFace, fontSize: 28, bold: true, color: G, valign: "middle", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.45, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED },
});
pres.defineSlideMaster({ title: "DARK", background: { color: DARK }, objects: [] });

const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontFace: "Calibri", fontSize: 16, color: "1C2622", margin: 0, valign: "top" }, o));
const bullets = (s, items, o) => s.addText(items.map((t, i) => {
  const run = typeof t === "string" ? { text: t } : t;
  return { text: run.text, options: Object.assign({ bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 6 }, run.options || {}) };
}), Object.assign({ isTextBox: true, fontFace: "Calibri", fontSize: 16, color: "1C2622", valign: "top", margin: 0 }, o));
const foot = (s, text) => T(s, text, { x: 0.55, y: 6.78, w: 11.6, h: 0.5, fontSize: 9, color: MUTED, valign: "bottom" });
const card = (s, x, y, w, h, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || LIGHT }, line: { color: fill || LIGHT } });
const stat = (s, x, y, w, big, small, color) => {
  T(s, big, { x, y, w, h: 0.75, fontFace: "Cambria", fontSize: 40, bold: true, color: color || G });
  T(s, small, { x, y: y + 0.78, w, h: 0.6, fontSize: 13, color: MUTED });
};
const img = (s, p, x, y, w, h, o) => s.addImage(Object.assign({ path: F(p), x, y, w, h }, o || {}));
const video = (s, p, cover, x, y, w, h) => s.addMedia({ type: "video", path: F(p), cover: b64(cover), x, y, w, h });

// ---------------------------------------------------------------- 1. Title (beauty)
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Introduction" });
img(s, "slides_figs/title_mirror_glint.png", 5.55, 0.0, 7.78, 4.86);
T(s, "TurtleBot4 OAK-D Pro, Dec 4: the robot's own infrared light, reflected back by a mirror", { x: 5.75, y: 4.95, w: 7.3, h: 0.4, fontSize: 12, color: "B7C7C0", italic: true });
T(s, "Interventional Perception", { x: 0.6, y: 1.15, w: 4.8, h: 1.5, fontFace: "Cambria", fontSize: 40, bold: true, color: "FFFFFF" });
T(s, "Verifying surfaces through the robot's own light, motion and contact", { x: 0.6, y: 2.75, w: 4.7, h: 1.1, fontSize: 20, color: LIME });
T(s, [{ text: "Austine Oloo", options: { bold: true, breakLine: true } }, { text: "Robot Perception · Final Presentation · Fall 2026", options: { breakLine: true } }, { text: "Binghamton University" }],
  { x: 0.6, y: 5.55, w: 6, h: 1.2, fontSize: 16, color: "FFFFFF" });
s.addNotes("(30 s) I'm presenting interventional perception: instead of guessing whether a surface is real, the robot switches its own infrared light on and off and looks at what comes back. The bright spot here is the robot's own emitter, reflected by a mirror that its depth sensor thinks is a doorway into another room.");

// ---------------------------------------------------------------- 2. Motivation
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
s.addText("To a robot, a closed glass door is an open doorway", { placeholder: "title" });
img(s, "slides_figs/ir_glass.png", 0.55, 1.35, 3.9, 2.44);
img(s, "slides_figs/ir_open.png", 4.65, 1.35, 3.9, 2.44);
T(s, "Glass door CLOSED, 1 m ahead", { x: 0.55, y: 3.85, w: 3.9, h: 0.35, fontSize: 14, bold: true, color: RED });
T(s, "Same door OPEN, robot not moved", { x: 4.65, y: 3.85, w: 3.9, h: 0.35, fontSize: 14, bold: true, color: BLUE });
stat(s, 0.55, 4.35, 1.9, "4.40 m", "LiDAR, straight ahead", RED);
stat(s, 2.55, 4.35, 1.9, "6.87 m", "stereo depth", RED);
stat(s, 4.65, 4.35, 1.9, "4.44 m", "LiDAR, straight ahead", BLUE);
stat(s, 6.65, 4.35, 1.9, "6.50 m", "stereo depth", BLUE);
card(s, 8.95, 1.35, 3.85, 5.2);
T(s, "The problem", { x: 9.2, y: 1.55, w: 3.4, h: 0.4, fontFace: "Cambria", fontSize: 20, bold: true, color: G });
bullets(s, [
  "Mirrors, glass doors, screens and posters look like geometry",
  "LiDAR, stereo and learned depth are fooled together, so fusing them does not help",
  "The error is optics, not noise: more data or a bigger model sees the same thing",
  { text: "Open challenge: a robot that can check a surface before it trusts it", options: { bold: true, color: G } },
], { x: 9.2, y: 2.1, w: 3.4, h: 4.3, fontSize: 15 });
foot(s, "Our TurtleBot4, Dec 4 2026: RPLIDAR median of ±5° forward beams over ~70 scans; OAK-D stereo median of the image centre.");
s.addNotes("(1 min) This is our robot, today. With the glass door closed the LiDAR reads 4.40 metres straight ahead: it goes through the glass. With the door open: 4.44. Stereo says the same. Every sensor on a low-cost robot is fooled at once, so sensor fusion does not save us. This matters to me because glass doors and mirrors are in every building our robots drive in, and the failure is silent: the map says free space.");

// ---------------------------------------------------------------- 3. Related work
pres.addSection({ title: "Background" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Background" });
s.addText("Related work: passive, glass-only, or not surfaces", { placeholder: "title" });
const rw = [
  ["Depth on visual illusions", "Yao et al., 2025 ¹", "Benchmark of pictures and screens; ask a vision-language model which depth regions to trust.", "A guess from appearance; no measurement, no robot, no mirrors or glass."],
  ["Glass from an onboard projector", "Hopkins et al., 2025 ²", "280 g quadrotor detects glass from its ToF projector's speckle at 92% precision.", "Never switches the emitter; glass only; no choice of which test to run."],
  ["Active hypothesis testing", "Atanasov et al., 2013 ³", "Chooses camera viewpoints by sequential hypothesis testing with action costs.", "Viewpoints for object recognition; not sensor-level light, motion or contact."],
];
rw.forEach((r, i) => {
  const x = 0.55 + i * 4.15;
  card(s, x, 1.35, 3.95, 4.15);
  T(s, r[0], { x: x + 0.25, y: 1.55, w: 3.45, h: 0.75, fontFace: "Cambria", fontSize: 19, bold: true, color: G });
  T(s, r[1], { x: x + 0.25, y: 2.3, w: 3.45, h: 0.35, fontSize: 13, italic: true, color: MUTED });
  T(s, [{ text: "Did: ", options: { bold: true } }, { text: r[2] }], { x: x + 0.25, y: 2.75, w: 3.45, h: 1.3, fontSize: 15 });
  T(s, [{ text: "Gap: ", options: { bold: true, color: RED } }, { text: r[3] }], { x: x + 0.25, y: 4.1, w: 3.45, h: 1.3, fontSize: 15 });
});
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.55, y: 5.7, w: 12.25, h: 0.75, rectRadius: 0.08, fill: { color: G }, line: { color: G } });
T(s, "Open problem: switch the robot's own light as an experiment, choose which experiment to run, and cover mirrors, glass and screens", { x: 0.8, y: 5.7, w: 11.8, h: 0.75, fontSize: 16, bold: true, color: "FFFFFF", valign: "middle" });
foot(s, "¹ C. Yao, Z. Liu, J. Zeng, L. Yu, Y. Wu, Y. Jia, \"3D Visual Illusion Depth Estimation,\" NeurIPS 2025.   ² Hopkins, Murali, Kumar, Taylor, \"Real-Time Glass Detection and Reprojection using Sensor Fusion Onboard Aerial Robots,\" arXiv 2025.   ³ N. Atanasov, B. Sankaran, J. Le Ny, T. Koletschka, G. J. Pappas, K. Daniilidis, \"Hypothesis Testing Framework for Active Object Detection,\" ICRA 2013.");
s.addNotes("(2 min) Three closest works. Yao et al. showed depth foundation models are fooled by pictures and screens; their fix asks a VLM which regions to trust, a guess, not a measurement. Hopkins et al. detect glass on a tiny drone from its own depth projector, but they never switch it, and only glass. Atanasov et al. choose actions by sequential hypothesis testing with costs, but the actions are viewpoints for recognising objects. Nobody uses the robot's own light as an experiment, and nobody decides which experiment to run for a surface.");

// ---------------------------------------------------------------- 4. Approach overview
pres.addSection({ title: "Method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Approach: treat depth as a hypothesis and test it", { placeholder: "title" });
img(s, "stills/00_overview.png", 0.55, 1.3, 12.25, 4.62);
T(s, [{ text: "Input: ", options: { bold: true, color: G } }, { text: "IR frames, depth and LiDAR of a region the robot cannot trust.     " },
      { text: "Output: ", options: { bold: true, color: G } }, { text: "surface class + provenance in the costmap." }],
  { x: 0.55, y: 5.98, w: 12.25, h: 0.36, fontSize: 14 });
T(s, [{ text: "Ours: ", options: { bold: true, color: G } },
      { text: "per-frame strobe read from the images  ·  the 2× glint test  ·  experiments chosen by information per cost  ·  provenance costmap" }],
  { x: 0.55, y: 6.38, w: 12.25, h: 0.36, fontSize: 14 });
s.addNotes("(45 s) The whole method on one figure, with real robot data. Step 1: at a closed glass door the camera and the LiDAR both see open space, so the surface could be any of five things: real geometry, a picture, a screen, a mirror or glass. Step 2: the robot chooses the experiment worth the most information per unit cost; here, a strobe. Step 3: it switches its own emitter on and off, the difference shows a single glint, and that glint sits at twice the surface distance, which the physics predicts only for a mirror or glass. If the answer is not decisive, it loops back and picks another experiment. Step 4: the result goes into a costmap that records how each cell was established: measured, verified, or imagined.");

// ---------------------------------------------------------------- 5. Strobe
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Step 1 · Switch our own light every frame", { placeholder: "title" });
video(s, "videos/01_oakd_pattern_strobe_slowmo.mp4", "slides_figs/cover_01_oakd_pattern_strobe_slowmo.png", 0.55, 1.35, 7.0, 4.42);
T(s, "OAK-D Pro on the TurtleBot4: dot projector on / off on alternate frames (slowed 6×)", { x: 0.55, y: 5.85, w: 7.0, h: 0.4, fontSize: 12, italic: true, color: MUTED });
bullets(s, [
  "A DepthAI script on the camera toggles the IR driver at each start-of-frame: 30 fps = 15 on/off pairs per second",
  "Subtracting off from on keeps only what our own light did to the scene",
  "Emitter state is read from the image, never from metadata (one-frame shifts are documented)",
], { x: 7.95, y: 1.4, w: 4.85, h: 3.3, fontSize: 16 });
card(s, 7.95, 4.75, 4.85, 1.5);
T(s, [{ text: "s", options: { italic: true } }, { text: "t", options: { subscript: true, italic: true } }, { text: " = m" }, { text: "t", options: { subscript: true } }, { text: " − ½(m" }, { text: "t−1", options: { subscript: true } }, { text: " + m" }, { text: "t+1", options: { subscript: true } }, { text: ")" }],
  { x: 8.2, y: 4.85, w: 4.4, h: 0.6, fontFace: "Cambria", fontSize: 22, color: G });
T(s, "+ on / − off. The static scene and slow exposure drift cancel.", { x: 8.2, y: 5.5, w: 4.4, h: 0.6, fontSize: 14, color: MUTED });
s.addNotes("(45 s) The core experiment. A small script running on the camera switches the dot projector on every other frame. If we subtract an off frame from an on frame, everything that is not our light cancels. We decide which frames were on from the images themselves: each frame's brightness minus the average of its neighbours. That cancels the scene and auto-exposure drift. A plain threshold gave about 100 false errors per 600 frames; this gives zero.");

// ---------------------------------------------------------------- 6. Signatures
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Step 2 · Each hypothesis predicts the outcome", { placeholder: "title" });
const hdr = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: G }, fontSize: 15 } });
const cell = (t, o) => ({ text: t, options: Object.assign({ fontSize: 14 }, o || {}) });
s.addTable([
  [hdr("Surface"), hdr("Strobe on − off"), hdr("Small turn / sidestep"), hdr("LiDAR")],
  [cell("Real geometry", { bold: true }), cell("dots at stereo depth; no glint"), cell("parallax matches depth"), cell("range matches")],
  [cell("Picture", { bold: true }), cell("dots on one plane; no glint"), cell("pure homography"), cell("range = the plane")],
  [cell("Screen", { bold: true }), cell("dots on one plane; high ambient"), cell("pure homography"), cell("range = the plane")],
  [cell("Specular (mirror, glass)", { bold: true, color: G }), cell("GLINT: own emitter reflected, head-on only", { bold: true, color: G }), cell("parallax of the far / virtual room"), cell("passes through or far")],
], { x: 0.55, y: 1.4, w: 8.0, colW: [2.0, 2.4, 1.9, 1.7], border: { type: "solid", pt: 0.75, color: "C9D3CE" }, fill: { color: "FFFFFF" }, fontFace: "Calibri", valign: "middle", rowH: 0.62 });
T(s, "From optics, not training data. Mirror and glass merged into one class: no remote test separated them, and both are obstacles.", { x: 0.55, y: 5.75, w: 8.0, h: 0.8, fontSize: 14, italic: true, color: MUTED });
// glint geometry sketch
card(s, 8.95, 1.4, 3.85, 5.1);
T(s, "Why the glint is a test", { x: 9.2, y: 1.55, w: 3.4, h: 0.4, fontFace: "Cambria", fontSize: 18, bold: true, color: G });
s.addShape(pres.shapes.LINE, { x: 12.2, y: 2.2, w: 0, h: 2.0, line: { color: BLUE, width: 4 } });
T(s, "mirror / glass", { x: 11.2, y: 4.25, w: 1.5, h: 0.3, fontSize: 11, color: BLUE, align: "right" });
s.addShape(pres.shapes.RECTANGLE, { x: 9.35, y: 3.0, w: 0.45, h: 0.4, fill: { color: DARK }, line: { color: DARK } });
T(s, "robot", { x: 9.2, y: 3.45, w: 0.8, h: 0.3, fontSize: 11, color: MUTED });
s.addShape(pres.shapes.LINE, { x: 9.8, y: 3.2, w: 2.4, h: 0, line: { color: LIME, width: 3, endArrowType: "triangle", dashType: "solid" } });
s.addShape(pres.shapes.OVAL, { x: 12.1, y: 3.1, w: 0.2, h: 0.2, fill: { color: LIME }, line: { color: G } });
bullets(s, ["Head-on, our emitter shines straight back: a bright point on the surface", "It is a virtual source at 2× the distance; a lamp on the surface sits at 1×", "Short 1 ms exposure keeps the glint, drops the dots"], { x: 9.2, y: 4.4, w: 3.4, h: 2.0, fontSize: 14 });
s.addNotes("(45 s) Each hypothesis predicts something different. The key one: a mirror or glass pane reflects our own emitter straight back, but only where the camera looks at it at normal incidence. So head-on we see a bright point on the surface. And because it is a mirror image of our emitter, stereo places it at twice the surface distance; a lamp or a bright spot on the surface would sit at the surface. That is a closed-form test with no training. We merged mirror and glass: no remote test separated them, and the planner treats both as walls anyway.");

// ---------------------------------------------------------------- 7. Choosing experiments
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Steps 3–4 · Choose the test, record the result", { placeholder: "title" });
card(s, 0.55, 1.4, 6.6, 1.55);
T(s, [{ text: "e* = argmax", options: { italic: true } }, { text: "e", options: { subscript: true } }, { text: "  [ H(p) − E", options: {} }, { text: "y", options: { subscript: true } }, { text: " H(p | y) ] / c", options: {} }, { text: "e", options: { subscript: true } }],
  { x: 0.8, y: 1.5, w: 6.2, h: 0.6, fontFace: "Cambria", fontSize: 21, color: G });
T(s, "expected information gain divided by the experiment's cost in seconds; stop when one class passes a threshold, else label the cell imagined", { x: 0.8, y: 2.15, w: 6.2, h: 0.7, fontSize: 13, color: MUTED });
s.addTable([
  [hdr("TurtleBot4 experiment"), hdr("Cost model"), hdr("Measured")],
  [cell("Strobe dots / flood"), cell("0.07 s (2 frames)"), cell("3.4–4.5 s if the camera must restart", { color: RED, bold: true })],
  [cell("LiDAR range check"), cell("0.15 s"), cell("~0.13 s per scan")],
  [cell("Turn / sidestep"), cell("4 s"), cell("not measured (battery)")],
  [cell("Bumper contact"), cell("15 s"), cell("not measured")],
], { x: 0.55, y: 3.1, w: 6.6, colW: [2.2, 1.8, 2.6], border: { type: "solid", pt: 0.75, color: "C9D3CE" }, fontFace: "Calibri", valign: "middle", rowH: 0.45 });
T(s, [{ text: "Platform-agnostic: ", options: { bold: true, color: G } }, { text: "a robot is just a list of experiments and their costs; the same test runs on the TurtleBot4 and on a RealSense." }],
  { x: 0.55, y: 6.05, w: 6.6, h: 0.6, fontSize: 13 });
card(s, 7.55, 1.4, 5.25, 5.15);
T(s, "Step 4 · Provenance costmap", { x: 7.75, y: 1.5, w: 4.9, h: 0.4, fontFace: "Cambria", fontSize: 18, bold: true, color: G });
img(s, "stills/10_costmap_vertical.png", 7.7, 1.95, 2.5, 4.44);
bullets(s, [
  { text: "Verified obstacle: the robot stops, even where LiDAR saw nothing", options: { color: G } },
  "Verified free: it drives through",
  { text: "Imagined: it slows down and runs the next test", options: { color: "B07A20" } },
  { text: "Planned as a Nav2 costmap layer", options: { italic: true, color: MUTED } },
], { x: 10.35, y: 2.1, w: 2.35, h: 4.3, fontSize: 14 });
s.addNotes("(1 min) Step three: which experiment to run. The one with the largest expected information gain per second of robot time, the classic active sequential hypothesis test. A robot is just a list of experiments and their costs. One lesson from the robot: the strobe is two frames in theory, but three to four and a half seconds when the ROS driver must hand over the camera. Step four: the answer goes into the costmap with how it was established. These are our real LiDAR scans: the closed glass becomes an obstacle the LiDAR never saw, the open door is verified free, and the turned mirror, where nothing was decisive, stays imagined, so the robot slows down there and tries another experiment.");

// ---------------------------------------------------------------- 8. Implementation & metrics
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Implementation and metrics", { placeholder: "title" });
const col3 = [
  ["Hardware", ["TurtleBot4 Standard, ROS 2 Jazzy", "OAK-D Pro: 2 global-shutter IR cameras, 940 nm dots + flood LED", "RPLIDAR A1, Create 3 base, Raspberry Pi 4", "RealSense D435i (second device)"]],
  ["Software", ["Python package: hypotheses, physics, sequential test (56 unit tests pass)", "DepthAI script for the strobe; one-command station capture over SSH", "Policy benchmark vs exact Bayes-optimal"]],
  ["Metrics", ["Strobe: slips, drops, pairs/s, d′", "Depth vs LiDAR ground truth, fill rate", "Passive failure: LiDAR range + return rate, stereo depth", "Cue: glint peak (1 ms on − off)", "Selection: Bayes risk / optimal"]],
];
col3.forEach(([h, items], i) => {
  const x = 0.55 + i * 4.15;
  card(s, x, 1.4, 3.95, 5.1);
  T(s, h, { x: x + 0.25, y: 1.55, w: 3.45, h: 0.45, fontFace: "Cambria", fontSize: 20, bold: true, color: G });
  bullets(s, items, { x: x + 0.25, y: 2.15, w: 3.45, h: 4.2, fontSize: 15 });
});
foot(s, "Data: Oct 8 & Nov 2 (RealSense, handheld), Nov 18 & Dec 4 (TurtleBot4). Ground truth for range: LiDAR line fit to a wall (rms 1.4 mm) and tape.");
s.addNotes("(30 s) Implementation: a stock TurtleBot4 and a RealSense as a second device. Our code is a small Python package with 56 passing unit tests, a capture script that runs one station over SSH, and a benchmark against the exact optimal policy. Metrics per question, listed on the right.");

// ---------------------------------------------------------------- 9. Strobe results
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Result 1 · The strobe works on the robot: 0 slips", { placeholder: "title" });
s.addTable([
  [hdr("Run (wall, 1 m)"), hdr("d′"), hdr("Slips"), hdr("Pairs/s")],
  [cell("OAK-D dots, auto exp."), cell("79"), cell("0 / 600"), cell("15")],
  [cell("OAK-D dots, 8 ms ISO 100"), cell("553"), cell("0 / 600"), cell("15")],
  [cell("OAK-D flood, auto exp."), cell("21"), cell("0 / 600"), cell("15")],
  [cell("OAK-D flood, 8 ms ISO 400"), cell("856"), cell("0 / 600"), cell("15")],
  [cell("RealSense D435i, 6 runs"), cell("–"), cell("0 / 13,200"), cell("15")],
], { x: 0.55, y: 1.4, w: 6.0, colW: [2.75, 0.8, 1.35, 1.1], border: { type: "solid", pt: 0.75, color: "C9D3CE" }, fontFace: "Calibri", valign: "middle", rowH: 0.45 });
img(s, "stills/02_oakd_strobe_trace.png", 6.85, 1.35, 5.95, 3.87);
bullets(s, [
  { text: "Main hardware risk retired: per-frame switching works on a stock robot, both emitters", options: { bold: true } },
  "Fixed exposure separates on/off far better than auto (d′ 553–856 vs 21–79)",
  "Stereo needs the dots: 98–100% valid depth with, 7–14% without",
], { x: 0.55, y: 4.65, w: 6.0, h: 2.0, fontSize: 15 });
T(s, "Mean brightness of every frame: red on, blue off, alternating even through the auto-exposure ramp", { x: 6.85, y: 5.3, w: 5.95, h: 0.6, fontSize: 12, italic: true, color: MUTED });
s.addNotes("(30 s) First result: the strobe works on the stock robot. 3,000 OAK-D frames and 13,200 RealSense frames, zero slips, 15 pairs a second. Fixed exposure gives much cleaner separation than auto. And the dots are what make stereo work at all: 98 percent valid depth with them, about 10 without.");

// ---------------------------------------------------------------- 10. Passive failure
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Result 2 · Passive depth fails on these surfaces", { placeholder: "title" });
img(s, "stills/09_lidar_glass_vs_open.png", 0.55, 1.35, 6.1, 2.8);
T(s, "Our robot, glass door closed (red) vs open (blue), robot not moved", { x: 0.55, y: 4.2, w: 6.1, h: 0.35, fontSize: 12, italic: true, color: MUTED });
img(s, "report_ieee/figs/prev_failure_analysis.png", 6.95, 1.45, 5.85, 2.22);
T(s, "Public benchmarks: Booster (228 stereo pairs) and 3D-Visual-Illusion (455 real pairs)", { x: 6.95, y: 4.2, w: 5.85, h: 0.35, fontSize: 12, italic: true, color: MUTED });
bullets(s, [
  "LiDAR: 4.40 m vs 4.44 m with the door closed vs open; only 21% of forward scans return, all from the far wall",
  "Stereo puts a mirror 1 m away at 7.07 m; on Booster, 67–82% of glass and mirror pixels are wrong, mostly too far",
  "Depth Anything V2 sees 32% of flat pictures and screens as 3D",
  { text: "Every passive channel agrees, and every one is wrong", options: { bold: true, color: RED } },
], { x: 0.55, y: 4.75, w: 12.25, h: 1.9, fontSize: 15 });
s.addNotes("(45 s) Second result: the failure, measured two ways. Left, our robot with nothing changed except the door: the LiDAR picture is almost identical, and straight ahead only 21 percent of scans return at all, from the far wall. Right, public benchmarks: on Booster, stereo and Depth Anything get 67 to 82 percent of glass and mirror pixels wrong, mostly placing the surface too far away, and Depth Anything sees a third of flat pictures and screens as 3D. Every passive channel agrees, and every one is wrong.");

// ---------------------------------------------------------------- 11. Glint results (images)
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Result 3 · Our own light marks mirrors and glass", { placeholder: "title" });
const cols = [["mirror", "Mirror, head-on", "254", G], ["glass", "Glass door, closed", "125", G], ["screen", "Glossy laptop screen", "214", G], ["mirror35", "Mirror, turned 35°", "49", MUTED], ["open", "Door open", "63", MUTED]];
cols.forEach(([k, lab, pk, col], i) => {
  const x = 0.55 + i * 2.47;
  img(s, `slides_figs/ir_${k}.png`, x, 1.35, 2.35, 1.47);
  img(s, `slides_figs/glint_${k}.png`, x, 2.9, 2.35, 1.47);
  T(s, lab, { x, y: 4.45, w: 2.35, h: 0.35, fontSize: 14, bold: true, color: col });
  T(s, pk, { x, y: 4.8, w: 2.35, h: 0.6, fontFace: "Cambria", fontSize: 30, bold: true, color: col });
});
T(s, "Top: IR view. Bottom: 1 ms emitter on − off; number = brightest point (grey levels, 0–255). Ring = detected glint.", { x: 0.55, y: 5.45, w: 12.2, h: 0.35, fontSize: 12, italic: true, color: MUTED });
bullets(s, [
  { text: "Head-on, every specular surface glints; the open doorway does not, though LiDAR and stereo cannot tell them apart", options: { bold: true } },
  { text: "Triangulated, every glint sits at 2× the surface: 2.11× mirror, 2.21× glass, 1.99× screen. A virtual source, not a light on the surface", options: { bold: true, color: G } },
], { x: 0.55, y: 5.85, w: 12.2, h: 0.9, fontSize: 15 });
s.addNotes("(45 s) The main result, on the robot today. Top row the camera view, bottom row on minus off at 1 millisecond exposure. Mirror head-on: 254, saturated. Closed glass: 125, right on the pane. And the glint triangulates at about twice the surface distance: 2.11 times for the mirror, 2.21 for the glass: a virtual source behind the surface, exactly what a reflector predicts. Turned 35 degrees, the mirror's normal is out of view, so there is no glint and no evidence. The open doorway: nothing on the doorway. And a surprise: a glossy laptop screen glints too, so glossy screens behave partly like glass.");

// ---------------------------------------------------------------- 12. Videos + RealSense
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Result 3 · It holds on a second camera", { placeholder: "title" });
video(s, "videos/03_robot_mirror_headon_dec4.mp4", "slides_figs/cover_03_robot_mirror_headon_dec4.png", 0.55, 1.35, 6.1, 1.95);
video(s, "videos/03_robot_glass_headon_dec4.mp4", "slides_figs/cover_03_robot_glass_headon_dec4.png", 0.55, 3.45, 6.1, 1.95);
T(s, "TurtleBot4, Dec 4: IR | stereo depth, emitter alternating (mirror, then closed glass)", { x: 0.55, y: 5.5, w: 6.1, h: 0.4, fontSize: 12, italic: true, color: MUTED });
img(s, "report_ieee/figs/prev_separability.png", 6.95, 1.35, 5.85, 2.34);
T(s, "RealSense D435i, 27 stations: glint signal-to-noise per surface", { x: 6.95, y: 3.72, w: 5.85, h: 0.35, fontSize: 12, italic: true, color: MUTED });
bullets(s, [
  { text: "0 / 14 false alarms on doorways, walls and screens", options: { bold: true, color: G } },
  { text: "9 / 13 mirrors and glass detected: all 8 facing the camera", options: { bold: true, color: G } },
  "Close screens are bright but not at 2×: the depth check rejects them",
  "Turned away, the glint is out of view: no evidence, so the region stays imagined",
  { text: "Thresholds set on these same stations: separability, not held-out accuracy", options: { italic: true, color: MUTED } },
], { x: 6.95, y: 4.15, w: 5.85, h: 2.5, fontSize: 14 });
s.addNotes("(45 s) The videos are the raw strobe on the robot. On the right, the same test on a second camera, a RealSense, over 27 stations. A station counts as mirror or glass only if the glint is bright and sits at twice the surface distance. No false alarms on fourteen doorways, walls and screens; the two close screens are bright, but the depth check rejects them. All eight mirrors and glass facing the camera are found. The turned ones give no glint, so they stay imagined and the robot needs another experiment. Honest caveat: these thresholds were set on the same stations.");

// ---------------------------------------------------------------- 13. Selection results
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Result 4 · Cost-aware choice is near-optimal (sim)", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Eq. (cost-aware)", labels: ["λ = 3", "λ = 10", "λ = 100", "λ = 1000"], values: [1.11, 1.46, 2.08, 1.25] },
  { name: "Information only", labels: ["λ = 3", "λ = 10", "λ = 100", "λ = 1000"], values: [1.11, 1.46, 2.42, 1.50] },
  { name: "Random", labels: ["λ = 3", "λ = 10", "λ = 100", "λ = 1000"], values: [39.66, 22.34, 6.10, 1.98] },
], {
  x: 0.55, y: 1.35, w: 7.4, h: 4.9, barDir: "col", barGrouping: "clustered",
  chartColors: [G, LIME, "9AA7A2"], showLegend: true, legendPos: "b", legendFontSize: 12, legendFontFace: "+mn-lt",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelFontFace: "+mn-lt", dataLabelColor: "1C2622", dataLabelFormatCode: "0.0#",
  valAxisLogScaleBase: 10, valAxisMinVal: 1, valAxisMaxVal: 100, valAxisLabelFontSize: 11, catAxisLabelFontSize: 12,
  valAxisLabelFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: "5E6E68", valAxisLabelColor: "5E6E68",
  valGridLine: { color: "E1E7E4", size: 0.5 }, catGridLine: { style: "none" },
  showTitle: true, title: "Bayes risk relative to optimal (1 = optimal, log scale), TurtleBot4", titleFontSize: 13, titleFontFace: "+mn-lt", titleColor: "1C2622",
});
card(s, 8.3, 1.35, 4.5, 4.9);
T(s, "What it shows", { x: 8.55, y: 1.5, w: 4.0, h: 0.4, fontFace: "Cambria", fontSize: 18, bold: true, color: G });
bullets(s, [
  "With optimal stopping, the cost-aware rule is within 1% of optimal",
  "2–40× cheaper than random experiment choice",
  "Ignoring cost loses up to 23% when errors are expensive: it pays for a 4 s sidestep when a strobe would do",
  { text: "Placeholder costs and likelihoods; the measured 4 s strobe start-up must be fed back in", options: { italic: true, color: MUTED } },
], { x: 8.55, y: 2.0, w: 4.0, h: 4.1, fontSize: 15 });
foot(s, "Risk = expected seconds + λ · P(wrong label), median over a grid of scenes on the physics models; threshold stopping, best threshold per λ.");
s.addNotes("(30 s) Last result, in simulation, because the closed-loop robot runs are not done. Against the exact optimal policy, our cost-aware rule is within 1 percent when stopping is optimal and 2 to 40 times cheaper than choosing experiments at random. These use placeholder numbers; the real strobe cost we measured on the robot changes the ordering, and that is the next thing to feed in.");

// ---------------------------------------------------------------- 14. Dirty laundry & future work
pres.addSection({ title: "Wrap-up" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Wrap-up" });
s.addText("Dirty laundry and future work", { placeholder: "title" });
const dl = [
  ["Tricks we needed", RED, ["Projector at 400 mA: 500 mA crashes the OAK-D over the Pi's USB", "ISO 100: 45% of the wall saturated at ISO 400", "Pause the LiDAR motor during captures or the camera crashes", "Mask the robot's own body at the image edge"]],
  ["Went well / wrong", G, ["Strobe worked on the first robot session", "Networking cost more than perception: discovery server, ROS_SUPER_CLIENT, Python paths", "Battery 12–19%: stations placed by hand", "Screen-off control invalid (laptop moved)"]],
  ["Next", BLUE, ["Report: distance and angle sweep, held-out split, detection rate", "Short term: strobe inside the ROS driver (2 frames, not 4 s); costmap layer; 3-station closed loop vs LiDAR-only", "Long term (RSS 2027): full course vs 3 baselines; RealSense robot for transfer"]],
];
dl.forEach(([h, col, items], i) => {
  const x = 0.55 + i * 4.15;
  card(s, x, 1.4, 3.95, 5.2);
  T(s, h, { x: x + 0.25, y: 1.55, w: 3.45, h: 0.45, fontFace: "Cambria", fontSize: 20, bold: true, color: col });
  bullets(s, items, { x: x + 0.25, y: 2.15, w: 3.45, h: 4.35, fontSize: 15 });
});
s.addNotes("(45 s) Dirty laundry. We had to run the projector below its rated current, drop the gain, and pause the LiDAR, or the camera crashed. Robot networking cost more time than perception. The battery was low today, so I placed the stations by hand, and the screen-off control is invalid. Not done: the Nav2 costmap layer and the closed-loop pilot. Next: a proper sweep with a held-out set, the strobe inside the ROS driver, then the three-station closed loop, and for RSS the full course and a second robot.");

// ---------------------------------------------------------------- 15. Conclusion
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Wrap-up" });
T(s, "Conclusion", { x: 0.6, y: 0.5, w: 8, h: 0.8, fontFace: "Cambria", fontSize: 36, bold: true, color: "FFFFFF" });
T(s, "A robot does not have to guess whether a surface is real: it can switch its own light and look.", { x: 0.6, y: 1.4, w: 11.8, h: 0.9, fontSize: 22, color: LIME, italic: true });
const concl = [
  ["0 slips", "per-frame strobe of both emitters on a stock TurtleBot4"],
  ["4.40 m", "LiDAR through a closed glass door 1 m away: the failure, measured"],
  ["2.1–2.2×", "own-light glint depth over surface depth on mirror and glass: a virtual source"],
  ["≤ 1%", "cost-aware choice from optimal, 2–40× better than random (sim)"],
];
concl.forEach(([big, small], i) => {
  const x = 0.6 + i * 3.1;
  T(s, big, { x, y: 2.75, w: 2.9, h: 0.9, fontFace: "Cambria", fontSize: 36, bold: true, color: "FFFFFF" });
  T(s, small, { x, y: 3.7, w: 2.8, h: 1.2, fontSize: 15, color: "C8D6D0" });
});
T(s, "Why it matters: glass and mirrors are in every building robots drive in, and today the map silently calls them free space. Measuring instead of guessing lets the planner detour only where the robot could not verify.", { x: 0.6, y: 5.2, w: 11.9, h: 1.0, fontSize: 16, color: "FFFFFF" });
T(s, "Questions?", { x: 0.6, y: 6.5, w: 4, h: 0.5, fontSize: 18, bold: true, color: LIME });
s.addNotes("(30 s) To conclude: the strobe works on a stock robot, the passive failure is real and measured, the robot's own light marks mirrors and glass and triangulates at twice the surface distance, as the physics predicts, and choosing experiments by information per second is near-optimal in simulation. It matters because today the map silently calls glass free space. Thank you, happy to take questions.");

const OUTF = path.join(__dirname, "Interventional_Perception_Final_Presentation.pptx");
pres.writeFile({ fileName: OUTF }).then(async () => {
  const SK = process.env.SKILL_DIR;
  if (SK) { const { applyTheme } = require(path.join(SK, "scripts/apply_theme.js")); await applyTheme(OUTF, THEME); }
  console.log("wrote", OUTF);
});
