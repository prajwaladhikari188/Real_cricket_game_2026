"""Dedicated 9-table SQLite schema for the 7-Team NPL 2026 Live Auction System."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ..config import DB_FILE
from .config import (
    DEFAULT_MAX_OVERSEAS,
    DEFAULT_MIN_NEPALESE,
    DEFAULT_STARTING_PURSE_LAKHS,
    MAX_RETAINED_PER_TEAM,
    MAX_SOLD_PER_TEAM,
    NPL7_FRANCHISES,
)
from .players_seed import build_npl7_seed_players


def init_npl7_schema(db_path: Path | str | None = None) -> Path:
    path = Path(db_path) if db_path else DB_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS npl7_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS npl7_teams (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                short TEXT NOT NULL,
                city TEXT NOT NULL DEFAULT '',
                primary_color TEXT NOT NULL,
                secondary_color TEXT NOT NULL,
                logo_url TEXT NOT NULL DEFAULT '',
                representative TEXT NOT NULL DEFAULT '',
                starting_purse INTEGER NOT NULL,
                retention_spent INTEGER NOT NULL DEFAULT 0,
                auction_spent INTEGER NOT NULL DEFAULT 0,
                remaining_purse INTEGER NOT NULL CHECK (remaining_purse >= 0),
                retained_count INTEGER NOT NULL DEFAULT 0 CHECK (retained_count <= 6),
                sold_count INTEGER NOT NULL DEFAULT 0 CHECK (sold_count <= 15),
                overseas_count INTEGER NOT NULL DEFAULT 0,
                domestic_count INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS npl7_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                country TEXT NOT NULL,
                country_code TEXT NOT NULL DEFAULT 'NP',
                flag TEXT NOT NULL DEFAULT '🇳🇵',
                is_overseas INTEGER NOT NULL DEFAULT 0,
                age INTEGER NOT NULL DEFAULT 24,
                role TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Nepalese Domestic',
                bat_style TEXT NOT NULL DEFAULT '',
                bowl_style TEXT NOT NULL DEFAULT '',
                base_price INTEGER NOT NULL DEFAULT 15,
                rating INTEGER NOT NULL DEFAULT 72,
                matches INTEGER NOT NULL DEFAULT 0,
                runs INTEGER NOT NULL DEFAULT 0,
                wickets INTEGER NOT NULL DEFAULT 0,
                data_source TEXT NOT NULL DEFAULT 'SAMPLE',
                status TEXT NOT NULL DEFAULT 'AVAILABLE'
                    CHECK (status IN ('AVAILABLE', 'RETAINED', 'SOLD', 'UNSOLD', 'WITHDRAWN'))
            );

            CREATE TABLE IF NOT EXISTS npl7_retained_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                player_id INTEGER UNIQUE NOT NULL,
                retention_price INTEGER NOT NULL CHECK (retention_price >= 0),
                slot_no INTEGER NOT NULL CHECK (slot_no BETWEEN 1 AND 6),
                retained_at TEXT NOT NULL,
                UNIQUE(team_id, slot_no),
                FOREIGN KEY(team_id) REFERENCES npl7_teams(id),
                FOREIGN KEY(player_id) REFERENCES npl7_players(id)
            );

            CREATE TABLE IF NOT EXISTS npl7_registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id INTEGER UNIQUE NOT NULL,
                lot_no INTEGER NOT NULL,
                base_price INTEGER NOT NULL,
                auction_status TEXT NOT NULL DEFAULT 'QUEUED',
                registered_at TEXT NOT NULL,
                FOREIGN KEY(player_id) REFERENCES npl7_players(id)
            );

            CREATE TABLE IF NOT EXISTS npl7_bids (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                undone INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(player_id) REFERENCES npl7_players(id),
                FOREIGN KEY(team_id) REFERENCES npl7_teams(id)
            );

            CREATE TABLE IF NOT EXISTS npl7_sold_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                player_id INTEGER UNIQUE NOT NULL,
                sold_price INTEGER NOT NULL CHECK (sold_price >= 0),
                sold_at TEXT NOT NULL,
                FOREIGN KEY(team_id) REFERENCES npl7_teams(id),
                FOREIGN KEY(player_id) REFERENCES npl7_players(id)
            );

            CREATE TABLE IF NOT EXISTS npl7_unsold_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id INTEGER UNIQUE NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('UNSOLD', 'WITHDRAWN')),
                note TEXT NOT NULL DEFAULT '',
                recorded_at TEXT NOT NULL,
                FOREIGN KEY(player_id) REFERENCES npl7_players(id)
            );

            CREATE TABLE IF NOT EXISTS npl7_squad_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                player_id INTEGER UNIQUE NOT NULL,
                player_no INTEGER NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Retained', 'SOLD')),
                price INTEGER NOT NULL,
                recorded_at TEXT NOT NULL,
                FOREIGN KEY(team_id) REFERENCES npl7_teams(id),
                FOREIGN KEY(player_id) REFERENCES npl7_players(id)
            );

            CREATE TABLE IF NOT EXISTS npl7_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                player_id INTEGER,
                tx_type TEXT NOT NULL CHECK (tx_type IN ('RETENTION', 'UNRETAIN', 'SOLD', 'RESET_SALE', 'PURSE_ADJUST')),
                amount INTEGER NOT NULL,
                balance_after INTEGER NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(team_id) REFERENCES npl7_teams(id)
            );

            CREATE INDEX IF NOT EXISTS idx_npl7_bids_player ON npl7_bids(player_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_npl7_squad_team ON npl7_squad_records(team_id, player_no);
            """
        )

        # Settings defaults
        defaults = {
            "starting_purse": str(DEFAULT_STARTING_PURSE_LAKHS),
            "max_retained_per_team": str(MAX_RETAINED_PER_TEAM),
            "max_sold_per_team": str(MAX_SOLD_PER_TEAM),
            "max_overseas": str(DEFAULT_MAX_OVERSEAS),
            "min_nepalese": str(DEFAULT_MIN_NEPALESE),
            "stage": "retention",  # retention | live | closed
            "current_player_id": "",
            "current_bid": "0",
            "current_team_id": "",
            "timer_seconds": "15",
            "auction_closed": "0",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO npl7_settings(key, value) VALUES (?, ?)", (k, v))

        # Seed strictly the 7 franchises
        for f in NPL7_FRANCHISES:
            conn.execute(
                """
                INSERT OR IGNORE INTO npl7_teams(
                    id, name, short, city, primary_color, secondary_color,
                    logo_url, representative, starting_purse, remaining_purse
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["id"], f["name"], f["short"], f["city"],
                    f["primary_color"], f["secondary_color"],
                    f["logo_url"], f["representative"],
                    DEFAULT_STARTING_PURSE_LAKHS, DEFAULT_STARTING_PURSE_LAKHS,
                ),
            )

        # Seed 188+ players idempotently (guarantees enough domestic players for 6*7=42 retained + 15*7=105 sold)
        existing_count = conn.execute("SELECT COUNT(*) FROM npl7_players").fetchone()[0]
        if existing_count < 185:
            for p in build_npl7_seed_players():
                conn.execute(
                    """
                    INSERT OR IGNORE INTO npl7_players(
                        name, country, country_code, flag, is_overseas, age, role,
                        category, bat_style, bowl_style, base_price, rating,
                        matches, runs, wickets, data_source, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'AVAILABLE')
                    """,
                    (
                        p["name"], p["country"], p["country_code"], p["flag"],
                        p["is_overseas"], p["age"], p["role"], p["category"],
                        p["bat_style"], p["bowl_style"], p["base_price"], p["rating"],
                        p["matches"], p["runs"], p["wickets"], p["data_source"],
                    ),
                )
            # Register non-retained players cleanly
            rows = conn.execute("SELECT id, base_price FROM npl7_players ORDER BY rating DESC, id ASC").fetchall()
            for lot_no, r in enumerate(rows, start=1):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO npl7_registrations(player_id, lot_no, base_price, auction_status, registered_at)
                    VALUES (?, ?, ?, 'QUEUED', datetime('now'))
                    """,
                    (r["id"], lot_no, r["base_price"]),
                )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return path
