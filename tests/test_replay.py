"""Unit tests for the REAL CRICKET 2026 Instant Replay Engine."""

from __future__ import annotations

import unittest

from cricket_app.replay import (
    BallTracking,
    ReplayCamera,
    ReplayManager,
    SlowMotionController,
)


class InstantReplayEngineTests(unittest.TestCase):
    def test_six_detection_no_duplicates_and_history(self) -> None:
        mgr = ReplayManager()
        payload = {
            "result_calculated": True,
            "batter": "Lokesh Bam",
            "bowler": "Kushal Malla",
            "runs_off_bat": 6,
            "batter_runs_before": 46,
            "batter_runs_after": 52,
        }
        first = mgr.process_delivery("m1", 1, 4, 2, payload)
        types = {e["event_type"] for e in first}
        self.assertIn("six", types)
        self.assertIn("half_century", types)

        # Duplicate event on same ball must be ignored
        dup = mgr.process_delivery("m1", 1, 4, 2, payload)
        self.assertEqual(dup, [])

        hist = mgr.get_history("m1")
        self.assertEqual(len(hist), len(first))
        self.assertEqual(hist[0]["match_id"], "m1")

    def test_grand_final_winning_moment_and_controls(self) -> None:
        mgr = ReplayManager()
        events = mgr.process_delivery(
            "final-1",
            2,
            20,
            6,
            {
                "result_calculated": True,
                "batter": "Anil Sah",
                "bowler": "Karan KC",
                "runs_off_bat": 4,
                "is_match_winning": True,
                "is_grand_final": True,
            },
        )
        self.assertEqual(events[0]["event_type"], "final_winning_moment")
        self.assertTrue(events[0]["metadata"]["award_trophy"])

        # Playback controls
        res = mgr.control("SLOW MOTION", 0.25)
        self.assertEqual(res["playback"]["speed"], 0.25)
        res = mgr.control("FRAME BY FRAME", 1)
        self.assertTrue(res["playback"]["paused"])
        self.assertEqual(res["playback"]["current_frame"], 1)
        res = mgr.control("CAMERA ANGLE", "stump")
        self.assertEqual(res["active_replay"]["camera_preset"]["key"], "stump")
        res = mgr.control("SKIP REPLAY")
        self.assertIsNone(res["active_replay"])

    def test_camera_angles_slow_motion_and_drs_tracking(self) -> None:
        cam = ReplayCamera()
        self.assertEqual(len(cam.list_angles()), 12)

        sm = SlowMotionController(fps=60, duration_seconds=2.0)
        self.assertEqual(sm.set_speed("half"), 0.5)
        self.assertEqual(sm.forward(0.5), 30)
        self.assertEqual(sm.rewind(0.25), 15)

        pts = BallTracking.build_trajectory()
        self.assertGreaterEqual(len(pts), 4)
        verdict = BallTracking.evaluate_drs_review("lbw", pitching="OUTSIDE LEG", wickets="HITTING", on_field_decision="OUT")
        self.assertEqual(verdict["final_decision"], "NOT OUT")
        self.assertTrue(verdict["overturned"])


if __name__ == "__main__":
    unittest.main()
