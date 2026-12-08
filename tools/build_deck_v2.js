// Final presentation, v2: plain lab-talk style. One message per slide, one large figure, little text.
// Run: node build_deck_v2.js   (needs pptxgenjs; SKILL_DIR for applyTheme)
const path = require("path");
const fs = require("fs");
const pptxgen = require(process.env.PPTXGENJS || "pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const F = (p) => path.join(ROOT, p);
const b64 = (p) => "image/png;base64," + fs.readFileSync(F(p)).toString("base64");

const THEME = {
  name: "Interventional Perception",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: { dk1: "222222", lt1: "FFFFFF", dk2: "1F3A33", lt2: "F2F2F2", accent1: "005A43", accent2: "C0392B",
            accent3: "2B6CB0", accent4: "B07A20", accent5: "777777", accent6: "1F3A33", hlink: "005A43", folHlink: "777777" },
};
const INK = "222222", GREY = "6B6B6B", GREEN = "005A43", RED = "C0392B", BLUE = "2B6CB0";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.author = "Austine Oloo";
pres.title = "Interventional Perception";
pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };

const LOGO = path.join(__dirname, "assets", "binghamton_logo.png");   // 960 x 315
pres.defineSlideMaster({
  title: "PLAIN",
  background: { color: "FFFFFF" },
  objects: [
    { image: { path: LOGO, x: 11.25, y: 0.38, w: 1.6, h: 0.525 } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 10.4, h: 0.8, fontFace: "Calibri", fontSize: 30,
                                bold: true, color: GREEN, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { rect: { x: 0, y: 7.14, w: 13.333, h: 0.36, fill: { color: GREEN }, line: { color: GREEN } } },
    { text: { text: "Interventional Perception  ·  Austine Oloo  ·  CS 525 Robot Perception", options: { x: 0.6, y: 7.17, w: 9, h: 0.3, fontSize: 11, color: "FFFFFF", fontFace: "Calibri", margin: 0, valign: "middle" } } },
  ],
  slideNumber: { x: 12.3, y: 7.17, w: 0.6, h: 0.3, fontSize: 11, color: "FFFFFF", fontFace: "Calibri", align: "right" },
});
pres.defineSlideMaster({
  title: "TITLE",
  background: { color: "FFFFFF" },
  objects: [
    { image: { path: LOGO, x: 0.9, y: 0.75, w: 3.2, h: 1.05 } },
    { rect: { x: 0, y: 6.45, w: 13.333, h: 1.05, fill: { color: GREEN }, line: { color: GREEN } } },
    { text: { text: "CS 525 Robot Perception  ·  Final presentation  ·  December 2026", options: { x: 0.9, y: 6.6, w: 11.5, h: 0.75, fontSize: 18, color: "FFFFFF", fontFace: "Calibri", margin: 0, valign: "middle" } } },
  ],
});

const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontFace: "Calibri", fontSize: 20, color: INK, margin: 0, valign: "top" }, o));
const bullets = (s, items, o) => s.addText(items.map((t, i) => {
  const run = typeof t === "string" ? { text: t } : t;
  return { text: run.text, options: Object.assign({ bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 10 }, run.options || {}) };
}), Object.assign({ isTextBox: true, fontFace: "Calibri", fontSize: 20, color: INK, valign: "top", margin: 0 }, o));
const img = (s, p, x, y, w, h) => s.addImage({ path: F(p), x, y, w, h });
const caption = (s, text, x, y, w) => T(s, text, { x, y, w, h: 0.35, fontSize: 14, color: GREY, italic: true });
const video = (s, p, cover, x, y, w, h) => s.addMedia({ type: "video", path: F(p), cover: b64(cover), x, y, w, h });
const slide = (title, section) => { const s = pres.addSlide({ masterName: "PLAIN", sectionTitle: section }); s.addText(title, { placeholder: "title" }); return s; };

// ---------------------------------------------------------------- 1. Title (text only)
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Introduction" });
T(s, "Interventional Perception", { x: 0.9, y: 2.45, w: 11.5, h: 1.0, fontSize: 50, bold: true, color: GREEN });
T(s, "Verifying surfaces through the robot's own light, motion and contact", { x: 0.9, y: 3.5, w: 11.5, h: 0.6, fontSize: 24, color: GREY });
T(s, [{ text: "Austine Oloo", options: { bold: true, breakLine: true } },
      { text: "School of Computing, Binghamton University" }],
  { x: 0.9, y: 4.7, w: 11.5, h: 0.9, fontSize: 20, color: INK, paraSpaceAfter: 4 });
