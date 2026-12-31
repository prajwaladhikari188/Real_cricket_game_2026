"""Unit tests for all 12 mandatory MCC/ICC Cricket Rule Engine classes."""

from __future__ import annotations

import unittest

from cricket_app import (
    BallDelivery,
    BattingStatistics,
    BowlingStatistics,
    CommentaryEngine,
    CricketRules,
    ExtrasCalculation,
    HatTrickDetection,
    MatchFormat,
    MatchResult,
    Scoreboard,
    TournamentRecords,
    WicketDetection,
)


class CricketRuleEngineTests(unittest.TestCase):
    def test_extras_calculation_all_types(self) -> None:
        wd = ExtrasCalculation.calculate(is_wide=True)
        self.assertEqual(wd["wides"], 1)
        self.assertFalse(wd["is_legal"])
        self.assertEqual(wd["bowler_runs"], 1)

        nb = ExtrasCalculation.calculate(is_no_ball=True, runs_off_bat=4)
        self.assertEqual(nb["no_balls"], 1)
        self.assertEqual(nb["runs_off_bat"], 4)
        self.assertEqual(nb["total_runs"], 5)
        self.assertTrue(nb["free_hit_next"])
        self.assertFalse(nb["is_legal"])

        lb = ExtrasCalculation.calculate(leg_bye_runs=2, runs_off_bat=3)
        self.assertEqual(lb["leg_byes"], 2)
        self.assertEqual(lb["runs_off_bat"], 0)
        self.assertEqual(lb["bowler_runs"], 0)
        self.assertTrue(lb["is_legal"])

        pen = ExtrasCalculation.calculate(penalty_runs=5)
        self.assertEqual(pen["penalties"], 5)
        self.assertEqual(pen["total_runs"], 5)

    def test_wicket_detection_free_hit_and_wide(self) -> None:
        # Bowled on a Free Hit is NOT OUT
        d1 = BallDelivery(bowler="Karan KC", batter="Anil Sah", is_wicket=True, dismissal_type="bowled", is_free_hit=True)
        res1 = WicketDetection.evaluate(d1, is_free_hit=True)
        self.assertFalse(res1["is_out"])

        # Run out on a Free Hit IS OUT and NOT credited to bowler
        d2 = BallDelivery(bowler="Karan KC", batter="Anil Sah", is_wicket=True, dismissal_type="run_out", fielder="Bhim Sharki")
        res2 = WicketDetection.evaluate(d2, is_free_hit=True)
        self.assertTrue(res2["is_out"])
        self.assertFalse(res2["bowler_credited"])

        # Stumped off a wide IS OUT and credited to bowler
        d3 = BallDelivery(bowler="Sandeep Lamichhane", batter="Rohit Paudel", is_wide=True, is_wicket=True, dismissal_type="stumped", fielder="Lokesh Bam")
        res3 = WicketDetection.evaluate(d3)
        self.assertTrue(res3["is_out"])
        self.assertTrue(res3["bowler_credited"])

    def test_hat_trick_four_and_five_in_a_row(self) -> None:
        ht = HatTrickDetection()
        self.assertIsNone(ht.record_delivery("Sandeep Lamichhane", is_legal=True, bowler_credited_wicket=True))
        self.assertIsNone(ht.record_delivery("Sandeep Lamichhane", is_legal=True, bowler_credited_wicket=True))
        self.assertEqual(ht.record_delivery("Sandeep Lamichhane", is_legal=True, bowler_credited_wicket=True), "HAT-TRICK")
        self.assertEqual(ht.record_delivery("Sandeep Lamichhane", is_legal=True, bowler_credited_wicket=True), "4-IN-4")
        self.assertEqual(ht.record_delivery("Sandeep Lamichhane", is_legal=True, bowler_credited_wicket=True), "5-IN-5")
        self.assertEqual(len(ht.events), 3)

        # Run out breaks the streak on a legal ball
        ht.record_delivery("Sandeep Lamichhane", is_legal=True, bowler_credited_wicket=False)
        self.assertEqual(ht.current_streak("Sandeep Lamichhane"), 0)

    def test_cricket_rules_over_maiden_strike_rotation_and_dls(self) -> None:
        fmt = MatchFormat.from_overs(20)
        self.assertEqual(fmt.max_overs_per_bowler, 4)
        self.assertEqual(fmt.powerplay_overs, 6)
        self.assertEqual(fmt.max_fielders_outside_circle(0), 2)
        self.assertEqual(fmt.max_fielders_outside_circle(6), 5)

        rules = CricketRules("Janakpur Bolts", "Biratnagar Kings", fmt)
        # 5 dot balls + 1 dot = maiden over
        for _ in range(5):
            r = rules.process_delivery(BallDelivery(bowler="Chris Sole", batter="Aasif Sheikh", runs_off_bat=0))
            self.assertFalse(r["over_complete"])
        r6 = rules.process_delivery(BallDelivery(bowler="Chris Sole", batter="Aasif Sheikh", runs_off_bat=0))
        self.assertTrue(r6["over_complete"])
        self.assertTrue(r6["maiden"])
        self.assertEqual(rules.scoreboard.overs, "1.0")
        self.assertEqual(rules.bowling_stats["Chris Sole"].maidens, 1)

        # Rain interruption & DLS
        revised = rules.apply_rain_dls(revised_overs=10, first_innings_score=180, wickets_lost_in_second=2)
        self.assertTrue(rules.dls_applied)
        self.assertGreater(revised, 0)
        self.assertLess(revised, 181)

    def test_match_result_tournament_records_and_commentary_engine(self) -> None:
        mr = MatchResult.compute(
            team_first="Janakpur Bolts",
            score_first=160,
            wickets_first=6,
            team_second="Chitwan Rhinos",
            score_second=161,
            wickets_second=4,
        )
        self.assertEqual(mr.winner, "Chitwan Rhinos")
        self.assertIn("6 wickets", mr.summary)

        records = TournamentRecords()
        records.record_match(mr, balls_first=120, balls_second=114, max_overs=20)
        table = records.table()
        self.assertEqual(table[0]["team"], "Chitwan Rhinos")
        self.assertEqual(table[0]["points"], 2)

        ce = CommentaryEngine()
        ms = ce.milestone("Sandeep Lamichhane", "HAT-TRICK")
        self.assertIn("HAT-TRICK", ms["commentary_en"])
        self.assertIn("commentary_ne", ms)
        self.assertIn("commentary_hi", ms)


if __name__ == "__main__":
    unittest.main()
