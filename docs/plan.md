# Plan and milestones

## Phase 1 — Oct 7 → Nov 7 (no TurtleBot needed)

- [ ] **Emitter go/no-go (by Oct 15).** Bare OAK-D Pro on USB: run Luxonis
      `mono_preview_alternate_pro.py`; measure alternation latency and desync rate at 30 FPS;
      verify emitter state from image content; confirm flood-LED wavelength (spectrometer or
      940 nm filter). Decision: OAK-D path vs RealSense vs LED array.
  - **RealSense D435i: GO (Oct 8).** Firmware toggle (`emitter_on_off`), 848x480 at 30 FPS, fw
    5.15.1.55. 0 emitter slips in 13,200 frames over six captures (longest 5,400 frames / 3 min),
    15 on/off pairs per second, state read from image content. Frame metadata was wrong on every
    frame of one run and right on every frame of the others, so it is not used.
    Open: dot visibility vs range and ambient light (bright white walls clip before far dots
    become visible); the D435i has no flood LED.
  - **OAK-D Pro: not yet tested** (Script-node toggle, flood LED wavelength).
- [ ] **Failure analysis.** Download 3D-Visual-Illusion (real split, 72 scenes / 617 frames) and
      Booster. Run OAK on-device stereo / RAFT-Stereo, Depth Anything 3, VGGT; report bad2 per
      surface class.
- [ ] **Hand-carried capture rig.** OAK-D Pro + RPLIDAR on a cart; record strobe-alternated mono
      pairs, stereo depth, LiDAR. Stations: mirror, glass door, poster, TV, plain wall;
      1–4 m, several angles, two lighting levels → `data/campus_v0/`.
- [ ] **Physics models v0.** One predictive model per hypothesis per experiment (table below);
      sanity-check on Blender renders with a co-located 940 nm spotlight.
- [ ] **Offline separability** (low bar; `scripts/separability.py`): confusion matrix + per-class AUROC vs baselines
      (depth-model confidence, LiDAR intensity, flash/no-flash glass mask).

## Phase 2 — Nov 7 → Dec 4 (first embodiment: TurtleBot4)

- [ ] Sequential test online (pattern / flood strobe, lateral motion, range scan), cost model from measured timings.
- [ ] Nav2 provenance costmap layer plugin (`ros2/`).
- [ ] 3-station closed-loop pilot vs LiDAR-only; ablation cost-aware vs random.
- [ ] RSS 2027 Stage-1 extended abstract (6 pages) — **due Dec 4**.

## Spring 2027 — high bar

- [ ] Full 4-class lobby course (mirrors and glass both included) vs LiDAR-only, stereo+LiDAR, learned-depth-only (10 runs each).
- [ ] Second embodiment (RealSense D435/D455 on a different robot) to show transfer.
- [ ] Model-under-test sweep (stereo, Depth Anything 3, VGGT); detection power vs range and lux.
- [ ] RSS key dates: Stage-1 decisions Feb 5, Extension Charter Feb 26, final paper Apr 16.

## Predicted signatures

Mirror and glass are one hypothesis, `specular` (Nov 2): on the D435i both reflected the emitter
at twice the plane distance with overlapping strength, and no remote experiment told them apart.
The dataset keeps them as separate instance labels.

| Hypothesis | Pattern strobe | Flood strobe | Lateral motion (10–20 cm) | Range scan |
|---|---|---|---|---|
| Real geometry | dots land at stereo depth | inverse-square falloff at that depth | parallax matches depth | range matches |
| Flat picture | dots on one plane | uniform falloff, no relief shading | pure homography | range is the plane |
| Video screen | dots on one plane (on−off cancels emission); low return, high ambient-to-return ratio; no glint at 2× | low differential return | pure homography | range is the plane |
| Planar mirror | dots on the virtual room; own emitter reflection at 2× plane distance, only while the foot of the perpendicular lies on the mirror | virtual scene lit as if twice as far | parallax of the virtual room | range to reflected scene |
| Glass pane | dots pass through; own emitter reflection at 2× plane distance, as bright as a mirror's (same visibility condition) | weak diffuse return; pane highlight | parallax of far scene | beam passes through |

## Evaluation

1. Separability — 4-class confusion (real, picture, screen, specular), per-class AUROC.
2. Experiment efficiency — # and cost of experiments per decision, time-to-decision.
3. Closed loop — collisions, false stops, false-obstacle / false-free-space costmap area, detour length.
4. Generality — RealSense embodiment; model-under-test sweep.