s.addNotes("(30 s) Hi, I'm Austine Oloo. My project is interventional perception: instead of trusting how a surface looks, the robot verifies it by intervening, first with its own light.");

// ---------------------------------------------------------------- 2. Motivation
s = slide("A closed glass door looks like an open one", "Introduction");
img(s, "slides_figs/plain_glass.png", 0.6, 1.4, 5.9, 3.69);
img(s, "slides_figs/plain_open.png", 6.8, 1.4, 5.9, 3.69);
T(s, [{ text: "Door closed:  ", options: { bold: true, color: RED } }, { text: "LiDAR 4.40 m, stereo 6.9 m" }], { x: 0.6, y: 5.2, w: 5.9, h: 0.4, fontSize: 18 });
T(s, [{ text: "Door open:  ", options: { bold: true, color: BLUE } }, { text: "LiDAR 4.44 m, stereo 6.5 m" }], { x: 6.8, y: 5.2, w: 5.9, h: 0.4, fontSize: 18 });
T(s, "Every depth sensor on the robot is fooled the same way, so fusing them doesn't help.", { x: 0.6, y: 6.05, w: 12.1, h: 0.5, fontSize: 20 });
s.addNotes("(1 min) This is our TurtleBot's camera, one metre from a glass door. On the left the door is closed, on the right it's open, and the robot hasn't moved. Its LiDAR reads four point four metres in both cases, and stereo reads six or seven. To the robot, the closed door is open space. Mirrors, posters and screens fool it the same way, and since all its sensors agree, fusing them doesn't help. The error comes from optics, so more data won't fix it. That's the problem: a robot needs a way to check a surface before trusting it.");

// ---------------------------------------------------------------- 3. Related work
pres.addSection({ title: "Background" });
s = slide("What others have done", "Background");
const H = (t) => ({ text: t, options: { bold: true, color: INK, fontSize: 16, fill: { color: "F2F2F2" } } });
const C = (t, o) => ({ text: t, options: Object.assign({ fontSize: 16 }, o || {}) });
s.addTable([
  [H("Work"), H("What they did"), H("What is still missing")],
  [C("Yao et al. ¹", { bold: true }), C("Benchmark of pictures and screens; a vision-language model decides which depth to trust"), C("A guess from appearance, not a measurement")],
  [C("Hopkins et al. ²", { bold: true }), C("A small drone finds glass from its own depth projector's speckle"), C("Never switches the light; glass only")],
  [C("Atanasov et al. ³", { bold: true }), C("Picks camera viewpoints by hypothesis testing with action costs"), C("Viewpoints only, not light, motion or contact")],
], { x: 0.6, y: 1.45, w: 12.1, colW: [2.3, 5.4, 4.4], border: { type: "solid", pt: 0.75, color: "D0D0D0" }, fontFace: "Calibri", valign: "middle", rowH: 0.9 });
T(s, "Missing: a robot that tests a surface with its own light, and chooses which test to run.", { x: 0.6, y: 5.35, w: 12.1, h: 0.5, fontSize: 20, bold: true, color: GREEN });
T(s, "¹ C. Yao et al., \"3D Visual Illusion Depth Estimation,\" NeurIPS 2025.   ² Hopkins, Murali, Kumar, Taylor, \"Real-Time Glass Detection and Reprojection using Sensor Fusion Onboard Aerial Robots,\" arXiv 2025.   ³ N. Atanasov et al., \"Hypothesis Testing Framework for Active Object Detection,\" ICRA 2013.",
  { x: 0.6, y: 6.35, w: 12.1, h: 0.55, fontSize: 10, color: GREY, valign: "bottom" });
s.addNotes("(2 min) Three works are closest. Yao and colleagues built a benchmark of pictures and screens that fool depth models; their fix asks a vision-language model which regions to trust, which is still a guess from appearance. Hopkins and colleagues detect glass on a small drone from the speckle of its own depth projector, but they never switch that light on and off, and they only handle glass. Atanasov and colleagues choose camera viewpoints by sequential hypothesis testing with action costs, the decision theory we build on, but their actions are viewpoints, not physical tests of a surface. What's missing is a robot that uses its own light as an experiment and decides which experiment to run.");

// ---------------------------------------------------------------- 4. Approach
pres.addSection({ title: "Method" });
s = slide("Our idea: treat depth as a hypothesis, and test it", "Method");
img(s, "stills/00_overview.png", 0.6, 1.35, 12.1, 4.56);
T(s, [{ text: "In: ", options: { bold: true } }, { text: "sensor data of a region the robot can't trust.      " },
      { text: "Out: ", options: { bold: true } }, { text: "the surface class, and how it was verified." }], { x: 0.6, y: 6.15, w: 12.1, h: 0.45, fontSize: 18 });
