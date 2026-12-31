"""Slow-motion playback controller for REAL CRICKET 2026."""

from __future__ import annotations

from typing import Dict


class SlowMotionController:
    """Manages normal (1.0x), half (0.5x), quarter (0.25x), and frame-by-frame playback."""

    VALID_SPEEDS: Dict[str, float] = {
        "normal": 1.0,
        "half": 0.5,
        "quarter": 0.25,
    }

    def __init__(self, fps: int = 60, duration_seconds: float = 4.0) -> None:
        self.fps = max(1, int(fps))
        self.duration_seconds = max(0.5, float(duration_seconds))
        self.total_frames = int(self.fps * self.duration_seconds)
        self.speed: float = 1.0
        self.paused: bool = False
        self.current_frame: int = 0

    def set_speed(self, speed_or_name: float | str) -> float:
        if isinstance(speed_or_name, str):
            self.speed = self.VALID_SPEEDS.get(speed_or_name.lower(), 0.5)
        else:
            val = float(speed_or_name)
            self.speed = min(self.VALID_SPEEDS.values(), key=lambda v: abs(v - val))
        return self.speed

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def rewind(self, seconds: float = 0.5) -> int:
        delta = int(seconds * self.fps)
        self.current_frame = max(0, self.current_frame - delta)
        return self.current_frame

    def forward(self, seconds: float = 0.5) -> int:
        delta = int(seconds * self.fps)
        self.current_frame = min(self.total_frames, self.current_frame + delta)
        return self.current_frame

    def step_frame(self, delta: int = 1) -> int:
        self.paused = True
        self.current_frame = max(0, min(self.total_frames, self.current_frame + int(delta)))
        return self.current_frame

    def reset(self) -> None:
        self.current_frame = 0
        self.paused = False

    def state(self) -> Dict[str, object]:
        return {
            "fps": self.fps,
            "speed": self.speed,
            "paused": self.paused,
            "current_frame": self.current_frame,
            "total_frames": self.total_frames,
            "progress": round(self.current_frame / max(1, self.total_frames), 4),
        }
