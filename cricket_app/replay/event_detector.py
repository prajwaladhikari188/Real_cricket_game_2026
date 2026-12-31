"""Event detection for the REAL CRICKET 2026 Instant Replay Engine.

Detects boundaries, dismissals, extras, milestones, hat-tricks, match-winning
moments, Super Overs, and Grand Final victories from actual match-engine data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class DetectedReplayEvent:
    """Structured replay event derived from a completed delivery."""

    event_id: str
    event_type: str
    priority: int  # 1 (low) .. 10 (highest: Grand Final winning moment)
    is_drs_review: bool
    title: str
    summary: str
    recommended_cameras: List[str] = field(default_factory=list)
    recommended_speed: float = 0.5
    sequence_steps: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "priority": self.priority,
            "is_drs_review": self.is_drs_review,
            "title": self.title,
            "summary": self.summary,
            "recommended_cameras": list(self.recommended_cameras),
            "recommended_speed": self.recommended_speed,
            "sequence_steps": list(self.sequence_steps),
            "metadata": dict(self.metadata),
        }


class EventDetector:
    """Detects replay-worthy cricket events without duplicating already-emitted ones."""

    def __init__(self) -> None:
        self._seen_event_ids: set[str] = set()

    def reset(self) -> None:
        self._seen_event_ids.clear()

    def _make_id(self, match_id: str, innings: int, over_no: int, ball_no: int, event_type: str) -> str:
        return f"{match_id}:{innings}:{over_no}.{ball_no}:{event_type}"

    def detect_from_delivery(
        self,
        match_id: str,
        innings: int,
        over_no: int,
        ball_no: int,
        payload: Dict[str, Any],
    ) -> List[DetectedReplayEvent]:
        """Inspect a resolved delivery payload and return unique DetectedReplayEvent items."""
        events: List[DetectedReplayEvent] = []

        batter = str(payload.get("batter", "Batter"))
        bowler = str(payload.get("bowler", "Bowler"))
        runs = int(payload.get("runs_off_bat", payload.get("runs", 0)) or 0)
        is_wicket = bool(payload.get("is_wicket", False))
        dismissal = str(payload.get("dismissal_type", "") or "").lower().strip()
        extra_type = str(payload.get("extra_type", "") or "").lower().strip()
        free_hit = bool(payload.get("free_hit", False))
        overthrow = int(payload.get("overthrow_runs", 0) or 0) > 0
        maiden = bool(payload.get("is_maiden_over", False))
        consecutive_w = int(payload.get("consecutive_wickets", 0) or 0)
        batter_runs_after = int(payload.get("batter_runs_after", 0) or 0)
        batter_runs_before = int(payload.get("batter_runs_before", 0) or 0)
        bowler_wickets_after = int(payload.get("bowler_wickets_after", 0) or 0)
        match_wickets_after = int(payload.get("bowler_match_wickets_after", 0) or 0)
        highest_partnership = bool(payload.get("is_highest_partnership", False))
        record_broken = bool(payload.get("is_record_broken", False))
        match_won = bool(payload.get("is_match_winning", False))
        is_super_over = bool(payload.get("is_super_over", False))
        is_grand_final = bool(payload.get("is_grand_final", False))
        drs_requested = bool(payload.get("drs_requested", False))

        def add(
            event_type: str,
            priority: int,
            title: str,
            summary: str,
            cameras: List[str],
            speed: float = 0.5,
            steps: List[str] | None = None,
            is_drs: bool = False,
            extra: Dict[str, Any] | None = None,
        ) -> None:
            eid = self._make_id(match_id, innings, over_no, ball_no, event_type)
            if eid in self._seen_event_ids:
                return
            self._seen_event_ids.add(eid)
            events.append(
                DetectedReplayEvent(
                    event_id=eid,
                    event_type=event_type,
                    priority=priority,
                    is_drs_review=is_drs,
                    title=title,
                    summary=summary,
                    recommended_cameras=cameras,
                    recommended_speed=speed,
                    sequence_steps=steps or [],
                    metadata={
                        "match_id": match_id,
                        "innings": innings,
                        "over_no": over_no,
                        "ball_no": ball_no,
                        "batter": batter,
                        "bowler": bowler,
                        **(extra or {}),
                    },
                )
            )

        # Six / Four
        if runs == 6:
            add(
                "six",
                7,
                "MASSIVE SIX!",
                f"{batter} launches {bowler} over the boundary for 6.",
                ["main_broadcast", "close_up_batting", "ball_tracking", "boundary", "celebration"],
                speed=0.5,
                steps=[
                    "bat_ball_contact",
                    "ball_flight_tracking",
                    "boundary_crossing",
                    "crowd_reaction",
                    "batter_celebration",
                    "scoreboard_six",
                    "return_to_live",
                ],
            )
        elif runs == 4:
            add(
                "four",
                5,
                "CRACKING FOUR!",
                f"{batter} dispatches {bowler} to the fence for 4.",
                ["main_broadcast", "side_on", "ball_tracking", "boundary"],
                speed=0.5,
                steps=[
                    "batting_shot",
                    "ball_to_boundary",
                    "boundary_crossing",
                    "scoreboard_four",
                    "short_reaction",
                    "return_to_live",
                ],
            )

        # Wicket & specific dismissal sequences
        if is_wicket:
            dtype = dismissal or "wicket"
            seq_map = {
                "caught": ["original_delivery", "edge_and_flight", "catch_taken", "umpire_signal", "batter_reaction", "bowler_celebration", "scoreboard_wicket"],
                "bowled": ["original_delivery", "stump_cam_impact", "bails_flying", "umpire_signal", "batter_reaction", "bowler_celebration", "scoreboard_wicket"],
                "lbw": ["original_delivery", "pad_impact", "ball_tracking_check", "umpire_signal", "batter_reaction", "bowler_celebration", "scoreboard_wicket"],
                "stumped": ["original_delivery", "keeper_collect", "stump_cam_bails", "umpire_signal", "batter_reaction", "bowler_celebration", "scoreboard_wicket"],
                "run out": ["original_delivery", "running_between_wickets", "throw_to_stumps", "crease_zoom", "umpire_signal", "batter_reaction", "scoreboard_wicket"],
                "hit wicket": ["original_delivery", "bat_hits_stumps", "umpire_signal", "batter_reaction", "scoreboard_wicket"],
            }
            cam_map = {
                "caught": ["main_broadcast", "fielding", "slow_motion", "celebration"],
                "bowled": ["behind_bowler", "stump", "slow_motion", "celebration"],
                "lbw": ["behind_bowler", "ball_tracking", "side_on", "stump"],
                "stumped": ["stump", "side_on", "slow_motion", "celebration"],
                "run out": ["fielding", "side_on", "stump", "slow_motion"],
                "hit wicket": ["behind_batsman", "stump", "slow_motion"],
            }
            add(
                dtype if dtype in seq_map else "wicket",
                8,
                f"WICKET — {dtype.upper()}!",
                f"{batter} dismissed ({dtype}) off {bowler}.",
                cam_map.get(dtype, ["main_broadcast", "stump", "slow_motion", "celebration"]),
                speed=0.25,
                steps=seq_map.get(dtype, ["original_delivery", "dismissal_action", "umpire_signal", "celebration", "scoreboard_wicket"]),
                extra={"dismissal_type": dtype},
            )

        # Extras & Free Hit
        if extra_type in {"no_ball", "no ball", "nb"}:
            add("no_ball", 3, "NO BALL", f"{bowler} overstepped — free hit awarded.", ["side_on", "stump"], speed=0.25)
        if extra_type in {"wide", "wd"}:
            add("wide", 2, "WIDE BALL", f"{bowler} strays outside the guideline.", ["behind_bowler", "main_broadcast"], speed=0.5)
        if free_hit:
            add("free_hit", 3, "FREE HIT", f"Free hit delivery faced by {batter}.", ["main_broadcast", "behind_batsman"], speed=0.5)
        if overthrow:
            add("overthrow", 4, "OVERTHROW", "Extra runs conceded on an overthrow.", ["fielding", "high_angle"], speed=0.5)

        # Consecutive wickets
        if consecutive_w >= 4:
            add("four_in_four", 9, "FOUR IN FOUR!", f"{bowler} takes 4 wickets in 4 consecutive legal balls!", ["stump", "slow_motion", "celebration", "high_angle"], speed=0.25)
        elif consecutive_w == 3:
            add("hat_trick", 9, "HAT-TRICK!", f"{bowler} completes a sensational hat-trick!", ["stump", "slow_motion", "celebration", "high_angle"], speed=0.25)

        # Maiden over
        if maiden:
            add("maiden_over", 5, "MAIDEN OVER", f"{bowler} bowls a spotless maiden over.", ["main_broadcast", "high_angle"], speed=0.5)

        # Batting milestones
        if batter_runs_before < 200 <= batter_runs_after:
            add("double_century", 9, "DOUBLE CENTURY!", f"{batter} reaches 200*!", ["close_up_batting", "celebration", "high_angle"], speed=0.5)
        elif batter_runs_before < 100 <= batter_runs_after:
            add("century", 8, "CENTURY!", f"{batter} brings up a magnificent 100!", ["close_up_batting", "celebration", "high_angle"], speed=0.5)
        elif batter_runs_before < 50 <= batter_runs_after:
            add("half_century", 6, "HALF-CENTURY!", f"{batter} reaches 50!", ["close_up_batting", "celebration"], speed=0.5)

        # Bowling milestones
        if is_wicket and bowler_wickets_after == 5:
            add("five_wicket_haul", 8, "FIVE-WICKET HAUL!", f"{bowler} claims 5 wickets in the innings!", ["behind_bowler", "celebration", "high_angle"], speed=0.5)
        if is_wicket and match_wickets_after == 10:
            add("ten_wicket_haul", 9, "TEN-WICKET MATCH HAUL!", f"{bowler} claims 10 wickets in the match!", ["celebration", "high_angle"], speed=0.5)

        # Records & Partnerships
        if highest_partnership:
            add("highest_partnership", 6, "HIGHEST PARTNERSHIP!", "New highest partnership milestone.", ["main_broadcast", "high_angle"], speed=0.5)
        if record_broken:
            add("record_breaking", 7, "RECORD BROKEN!", f"Historic milestone achieved on this delivery.", ["celebration", "high_angle"], speed=0.5)

        # Match-winning / Super Over / Grand Final
        if is_super_over:
            add("super_over", 8, "SUPER OVER DRAMA!", "Every ball counts in the Super Over!", ["behind_bowler", "ball_tracking", "celebration"], speed=0.25)
        if match_won and is_grand_final:
            add(
                "final_winning_moment",
                10,
                "CHAMPIONS! NPL GRAND FINAL WINNER!",
                f"Title-clinching moment by {batter if runs > 0 else bowler}!",
                ["slow_motion", "celebration", "high_angle", "main_broadcast"],
                speed=0.25,
                steps=[
                    "winning_delivery_slow_mo",
                    "batting_team_reaction",
                    "winning_team_celebration",
                    "final_scoreboard",
                    "captain_and_team_celebration",
                    "trophy_ceremony_transition",
                ],
                extra={"award_trophy": True},
            )
        elif match_won:
            if is_wicket:
                add("match_winning_wicket", 9, "MATCH-WINNING WICKET!", f"{bowler} seals the victory!", ["stump", "slow_motion", "celebration"], speed=0.25)
            else:
                add("match_winning_boundary", 9, "MATCH-WINNING SHOT!", f"{batter} seals the victory!", ["ball_tracking", "boundary", "celebration"], speed=0.25)

        # DRS review event (strictly separated from cinematic replay)
        if drs_requested:
            add(
                "drs_review",
                9,
                "OFFICIAL THIRD UMPIRE DRS REVIEW",
                "Decision Review System active — UltraEdge & Hawk-Eye tracking.",
                ["ball_tracking", "stump", "side_on"],
                speed=0.25,
                is_drs=True,
                extra={"review_type": str(payload.get("drs_review_type", "lbw"))},
            )

        events.sort(key=lambda e: e.priority, reverse=True)
        return events
