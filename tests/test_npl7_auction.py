"""Unit & API tests for the 7-Team NPL 2026 Live Player Auction Management System."""

from __future__ import annotations

import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from cricket_app.npl7_auction import (
    MAX_RETAINED_PER_TEAM,
    MAX_SOLD_PER_TEAM,
    NPL7_TEAM_NAMES,
    TOTAL_RETAINED_SLOTS,
    TOTAL_SOLD_SLOTS,
    TOTAL_SQUAD_SLOTS,
    Npl7AuctionEngine,
)
from cricket_app.server import create_app


class Npl7AuctionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "npl7_test.db"
        self.engine = Npl7AuctionEngine(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_exact_7_teams_and_capacity_formulas(self) -> None:
        dash = self.engine.get_dashboard()
        self.assertEqual(len(dash["teams"]), 7)
        self.assertEqual([t["name"] for t in dash["teams"]], NPL7_TEAM_NAMES)
        self.assertEqual(MAX_RETAINED_PER_TEAM, 6)
        self.assertEqual(MAX_SOLD_PER_TEAM, 15)
        self.assertEqual(TOTAL_RETAINED_SLOTS, 42)
        self.assertEqual(TOTAL_SOLD_SLOTS, 105)
        self.assertEqual(TOTAL_SQUAD_SLOTS, 147)
        self.assertGreaterEqual(len(dash["available_players"]), 150)

    def test_strict_6_retained_and_15_sold_per_team_limits(self) -> None:
        # Auto-retain fills strictly 6 per team = 42 total
        dash = self.engine.auto_fill_demo_retentions()
        self.assertEqual(dash["capacity"]["retained_filled"], 42)
        for t in dash["teams"]:
            self.assertEqual(t["retained_count"], 6)
            self.assertEqual(t["remaining_purse"], t["starting_purse"] - t["retention_spent"])

        # Attempting a 7th retention must fail
        extra_pid = dash["available_players"][0]["id"]
        with self.assertRaises(ValueError):
            self.engine.retain_player(1, extra_pid, 15)

        # Auto-fill sold slots fills strictly 15 per team = 105 total (15 x 7 = 105)
        full = self.engine.auto_fill_remaining_sold_slots()
        self.assertEqual(full["capacity"]["sold_filled"], 105)
        self.assertEqual(full["capacity"]["total_filled"], 147)
        for t in full["teams"]:
            self.assertEqual(t["sold_count"], 15)
            self.assertEqual(t["total_squad"], 21)
            self.assertEqual(
                t["remaining_purse"],
                t["starting_purse"] - t["retention_spent"] - t["auction_spent"],
            )
            self.assertGreaterEqual(t["remaining_purse"], 0)

        # Attempting to bid after hitting 15 sold cap must fail
        self.assertIsNotNone(full["current_player"])
        with self.assertRaises(ValueError):
            self.engine.place_bid(1)

    def test_live_bidding_undo_sold_reset_and_exports(self) -> None:
        app = create_app(self.db_path)
        app.config["TESTING"] = True
        client = app.test_client()

        # Page loads cleanly
        page = client.get("/npl7-auction")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"15", page.data)

        client.post("/api/npl7/start-live")
        b1 = client.post("/api/npl7/bid", json={"team_id": 1})
        self.assertEqual(b1.status_code, 200)
        first_bid = b1.get_json()["settings"]["current_bid"]

        b2 = client.post("/api/npl7/bid", json={"team_id": 2})
        self.assertGreater(b2.get_json()["settings"]["current_bid"], first_bid)

        # Undo last bid rolls back cleanly to team 1
        undone = client.post("/api/npl7/undo-bid").get_json()
        self.assertEqual(undone["settings"]["current_team_id"], 1)
        self.assertEqual(undone["settings"]["current_bid"], first_bid)

        # Mark SOLD and confirm team 1 purse deduction & squad update
        sold = client.post("/api/npl7/sold").get_json()
        pid_sold = sold["teams"][0]["purchased_players"][0]["player_id"]
        self.assertEqual(sold["teams"][0]["sold_count"], 1)
        self.assertEqual(sold["teams"][0]["remaining_purse"], sold["teams"][0]["starting_purse"] - first_bid)

        # Reset player sale refunds purse
        reset = client.post("/api/npl7/reset-player", json={"player_id": pid_sold}).get_json()
        self.assertEqual(reset["teams"][0]["sold_count"], 0)
        self.assertEqual(reset["teams"][0]["remaining_purse"], reset["teams"][0]["starting_purse"])

        # CSV export
        r_csv = client.get("/api/npl7/export/csv")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn(b"Biratnagar Kings", r_csv.data)

        # Genuine .xlsx Excel workbook export
        r_xlsx = client.get("/api/npl7/export/excel")
        self.assertEqual(r_xlsx.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r_xlsx.data)) as zf:
            self.assertIn("xl/workbook.xml", zf.namelist())
            self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())

        # Genuine PDF A4 export
        r_pdf = client.get("/api/npl7/export/pdf")
        self.assertEqual(r_pdf.status_code, 200)
        self.assertTrue(r_pdf.data.startswith(b"%PDF-1.4"))

    def test_npl_s3_2026_retained_players_endpoint_and_loader(self) -> None:
        app = create_app(self.db_path)
        app.config["TESTING"] = True
        client = app.test_client()

        s3 = client.get("/api/npl7/s3-retentions").get_json()
        self.assertEqual(s3["total_teams"], 7)
        self.assertEqual(s3["excluded_team"], "Janakpur Bolts")
        self.assertEqual(s3["total_listed_players"], 45)
        by_team = {t["team"]: t["players"] for t in s3["teams"]}
        self.assertEqual(len(by_team["Lumbini Lions"]), 7)
        self.assertEqual(len(by_team["Sudurpashchim Royals"]), 7)
        self.assertEqual(len(by_team["Karnali Yaks"]), 7)
        self.assertEqual(len(by_team["Chitwan Rhinos"]), 7)
        self.assertEqual(len(by_team["Pokhara Avengers"]), 6)
        self.assertEqual(len(by_team["Biratnagar Kings"]), 6)
        self.assertEqual(len(by_team["Kathmandu Gorkhas"]), 5)
        self.assertIn("Rohit Kumar Paudel", by_team["Lumbini Lions"])
        self.assertIn("Santosh Yadav", by_team["Kathmandu Gorkhas"])

        loaded = client.post("/api/npl7/load-s3-retentions", json={"default_price": 25})
        self.assertEqual(loaded.status_code, 200)
        data = loaded.get_json()
        self.assertGreater(data["capacity"]["retained_filled"], 0)
        self.assertGreater(len(data["s3_load_summary"]["skipped"]), 0)

        # Verify 8-team x 6-player = 48 slot game setup (47 named + Janakpur slot 6 open)
        npl8 = client.get("/api/npl7/npl8-retentions").get_json()
        self.assertEqual(npl8["total_teams"], 8)
        self.assertEqual(npl8["total_slots"], 48)
        self.assertEqual(npl8["named_players"], 47)
        self.assertEqual(npl8["open_slots"], 1)
        by8 = {t["team"]: t for t in npl8["teams"]}
        self.assertIn("Bhim Sharki", by8["Kathmandu Gorkhas"]["players"])
        self.assertEqual(len(by8["Kathmandu Gorkhas"]["players"]), 6)
        self.assertEqual(len(by8["Janakpur Bolts"]["players"]), 5)
        self.assertEqual(by8["Janakpur Bolts"]["open_slot_label"], "No sixth retained player")


if __name__ == "__main__":
    unittest.main()
