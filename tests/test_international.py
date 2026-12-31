"""Unit and API tests for International teams, Major Tournaments, and Trophy gating."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cricket_app.international import INTERNATIONAL_TEAMS, MAJOR_TOURNAMENTS
from cricket_app.server import create_app


class InternationalAndTournamentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "intl_test.db"
        self.app = create_app(self.db_path)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_ten_international_teams_api(self) -> None:
        resp = self.client.get("/api/international")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["count"], 10)
        names = {t["name"] for t in data["teams"]}
        for expected in ("Nepal", "India", "Australia", "England", "Pakistan", "South Africa", "New Zealand", "Sri Lanka", "Bangladesh", "Afghanistan"):
            self.assertIn(expected, names)

    def test_major_tournaments_catalog_api(self) -> None:
        resp = self.client.get("/api/tournaments/catalog")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertGreaterEqual(data["count"], 11)
        ids = {t["id"] for t in data["tournaments"]}
        for expected in ("npl_2026", "ashes_1882", "odi_wc_1975", "asia_cup_1984", "t20_wc_2007", "wtc_2019", "champions_trophy_1998"):
            self.assertIn(expected, ids)


if __name__ == "__main__":
    unittest.main()
