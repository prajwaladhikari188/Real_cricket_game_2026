"""Per-match replay event history store for REAL CRICKET 2026."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


class MatchEventHistory:
    """Stores replayable match events so users can revisit them anytime."""

    def __init__(self) -> None:
        self._records: Dict[str, List[Dict[str, Any]]] = {}

    def record(
        self,
        match_id: str,
        innings: int,
        over_no: int,
        ball_no: int,
        event_type: str,
        player_name: str,
        bowler_name: str,
        event_result: str,
        camera_angle: str = "main_broadcast",
        extra: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        entry: Dict[str, Any] = {
            "match_id": str(match_id),
            "innings": int(innings),
            "over_no": int(over_no),
            "ball_no": int(ball_no),
            "event_type": str(event_type),
            "player_name": str(player_name),
            "bowler_name": str(bowler_name),
            "event_result": str(event_result),
            "camera_angle": str(camera_angle),
            "replay_timestamp": datetime.now(timezone.utc).isoformat(),
            **(extra or {}),
        }
        self._records.setdefault(str(match_id), []).append(entry)
        return entry

    def get_for_match(self, match_id: str) -> List[Dict[str, Any]]:
        return list(self._records.get(str(match_id), []))

    def clear_match(self, match_id: str) -> None:
        self._records.pop(str(match_id), None)
