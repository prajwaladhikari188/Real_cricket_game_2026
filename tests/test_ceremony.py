"""Unit & API integration tests for live 50/100 milestones & post-match ceremony."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cricket_app.ceremony import build_ceremony_package
from cricket_app.config import TEAM_NAMES
from cricket_app.database import create_database, get_match_detail
from cricket_app.engine import CricketMatch
from cricket_app.server import create_app


class MilestoneAndCeremonyTests(unittest.TestCase):
    def test_milestone_triggers_once_per_batter_for_50_and_100(self) -> None:
        match = CricketMatch(TEAM_NAMES[0], TEAM_NAMES[1], player_team=TEAM_NAMES[0], overs=20, seed=11)
        match.set_toss_direct(TEAM_NAMES[0], "bat")
        inn = match.current_innings
        batter = inn.batters[inn.striker_idx]

        # Put batter on 48, score runs to cross 50
        batter.runs = 48
        batter.balls = 20
        ev1 = match.play_batting_shot(shot_id=1, aim=0.0, power=1.5, timing=0.95, loft=True)
        if ev1["runs"] >= 2 and not ev1["is_wicket"]:
            self.assertIsNotNone(ev1["milestone"])
            self.assertEqual(ev1["milestone"]["runs_milestone"], 50)
            self.assertIn("FIFTY!", ev1["milestone"]["title"])
            self.assertTrue(bool(ev1["milestone"]["commentary_hi"]))
            self.assertTrue(bool(ev1["milestone"]["commentary_ne"]))
            self.assertTrue(bool(ev1["milestone"]["commentary_en"]))

            # Score again while still above 50 -> must NOT re-trigger 50!
            inn.striker_idx = 0
            ev2 = match.play_batting_shot(shot_id=1, aim=0.0, power=1.2, timing=0.90, loft=False)
            if ev2["milestone"] is not None:
                self.assertNotEqual(ev2["milestone"]["runs_milestone"], 50)

        # Put batter on 98, cross 100
        inn.striker_idx = 0
        batter.is_out = False
        batter.runs = 98
        batter.balls = 45
        ev100 = None
        for _ in range(8):
            if match.status != "live":
                break
            inn.striker_idx = 0
            batter.is_out = False
            batter.runs = 98
            ev = match.play_batting_shot(shot_id=5, aim=0.2, power=1.6, timing=0.96, loft=True)
            if ev.get("milestone") and ev["milestone"]["runs_milestone"] == 100:
                ev100 = ev["milestone"]
                break
        self.assertIsNotNone(ev100)
        self.assertIn("HUNDRED!", ev100["title"])
        self.assertTrue(bool(ev100["commentary_hi"]))
        self.assertTrue(bool(ev100["commentary_ne"]))
        self.assertTrue(bool(ev100["commentary_en"]))

        # Verify 100 does not trigger a second time
        inn.striker_idx = 0
        batter.runs = 102
        ev_after = match.play_batting_shot(shot_id=1, aim=0.0, power=1.4, timing=0.92, loft=False)
        self.assertIsNone(ev_after.get("milestone"))

    def test_ceremony_awards_use_actual_match_stats(self) -> None:
        inn1 = {
            "batting_team": "Lumbini Lions",
            "bowling_team": "Sudurpaschim Royals",
            "score": 155,
            "wickets": 4,
            "overs": "20.0",
            "batters": [
                {"name": "Rohit Paudel", "runs": 72, "balls": 44, "fours": 6, "sixes": 4, "is_out": True, "dismissal": "c Binod Bhandari b Scott Kuggeleijn"},
                {"name": "Aasif Sheikh", "runs": 28, "balls": 20, "fours": 3, "sixes": 1, "is_out": False, "dismissal": "not out"},
            ],
            "bowlers": [
                {"name": "Scott Kuggeleijn", "wickets": 3, "balls": 24, "runs_conceded": 22, "maidens": 1},
            ],
        }
        inn2 = {
            "batting_team": "Sudurpaschim Royals",
            "bowling_team": "Lumbini Lions",
            "score": 140,
            "wickets": 6,
            "overs": "20.0",
            "batters": [
                {"name": "Dipendra Singh Airee", "runs": 45, "balls": 28, "fours": 4, "sixes": 2, "is_out": False, "dismissal": "not out"},
            ],
            "bowlers": [
                {"name": "Ruben Trumpelmann", "wickets": 4, "balls": 24, "runs_conceded": 18, "maidens": 1},
            ],
        }
        pkg = build_ceremony_package(
            innings_1=inn1,
            innings_2=inn2,
            winner="Lumbini Lions",
            result="Lumbini Lions won by 15 runs",
            overs=20,
            fixture_no=32,
            season_leaders={
                "orange_cap": [{"name": "Rohit Paudel", "team": "Lumbini Lions", "career_runs": 412, "sr": 142.5}],
                "purple_cap": [{"name": "Ruben Trumpelmann", "team": "Lumbini Lions", "career_wickets": 19, "econ": 6.4}],
            },
        )
        self.assertTrue(pkg["is_final"])
        self.assertTrue(pkg["trophy_awarded"])
        self.assertEqual(pkg["default_duration_sec"], 150)
        self.assertIn("victory_lap", [c["id"] for c in pkg["chapters"]])
        self.assertTrue(bool(pkg["victory_lap_commentary"]["commentary_en"]))
        self.assertTrue(bool(pkg["victory_lap_commentary"]["commentary_hi"]))
        self.assertTrue(bool(pkg["victory_lap_commentary"]["commentary_ne"]))
        by_id = {a["id"]: a for a in pkg["awards"]}
        self.assertEqual(by_id["best_batter"]["player_name"], "Rohit Paudel")
        self.assertEqual(by_id["best_bowler"]["player_name"], "Ruben Trumpelmann")
        self.assertEqual(by_id["best_fielder"]["player_name"], "Binod Bhandari")
        self.assertEqual(by_id["most_sixes"]["player_name"], "Rohit Paudel")
        self.assertEqual(by_id["most_fours"]["player_name"], "Rohit Paudel")
        self.assertEqual(by_id["best_economy"]["player_name"], "Ruben Trumpelmann")
        self.assertGreaterEqual(len(pkg["final_honors"]), 4)

    def test_ceremony_api_guard_and_db_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "cer_api.db"
            create_database(db_path)
            app = create_app(db_path)
            app.config["TESTING"] = True
            client = app.test_client()

            m = client.post("/api/matches/new", json={"team_a": TEAM_NAMES[0], "team_b": TEAM_NAMES[1], "overs": 2}).get_json()["match"]
            mid = m["match_id"]
            # Must reject ceremony before match finishes
            early = client.get(f"/api/matches/{mid}/ceremony")
            self.assertEqual(early.status_code, 400)

            client.post(f"/api/matches/{mid}/toss", json={"call": "heads", "decision": "bat"})
            client.post(f"/api/matches/{mid}/simulate-innings")
            client.post(f"/api/matches/{mid}/start-second-innings")
            fin = client.post(f"/api/matches/{mid}/simulate-innings").get_json()["match"]
            self.assertEqual(fin["status"], "finished")

            # Now ceremony returns full package and is saved in SQLite history
            cer_resp = client.get(f"/api/matches/{mid}/ceremony")
            self.assertEqual(cer_resp.status_code, 200)
            cer = cer_resp.get_json()["ceremony"]
            self.assertGreater(len(cer["awards"]), 0)
            self.assertTrue(bool(cer["opening_commentary"]["commentary_hi"]))

            detail = get_match_detail(fin["saved_db_id"], db_path)
            self.assertTrue(bool(detail["ceremony"]))
            self.assertEqual(detail["ceremony"]["winner"], fin["winner"])


if __name__ == "__main__":
    unittest.main()
