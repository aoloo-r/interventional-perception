"""Physics models v0: what each experiment should measure under each surface hypothesis.

Geometry. The robot looks at a candidate planar surface ``plane_distance`` metres away whose
appearance suggests a scene at ``apparent_depth`` (the depicted corridor of a poster or screen, the
virtual room of a mirror, the room behind a pane, or the real geometry itself). ``real`` means the
scene is where it appears to be and there is no surface at the plane.

Each experiment yields a small vector of observables:

    pattern_strobe   depth at which the projected dots triangulate; their diffuse on-minus-off
                     return; strength of the specular image of the robot's own emitter (the
                     "glint"), counted only when it triangulates at twice the plane distance
    flood_strobe     diffuse on-minus-off return; glint strength
    lateral_motion   depth implied by parallax
    range_scan       range of the return
    contact          distance at which the robot touches something

Idealisations, all to be checked against captures: perfectly planar and clean mirror and glass,
Lambertian scene, emitter co-located with the camera, no frame or edge cues. The glint is visible
only when the foot of the perpendicular from the camera lies on the surface, i.e. within
``half_extent`` of the point the camera faces: a 40 cm mirror at 2 m lost it when turned 7 degrees
(D435i bench). A display's anti-glare coating spreads its reflection so that it does not
triangulate at twice the distance (two close head-on captures), so a screen shows no glint. The
glint is scored by presence, not strength: a door pane gave one as bright as the mirror's (signal
to noise 196-5634 against 327-3832), so strength does not separate mirror from glass, and the
two are one hypothesis, ``specular``.
Constants in ``Optics`` and ``Noise`` are placeholders, not measurements.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .hypotheses import SURFACES, Experiment, Surface


@dataclass(frozen=True)
class Scene:
    plane_distance: float          # m, to the candidate surface
    apparent_depth: float          # m, depth the appearance suggests (>= plane_distance)
    incidence_deg: float = 0.0     # angle between the optical axis and the surface normal
    half_extent: float = np.inf    # m, from the point the camera faces to the surface's edge
    albedo: float = 0.5            # diffuse albedo of whatever finally scatters the light


@dataclass(frozen=True)
class Optics:
    screen_albedo: float = 0.05        # diffuse return of a display in the emitter band
    half_fov_deg: float = 43.0
    floor: float = 1e-3                # strength reported when nothing is detected


@dataclass(frozen=True)
class Noise:
    depth_per_m2: float = 0.02     # stereo / parallax depth sigma = this * depth^2
    log_return: float = 0.7        # natural-log sigma of diffuse return; dominated by unknown albedo
    log_glint: float = 0.5
    range_m: float = 0.03
    contact_m: float = 0.05


def _glint(surface: Surface, scene: Scene, optics: Optics) -> float:
    tilt = np.radians(abs(scene.incidence_deg))
    if abs(scene.incidence_deg) >= optics.half_fov_deg or scene.plane_distance * np.tan(tilt) > scene.half_extent:
        return optics.floor
    return 1.0 if surface is Surface.SPECULAR else optics.floor


def _light_path(surface: Surface, scene: Scene, optics: Optics) -> tuple[float, float]:
    """Depth at which emitted light is diffusely scattered, and the round-trip gain on the way."""
    d, z = scene.plane_distance, scene.apparent_depth
    return {
        Surface.REAL: (z, scene.albedo),
        Surface.PICTURE: (d, scene.albedo),
        Surface.SCREEN: (d, optics.screen_albedo),
        # the 10-20% lost at a mirror or pane is indistinguishable from the unknown albedo of the
        # scene behind it; modelling it would let pattern and flood returns, which share that
        # albedo, count the same weak evidence twice
        Surface.SPECULAR: (z, scene.albedo),
    }[surface]


def signature(surface: Surface, experiment: Experiment, scene: Scene, optics: Optics = Optics()) -> np.ndarray:
    """Predicted observables for one experiment (depths in metres, strengths in natural log)."""
    depth, gain = _light_path(surface, scene, optics)
    glint = np.log(_glint(surface, scene, optics))
    ret = np.log(gain / depth ** 2)
    if experiment is Experiment.PATTERN_STROBE:
        return np.array([depth, ret, glint])
    if experiment is Experiment.FLOOD_STROBE:
        return np.array([ret, glint])
    if experiment in (Experiment.LATERAL_MOTION, Experiment.RANGE_SCAN):
        # a flat picture or screen moves as its own plane; mirror and glass show the far scene
        return np.array([depth])
    if experiment is Experiment.CONTACT:
        return np.array([scene.apparent_depth if surface is Surface.REAL else scene.plane_distance])
    raise ValueError(experiment)


def _sigma(experiment: Experiment, sig: np.ndarray, noise: Noise) -> np.ndarray:
    if experiment is Experiment.PATTERN_STROBE:
        return np.array([noise.depth_per_m2 * sig[0] ** 2, noise.log_return, noise.log_glint])
    if experiment is Experiment.FLOOD_STROBE:
        return np.array([noise.log_return, noise.log_glint])
    if experiment is Experiment.LATERAL_MOTION:
        return np.array([noise.depth_per_m2 * sig[0] ** 2])
    if experiment is Experiment.RANGE_SCAN:
        return np.array([noise.range_m])
    return np.array([noise.contact_m])


def likelihood(
    experiment: Experiment,
    scene: Scene,
    optics: Optics = Optics(),
    noise: Noise = Noise(),
    samples: int = 4000,
    seed: int = 0,
) -> np.ndarray:
    """``L[h, y]``: probability that a measurement under hypothesis ``h`` is closest to the
    signature of hypothesis ``y``. Hypotheses with the same signature get the same row, so the
    experiment carries no information between them. Rows and columns follow ``SURFACES``.
    """
    rng = np.random.default_rng(seed)
    sigs = np.array([signature(s, experiment, scene, optics) for s in SURFACES])
    sigmas = np.array([_sigma(experiment, sig, noise) for sig in sigs])
    L = np.zeros((len(SURFACES), len(SURFACES)))
    for h in range(len(SURFACES)):
        x = rng.normal(sigs[h], sigmas[h], (samples, sigs.shape[1]))
        dist = (((x[:, None, :] - sigs[None]) / sigmas[None]) ** 2).sum(-1)
        dist += rng.uniform(0, 1e-9, dist.shape)   # split exact ties evenly
        L[h] = np.bincount(dist.argmin(1), minlength=len(SURFACES)) / samples
    return L


def confusable(L: np.ndarray, tolerance: float = 0.1) -> list[set[Surface]]:
    """Groups of hypotheses an experiment cannot tell apart (rows within ``tolerance`` in
    total variation)."""
    groups: list[set[Surface]] = []
    for i, s in enumerate(SURFACES):
        for g in groups:
            j = SURFACES.index(next(iter(g)))
            if 0.5 * np.abs(L[i] - L[j]).sum() < tolerance:
                g.add(s)
                break
        else:
            groups.append({s})
    return groups
