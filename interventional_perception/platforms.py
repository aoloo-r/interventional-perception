"""Robot platform profiles.

The method needs only *capabilities*, not a specific robot. A platform declares which
interventions it can run and what each costs (seconds of robot time); the sequential test then
chooses among whatever is available. Adding a robot means adding a profile here plus a driver that
implements the experiments it lists.

Minimum requirement: at least one active-illumination experiment (pattern or flood strobe) or
lateral motion. Range and contact experiments are optional.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .hypotheses import Experiment


@dataclass(frozen=True)
class Platform:
    name: str
    description: str
    costs: dict[Experiment, float] = field(default_factory=dict)  # experiment -> seconds
    notes: str = ""

    @property
    def experiments(self) -> list[Experiment]:
        return list(self.costs)

    def supports(self, experiment: Experiment) -> bool:
        return experiment in self.costs

    def validate(self) -> None:
        active = {Experiment.PATTERN_STROBE, Experiment.FLOOD_STROBE, Experiment.LATERAL_MOTION}
        if not active & set(self.costs):
            raise ValueError(f"{self.name}: needs an active-illumination or lateral-motion experiment")


# Costs below are placeholders until measured on each platform.

TURTLEBOT4 = Platform(
    name="turtlebot4",
    description="TurtleBot4 Standard: OAK-D Pro, RPLIDAR A1, iRobot Create 3 (first embodiment, course robot)",
    costs={
        Experiment.PATTERN_STROBE: 0.07,   # ~2 frames at 30 FPS via DepthAI Script node
        Experiment.FLOOD_STROBE: 0.07,
        Experiment.RANGE_SCAN: 0.15,
        Experiment.LATERAL_MOTION: 4.0,    # 10-20 cm base sidestep
        Experiment.CONTACT: 15.0,          # Create 3 bumper IR
    },
)

HANDHELD_OAKD = Platform(
    name="handheld_oakd",
    description="Hand-carried OAK-D Pro + RPLIDAR rig (Phase 1, no robot required)",
    costs={
        Experiment.PATTERN_STROBE: 0.07,
        Experiment.FLOOD_STROBE: 0.07,
        Experiment.RANGE_SCAN: 0.15,
        Experiment.LATERAL_MOTION: 3.0,    # operator sidestep on a rail or marked floor
    },
    notes="No contact sensing; motion is human-executed.",
)

REALSENSE = Platform(
    name="realsense",
    description="Any base or arm carrying an Intel RealSense D435/D455 (firmware emitter toggle)",
    costs={
        Experiment.PATTERN_STROBE: 0.07,   # RS2_OPTION_EMITTER_ON_OFF; measured 15 pairs/s on a D435i
        Experiment.LATERAL_MOTION: 4.0,
    },
    notes="No flood LED; add range/contact experiments if the host robot has them.",
)

PLATFORMS: dict[str, Platform] = {p.name: p for p in (TURTLEBOT4, HANDHELD_OAKD, REALSENSE)}