s.addNotes("(1 min) Here is the whole method. One: where depth can't be trusted, the robot keeps five hypotheses: real geometry, a picture, a screen, a mirror or glass. Two: it picks the experiment worth the most information per unit cost. Three: it runs it and compares the result with what physics predicts for each hypothesis; if that's not decisive, it picks another. Four: the answer goes into the costmap, together with how it was established: measured, verified, or imagined.");

// ---------------------------------------------------------------- 5. Step 1
s = slide("Step 1: switch the robot's own light, every frame", "Method");
video(s, "videos/01_oakd_pattern_strobe_slowmo.mp4", "slides_figs/cover_01_oakd_pattern_strobe_slowmo.png", 0.6, 1.4, 7.4, 4.66);
caption(s, "OAK-D Pro on the TurtleBot4, dot projector on / off (slowed down)", 0.6, 6.15, 7.4);
bullets(s, ["30 frames/s: 15 on/off pairs every second", "On minus off keeps only the robot's own light", "Which frame is \"on\" is read from the image itself"],
  { x: 8.4, y: 1.6, w: 4.3, h: 4.2, fontSize: 20 });
s.addNotes("(45 s) The first experiment costs almost nothing. A small script on the camera switches the infrared dot projector on and off on every frame. Subtract an off frame from an on frame, and everything except the robot's own light cancels. We decide which frames were on from the images themselves, because the camera's metadata is sometimes a frame off.");

// ---------------------------------------------------------------- 6. Step 2
s = slide("Step 2: compare with what physics predicts", "Method");
img(s, "stills/11_virtual_source.png", 1.6, 1.35, 10.1, 4.55);
T(s, [{ text: "Mirror or glass: ", options: { bold: true, color: GREEN } }, { text: "glint at 2d        " },
      { text: "Light on the surface: ", options: { bold: true } }, { text: "at d        " },
      { text: "Open doorway: ", options: { bold: true } }, { text: "no glint" }], { x: 0.6, y: 6.1, w: 12.1, h: 0.45, fontSize: 19, align: "center" });
s.addNotes("(45 s) Each hypothesis predicts something different. A mirror or a glass pane sends the robot's light straight back, and because it's a mirror image, the two cameras see that glint at twice the distance of the surface. A real light on the surface would sit at the surface, and an open doorway sends nothing back. So where the glint is tells us what the surface is, with no training data.");

// ---------------------------------------------------------------- 7. Steps 3-4
s = slide("Steps 3–4: choose a test, record the result", "Method");
T(s, [{ text: "Next test = most information per second:  ", options: { bold: true } }, { text: "strobe 2 frames · LiDAR 0.15 s · sidestep 4 s · bump 15 s" }],
  { x: 0.6, y: 1.4, w: 12.1, h: 0.45, fontSize: 18 });
img(s, "stills/10_costmap_three.png", 0.6, 2.15, 12.1, 3.66);
caption(s, "Costmaps from the robot's real LiDAR scans (red triangle: robot)", 0.6, 5.9, 12.1);
T(s, "Nothing decisive? The region stays \"imagined\": the robot slows down there and tries another test.", { x: 0.6, y: 6.3, w: 12.1, h: 0.45, fontSize: 19 });
s.addNotes("(1 min) Which test to run? The one with the most expected information per second of robot time: a strobe costs two frames, a sidestep four seconds, so light comes first. The answer is written into the costmap along with how it was established. These are our robot's real scans: the closed glass door becomes an obstacle even though the LiDAR saw nothing, the open door is verified free, and the turned mirror, where nothing was decisive, stays imagined, so the robot slows down and tries another test.");

// ---------------------------------------------------------------- 8. Setup
pres.addSection({ title: "Results" });
s = slide("Setup", "Results");
s.addTable([
  [C("Robot", { bold: true }), C("TurtleBot4: OAK-D Pro camera (IR dots + flood light), RPLIDAR, Create 3 base")],
  [C("Second camera", { bold: true }), C("Intel RealSense D435i, hand-held")],
  [C("Stations", { bold: true }), C("5 on the robot at about 1 m; 27 on the RealSense at 1–4 m")],
  [C("Baselines", { bold: true }), C("The robot's own LiDAR and stereo depth")],
  [C("Metrics", { bold: true }), C("Strobe errors · glint brightness · glint depth ÷ surface distance · false alarms")],
], { x: 0.6, y: 1.5, w: 12.1, colW: [2.6, 9.5], border: { type: "none" }, fontFace: "Calibri", valign: "middle", rowH: 0.75 });
s.addNotes("(30 s) The setup: a standard TurtleBot4 with an OAK-D Pro camera, which has an infrared dot projector and flood light, plus a hand-held RealSense as a second camera. Five stations on the robot, twenty-seven on the RealSense. We compare against the robot's own LiDAR and stereo, as a navigation stack would use them.");

