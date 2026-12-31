"""Unit tests for cricket_app.systems modular engines."""

from __future__ import annotations

import tempfile
import unittest

from cricket_app.systems import (
    AIEngine,
    AudioEngine,
    AwardsEngine,
    BattingEngine,
    BowlingEngine,
    CareerEngine,
    FieldingEngine,
    SaveSystem,
    StadiumEngine,
    StatisticsEngine,
)


class SystemsEnginesTests(unittest.TestCase):
    def test_batting_bowling_fielding_engines(self) -> None:
        bat = BattingEngine()
        shot = bat.evaluate_shot("lofted", timing=0.95, batter_rating=90, lofted=True)
        self.assertEqual(shot.expected_runs, 6)

        bowl = BowlingEngine()
        deliv = bowl.generate_delivery(style="fast", variation="yorker", base_speed_kph=140, stamina=0.9)
        self.assertGreater(deliv.speed_kph, 120)

        fld = FieldingEngine()
        self.assertTrue(fld.attempt_catch(88, 0.3)["success"])
        self.assertTrue(fld.attempt_run_out(85, -0.4)["is_out"])
        self.assertTrue(fld.attempt_stumping(84, True)["is_out"])

    def test_ai_stadium_stats_career_audio_and_save(self) -> None:
        ai = AIEngine()
        self.assertEqual(ai.choose_batting_plan(11.5, 6, "hard"), "aggressive")
        self.assertEqual(ai.choose_bowling_plan(19, False)["variation"], "yorker")

        st = StadiumEngine("TU Ground", "night", "clear")
        self.assertTrue(st.get_environment()["floodlights_on"])
        self.assertGreater(st.on_event("six"), 0.5)

        self.assertEqual(StatisticsEngine.strike_rate(50, 25), 200.0)
        self.assertEqual(StatisticsEngine.bowling_economy(36, 24), 9.0)
        self.assertEqual(StatisticsEngine.net_run_rate(180, 20, 160, 20), 1.0)

        car = CareerEngine()
        upd = car.update_after_match(80, runs=60, wickets=2, catches=1)
        self.assertGreater(upd["new_rating"], 80)

        aud = AudioEngine("dual", True, 0.9)
        self.assertEqual(aud.set_language("ne"), "ne")

        with tempfile.TemporaryDirectory() as tmp:
            saver = SaveSystem(tmp)
            saver.save("slot_1", {"score": "155/6"})
            self.assertEqual(saver.load("slot_1")["score"], "155/6")

    def test_awards_engine_trophy_guard(self) -> None:
        stats = [
            {"name": "Rohit Paudel", "runs": 72, "strike_rate": 145.0, "wickets": 1, "economy": 6.5, "catches": 1},
            {"name": "Sandeep Lamichhane", "runs": 4, "strike_rate": 100.0, "wickets": 4, "economy": 5.0, "catches": 2},
        ]
        league = AwardsEngine.compute_awards(stats, "Lumbini Lions", "Biratnagar Kings", is_final=False)
        self.assertFalse(league["award_trophy"])
        self.assertIsNone(league["trophy_name"])

        final = AwardsEngine.compute_awards(stats, "Lumbini Lions", "Sudurpaschim Royals", is_final=True)
        self.assertTrue(final["award_trophy"])
        self.assertEqual(final["awards"]["best_batter"], "Rohit Paudel")
        self.assertEqual(final["awards"]["best_bowler"], "Sandeep Lamichhane")
        self.assertTrue(final["celebration"]["captain_lifts_trophy"])


if __name__ == "__main__":
    unittest.main()
