"""Idempotent SQLite schema migrations for the REAL CRICKET 2026 Auction System."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..config import DB_FILE
from .leagues import PLAYER_CATEGORIES
from .players_db import get_seed_players


def init_auction_schema(db_path: Path | str | None = None) -> Path:
    """Create/upgrade all v2 auction tables inside the existing SQLite database."""
    path = Path(db_path) if db_path else DB_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS auction_categories (
                id TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                short TEXT NOT NULL,
                color TEXT NOT NULL DEFAULT '#f59e0b',
                sort_order INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS auction_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                country TEXT NOT NULL,
                country_code TEXT NOT NULL DEFAULT 'NP',
                flag TEXT NOT NULL DEFAULT '🏏',
                age INTEGER NOT NULL DEFAULT 24,
                role TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'nepalese_domestic',
                bat_style TEXT NOT NULL DEFAULT 'Right-hand classic',
                bowl_style TEXT NOT NULL DEFAULT 'Right-arm medium',
                batting_rating INTEGER NOT NULL DEFAULT 75,
                bowling_rating INTEGER NOT NULL DEFAULT 60,
                rating INTEGER NOT NULL DEFAULT 72,
                base_price_l INTEGER NOT NULL DEFAULT 20,
                matches INTEGER NOT NULL DEFAULT 0,
                runs INTEGER NOT NULL DEFAULT 0,
                strike_rate REAL NOT NULL DEFAULT 120.0,
                average REAL NOT NULL DEFAULT 25.0,
                wickets INTEGER NOT NULL DEFAULT 0,
                economy REAL NOT NULL DEFAULT 7.5,
                jersey_no INTEGER NOT NULL DEFAULT 7,
                is_emerging INTEGER NOT NULL DEFAULT 0,
                is_capped INTEGER NOT NULL DEFAULT 1,
                skin_tone TEXT NOT NULL DEFAULT '#d49c73',
                default_npl_team TEXT NOT NULL DEFAULT '',
                eligible_leagues_json TEXT NOT NULL DEFAULT '[]',
                is_custom INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS auction_sessions (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                league_id TEXT NOT NULL,
                mode TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'lobby',
                room_code TEXT UNIQUE NOT NULL,
                human_franchise TEXT NOT NULL DEFAULT '',
                current_player_id INTEGER,
                current_lot_idx INTEGER NOT NULL DEFAULT 0,
                lot_order_json TEXT NOT NULL DEFAULT '[]',
                unsold_order_json TEXT NOT NULL DEFAULT '[]',
                current_bid REAL NOT NULL DEFAULT 0,
                current_bidder TEXT NOT NULL DEFAULT '',
                current_set TEXT NOT NULL DEFAULT 'marquee',
                round_no INTEGER NOT NULL DEFAULT 1,
                accelerated INTEGER NOT NULL DEFAULT 0,
                paused INTEGER NOT NULL DEFAULT 0,
                timer_seconds INTEGER NOT NULL DEFAULT 15,
                deadline_ts REAL NOT NULL DEFAULT 0,
                rules_json TEXT NOT NULL DEFAULT '{}',
                rtm_offer_json TEXT NOT NULL DEFAULT '',
                last_resolution_json TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auction_franchises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                name TEXT NOT NULL,
                short TEXT NOT NULL,
                city TEXT NOT NULL DEFAULT '',
                owner_name TEXT NOT NULL DEFAULT 'Franchise Owner',
                strategy TEXT NOT NULL DEFAULT 'balanced',
                primary_color TEXT NOT NULL DEFAULT '#2463eb',
                secondary_color TEXT NOT NULL DEFAULT '#facc15',
                logo_url TEXT NOT NULL DEFAULT '',
                purse_total REAL NOT NULL,
                purse_remaining REAL NOT NULL CHECK (purse_remaining >= 0),
                total_spent REAL NOT NULL DEFAULT 0,
                min_squad INTEGER NOT NULL DEFAULT 11,
                max_squad INTEGER NOT NULL DEFAULT 16,
                min_domestic INTEGER NOT NULL DEFAULT 6,
                max_overseas INTEGER NOT NULL DEFAULT 5,
                domestic_count INTEGER NOT NULL DEFAULT 0,
                overseas_count INTEGER NOT NULL DEFAULT 0,
                retentions_used INTEGER NOT NULL DEFAULT 0,
                rtm_left INTEGER NOT NULL DEFAULT 1,
                is_human INTEGER NOT NULL DEFAULT 0,
                seat_token TEXT NOT NULL DEFAULT '',
                seat_holder TEXT NOT NULL DEFAULT '',
                last_seen_ts REAL NOT NULL DEFAULT 0,
                captain_player_id INTEGER,
                vice_captain_player_id INTEGER,
                wicketkeeper_player_id INTEGER,
                UNIQUE(session_id, name),
                FOREIGN KEY(session_id) REFERENCES auction_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS auction_bids (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                player_id INTEGER NOT NULL,
                franchise_name TEXT NOT NULL,
                amount REAL NOT NULL,
                is_ai INTEGER NOT NULL DEFAULT 0,
                round_no INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY(session_id) REFERENCES auction_sessions(id) ON DELETE CASCADE,
                FOREIGN KEY(player_id) REFERENCES auction_players(id)
            );

            CREATE TABLE IF NOT EXISTS auction_purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                player_id INTEGER NOT NULL,
                franchise_name TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL CHECK (status IN ('SOLD', 'UNSOLD', 'RETAINED')),
                price REAL NOT NULL DEFAULT 0,
                is_overseas INTEGER NOT NULL DEFAULT 0,
                round_no INTEGER NOT NULL DEFAULT 1,
                via_rtm INTEGER NOT NULL DEFAULT 0,
                purchased_at TEXT NOT NULL,
                UNIQUE(session_id, player_id),
                FOREIGN KEY(session_id) REFERENCES auction_sessions(id) ON DELETE CASCADE,
                FOREIGN KEY(player_id) REFERENCES auction_players(id)
            );

            CREATE TABLE IF NOT EXISTS auction_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                franchise_name TEXT NOT NULL,
                player_id INTEGER,
                tx_type TEXT NOT NULL CHECK (tx_type IN ('OPENING_PURSE', 'RETENTION', 'PURCHASE', 'REFUND')),
                amount REAL NOT NULL,
                balance_after REAL NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(session_id) REFERENCES auction_sessions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_auction_bids_session_player
                ON auction_bids(session_id, player_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_auction_purchases_session
                ON auction_purchases(session_id, status, price DESC);
            CREATE INDEX IF NOT EXISTS idx_auction_tx_session
                ON auction_transactions(session_id, id DESC);
            """
        )

        # Seed player categories idempotently
        for idx, cat in enumerate(PLAYER_CATEGORIES, start=1):
            conn.execute(
                """
                INSERT INTO auction_categories(id, label, short, color, sort_order)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    label = excluded.label,
                    short = excluded.short,
                    color = excluded.color,
                    sort_order = excluded.sort_order
                """,
                (cat["id"], cat["label"], cat["short"], cat["color"], idx),
            )

        # Sync verified real players idempotently (preserve any custom user edits)
        for p in get_seed_players():
            conn.execute(
                """
                INSERT INTO auction_players(
                    name, country, country_code, flag, age, role, category,
                    bat_style, bowl_style, batting_rating, bowling_rating, rating,
                    base_price_l, matches, runs, strike_rate, average, wickets,
                    economy, jersey_no, is_emerging, is_capped, skin_tone,
                    default_npl_team, eligible_leagues_json, is_custom
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(name) DO UPDATE SET
                    category = CASE WHEN auction_players.is_custom = 0 THEN excluded.category ELSE auction_players.category END,
                    default_npl_team = CASE WHEN auction_players.is_custom = 0 THEN excluded.default_npl_team ELSE auction_players.default_npl_team END
                """,
                (
                    p["name"],
                    p["country"],
                    p["country_code"],
                    p["flag"],
                    p["age"],
                    p["role"],
                    p["category"],
                    p["bat_style"],
                    p["bowl_style"],
                    p["batting_rating"],
                    p["bowling_rating"],
                    p["rating"],
                    p["base_price_l"],
                    p["matches"],
                    p["runs"],
                    p["strike_rate"],
                    p["average"],
                    p["wickets"],
                    p["economy"],
                    p["jersey_no"],
                    p["is_emerging"],
                    p["is_capped"],
                    p["skin_tone"],
                    p["default_npl_team"],
                    json.dumps(p["eligible_leagues"]),
                ),
            )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return path