// ---------------------------------------------------------------- 9. Result 1
s = slide("The strobe works on a stock robot: no errors", "Results");
img(s, "stills/02_oakd_strobe_trace_hi.png", 0.6, 1.35, 7.6, 4.98);
bullets(s, ["0 errors in 16,200 frames, two cameras", "Every frame alternates, even while auto-exposure settles", "Stereo needs the dots: 98% valid depth with them, about 10% without"],
  { x: 8.6, y: 1.6, w: 4.1, h: 4.5, fontSize: 19 });
s.addNotes("(30 s) First, the hardware question: can a stock robot do this at all? Yes. Brightness alternates on every single frame, red on, blue off, zero errors in over sixteen thousand frames on two cameras.");

// ---------------------------------------------------------------- 10. Result 2
s = slide("Passive depth fails on these surfaces", "Results");
img(s, "stills/09_lidar_glass_vs_open_hi.png", 0.6, 1.45, 6.2, 2.72);
img(s, "report_ieee/figs/prev_failure_analysis.png", 7.1, 1.55, 5.6, 2.12);
caption(s, "Our robot: door closed (red) vs open (blue)", 0.6, 4.3, 6.2);
caption(s, "Public benchmarks: Booster, 3D-Visual-Illusion", 7.1, 4.3, 5.6);
bullets(s, ["LiDAR sees straight through the closed door", "Stereo and learned depth get 67–82% of glass and mirror pixels wrong, mostly too far"],
  { x: 0.6, y: 5.05, w: 12.1, h: 1.5, fontSize: 20 });
s.addNotes("(45 s) The failure, measured two ways. On our robot, the LiDAR picture barely changes when the glass door closes. On public benchmarks, stereo and Depth Anything get two thirds or more of glass and mirror pixels wrong, mostly placing the surface too far away, which is exactly the error that sends a robot into a glass door.");

// ---------------------------------------------------------------- 11. Result 3
s = slide("The robot's own light finds glass and mirrors", "Results");
img(s, "stills/08b_stations_compact_hi.png", 0.6, 1.3, 12.1, 4.81);
T(s, [{ text: "Glint at 2.11× (mirror), 2.21× (glass), 1.99× (glossy screen) the surface distance; " }, { text: "none at the open door.", options: { bold: true } }],
  { x: 0.6, y: 6.25, w: 12.1, h: 0.45, fontSize: 18 });
s.addNotes("(45 s) The main result, on the robot. Top: the camera view. Middle: on minus off. Bottom: stereo depth. Head-on, the mirror, the closed glass and a glossy laptop screen all return a glint, and it sits at about twice the surface distance, just as predicted. The open doorway returns nothing. Turned thirty-five degrees, the mirror's glint is out of view, so the robot simply has no evidence yet.");

// ---------------------------------------------------------------- 12. Result 3b
s = slide("It also works on a second camera", "Results");
video(s, "videos/03_robot_mirror_headon_dec4.mp4", "slides_figs/cover_03_robot_mirror_headon_dec4.png", 0.6, 1.35, 6.1, 1.95);
video(s, "videos/03_robot_glass_headon_dec4.mp4", "slides_figs/cover_03_robot_glass_headon_dec4.png", 0.6, 3.45, 6.1, 1.95);
caption(s, "Robot footage: infrared view | stereo depth", 0.6, 5.5, 6.1);
img(s, "report_ieee/figs/prev_separability.png", 7.0, 1.4, 5.7, 2.28);
caption(s, "RealSense, 27 stations", 7.0, 3.75, 5.7);
bullets(s, [{ text: "0 / 14 false alarms", options: { bold: true, color: GREEN } }, { text: "9 / 13 mirrors and glass found (all 8 facing the camera)", options: { bold: true, color: GREEN } }, "Thresholds set on these same stations"],
  { x: 7.0, y: 4.3, w: 5.7, h: 2.2, fontSize: 18 });
s.addNotes("(45 s) The videos are the raw strobe on the robot. On a second camera, across twenty-seven stations: no false alarms on doorways, walls or screens, and every mirror and glass pane facing the camera was found. The ones turned away gave no glint, so they stay imagined. One caveat: these thresholds were set on the same stations.");

