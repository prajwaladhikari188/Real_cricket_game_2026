"""Unit and API integration tests for Real Cricket 2026 v3.0."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cricket_app.config import FIELD_PRESETS, PITCH_PROFILES, TEAM_NAMES, WEATHER_PROFILES
from cricket_app.database import (
    create_database,
    get_auction_pool,
    get_match_detail,
    get_match_history,
    get_season_leaders,
    get_squad,
    get_standings,
    get_teams,
    get_tournament_state,
    sign_auction_player,
    swap_squad_order,
)
from cricket_app.engine import CricketMatch
from cricket_app.server import create_app


class RealCricketDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_cricket.db"
        create_database(self.db_path, seed=2026)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_eight_npl_franchises_real_squads_and_32_fixtures(self) -> None:
        teams = get_teams(self.db_path)
        self.assertEqual(len(teams), 8)
        captains = {t["captain"] for t in teams}
        self.assertIn("Sandeep Lamichhane", captains)
        self.assertIn("Dipendra Singh Airee", captains)
        self.assertIn("Karan KC", captains)
        self.assertIn("Rohit Paudel", captains)

        for team in teams:
            self.assertIn(team["home_pitch"], PITCH_PROFILES)
            squad = get_squad(team["name"], self.db_path)
            self.assertEqual(len(squad), 11)

        # Playing XI batting order swap
        brk = get_squad("Biratnagar Kings", self.db_path)
        swapped = swap_squad_order("Biratnagar Kings", brk[0]["id"], brk[1]["id"], self.db_path)
        self.assertEqual(swapped[0]["id"], brk[1]["id"])
        self.assertEqual(swapped[1]["id"], brk[0]["id"])

        # Exact 32-match NPL Trophy fixture schedule (28 league + 4 playoffs)
        tour = get_tournament_state(self.db_path)
        self.assertEqual(tour["total_matches"], 32)
        self.assertEqual(len(tour["fixtures"]), 32)
        league = [f for f in tour["fixtures"] if f["match_no"] <= 28]
        playoffs = [f for f in tour["fixtures"] if f["match_no"] >= 29]
        self.assertEqual(len(league), 28)
        self.assertEqual([p["stage"] for p in playoffs], ["Qualifier 1", "Eliminator", "Qualifier 2", "Final"])

        # Every pair of the 8 teams meets exactly once in matches 1-28
        pairs = {frozenset((f["team_a"], f["team_b"])) for f in league}
        self.assertEqual(len(pairs), 28)

    def test_auction_signing_updates_purse_and_squad(self) -> None:
        pool = get_auction_pool(self.db_path)
        star = pool[0]
        team_name = TEAM_NAMES[0]
        bid = star["base_price"] + 10
        result = sign_auction_player(star["id"], team_name, bid, self.db_path)
        self.assertEqual(result["player"]["sold_to"], team_name)
        self.assertEqual(result["team"]["purse"], 250 - bid)
        self.assertIn(star["name"], [p["name"] for p in result["squad"]])
        self.assertEqual(len(result["squad"]), 11)


class RealCricketEngineTests(unittest.TestCase):
    def test_hindi_and_nepali_commentary_and_innings_persistence(self) -> None:
        match = CricketMatch(
            TEAM_NAMES[0], TEAM_NAMES[1], player_team=TEAM_NAMES[0], overs=2, seed=42
        )
        toss_ev = match.perform_toss("heads", "bat")
        self.assertTrue(bool(toss_ev["commentary_ne"]))
        self.assertTrue(bool(toss_ev["commentary_hi"]))
        self.assertTrue(bool(toss_ev["commentary_en"]))

        for _ in range(5):
            if match.status != "live":
                break
            ev = match.play_batting_shot(shot_id=2, aim=-0.5, power=1.2, timing=0.82, loft=True)
            self.assertIn("commentary_ne", ev)
            self.assertIn("commentary_hi", ev)
            self.assertIn("[नेपाली]", ev["commentary"])
            self.assertIn("[हिन्दी]", ev["commentary"])

    def test_field_presets_and_two_innings_analytics(self) -> None:
        match = CricketMatch(
            TEAM_NAMES[0], TEAM_NAMES[1], player_team=TEAM_NAMES[0], overs=2, pitch_type="green", weather="humid", seed=99
        )
        match.set_toss_direct(TEAM_NAMES[0], "bat")
        for preset_id in FIELD_PRESETS:
            spec = match.set_field_preset(preset_id)
            self.assertEqual(len(spec["positions"]), 9)
        match.simulate_rest_of_innings()
        self.assertEqual(match.status, "innings_break")
        match.start_second_innings()
        match.simulate_rest_of_innings()
        self.assertTrue(match.finished)
        self.assertTrue(bool(match.motm_name))

    def test_drs_review_batting_and_bowling_modes(self) -> None:
        # 1. Batting DRS challenge (OUT -> NOT OUT / OUT)
        found_bat = False
        for seed in range(1, 60):
            match = CricketMatch(
                TEAM_NAMES[0], TEAM_NAMES[1], player_team=TEAM_NAMES[0], overs=5, difficulty="legend", seed=seed
            )
            match.set_toss_direct(TEAM_NAMES[0], "bat")
            for _ in range(12):
                if match.status != "live":
                    break
                ev = match.play_batting_shot(shot_id=5, aim=0.5, power=1.8, timing=0.22, loft=True)
                if ev.get("drs_available") and ev.get("drs_side") == "batting":
                    review = match.request_drs_review()
                    self.assertEqual(review["side"], "batting")
                    self.assertTrue(bool(review["commentary_ne"]))
                    self.assertTrue(bool(review["commentary_hi"]))
                    self.assertEqual(len(match.current_innings.drs_history), 1)
                    found_bat = True
                    break
            if found_bat:
                break
        self.assertTrue(found_bat)

        # 2. Bowling DRS challenge (NOT OUT close appeal -> Overturned to WICKET or Upheld)
        found_bowl = False
        for seed in range(1, 60):
            match = CricketMatch(
                TEAM_NAMES[0], TEAM_NAMES[1], player_team=TEAM_NAMES[0], overs=5, difficulty="pro", seed=seed
            )
            match.set_toss_direct(TEAM_NAMES[1], "bat")  # Player bowls first
            for _ in range(12):
                if match.status != "live":
                    break
                ev = match.bowl_delivery(delivery_id=1, line=0.05, length=0.85, release_timing=0.88)
                self.assertIsNotNone(match.last_ball_tracking)
                if ev.get("drs_available") and ev.get("drs_side") == "bowling":
                    wkts_before = match.current_innings.wickets
                    review = match.request_drs_review()
                    self.assertEqual(review["side"], "bowling")
                    self.assertIn(review["verdict"], ("OVERTURNED", "UMPIRES_CALL", "UPHELD"))
                    if review["verdict"] == "OVERTURNED":
                        self.assertEqual(match.current_innings.wickets, wkts_before + 1)
                    found_bowl = True
                    break
            if found_bowl:
                break
        self.assertTrue(found_bowl)

    def test_wide_and_no_ball_extras(self) -> None:
        match = CricketMatch(TEAM_NAMES[0], TEAM_NAMES[1], player_team=TEAM_NAMES[0], overs=2, seed=7)
        match.set_toss_direct(TEAM_NAMES[1], "bat")
        event = match.bowl_delivery(delivery_id=2, line=2.3, length=0.55, release_timing=0.8)
        self.assertEqual(event["extra_type"], "wide")
        self.assertTrue(bool(event["commentary_ne"]))
        self.assertTrue(bool(event["commentary_hi"]))
        self.assertEqual(match.current_innings.legal_balls, 0)


class RealCricketAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "api_cricket.db"
        self.app = create_app(self.db_path)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_meta_and_full_32_match_trophy_bracket_to_champion(self) -> None:
        meta = self.client.get("/api/meta").get_json()
        self.assertEqual(len(meta["teams"]), 8)
        self.assertEqual(len(meta["commentary_languages"]), 4)
        self.assertEqual(len(meta["pitches"]), len(PITCH_PROFILES))
        self.assertEqual(len(meta["weathers"]), len(WEATHER_PROFILES))

        # Play Match 1 live from the 32-match schedule using 2-step IPL-style Toss
        create = self.client.post("/api/matches/new", json={"fixture_no": 1, "overs": 2})
        self.assertEqual(create.status_code, 201)
        m_data = create.get_json()["match"]
        match_id = m_data["match_id"]
        self.assertEqual(m_data["last_event"]["type"], "toss_intro")
        self.assertTrue(bool(m_data["last_event"]["commentary_ne"]))
        self.assertTrue(bool(m_data["last_event"]["commentary_hi"]))

        spin = self.client.post(f"/api/matches/{match_id}/toss/spin", json={"call": "heads"}).get_json()
        if spin["event"].get("awaiting_decision"):
            self.assertEqual(spin["match"]["status"], "toss_decision")
            dec = self.client.post(f"/api/matches/{match_id}/toss/decide", json={"decision": "bat"}).get_json()
            self.assertEqual(dec["match"]["status"], "live")
            self.assertTrue(bool(dec["event"]["winner_quote"]))
        else:
            self.assertEqual(spin["match"]["status"], "live")
            self.assertTrue(bool(spin["event"]["winner_quote"]))
        self.client.post(f"/api/matches/{match_id}/simulate-innings")
        self.client.post(f"/api/matches/{match_id}/start-second-innings")
        sim2 = self.client.post(f"/api/matches/{match_id}/simulate-innings").get_json()["match"]
        self.assertEqual(sim2["status"], "finished")
        self.assertEqual(sim2["fixture_no"], 1)

        # Simulate remaining 27 league fixtures (matches 2-28)
        resp_league = self.client.post(
            "/api/tournament/simulate-round", json={"overs": 2, "count": 27}
        )
        self.assertEqual(resp_league.status_code, 200)
        tour = resp_league.get_json()
        self.assertEqual(tour["completed_count"], 28)

        # Qualifier 1 (29) and Eliminator (30) must now be populated with Top 4 teams!
        q1 = tour["fixtures"][28]
        elim = tour["fixtures"][29]
        self.assertIn(q1["team_a"], TEAM_NAMES)
        self.assertIn(q1["team_b"], TEAM_NAMES)
        self.assertIn(elim["team_a"], TEAM_NAMES)
        self.assertIn(elim["team_b"], TEAM_NAMES)

        # Simulate Qualifier 1, Eliminator, Qualifier 2, and Grand Final (Match 32)
        self.assertEqual(self.client.post("/api/tournament/fixtures/29/sim", json={"overs": 2}).status_code, 200)
        self.assertEqual(self.client.post("/api/tournament/fixtures/30/sim", json={"overs": 2}).status_code, 200)
        q2_resp = self.client.post("/api/tournament/fixtures/31/sim", json={"overs": 2})
        self.assertEqual(q2_resp.status_code, 200)
        fin_resp = self.client.post("/api/tournament/fixtures/32/sim", json={"overs": 2})
        self.assertEqual(fin_resp.status_code, 200)

        final_state = fin_resp.get_json()
        self.assertEqual(final_state["completed_count"], 32)
        self.assertIn(final_state["champion"], TEAM_NAMES)
        self.assertIn(final_state["runner_up"], TEAM_NAMES)
        self.assertNotEqual(final_state["champion"], final_state["runner_up"])

        leaders = get_season_leaders(5, self.db_path)
        self.assertEqual(leaders["totals"]["matches_played"], 32)
        self.assertGreater(len(leaders["orange_cap"]), 0)
        self.assertEqual(len(get_match_history(40, self.db_path)), 32)


if __name__ == "__main__":
    unittest.main()
