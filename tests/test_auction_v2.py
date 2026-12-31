"""Unit & API integration tests for the REAL CRICKET 2026 v2 Player Auction System."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cricket_app.auction import AuctionEngine
from cricket_app.database import create_database, get_squad
from cricket_app.server import create_app


class AuctionEngineV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "auction_v2_test.db"
        create_database(self.db_path)
        self.engine = AuctionEngine(self.db_path, seed=2026)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_leagues_modes_categories_and_real_players(self) -> None:
        meta = self.engine.get_meta()
        league_ids = {l["id"] for l in meta["leagues"]}
        self.assertTrue({"npl", "ipl", "psl", "bpl", "bbl", "sa20", "lpl", "hundred", "custom"}.issubset(league_ids))
        self.assertEqual(len(meta["modes"]), 6)
        self.assertEqual(len(meta["categories"]), 10)
        self.assertGreaterEqual(meta["stats"]["total_players"], 60)

        # Never allow overseas players in the Marquee category
        marquees = self.engine.list_players(league_id="npl", category="marquee")
        self.assertGreaterEqual(len(marquees), 8)
        for mp in marquees:
            self.assertEqual(mp["country"], "Nepal")
            self.assertFalse(mp["is_overseas"])

        # Domestic vs overseas flips accurately per league
        npl_rohit = next(p for p in self.engine.list_players(league_id="npl", q="Rohit Paudel") if p["name"] == "Rohit Paudel")
        ipl_rohit = next(p for p in self.engine.list_players(league_id="ipl", q="Rohit Paudel") if p["name"] == "Rohit Paudel")
        self.assertFalse(npl_rohit["is_overseas"])
        self.assertTrue(ipl_rohit["is_overseas"])

        npl_virat = next(p for p in self.engine.list_players(league_id="npl", q="Virat Kohli") if p["name"] == "Virat Kohli")
        ipl_virat = next(p for p in self.engine.list_players(league_id="ipl", q="Virat Kohli") if p["name"] == "Virat Kohli")
        self.assertTrue(npl_virat["is_overseas"])
        self.assertFalse(ipl_virat["is_overseas"])

    def test_full_npl_auction_flow_validation_and_sync(self) -> None:
        created = self.engine.create_session(
            league_id="npl",
            mode="npl",
            human_franchise="Biratnagar Kings",
            include_retentions=True,
            auto_start=True,
        )
        sid = created["session"]["id"]
        self.assertEqual(len(created["franchises"]), 8)
        self.assertGreater(created["session"]["counts"]["retained"], 0)
        # Verify NPL S3 Retained counts (7,7,6,6,6,7,7,5) & Janakpur's Anil Sah marquee (Aasif released)
        counts_by_team = {f["name"]: f["retained_count"] for f in created["franchises"]}
        self.assertEqual(counts_by_team["Lumbini Lions"], 7)
        self.assertEqual(counts_by_team["Sudurpaschim Royals"], 7)
        self.assertEqual(counts_by_team["Biratnagar Kings"], 6)
        self.assertEqual(counts_by_team["Kathmandu Gurkhas"], 6)
        self.assertEqual(counts_by_team["Pokhara Avengers"], 6)
        self.assertEqual(counts_by_team["Karnali Yaks"], 7)
        self.assertEqual(counts_by_team["Chitwan Rhinos"], 7)
        self.assertEqual(counts_by_team["Janakpur Bolts"], 5)

        jkb = next(f for f in created["franchises"] if f["name"] == "Janakpur Bolts")
        jkb_names = {p["name"] for p in jkb["squad"]}
        self.assertIn("Anil Sah", jkb_names)
        self.assertIn("Lalit Rajbanshi", jkb_names)
        self.assertNotIn("Aasif Sheikh", jkb_names)

        # Place valid opening bid
        min_bid = created["session"]["next_bid"]
        after_bid = self.engine.place_bid(sid, "Biratnagar Kings", min_bid)
        self.assertEqual(after_bid["session"]["current_bidder"], "Biratnagar Kings")
        self.assertEqual(after_bid["session"]["current_bid"], min_bid)

        # Cannot outbid yourself
        with self.assertRaises(ValueError):
            self.engine.place_bid(sid, "Biratnagar Kings", min_bid + 20)

        # Cannot violate purse limit
        with self.assertRaises(ValueError):
            self.engine.place_bid(sid, "Chitwan Rhinos", 99999)

        # Let AI bid competitively or sell outright
        ai_res = self.engine.ai_step(sid)
        self.assertIn("bid_placed", ai_res)

        # Hammer current lot
        sold_state = self.engine.finalize_current_lot(sid, force_unsold=False)
        if sold_state["session"]["status"] == "rtm_pending":
            sold_state = self.engine.respond_rtm(sid, use_rtm=True)
        self.assertEqual(sold_state["last_resolution"]["status"], "SOLD")

        # Duplicate bid on sold player rejected
        with self.assertRaises(ValueError):
            self.engine.place_bid(sid, "Janakpur Bolts", 100)

        # Skip next lot -> UNSOLD -> Unsold Round 2
        self.engine.next_lot(sid)
        self.engine.finalize_current_lot(sid, force_unsold=True)
        rep = self.engine.get_report(sid)
        self.assertGreaterEqual(len(rep["report"]["unsold_players"]), 1)
        self.assertIsNotNone(rep["report"]["most_expensive_overall"])
        self.assertGreater(len(rep["report"]["transactions"]), 0)

        # Re-auction unsold player
        r2 = self.engine.start_unsold_round(sid)
        self.assertEqual(r2["session"]["round_no"], 2)
        self.assertTrue(r2["session"]["accelerated"])

        # Complete and sync NPL squads to main DB
        self.engine.complete_session(sid)
        sync_res = self.engine.sync_npl_squad_to_game(sid, "")
        self.assertGreater(sync_res["count"], 0)
        squad = get_squad("Biratnagar Kings", self.db_path)
        self.assertEqual(len(squad), 11)

    def test_multiplayer_seat_authority_and_reconnect(self) -> None:
        sess = self.engine.create_session(
            league_id="ipl",
            mode="multiplayer",
            auto_start=True,
        )
        sid = sess["session"]["id"]

        # Two owners claim two distinct franchises
        j1 = self.engine.join_room(sid, "Mumbai Indians", holder_name="Alice")
        tok_mi = j1["seat_token"]
        j2 = self.engine.join_room(sid, "Chennai Super Kings", holder_name="Bob")
        tok_csk = j2["seat_token"]

        # Wrong token rejected
        with self.assertRaises(ValueError):
            self.engine.place_bid(sid, "Mumbai Indians", seat_token=tok_csk)

        # Valid token succeeds
        b1 = self.engine.place_bid(sid, "Mumbai Indians", seat_token=tok_mi)
        self.assertEqual(b1["session"]["current_bidder"], "Mumbai Indians")

        # Reconnect with saved token succeeds
        reconn = self.engine.join_room(sid, "Mumbai Indians", holder_name="Alice", seat_token=tok_mi)
        self.assertEqual(reconn["seat_token"], tok_mi)

        # Another player cannot steal active seat
        with self.assertRaises(ValueError):
            self.engine.join_room(sid, "Mumbai Indians", holder_name="Intruder")

    def test_custom_player_and_overseas_limit(self) -> None:
        custom = self.engine.upsert_player({
            "name": "Custom Test Batter",
            "country": "India",
            "role": "Batter",
            "category": "international",
            "batting_rating": 88,
            "bowling_rating": 40,
            "base_price_l": 20,
        })
        self.assertEqual(custom["name"], "Custom Test Batter")

        # Custom auction with max_overseas = 0 blocks overseas bids
        sess = self.engine.create_session(
            league_id="custom",
            mode="custom",
            human_franchise="Biratnagar Kings",
            include_retentions=False,
            custom_rules={"max_overseas": 0, "starting_purse": 500},
            selected_categories=["international"],
            auto_start=True,
        )
        with self.assertRaises(ValueError):
            self.engine.place_bid(sess["session"]["id"], "Biratnagar Kings")

    def test_buy_player_direct_and_auto_buy_needed_players(self) -> None:
        created = self.engine.create_session(
            league_id="npl",
            mode="npl",
            human_franchise="Kathmandu Gurkhas",
            include_retentions=True,
            custom_rules={"starting_purse": 600, "min_squad": 11, "max_squad": 16, "max_overseas": 5},
            auto_start=True,
        )
        sid = created["session"]["id"]

        # Direct buy Rohit Paudel if not already retained, else buy first available player
        rohit = next(p for p in self.engine.list_players(league_id="npl", q="Rohit Paudel") if p["name"] == "Rohit Paudel")
        try:
            snap = self.engine.buy_player_direct(sid, "Kathmandu Gurkhas", rohit["id"])
            self.assertEqual(snap["session"]["league_id"], "npl")
        except ValueError:
            pass  # Already retained by Lumbini Lions

        # Auto-buy all remaining needed roles (WK, Batters, All-rounders, Fast & Spin Bowlers)
        res = self.engine.auto_buy_needed_players(sid, "Kathmandu Gurkhas", target_squad_size=11)
        self.assertGreater(res["purchased_count"], 0)
        kg = next(f for f in res["state"]["franchises"] if f["name"] == "Kathmandu Gurkhas")
        self.assertGreaterEqual(kg["squad_count"], 11)
        self.assertLessEqual(kg["overseas_count"], 5)
        self.assertGreaterEqual(kg["purse_remaining"], 0)
        roles_in_squad = {p["role"] for p in kg["squad"]}
        self.assertTrue({"Wicketkeeper", "Batter", "All-rounder", "Fast Bowler", "Spin Bowler"}.issubset(roles_in_squad))


class AuctionV2APITests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "auction_api.db"
        self.app = create_app(self.db_path)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_rest_api_endpoints_and_legacy_preserved(self) -> None:
        # Legacy endpoint still intact
        legacy = self.client.get("/api/auction")
        self.assertEqual(legacy.status_code, 200)
        self.assertIn("pool", legacy.get_json())

        # v2 meta & players
        meta = self.client.get("/api/auction/v2/meta").get_json()
        self.assertEqual(len(meta["leagues"]), 9)
        players = self.client.get("/api/auction/v2/players?league_id=npl&overseas=0").get_json()
        self.assertGreater(players["count"], 20)

        # Create session, lookup by room code, bid, finalize, report, delete
        create = self.client.post("/api/auction/v2/sessions", json={
            "league_id": "sa20",
            "mode": "international",
            "human_franchise": "MI Cape Town",
            "auto_start": True,
        })
        self.assertEqual(create.status_code, 201)
        data = create.get_json()
        sid = data["session"]["id"]
        room_code = data["session"]["room_code"]

        found = self.client.get(f"/api/auction/v2/rooms/{room_code}")
        self.assertEqual(found.status_code, 200)
        self.assertEqual(found.get_json()["session"]["id"], sid)

        bid = self.client.post(f"/api/auction/v2/sessions/{sid}/bid", json={
            "franchise_name": "MI Cape Town",
        })
        self.assertEqual(bid.status_code, 200)
        self.assertEqual(bid.get_json()["session"]["current_bidder"], "MI Cape Town")

        fin = self.client.post(f"/api/auction/v2/sessions/{sid}/finalize", json={})
        self.assertEqual(fin.status_code, 200)
        self.assertEqual(fin.get_json()["last_resolution"]["status"], "SOLD")

        rep = self.client.get(f"/api/auction/v2/sessions/{sid}/report")
        self.assertEqual(rep.status_code, 200)
        self.assertEqual(len(rep.get_json()["report"]["sold_players"]), 1)

        dl = self.client.delete(f"/api/auction/v2/sessions/{sid}")
        self.assertEqual(dl.status_code, 200)


if __name__ == "__main__":
    unittest.main()