// ---------------------------------------------------------------- 13. Result 4
s = slide("Choosing tests by information is near-optimal", "Results");
s.addChart(pres.charts.BAR, [
  { name: "Ours: information per second", labels: ["3 s", "10 s", "100 s", "1000 s"], values: [1.11, 1.46, 2.08, 1.25] },
  { name: "Random order", labels: ["3 s", "10 s", "100 s", "1000 s"], values: [39.66, 22.34, 6.10, 1.98] },
], { x: 0.6, y: 1.35, w: 8.0, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [GREEN, "B5B5B5"],
     showLegend: true, legendPos: "b", legendFontSize: 13, legendFontFace: "+mn-lt", showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11,
     dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0#", valAxisLogScaleBase: 10, valAxisMinVal: 1, valAxisMaxVal: 100,
     valAxisLabelFontSize: 12, catAxisLabelFontSize: 13, valAxisLabelFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt",
     catAxisLabelColor: "555555", valAxisLabelColor: "555555", valGridLine: { color: "E5E5E5", size: 0.5 }, catGridLine: { style: "none" },
     showCatAxisTitle: true, catAxisTitle: "cost of a wrong answer", catAxisTitleFontSize: 13, catAxisTitleColor: "555555",
     showValAxisTitle: true, valAxisTitle: "risk relative to optimal (1 = optimal)", valAxisTitleFontSize: 13, valAxisTitleColor: "555555" });
bullets(s, ["Within 1% of the optimal choice", "Up to 40× cheaper than a random order", { text: "Simulation with placeholder costs", options: { italic: true, color: GREY } }],
  { x: 9.0, y: 1.8, w: 3.7, h: 4.0, fontSize: 19 });
s.addNotes("(30 s) Last result, in simulation, because the closed-loop runs aren't done. Choosing the test with the most information per second comes within one percent of the optimal policy and is up to forty times cheaper than a random order. These use placeholder costs, and the real strobe cost we measured on the robot still has to be fed in.");

// ---------------------------------------------------------------- 14. Limitations and next steps
pres.addSection({ title: "Wrap-up" });
s = slide("What didn't work, and what's next", "Wrap-up");
T(s, "Dirty laundry", { x: 0.6, y: 1.45, w: 5.8, h: 0.5, fontSize: 22, bold: true, color: RED });
bullets(s, ["Low battery: stations placed by hand", "Projector run below rated current; LiDAR paused while strobing", "Thresholds set on the same data; no closed-loop run yet"],
  { x: 0.6, y: 2.1, w: 5.8, h: 3.8, fontSize: 19 });
T(s, "Next", { x: 6.9, y: 1.45, w: 5.8, h: 0.5, fontSize: 22, bold: true, color: GREEN });
bullets(s, ["Strobe inside the ROS driver: 2 frames, not 4 seconds", "Costmap layer in Nav2, closed-loop runs vs LiDAR-only", "Held-out sweep over distance, angle and lighting"],
  { x: 6.9, y: 2.1, w: 5.8, h: 3.8, fontSize: 19 });
s.addNotes("(45 s) Dirty laundry. The battery was low on our last session, so I placed the stations by hand. To keep the camera from crashing we ran the projector below its rated current and paused the LiDAR while strobing. Thresholds were set on the same data, and the closed-loop navigation run isn't done. Next: run the strobe inside the robot's driver so it costs two frames, build the costmap layer in Nav2 and compare against LiDAR-only navigation, and do a held-out sweep.");

// ---------------------------------------------------------------- 15. Conclusion
s = slide("Takeaways", "Wrap-up");
bullets(s, [
  "A robot can test a surface with light it already carries",
  "Its own glint, at twice the surface distance, marks mirrors and glass that LiDAR and stereo miss",
  "Tests are chosen by information per second, and the result goes into the map with how it was verified",
], { x: 0.6, y: 1.6, w: 12.1, h: 3.4, fontSize: 24 });
T(s, "Thank you. Questions?", { x: 0.6, y: 5.4, w: 12.1, h: 0.8, fontSize: 32, bold: true, color: GREEN });
s.addNotes("(30 s) To wrap up: a robot doesn't have to guess what a surface is. It can switch its own light and look, and that glint at twice the distance marks the mirrors and glass that its other sensors miss. This matters because glass and mirrors are in every building robots work in, and today the map silently calls them free space. Thank you, I'm happy to take questions.");

const OUTF = path.join(__dirname, "Interventional_Perception_Final_Presentation.pptx");
pres.writeFile({ fileName: OUTF }).then(async () => {
  const SK = process.env.SKILL_DIR;
  if (SK) { const { applyTheme } = require(path.join(SK, "scripts/apply_theme.js")); await applyTheme(OUTF, THEME); }
  console.log("wrote", OUTF);
});
