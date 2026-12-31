"""Centralized Instant Replay Manager for REAL CRICKET 2026."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .ball_tracking import BallTracking
from .commentary_manager import CommentaryManager
from .event_detector import DetectedReplayEvent, EventDetector
from .match_event_history import MatchEventHistory
from .replay_camera import ReplayCamera
from .slow_motion import SlowMotionController


class ReplayManager:
    """Orchestrates automatic event detection, cameras, slow-motion, DRS & history."""

    CONTROLS = (
        "PLAY REPLAY",
        "PAUSE",
        "RESUME",
        "REWIND",
        "FORWARD",
        "SLOW MOTION",
        "CAMERA ANGLE",
        "FRAME BY FRAME",
        "SKIP REPLAY",
    )

    def __init__(self) -> None:
        self.detector = EventDetector()
        self.camera = ReplayCamera()
        self.slow_motion = SlowMotionController()
        self.tracking = BallTracking()
        self.commentary = CommentaryManager()
        self.history = MatchEventHistory()
        self.active_replay: Optional[Dict[str, Any]] = None

    def process_delivery(
        self,
        match_id: str,
        innings: int,
        over_no: int,
        ball_no: int,
        delivery_result: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Process a *completed* delivery result and queue/record unique replay events."""
        if not delivery_result.get("result_calculated", True):
            return []

        detected: List[DetectedReplayEvent] = self.detector.detect_from_delivery(
            match_id=match_id,
            innings=innings,
            over_no=over_no,
            ball_no=ball_no,
            payload=delivery_result,
        )
        out: List[Dict[str, Any]] = []
        for ev in detected:
            primary_cam = ev.recommended_cameras[0] if ev.recommended_cameras else "main_broadcast"
            batter = str(delivery_result.get("batter", "Batter"))
            bowler = str(delivery_result.get("bowler", "Bowler"))
            comm = self.commentary.generate(ev.event_type, batter=batter, bowler=bowler)
            self.history.record(
                match_id=match_id,
                innings=innings,
                over_no=over_no,
                ball_no=ball_no,
                event_type=ev.event_type,
                player_name=batter,
                bowler_name=bowler,
                event_result=ev.title,
                camera_angle=primary_cam,
                extra={"is_drs_review": ev.is_drs_review, "event_id": ev.event_id},
            )
            package = {
                **ev.to_dict(),
                "camera_preset": self.camera.get(primary_cam).to_dict(),
                "available_cameras": [self.camera.get(c).to_dict() for c in ev.recommended_cameras],
                "commentary": comm,
                "trajectory": self.tracking.build_trajectory(),
                "controls": list(self.CONTROLS),
            }
            out.append(package)

        if out:
            self.active_replay = out[0]
            self.slow_motion.reset()
            self.slow_motion.set_speed(out[0].get("recommended_speed", 0.5))
        return out

    def control(self, action: str, value: Any = None) -> Dict[str, Any]:
        act = action.upper().strip()
        if act == "PAUSE":
            self.slow_motion.pause()
        elif act == "RESUME":
            self.slow_motion.resume()
        elif act == "REWIND":
            self.slow_motion.rewind(float(value or 0.5))
        elif act == "FORWARD":
            self.slow_motion.forward(float(value or 0.5))
        elif act == "SLOW MOTION":
            self.slow_motion.set_speed(value if value is not None else 0.25)
        elif act == "FRAME BY FRAME":
            self.slow_motion.step_frame(int(value or 1))
        elif act == "CAMERA ANGLE" and self.active_replay and value:
            self.active_replay["camera_preset"] = self.camera.get(str(value)).to_dict()
        elif act == "SKIP REPLAY":
            self.active_replay = None
            self.slow_motion.reset()
        elif act == "PLAY REPLAY":
            self.slow_motion.reset()
        return {
            "action": act,
            "active_replay": self.active_replay,
            "playback": self.slow_motion.state(),
        }

    def get_history(self, match_id: str) -> List[Dict[str, Any]]:
        return self.history.get_for_match(match_id)
