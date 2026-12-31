"""Ball tracking & official DRS review helpers for REAL CRICKET 2026."""

from __future__ import annotations

from typing import Any, Dict, List


class BallTracking:
    """Computes simplified Hawk-Eye trajectory points and DRS review telemetry."""

    REVIEW_TYPES = {
        "front_foot_no_ball",
        "run_out",
        "stumping",
        "boundary_catch",
        "boundary_clearance",
        "lbw",
    }

    @staticmethod
    def build_trajectory(
        release_xy: tuple[float, float] = (0.0, 11.2),
        pitch_xy: tuple[float, float] = (0.0, -3.5),
        end_xy: tuple[float, float] = (0.0, -11.2),
        release_height: float = 2.1,
        steps: int = 18,
    ) -> List[Dict[str, float]]:
        pts: List[Dict[str, float]] = []
        n = max(4, steps)
        half = n // 2
        for i in range(half):
            t = i / max(1, half - 1)
            x = release_xy[0] + (pitch_xy[0] - release_xy[0]) * t
            y = release_xy[1] + (pitch_xy[1] - release_xy[1]) * t
            z = max(0.05, release_height * (1.0 - t * t))
            pts.append({"x": round(x, 3), "y": round(y, 3), "z": round(z, 3)})
        for i in range(1, n - half + 1):
            t = i / max(1, n - half)
            x = pitch_xy[0] + (end_xy[0] - pitch_xy[0]) * t
            y = pitch_xy[1] + (end_xy[1] - pitch_xy[1]) * t
            z = max(0.08, 0.05 + 0.85 * t * (1.0 - 0.35 * t))
            pts.append({"x": round(x, 3), "y": round(y, 3), "z": round(z, 3)})
        return pts

    @classmethod
    def evaluate_drs_review(
        cls,
        review_type: str,
        pitching: str = "IN LINE",
        impact: str = "IN LINE",
        wickets: str = "HITTING",
        ultra_edge_spike: bool = False,
        on_field_decision: str = "OUT",
    ) -> Dict[str, Any]:
        rtype = review_type.lower().strip()
        if rtype not in cls.REVIEW_TYPES:
            rtype = "lbw"
        verdict = on_field_decision.upper()
        if rtype == "lbw":
            if ultra_edge_spike:
                verdict = "NOT OUT"
            elif pitching == "OUTSIDE LEG":
                verdict = "NOT OUT"
            elif wickets == "HITTING" and impact == "IN LINE":
                verdict = "OUT"
            elif wickets == "MISSING":
                verdict = "NOT OUT"
        return {
            "is_official_drs": True,
            "review_type": rtype,
            "on_field_decision": on_field_decision.upper(),
            "pitching": pitching,
            "impact": impact,
            "wickets": wickets,
            "ultra_edge_spike": ultra_edge_spike,
            "final_decision": verdict,
            "overturned": verdict != on_field_decision.upper(),
        }
