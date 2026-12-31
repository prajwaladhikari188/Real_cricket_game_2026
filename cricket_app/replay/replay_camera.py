"""Replay camera angle registry & shot framing presets for REAL CRICKET 2026."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class CameraPreset:
    key: str
    label: str
    position: Tuple[float, float, float]
    look_at: Tuple[float, float, float]
    fov: float
    description: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "key": self.key,
            "label": self.label,
            "position": list(self.position),
            "look_at": list(self.look_at),
            "fov": self.fov,
            "description": self.description,
        }


class ReplayCamera:
    """Provides all 12 official broadcast & replay camera angles."""

    ANGLES: Dict[str, CameraPreset] = {
        "main_broadcast": CameraPreset("main_broadcast", "Main Broadcast", (0.0, -56.0, 26.0), (0.0, 3.0, 1.0), 560.0, "Standard TV broadcast angle"),
        "behind_bowler": CameraPreset("behind_bowler", "Behind the Bowler", (0.0, 26.0, 6.2), (0.0, -10.0, 1.2), 620.0, "Bowler's line-and-length view"),
        "behind_batsman": CameraPreset("behind_batsman", "Behind the Batsman", (0.6, -24.5, 4.9), (0.0, 12.0, 1.2), 640.0, "Over-the-shoulder batter view"),
        "side_on": CameraPreset("side_on", "Side-On Camera", (34.0, 0.0, 6.0), (0.0, 0.0, 1.4), 590.0, "Crease, front-foot & run-out line"),
        "close_up_batting": CameraPreset("close_up_batting", "Close-Up Batting", (9.5, -16.5, 3.4), (0.0, -11.0, 1.5), 760.0, "Tight shot of bat-ball contact"),
        "ball_tracking": CameraPreset("ball_tracking", "Ball-Tracking Cam", (0.0, -34.0, 12.0), (0.0, 0.0, 2.0), 600.0, "Follows trajectory & Hawk-Eye path"),
        "boundary": CameraPreset("boundary", "Boundary Camera", (46.0, -18.0, 4.2), (0.0, 0.0, 1.5), 540.0, "Rope clearance & boundary catch view"),
        "stump": CameraPreset("stump", "Stump Camera", (0.0, -12.2, 0.9), (0.0, 10.0, 1.2), 700.0, "Ground-level stumps & bails impact"),
        "fielding": CameraPreset("fielding", "Fielding Camera", (-28.0, 16.0, 8.5), (0.0, -2.0, 1.0), 580.0, "Follows diving stops & catches"),
        "high_angle": CameraPreset("high_angle", "High-Angle Stadium", (0.0, -28.0, 58.0), (0.0, 2.0, 0.0), 520.0, "Elevated full-stadium view"),
        "slow_motion": CameraPreset("slow_motion", "Slow-Motion Cam", (14.0, -14.0, 3.8), (0.0, -6.0, 1.4), 720.0, "Cinema-grade slow-motion framing"),
        "celebration": CameraPreset("celebration", "Celebration Cam", (-11.0, -8.0, 4.5), (0.0, 2.0, 1.8), 660.0, "Player & crowd celebration framing"),
    }

    def get(self, key: str) -> CameraPreset:
        return self.ANGLES.get(key, self.ANGLES["main_broadcast"])

    def list_angles(self) -> List[Dict[str, object]]:
        return [preset.to_dict() for preset in self.ANGLES.values()]
