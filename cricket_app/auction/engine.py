"""Server-authoritative Cricket Player Auction Engine for REAL CRICKET 2026."""

from __future__ import annotations

import json
import random
import secrets
import sqlite3
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import DB_FILE, TEAM_NAMES
from .leagues import (
    AI_STRATEGIES,
    AUCTION_LEAGUES,
    AUCTION_MODES,
    CATEGORY_BY_ID,
    PLAYER_CATEGORIES,
    format_money,
    get_league_config,
    next_bid_increment,
)
from .players_db import COUNTRY_FLAGS
from .schema import init_auction_schema


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _gen_room_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "RC" + "".join(secrets.choice(alphabet) for _ in range(4))


def _round_money(val: float, league_cfg: dict[str, Any]) -> float:
    return round(float(val), 2) if league_cfg.get("unit_label") == "M" else int(round(float(val)))


def _scaled_base_price(base_price_l: int, league_cfg: dict[str, Any]) -> float:
    scale = float(league_cfg.get("unit_scale", 1.0))
    raw = max(float(league_cfg.get("min_base_price", 10)), float(base_price_l) * scale)
    if league_cfg.get("unit_label") == "M":
        return round(round(raw * 4) / 4, 2)
    if scale >= 5.0:
        return int(round(raw / 10.0) * 10)
    return int(round(raw / 5.0) * 5) or int(round(raw))


def _is_overseas_in_league(country_code: str, league_cfg: dict[str, Any]) -> bool:
    home = str(league_cfg.get("home_country_code", "NP")).upper()
    return str(country_code or "NP").upper() != home


def _format_player_row(row: sqlite3.Row | dict[str, Any], league_cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    d = dict(row)
    try:
        d["eligible_leagues"] = json.loads(d.pop("eligible_leagues_json", "[]") or "[]")
    except json.JSONDecodeError:
        d["eligible_leagues"] = []
    cat = CATEGORY_BY_ID.get(d.get("category", ""), {"label": "General", "short": "GEN", "color": "#94a3b8"})
    d["category_label"] = cat["label"]
    d["category_short"] = cat["short"]
    d["category_color"] = cat["color"]
    if league_cfg is not None:
        bp = _scaled_base_price(int(d.get("base_price_l", 20)), league_cfg)
        d["base_price"] = bp
        d["base_price_formatted"] = format_money(bp, league_cfg)
        d["is_overseas"] = _is_overseas_in_league(d.get("country_code", "NP"), league_cfg)
    return d


class AuctionEventHub:
    """Thread-safe pub/sub hub backing Server-Sent Events (SSE) for multiplayer rooms."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._versions: dict[str, int] = {}
        self._conds: dict[str, threading.Condition] = {}

    def _get_cond(self, session_id: str) -> threading.Condition:
        with self._lock:
            cond = self._conds.get(session_id)
            if cond is None:
                cond = threading.Condition()
                self._conds[session_id] = cond
            return cond

    def publish(self, session_id: str, version: int) -> None:
        cond = self._get_cond(session_id)
        with cond:
            self._versions[session_id] = max(self._versions.get(session_id, 0), version)
            cond.notify_all()

    def wait_for_update(self, session_id: str, last_version: int, timeout: float = 15.0) -> int:
        cond = self._get_cond(session_id)
        with cond:
            cur = self._versions.get(session_id, 0)
            if cur > last_version:
                return cur
            cond.wait(timeout=timeout)
            return self._versions.get(session_id, 0)


class AuctionEngine:
    """Authoritative SQLite-backed live Cricket Player Auction Engine."""

    def __init__(self, db_path: Path | str | None = None, seed: int | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DB_FILE
        init_auction_schema(self.db_path)
        self._rng = random.Random(seed)
        self._hub = AuctionEventHub()
        self._lock = threading.RLock()

    @contextmanager
    def _conn(self, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=15.0,
            isolation_level=None if immediate else "",
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        if immediate:
            conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        finally:
            conn.close()

    def get_meta(self) -> dict[str, Any]:
        from ..npl7_auction.s3_retentions import NPL8_S3_FULL_RETENTIONS_2026

        with self._conn() as conn:
            total_players = conn.execute("SELECT COUNT(*) FROM auction_players").fetchone()[0]
            nepali_count = conn.execute(
                "SELECT COUNT(*) FROM auction_players WHERE country_code = 'NP'"
            ).fetchone()[0]
            intl_count = total_players - nepali_count
        return {
            "modes": AUCTION_MODES,
            "leagues": list(AUCTION_LEAGUES.values()),
            "categories": PLAYER_CATEGORIES,
            "strategies": list(AI_STRATEGIES.values()),
            "npl_s3_retentions": NPL8_S3_FULL_RETENTIONS_2026,
            "stats": {
                "total_players": total_players,
                "nepalese_players": nepali_count,
                "international_players": intl_count,
            },
            "stage_themes": [
                {"id": "npl2026", "label": "NPL 2026 Official", "url": "/static/auction/npl_2026_stage.jpg"},
                {"id": "hall", "label": "Grand Hall", "url": "/static/auction/hall_circle.jpg"},
                {"id": "arena", "label": "Night Arena", "url": "/static/auction/arena_wide.jpg"},
                {"id": "split", "label": "Broadcast Stage", "url": "/static/auction/stage_split.jpg"},
                {"id": "podium", "label": "Blue Podium", "url": "/static/auction/podium_blue.jpg"},
                {"id": "game", "label": "Swipe Stage", "url": "/static/auction/game_stage.jpg"},
                {"id": "dark", "label": "Dark Gold", "url": "/static/auction/card_theme.jpg"},
            ],
            "reference_images": {
                "sold_confetti": "/static/auction/confetti_arena.jpg",
                "sold_overlay": "/static/auction/sold_overlay.jpg",
                "table_sold": "/static/auction/table_sold.jpg",
                "draft_board": "/static/auction/draft_board.jpg",
                "top_sales": "/static/auction/top_sales.jpg",
            },
        }

    def list_players(
        self,
        *,
        league_id: str = "npl",
        category: str = "",
        role: str = "",
        country: str = "",
        overseas: str = "",
        q: str = "",
    ) -> list[dict[str, Any]]:
        cfg = get_league_config(league_id)
        sql = "SELECT * FROM auction_players WHERE 1=1"
        params: list[Any] = []
        if category:
            sql += " AND category = ?"
            params.append(category)
        if role:
            sql += " AND role = ?"
            params.append(role)
        if country:
            sql += " AND country = ?"
            params.append(country)
        if q:
            sql += " AND (name LIKE ? OR country LIKE ? OR role LIKE ?)"
            like = f"%{q.strip()}%"
            params.extend([like, like, like])
        sql += " ORDER BY rating DESC, base_price_l DESC, name ASC"

        with self._conn() as conn:
            rows = conn.execute(sql, params).fetchall()

        players = [_format_player_row(r, cfg) for r in rows]
        players = [p for p in players if not p["eligible_leagues"] or cfg["id"] in p["eligible_leagues"]]
        if overseas == "1":
            players = [p for p in players if p["is_overseas"]]
        elif overseas == "0":
            players = [p for p in players if not p["is_overseas"]]
        return players

    def upsert_player(self, data: dict[str, Any]) -> dict[str, Any]:
        """Add a new player or update an existing player's ratings/base price/eligibility."""
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValueError("Player name is required.")
        country = str(data.get("country", "Nepal")).strip() or "Nepal"
        code, flag = COUNTRY_FLAGS.get(country, (str(data.get("country_code", "GL"))[:2].upper(), "🌍"))
        role = str(data.get("role", "Batter")).strip() or "Batter"
        category = str(data.get("category", "nepalese_domestic" if code == "NP" else "international"))
        if category not in CATEGORY_BY_ID:
            category = "international" if code != "NP" else "nepalese_domestic"
        if category == "marquee" and code != "NP":
            raise ValueError("Only Nepalese players may be designated as Marquee players.")
        bat = max(20, min(99, int(data.get("batting_rating", 75))))
        bowl = max(20, min(99, int(data.get("bowling_rating", 60))))
        overall = int(round(max(bat, bowl) * 0.68 + min(bat, bowl) * 0.32))
        base_price_l = max(5, min(200, int(data.get("base_price_l", 20))))
        age = max(16, min(48, int(data.get("age", 24))))
        eligible = data.get("eligible_leagues")
        if not isinstance(eligible, list) or not eligible:
            eligible = list(AUCTION_LEAGUES.keys())

        with self._conn(immediate=True) as conn:
            existing = conn.execute("SELECT id FROM auction_players WHERE name = ?", (name,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE auction_players
                    SET country = ?, country_code = ?, flag = ?, age = ?, role = ?,
                        category = ?, bat_style = ?, bowl_style = ?,
                        batting_rating = ?, bowling_rating = ?, rating = ?,
                        base_price_l = ?, eligible_leagues_json = ?, is_custom = 1
                    WHERE id = ?
                    """,
                    (
                        country, code, flag, age, role, category,
                        str(data.get("bat_style", "Right-hand classic")),
                        str(data.get("bowl_style", "Right-arm medium")),
                        bat, bowl, overall, base_price_l,
                        json.dumps(eligible), existing["id"],
                    ),
                )
                pid = existing["id"]
            else:
                cur = conn.execute(
                    """
                    INSERT INTO auction_players(
                        name, country, country_code, flag, age, role, category,
                        bat_style, bowl_style, batting_rating, bowling_rating, rating,
                        base_price_l, matches, runs, strike_rate, average, wickets,
                        economy, jersey_no, is_emerging, is_capped, skin_tone,
                        default_npl_team, eligible_leagues_json, is_custom
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        name, country, code, flag, age, role, category,
                        str(data.get("bat_style", "Right-hand classic")),
                        str(data.get("bowl_style", "Right-arm medium")),
                        bat, bowl, overall, base_price_l,
                        int(data.get("matches", 0)), int(data.get("runs", 0)),
                        float(data.get("strike_rate", 120.0)), float(data.get("average", 24.0)),
                        int(data.get("wickets", 0)), float(data.get("economy", 7.5)),
                        int(data.get("jersey_no", 10)),
                        1 if data.get("is_emerging") else 0,
                        1 if data.get("is_capped", True) else 0,
                        str(data.get("skin_tone", "#d49c73")),
                        str(data.get("default_npl_team", "")),
                        json.dumps(eligible),
                    ),
                )
                pid = int(cur.lastrowid)
            row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (pid,)).fetchone()
        return _format_player_row(row, get_league_config("npl"))

    def list_sessions(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.name, s.league_id, s.mode, s.status, s.room_code,
                       s.human_franchise, s.round_no, s.current_lot_idx,
                       s.lot_order_json, s.created_at, s.updated_at,
                       (SELECT COUNT(*) FROM auction_purchases p WHERE p.session_id = s.id AND p.status = 'SOLD') AS sold_count,
                       (SELECT COUNT(*) FROM auction_purchases p WHERE p.session_id = s.id AND p.status = 'RETAINED') AS retained_count,
                       (SELECT COUNT(*) FROM auction_purchases p WHERE p.session_id = s.id AND p.status = 'UNSOLD') AS unsold_count
                FROM auction_sessions s
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (max(1, min(50, limit)),),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                total_lots = len(json.loads(d.pop("lot_order_json") or "[]"))
            except json.JSONDecodeError:
                total_lots = 0
            cfg = get_league_config(d["league_id"])
            d["league_name"] = cfg["name"]
            d["league_short"] = cfg["short"]
            d["league_flag"] = cfg["flag"]
            d["total_lots"] = total_lots
            out.append(d)
        return out

    def create_session(
        self,
        *,
        league_id: str = "npl",
        mode: str = "npl",
        name: str = "",
        human_franchise: str = "",
        owner_name: str = "Franchise Owner",
        include_retentions: bool = True,
        selected_categories: list[str] | None = None,
        custom_rules: dict[str, Any] | None = None,
        auto_start: bool = False,
    ) -> dict[str, Any]:
        mode_clean = (mode or "npl").lower().strip()
        if mode_clean not in {m["id"] for m in AUCTION_MODES}:
            mode_clean = "npl"
        if mode_clean == "npl":
            league_id = "npl"
        elif mode_clean == "custom":
            league_id = (league_id or "custom").lower()
        cfg = get_league_config(league_id, custom_rules=custom_rules)
        franchises = cfg["franchises"]

        if mode_clean == "ai_vs_ai":
            human_franchise = ""
        elif human_franchise and human_franchise not in {f["name"] for f in franchises}:
            human_franchise = franchises[0]["name"]
        elif not human_franchise and mode_clean != "multiplayer":
            human_franchise = franchises[0]["name"]

        session_id = uuid.uuid4().hex[:12]
        room_code = _gen_room_code()
        now = _utc_now()
        session_name = (name or f"{cfg['short']} 2026 {mode_clean.replace('_', ' ').title()} Auction").strip()[:80]

        with self._conn(immediate=True) as conn:
            # Ensure unique room code
            for _ in range(10):
                exists = conn.execute("SELECT 1 FROM auction_sessions WHERE room_code = ?", (room_code,)).fetchone()
                if not exists:
                    break
                room_code = _gen_room_code()

            all_players = conn.execute("SELECT * FROM auction_players ORDER BY rating DESC").fetchall()
            eligible = []
            for r in all_players:
                p = _format_player_row(r, cfg)
                if p["eligible_leagues"] and cfg["id"] not in p["eligible_leagues"]:
                    continue
                if selected_categories and p["category"] not in selected_categories:
                    continue
                eligible.append(p)
            if not eligible:
                eligible = [_format_player_row(r, cfg) for r in all_players]

            # Insert parent session row first to satisfy SQLite FOREIGN KEY constraints
            conn.execute(
                """
                INSERT INTO auction_sessions(
                    id, name, league_id, mode, status, room_code, human_franchise,
                    current_player_id, current_lot_idx, lot_order_json, unsold_order_json,
                    current_bid, current_bidder, current_set, round_no, accelerated, paused,
                    timer_seconds, deadline_ts, rules_json, version, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'lobby', ?, ?, NULL, 0, '[]', '[]', 0, '', 'marquee', 1, 0, 0, ?, 0, ?, 1, ?, ?)
                """,
                (
                    session_id, session_name, cfg["id"], mode_clean, room_code, human_franchise,
                    int(cfg["timer_seconds"]), json.dumps(cfg), now, now,
                ),
            )

            # Build franchise rows
            human_seat_token = ""
            franchise_state_map: dict[str, dict[str, Any]] = {}
            for f in franchises:
                is_human = 1 if (human_franchise and f["name"] == human_franchise) else 0
                token = secrets.token_urlsafe(16) if is_human else ""
                if is_human:
                    human_seat_token = token
                purse = float(cfg["starting_purse"])
                conn.execute(
                    """
                    INSERT INTO auction_franchises(
                        session_id, name, short, city, owner_name, strategy,
                        primary_color, secondary_color, logo_url,
                        purse_total, purse_remaining, total_spent,
                        min_squad, max_squad, min_domestic, max_overseas,
                        rtm_left, is_human, seat_token, seat_holder, last_seen_ts
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session_id, f["name"], f["short"], f.get("city", ""),
                        owner_name if is_human else f.get("owner", "AI Owner"),
                        f.get("strategy", "balanced"),
                        f["primary_color"], f["secondary_color"], f.get("logo_url", ""),
                        purse, purse,
                        int(cfg["min_squad"]), int(cfg["max_squad"]),
                        int(cfg["min_domestic"]), int(cfg["max_overseas"]),
                        int(cfg["rtm_limit"]),
                        is_human, token, owner_name if is_human else "",
                        time.time() if is_human else 0.0,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO auction_transactions(
                        session_id, franchise_name, tx_type, amount, balance_after, note, created_at
                    )
                    VALUES (?, ?, 'OPENING_PURSE', ?, ?, ?, ?)
                    """,
                    (session_id, f["name"], purse, purse, f"Opening {cfg['short']} auction purse", now),
                )
                franchise_state_map[f["name"]] = {"purse": purse, "retentions": 0, "overseas": 0, "domestic": 0}

            # NPL Season 3 Retentions: 8 teams with actual retained counts (7,7,6,6,6,7,7,5)
            retained_ids: set[int] = set()
            if include_retentions and int(cfg.get("retention_limit", 0)) > 0 and cfg["id"] == "npl":
                from ..npl7_auction.s3_retentions import NPL8_S3_FULL_RETENTIONS_2026, NPL_S3_TEAM_ALIASES

                name_aliases = {
                    "Rohit Kumar Paudel": "Rohit Paudel",
                    "Gulshan Kumar Jha": "Gulshan Jha",
                    "Anil Kumar Sah": "Anil Sah",
                    "Lalit Narayan Rajbanshi": "Lalit Rajbanshi",
                }
                by_name_map = {p["name"].lower(): p for p in eligible}
                limit_per_team = int(cfg["retention_limit"])
                for entry in NPL8_S3_FULL_RETENTIONS_2026:
                    tname = NPL_S3_TEAM_ALIASES.get(entry["team"], entry["team"])
                    if tname not in franchise_state_map:
                        continue
                    fstate = franchise_state_map[tname]
                    for raw_pname in entry["players"]:
                        if fstate["retentions"] >= limit_per_team:
                            break
                        lookup_name = name_aliases.get(raw_pname, raw_pname)
                        p = by_name_map.get(lookup_name.lower()) or by_name_map.get(raw_pname.lower())
                        if not p:
                            # Insert S3 retained player into auction_players if not yet present
                            cur = conn.execute(
                                """
                                INSERT OR IGNORE INTO auction_players(
                                    name, country, country_code, flag, age, role, category,
                                    bat_style, bowl_style, batting_rating, bowling_rating, rating,
                                    base_price_l, matches, runs, strike_rate, average, wickets,
                                    economy, jersey_no, is_emerging, is_capped, skin_tone,
                                    default_npl_team, eligible_leagues_json, is_custom
                                )
                                VALUES (?, 'Nepal', 'NP', '🇳🇵', 24, 'All-rounder', 'nepalese_domestic',
                                        'Right-hand', 'Right-arm medium', 78, 74, 77,
                                        15, 20, 320, 122.0, 24.0, 18, 7.2, 7, 0, 1, '#d49c73', ?, '["npl","custom"]', 0)
                                """,
                                (raw_pname, tname),
                            )
                            row_p = conn.execute("SELECT * FROM auction_players WHERE name = ?", (raw_pname,)).fetchone()
                            if not row_p:
                                continue
                            p = _format_player_row(row_p, cfg)
                            by_name_map[p["name"].lower()] = p

                        if p["id"] in retained_ids:
                            continue
                        ret_price = _round_money(min(15.0, float(p["base_price"])), cfg)
                        if ret_price > fstate["purse"]:
                            continue
                        retained_ids.add(p["id"])
                        fstate["purse"] = _round_money(fstate["purse"] - ret_price, cfg)
                        fstate["retentions"] += 1
                        is_ov = 1 if p["is_overseas"] else 0
                        if is_ov:
                            fstate["overseas"] += 1
                        else:
                            fstate["domestic"] += 1
                        conn.execute(
                            """
                            INSERT INTO auction_purchases(
                                session_id, player_id, franchise_name, status, price, is_overseas, round_no, via_rtm, purchased_at
                            )
                            VALUES (?, ?, ?, 'RETAINED', ?, ?, 0, 0, ?)
                            """,
                            (session_id, p["id"], tname, ret_price, is_ov, now),
                        )
                        conn.execute(
                            """
                            UPDATE auction_franchises
                            SET purse_remaining = ?, total_spent = total_spent + ?,
                                retentions_used = retentions_used + 1,
                                overseas_count = overseas_count + ?,
                                domestic_count = domestic_count + ?
                            WHERE session_id = ? AND name = ?
                            """,
                            (fstate["purse"], ret_price, is_ov, 1 - is_ov, session_id, tname),
                        )
                        conn.execute(
                            """
                            INSERT INTO auction_transactions(
                                session_id, franchise_name, player_id, tx_type, amount, balance_after, note, created_at
                            )
                            VALUES (?, ?, ?, 'RETENTION', ?, ?, ?, ?)
                            """,
                            (session_id, tname, p["id"], ret_price, fstate["purse"], f"NPL S3 Retained {p['name']}", now),
                        )

            # Group remaining eligible players into realistic Auction Sets
            set_order = [c["id"] for c in PLAYER_CATEGORIES]
            remaining = [p for p in eligible if p["id"] not in retained_ids]
            remaining.sort(
                key=lambda p: (
                    set_order.index(p["category"]) if p["category"] in set_order else 99,
                    -int(p["rating"]),
                    p["name"],
                )
            )
            lot_ids = [p["id"] for p in remaining]
            first_pid = lot_ids[0] if lot_ids else None
            first_set = remaining[0]["category"] if remaining else "marquee"
            first_base = remaining[0]["base_price"] if remaining else 0
            status = "live" if (auto_start and first_pid) else "lobby"
            timer_s = int(cfg["timer_seconds"])
            deadline = time.time() + timer_s if status == "live" else 0.0

            conn.execute(
                """
                UPDATE auction_sessions
                SET status = ?, current_player_id = ?, current_lot_idx = 0,
                    lot_order_json = ?, current_bid = ?, current_set = ?,
                    timer_seconds = ?, deadline_ts = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    status, first_pid, json.dumps(lot_ids), first_base, first_set,
                    timer_s, deadline, now, session_id,
                ),
            )

        state = self.get_session_state(session_id)
        if human_seat_token:
            state["seat_token"] = human_seat_token
        return state

    def _load_cfg(self, sess: sqlite3.Row) -> dict[str, Any]:
        try:
            saved = json.loads(sess["rules_json"] or "{}")
            if saved and saved.get("id"):
                return saved
        except json.JSONDecodeError:
            pass
        return get_league_config(sess["league_id"])

    def _get_franchise_counts(self, conn: sqlite3.Connection, session_id: str, franchise_name: str) -> tuple[int, int, int]:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(CASE WHEN is_overseas = 1 THEN 1 ELSE 0 END), 0) AS ov,
                   COALESCE(SUM(CASE WHEN is_overseas = 0 THEN 1 ELSE 0 END), 0) AS dom
            FROM auction_purchases
            WHERE session_id = ? AND franchise_name = ? AND status IN ('SOLD', 'RETAINED')
            """,
            (session_id, franchise_name),
        ).fetchone()
        return int(row["total"]), int(row["ov"]), int(row["dom"])

    def _max_safe_bid(
        self,
        franchise: sqlite3.Row,
        total_bought: int,
        min_base_price: float,
    ) -> float:
        remaining_needed = max(0, int(franchise["min_squad"]) - total_bought - 1)
        reserve = remaining_needed * min_base_price
        return max(0.0, float(franchise["purse_remaining"]) - reserve)

    def _validate_bid_eligibility(
        self,
        conn: sqlite3.Connection,
        session_id: str,
        franchise: sqlite3.Row,
        is_overseas: bool,
        bid_amount: float,
        cfg: dict[str, Any],
    ) -> tuple[bool, str]:
        total_bought, ov_count, _ = self._get_franchise_counts(conn, session_id, franchise["name"])
        if total_bought >= int(franchise["max_squad"]):
            return False, f"{franchise['name']} has reached max squad size ({franchise['max_squad']})."
        if is_overseas and ov_count >= int(franchise["max_overseas"]):
            return False, f"{franchise['name']} has hit the overseas limit ({franchise['max_overseas']})."
        if bid_amount > float(franchise["purse_remaining"]):
            return False, f"Insufficient purse! Remaining: {format_money(franchise['purse_remaining'], cfg)}."
        min_base = _scaled_base_price(10, cfg)
        safe_max = self._max_safe_bid(franchise, total_bought, min_base)
        if bid_amount > safe_max and safe_max >= min_base:
            return False, (
                f"Must reserve funds for remaining squad slots. Max safe bid: {format_money(safe_max, cfg)}."
            )
        return True, ""

    def _next_required_bid(self, sess: sqlite3.Row, player_base: float, cfg: dict[str, Any]) -> float:
        if not sess["current_bidder"]:
            return _round_money(player_base, cfg)
        inc = next_bid_increment(float(sess["current_bid"]), cfg)
        return _round_money(float(sess["current_bid"]) + inc, cfg)

    def _bump_version(self, conn: sqlite3.Connection, session_id: str) -> int:
        now = _utc_now()
        conn.execute(
            "UPDATE auction_sessions SET version = version + 1, updated_at = ? WHERE id = ?",
            (now, session_id),
        )
        return int(conn.execute("SELECT version FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()[0])

    def start_session(self, session_id: str) -> dict[str, Any]:
        with self._conn(immediate=True) as conn:
            sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
            if not sess:
                raise ValueError("Auction session not found.")
            if not sess["current_player_id"]:
                raise ValueError("No players queued for auction.")
            cfg = self._load_cfg(sess)
            timer_s = int(cfg["accelerated_timer_seconds"] if sess["accelerated"] else cfg["timer_seconds"])
            deadline = time.time() + timer_s
            conn.execute(
                """
                UPDATE auction_sessions
                SET status = 'live', paused = 0, timer_seconds = ?, deadline_ts = ?, last_resolution_json = ''
                WHERE id = ?
                """,
                (timer_s, deadline, session_id),
            )
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def pause_session(self, session_id: str) -> dict[str, Any]:
        with self._conn(immediate=True) as conn:
            sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
            if not sess:
                raise ValueError("Auction session not found.")
            remaining = max(2.0, float(sess["deadline_ts"]) - time.time())
            conn.execute(
                "UPDATE auction_sessions SET paused = 1, timer_seconds = ?, deadline_ts = 0 WHERE id = ?",
                (int(round(remaining)), session_id),
            )
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def resume_session(self, session_id: str) -> dict[str, Any]:
        with self._conn(immediate=True) as conn:
            sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
            if not sess:
                raise ValueError("Auction session not found.")
            rem = max(5, int(sess["timer_seconds"]))
            conn.execute(
                "UPDATE auction_sessions SET paused = 0, deadline_ts = ? WHERE id = ?",
                (time.time() + rem, session_id),
            )
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def set_accelerated(self, session_id: str, enabled: bool) -> dict[str, Any]:
        with self._conn(immediate=True) as conn:
            sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
            if not sess:
                raise ValueError("Auction session not found.")
            cfg = self._load_cfg(sess)
            timer_s = int(cfg["accelerated_timer_seconds"] if enabled else cfg["timer_seconds"])
            deadline = time.time() + timer_s if (sess["status"] == "live" and not sess["paused"]) else sess["deadline_ts"]
            conn.execute(
                "UPDATE auction_sessions SET accelerated = ?, timer_seconds = ?, deadline_ts = ? WHERE id = ?",
                (1 if enabled else 0, timer_s, deadline, session_id),
            )
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def set_franchise_strategy(self, session_id: str, franchise_name: str, strategy: str) -> dict[str, Any]:
        if strategy not in AI_STRATEGIES:
            raise ValueError(f"Unknown AI strategy: {strategy}")
        with self._conn(immediate=True) as conn:
            cur = conn.execute(
                "UPDATE auction_franchises SET strategy = ? WHERE session_id = ? AND name = ?",
                (strategy, session_id, franchise_name),
            )
            if cur.rowcount == 0:
                raise ValueError("Franchise not found in this auction session.")
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def join_room(
        self,
        session_id: str,
        franchise_name: str,
        holder_name: str = "Owner",
        seat_token: str = "",
    ) -> dict[str, Any]:
        """Claim an open franchise seat or reconnect with an existing seat_token."""
        with self._conn(immediate=True) as conn:
            sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
            if not sess:
                raise ValueError("Auction room not found.")
            fr = conn.execute(
                "SELECT * FROM auction_franchises WHERE session_id = ? AND name = ?",
                (session_id, franchise_name),
            ).fetchone()
            if not fr:
                raise ValueError("Franchise not found in this room.")

            # Reconnect if matching seat_token provided
            if fr["seat_token"] and seat_token and secrets.compare_digest(fr["seat_token"], seat_token):
                conn.execute(
                    "UPDATE auction_franchises SET last_seen_ts = ?, seat_holder = ? WHERE id = ?",
                    (time.time(), holder_name or fr["seat_holder"], fr["id"]),
                )
                token = fr["seat_token"]
            elif fr["is_human"] and fr["seat_token"] and (time.time() - float(fr["last_seen_ts"])) < 180.0:
                raise ValueError(f"{franchise_name} is already actively controlled by {fr['seat_holder'] or 'another owner'}.")
            else:
                token = secrets.token_urlsafe(16)
                conn.execute(
                    """
                    UPDATE auction_franchises
                    SET is_human = 1, seat_token = ?, seat_holder = ?, owner_name = ?, last_seen_ts = ?
                    WHERE id = ?
                    """,
                    (token, holder_name, holder_name, time.time(), fr["id"]),
                )
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        state = self.get_session_state(session_id)
        state["seat_token"] = token
        state["claimed_franchise"] = franchise_name
        return state

    def place_bid(
        self,
        session_id: str,
        franchise_name: str,
        amount: float | None = None,
        *,
        seat_token: str = "",
        is_ai: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                if sess["status"] != "live":
                    raise ValueError(f"Auction is not accepting bids right now (status: {sess['status']}).")
                if sess["paused"]:
                    raise ValueError("Auction is paused.")
                if not sess["current_player_id"]:
                    raise ValueError("No player currently on the block.")

                cfg = self._load_cfg(sess)
                player_row = conn.execute(
                    "SELECT * FROM auction_players WHERE id = ?", (sess["current_player_id"],)
                ).fetchone()
                if not player_row:
                    raise ValueError("Current player record missing.")
                player = _format_player_row(player_row, cfg)

                already = conn.execute(
                    "SELECT status, franchise_name FROM auction_purchases WHERE session_id = ? AND player_id = ? AND status IN ('SOLD', 'RETAINED')",
                    (session_id, player["id"]),
                ).fetchone()
                if already:
                    raise ValueError(f"{player['name']} is already {already['status']} to {already['franchise_name']}.")

                fr = conn.execute(
                    "SELECT * FROM auction_franchises WHERE session_id = ? AND name = ?",
                    (session_id, franchise_name),
                ).fetchone()
                if not fr:
                    raise ValueError(f"Unknown franchise: {franchise_name}")

                # Multiplayer seat authorization check
                if sess["mode"] == "multiplayer" and not is_ai:
                    if fr["seat_token"] and (not seat_token or not secrets.compare_digest(fr["seat_token"], seat_token)):
                        raise ValueError("Invalid seat token for this franchise. Please claim or reconnect to your seat.")
                    conn.execute(
                        "UPDATE auction_franchises SET last_seen_ts = ? WHERE id = ?",
                        (time.time(), fr["id"]),
                    )

                if sess["current_bidder"] == franchise_name:
                    raise ValueError(f"{franchise_name} already holds the highest bid.")

                min_next = self._next_required_bid(sess, player["base_price"], cfg)
                bid_val = min_next if amount is None else _round_money(float(amount), cfg)
                if bid_val < min_next:
                    raise ValueError(f"Minimum valid bid is {format_money(min_next, cfg)}.")

                ok, reason = self._validate_bid_eligibility(
                    conn, session_id, fr, bool(player["is_overseas"]), bid_val, cfg
                )
                if not ok:
                    raise ValueError(reason)

                timer_s = int(cfg["accelerated_timer_seconds"] if sess["accelerated"] else cfg["timer_seconds"])
                deadline = time.time() + timer_s
                conn.execute(
                    """
                    UPDATE auction_sessions
                    SET current_bid = ?, current_bidder = ?, deadline_ts = ?, timer_seconds = ?
                    WHERE id = ?
                    """,
                    (bid_val, franchise_name, deadline, timer_s, session_id),
                )
                conn.execute(
                    """
                    INSERT INTO auction_bids(session_id, player_id, franchise_name, amount, is_ai, round_no, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (session_id, player["id"], franchise_name, bid_val, 1 if is_ai else 0, sess["round_no"], _utc_now()),
                )
                ver = self._bump_version(conn, session_id)

        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def _compute_ai_valuation(
        self,
        franchise: sqlite3.Row,
        player: dict[str, Any],
        counts: tuple[int, int, int],
        cfg: dict[str, Any],
    ) -> float:
        strat = AI_STRATEGIES.get(franchise["strategy"], AI_STRATEGIES["balanced"])
        total_bought, ov_count, _ = counts
        rating = float(player["rating"])
        base = float(player["base_price"])

        # Quality multiplier driven by rating above 70
        quality_mult = 1.0 + max(0.0, rating - 70.0) * 0.085
        val = base * quality_mult * float(strat["max_ratio"])
        if player["category"] in ("marquee", "icon"):
            val *= float(strat["marquee_bonus"])
        if not player["is_overseas"]:
            val *= float(strat["domestic_bonus"])
        if player["is_emerging"]:
            val *= float(strat["emerging_bonus"])
        if player["role"] in ("Fast Bowler", "Spin Bowler") and franchise["strategy"] == "bowling_heavy":
            val *= 1.18
        if player["role"] == "All-rounder":
            val *= 1.12
        if player["role"] == "Wicketkeeper":
            val *= 1.06

        # Urgency boost if squad slots still empty
        if total_bought < int(franchise["min_squad"]) - 3:
            val *= 1.08
        # Slight penalty if nearly full on overseas
        if player["is_overseas"] and ov_count >= int(franchise["max_overseas"]) - 1:
            val *= 0.90

        # Competitive variance so no two auctions are hardcoded identically
        val *= self._rng.uniform(0.86, 1.16)
        return _round_money(val, cfg)

    def ai_step(self, session_id: str) -> dict[str, Any]:
        """Have one eligible AI franchise place a realistic competitive bid if interested."""
        with self._lock:
            with self._conn() as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                if sess["status"] != "live" or sess["paused"] or not sess["current_player_id"]:
                    return {"bid_placed": False, "state": self.get_session_state(session_id)}

                cfg = self._load_cfg(sess)
                p_row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (sess["current_player_id"],)).fetchone()
                if not p_row:
                    return {"bid_placed": False, "state": self.get_session_state(session_id)}
                player = _format_player_row(p_row, cfg)
                next_bid = self._next_required_bid(sess, player["base_price"], cfg)

                franchises = conn.execute(
                    "SELECT * FROM auction_franchises WHERE session_id = ?", (session_id,)
                ).fetchall()
                candidates: list[tuple[float, sqlite3.Row]] = []
                for fr in franchises:
                    if fr["is_human"]:
                        continue
                    if sess["current_bidder"] == fr["name"]:
                        continue
                    ok, _ = self._validate_bid_eligibility(
                        conn, session_id, fr, bool(player["is_overseas"]), next_bid, cfg
                    )
                    if not ok:
                        continue
                    counts = self._get_franchise_counts(conn, session_id, fr["name"])
                    valuation = self._compute_ai_valuation(fr, player, counts, cfg)
                    strat = AI_STRATEGIES.get(fr["strategy"], AI_STRATEGIES["balanced"])
                    if next_bid <= valuation and self._rng.random() <= max(0.35, float(strat["aggression"]) + 0.15):
                        candidates.append((valuation - next_bid, fr))

        if not candidates:
            return {"bid_placed": False, "state": self.get_session_state(session_id)}

        # Pick among top 2 most motivated AI bidders
        candidates.sort(key=lambda item: item[0], reverse=True)
        chosen_fr = self._rng.choice([c[1] for c in candidates[:2]])
        state = self.place_bid(session_id, chosen_fr["name"], next_bid, is_ai=True)
        return {
            "bid_placed": True,
            "franchise": chosen_fr["name"],
            "amount": next_bid,
            "state": state,
        }

    def finalize_current_lot(self, session_id: str, *, force_unsold: bool = False) -> dict[str, Any]:
        """Drop the gavel: SOLD to highest bidder (or offer RTM), else UNSOLD."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                if not sess["current_player_id"]:
                    return self.get_session_state(session_id)

                cfg = self._load_cfg(sess)
                p_row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (sess["current_player_id"],)).fetchone()
                if not p_row:
                    raise ValueError("Player missing.")
                player = _format_player_row(p_row, cfg)
                bidder = "" if force_unsold else str(sess["current_bidder"] or "")
                price = float(sess["current_bid"] or 0)
                now = _utc_now()

                # Check RTM opportunity for NPL default franchise if it wasn't the winner
                if (
                    bidder
                    and not sess["rtm_offer_json"]
                    and cfg["id"] == "npl"
                    and player.get("default_npl_team")
                    and player["default_npl_team"] != bidder
                    and int(cfg.get("rtm_limit", 0)) > 0
                ):
                    rtm_fr = conn.execute(
                        "SELECT * FROM auction_franchises WHERE session_id = ? AND name = ?",
                        (session_id, player["default_npl_team"]),
                    ).fetchone()
                    if rtm_fr and int(rtm_fr["rtm_left"]) > 0 and rtm_fr["is_human"]:
                        ok, _ = self._validate_bid_eligibility(
                            conn, session_id, rtm_fr, bool(player["is_overseas"]), price, cfg
                        )
                        if ok:
                            offer = {
                                "player_id": player["id"],
                                "player_name": player["name"],
                                "rtm_franchise": rtm_fr["name"],
                                "winning_bidder": bidder,
                                "price": price,
                                "price_formatted": format_money(price, cfg),
                            }
                            conn.execute(
                                "UPDATE auction_sessions SET status = 'rtm_pending', rtm_offer_json = ?, deadline_ts = 0 WHERE id = ?",
                                (json.dumps(offer), session_id),
                            )
                            ver = self._bump_version(conn, session_id)
                            self._hub.publish(session_id, ver)
                            return self.get_session_state(session_id)

                resolution = self._commit_lot_resolution_locked(
                    conn, sess, player, bidder, price, cfg, via_rtm=False, now=now
                )
                ver = self._bump_version(conn, session_id)

        self._hub.publish(session_id, ver)
        state = self.get_session_state(session_id)
        state["last_resolution"] = resolution
        return state

    def respond_rtm(self, session_id: str, use_rtm: bool) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                if sess["status"] != "rtm_pending" or not sess["rtm_offer_json"]:
                    raise ValueError("No Right to Match decision is pending.")
                offer = json.loads(sess["rtm_offer_json"])
                cfg = self._load_cfg(sess)
                p_row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (offer["player_id"],)).fetchone()
                player = _format_player_row(p_row, cfg)

                winner = offer["rtm_franchise"] if use_rtm else offer["winning_bidder"]
                if use_rtm:
                    conn.execute(
                        "UPDATE auction_franchises SET rtm_left = MAX(0, rtm_left - 1) WHERE session_id = ? AND name = ?",
                        (session_id, winner),
                    )
                resolution = self._commit_lot_resolution_locked(
                    conn, sess, player, winner, float(offer["price"]), cfg, via_rtm=use_rtm, now=_utc_now()
                )
                ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        state = self.get_session_state(session_id)
        state["last_resolution"] = resolution
        return state

    def _commit_lot_resolution_locked(
        self,
        conn: sqlite3.Connection,
        sess: sqlite3.Row,
        player: dict[str, Any],
        bidder: str,
        price: float,
        cfg: dict[str, Any],
        *,
        via_rtm: bool,
        now: str,
    ) -> dict[str, Any]:
        session_id = sess["id"]
        pid = player["id"]
        is_ov = 1 if player["is_overseas"] else 0
        unsold_list = json.loads(sess["unsold_order_json"] or "[]")

        # Prevent duplicate sale
        existing = conn.execute(
            "SELECT status, franchise_name FROM auction_purchases WHERE session_id = ? AND player_id = ?",
            (session_id, pid),
        ).fetchone()
        if existing and existing["status"] in ("SOLD", "RETAINED"):
            return {"status": existing["status"], "player_name": player["name"], "franchise_name": existing["franchise_name"]}

        if bidder:
            fr = conn.execute(
                "SELECT * FROM auction_franchises WHERE session_id = ? AND name = ?",
                (session_id, bidder),
            ).fetchone()
            new_balance = _round_money(float(fr["purse_remaining"]) - price, cfg)
            if new_balance < 0:
                raise ValueError(f"Budget violation prevented for {bidder}.")
            if existing:
                conn.execute(
                    """
                    UPDATE auction_purchases
                    SET franchise_name = ?, status = 'SOLD', price = ?, is_overseas = ?,
                        round_no = ?, via_rtm = ?, purchased_at = ?
                    WHERE session_id = ? AND player_id = ?
                    """,
                    (bidder, price, is_ov, sess["round_no"], 1 if via_rtm else 0, now, session_id, pid),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO auction_purchases(
                        session_id, player_id, franchise_name, status, price, is_overseas, round_no, via_rtm, purchased_at
                    )
                    VALUES (?, ?, ?, 'SOLD', ?, ?, ?, ?, ?)
                    """,
                    (session_id, pid, bidder, price, is_ov, sess["round_no"], 1 if via_rtm else 0, now),
                )
            conn.execute(
                """
                UPDATE auction_franchises
                SET purse_remaining = ?, total_spent = total_spent + ?,
                    overseas_count = overseas_count + ?, domestic_count = domestic_count + ?
                WHERE session_id = ? AND name = ?
                """,
                (new_balance, price, is_ov, 1 - is_ov, session_id, bidder),
            )
            conn.execute(
                """
                INSERT INTO auction_transactions(
                    session_id, franchise_name, player_id, tx_type, amount, balance_after, note, created_at
                )
                VALUES (?, ?, ?, 'PURCHASE', ?, ?, ?, ?)
                """,
                (
                    session_id, bidder, pid, price, new_balance,
                    f"Signed {player['name']}{' (RTM)' if via_rtm else ''}", now,
                ),
            )
            if pid in unsold_list:
                unsold_list.remove(pid)
            resolution = {
                "status": "SOLD",
                "player_id": pid,
                "player_name": player["name"],
                "country": player["country"],
                "flag": player["flag"],
                "role": player["role"],
                "franchise_name": bidder,
                "franchise_short": fr["short"],
                "franchise_color": fr["primary_color"],
                "franchise_logo": fr["logo_url"],
                "price": price,
                "price_formatted": format_money(price, cfg),
                "via_rtm": via_rtm,
                "timestamp": now,
            }
        else:
            if not existing:
                conn.execute(
                    """
                    INSERT INTO auction_purchases(
                        session_id, player_id, franchise_name, status, price, is_overseas, round_no, via_rtm, purchased_at
                    )
                    VALUES (?, ?, '', 'UNSOLD', 0, ?, ?, 0, ?)
                    """,
                    (session_id, pid, is_ov, sess["round_no"], now),
                )
            if pid not in unsold_list:
                unsold_list.append(pid)
            resolution = {
                "status": "UNSOLD",
                "player_id": pid,
                "player_name": player["name"],
                "country": player["country"],
                "flag": player["flag"],
                "role": player["role"],
                "franchise_name": "",
                "price": 0,
                "price_formatted": "UNSOLD",
                "via_rtm": False,
                "timestamp": now,
            }

        conn.execute(
            """
            UPDATE auction_sessions
            SET status = 'lot_resolved', unsold_order_json = ?, rtm_offer_json = '',
                last_resolution_json = ?, deadline_ts = 0
            WHERE id = ?
            """,
            (json.dumps(unsold_list), json.dumps(resolution), session_id),
        )
        return resolution

    def next_lot(self, session_id: str) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                cfg = self._load_cfg(sess)
                lot_ids: list[int] = json.loads(sess["lot_order_json"] or "[]")
                next_idx = int(sess["current_lot_idx"]) + 1

                if next_idx >= len(lot_ids):
                    conn.execute(
                        """
                        UPDATE auction_sessions
                        SET status = 'completed', current_player_id = NULL, current_bid = 0,
                            current_bidder = '', deadline_ts = 0
                        WHERE id = ?
                        """,
                        (session_id,),
                    )
                else:
                    next_pid = lot_ids[next_idx]
                    p_row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (next_pid,)).fetchone()
                    p = _format_player_row(p_row, cfg)
                    timer_s = int(cfg["accelerated_timer_seconds"] if sess["accelerated"] else cfg["timer_seconds"])
                    conn.execute(
                        """
                        UPDATE auction_sessions
                        SET status = 'live', current_lot_idx = ?, current_player_id = ?,
                            current_bid = ?, current_bidder = '', current_set = ?,
                            paused = 0, timer_seconds = ?, deadline_ts = ?,
                            rtm_offer_json = '', last_resolution_json = ''
                        WHERE id = ?
                        """,
                        (
                            next_idx, next_pid, p["base_price"], p["category"],
                            timer_s, time.time() + timer_s, session_id,
                        ),
                    )
                ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def start_unsold_round(self, session_id: str) -> dict[str, Any]:
        """Queue all UNSOLD players into an accelerated Round 2."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                unsold_ids: list[int] = json.loads(sess["unsold_order_json"] or "[]")
                if not unsold_ids:
                    raise ValueError("There are no unsold players to re-auction.")
                cfg = self._load_cfg(sess)
                first_pid = unsold_ids[0]
                p_row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (first_pid,)).fetchone()
                p = _format_player_row(p_row, cfg)
                timer_s = int(cfg["accelerated_timer_seconds"])
                conn.execute(
                    """
                    UPDATE auction_sessions
                    SET status = 'live', round_no = round_no + 1, accelerated = 1,
                        lot_order_json = ?, unsold_order_json = '[]', current_lot_idx = 0,
                        current_player_id = ?, current_bid = ?, current_bidder = '',
                        current_set = ?, paused = 0, timer_seconds = ?, deadline_ts = ?,
                        last_resolution_json = ''
                    WHERE id = ?
                    """,
                    (
                        json.dumps(unsold_ids), first_pid, p["base_price"],
                        p["category"], timer_s, time.time() + timer_s, session_id,
                    ),
                )
                ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def complete_session(self, session_id: str) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                conn.execute(
                    "UPDATE auction_sessions SET status = 'completed', deadline_ts = 0, paused = 0 WHERE id = ?",
                    (session_id,),
                )
                ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_report(session_id)

    def delete_session(self, session_id: str) -> bool:
        with self._conn(immediate=True) as conn:
            cur = conn.execute("DELETE FROM auction_sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def get_session_state(self, session_id: str) -> dict[str, Any]:
        # Check if live timer has expired cleanly before returning authoritative state
        with self._conn() as conn:
            sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
            if not sess:
                raise ValueError("Auction session not found.")
            cfg = self._load_cfg(sess)
            lot_ids: list[int] = json.loads(sess["lot_order_json"] or "[]")
            unsold_ids: list[int] = json.loads(sess["unsold_order_json"] or "[]")

            current_player = None
            bid_history: list[dict[str, Any]] = []
            next_bid = 0.0
            if sess["current_player_id"]:
                p_row = conn.execute(
                    "SELECT * FROM auction_players WHERE id = ?", (sess["current_player_id"],)
                ).fetchone()
                if p_row:
                    current_player = _format_player_row(p_row, cfg)
                    next_bid = self._next_required_bid(sess, current_player["base_price"], cfg)
                    bid_rows = conn.execute(
                        """
                        SELECT b.franchise_name, f.short, f.primary_color, f.logo_url,
                               b.amount, b.is_ai, b.created_at
                        FROM auction_bids b
                        LEFT JOIN auction_franchises f
                            ON f.session_id = b.session_id AND f.name = b.franchise_name
                        WHERE b.session_id = ? AND b.player_id = ?
                        ORDER BY b.id DESC
                        LIMIT 20
                        """,
                        (session_id, sess["current_player_id"]),
                    ).fetchall()
                    for br in bid_rows:
                        bd = dict(br)
                        bd["amount_formatted"] = format_money(bd["amount"], cfg)
                        bid_history.append(bd)

            fr_rows = conn.execute(
                "SELECT * FROM auction_franchises WHERE session_id = ? ORDER BY id ASC", (session_id,)
            ).fetchall()
            franchises: list[dict[str, Any]] = []
            for fr in fr_rows:
                fd = dict(fr)
                fd.pop("seat_token", None)
                squad_rows = conn.execute(
                    """
                    SELECT p.id, p.name, p.country, p.flag, p.role, p.rating,
                           p.batting_rating, p.bowling_rating, p.bat_style, p.bowl_style,
                           ap.status, ap.price, ap.is_overseas, ap.via_rtm
                    FROM auction_purchases ap
                    JOIN auction_players p ON p.id = ap.player_id
                    WHERE ap.session_id = ? AND ap.franchise_name = ? AND ap.status IN ('SOLD', 'RETAINED')
                    ORDER BY ap.price DESC
                    """,
                    (session_id, fd["name"]),
                ).fetchall()
                squad = []
                for sr in squad_rows:
                    sd = dict(sr)
                    sd["price_formatted"] = format_money(sd["price"], cfg)
                    squad.append(sd)
                fd["squad"] = squad
                fd["squad_count"] = len(squad)
                fd["retained_count"] = sum(1 for sp in squad if sp["status"] == "RETAINED")
                fd["bought_count"] = sum(1 for sp in squad if sp["status"] == "SOLD")
                fd["auction_bid_target"] = int(cfg.get("auction_bid_target", max(0, fd["max_squad"] - fd["retained_count"])))
                fd["purse_total_formatted"] = format_money(fd["purse_total"], cfg)
                fd["purse_remaining_formatted"] = format_money(fd["purse_remaining"], cfg)
                fd["total_spent_formatted"] = format_money(fd["total_spent"], cfg)
                fd["seat_online"] = bool(fd["is_human"] and (time.time() - float(fd["last_seen_ts"] or 0)) < 180.0)
                franchises.append(fd)

            top_rows = conn.execute(
                """
                SELECT p.name, p.country, p.flag, p.role, ap.franchise_name,
                       f.short AS franchise_short, f.primary_color AS franchise_color,
                       f.logo_url AS franchise_logo, ap.status, ap.price
                FROM auction_purchases ap
                JOIN auction_players p ON p.id = ap.player_id
                LEFT JOIN auction_franchises f
                    ON f.session_id = ap.session_id AND f.name = ap.franchise_name
                WHERE ap.session_id = ? AND ap.status IN ('SOLD', 'RETAINED')
                ORDER BY ap.price DESC
                LIMIT 10
                """,
                (session_id,),
            ).fetchall()
            top_sales = []
            for tr in top_rows:
                td = dict(tr)
                td["price_formatted"] = format_money(td["price"], cfg)
                top_sales.append(td)

            counts_row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN status = 'SOLD' THEN 1 ELSE 0 END), 0) AS sold,
                    COALESCE(SUM(CASE WHEN status = 'RETAINED' THEN 1 ELSE 0 END), 0) AS retained,
                    COALESCE(SUM(CASE WHEN status = 'UNSOLD' THEN 1 ELSE 0 END), 0) AS unsold
                FROM auction_purchases
                WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()

        remaining_s = 0.0
        if sess["status"] == "live" and not sess["paused"] and float(sess["deadline_ts"]) > 0:
            remaining_s = max(0.0, float(sess["deadline_ts"]) - time.time())
        elif sess["paused"]:
            remaining_s = float(sess["timer_seconds"])

        inc = next_bid_increment(float(sess["current_bid"]), cfg)
        last_res = json.loads(sess["last_resolution_json"]) if sess["last_resolution_json"] else None
        rtm_offer = json.loads(sess["rtm_offer_json"]) if sess["rtm_offer_json"] else None
        cat_info = CATEGORY_BY_ID.get(sess["current_set"], {"label": "General", "short": "GEN", "color": "#f59e0b"})

        return {
            "session": {
                "id": sess["id"],
                "name": sess["name"],
                "league_id": sess["league_id"],
                "mode": sess["mode"],
                "status": sess["status"],
                "room_code": sess["room_code"],
                "human_franchise": sess["human_franchise"],
                "round_no": sess["round_no"],
                "accelerated": bool(sess["accelerated"]),
                "paused": bool(sess["paused"]),
                "current_lot_idx": sess["current_lot_idx"],
                "total_lots": len(lot_ids),
                "remaining_lots": max(0, len(lot_ids) - int(sess["current_lot_idx"])),
                "unsold_queue_count": len(unsold_ids),
                "current_bid": sess["current_bid"],
                "current_bid_formatted": format_money(sess["current_bid"], cfg),
                "current_bidder": sess["current_bidder"],
                "next_bid": next_bid,
                "next_bid_formatted": format_money(next_bid, cfg),
                "bid_increment": inc,
                "current_set": sess["current_set"],
                "current_set_label": cat_info["label"],
                "timer_seconds": sess["timer_seconds"],
                "timer_remaining": round(remaining_s, 1),
                "version": sess["version"],
                "counts": {
                    "sold": int(counts_row["sold"]),
                    "retained": int(counts_row["retained"]),
                    "unsold": int(counts_row["unsold"]),
                },
            },
            "league": cfg,
            "current_player": current_player,
            "bid_history": bid_history,
            "franchises": franchises,
            "top_sales": top_sales,
            "last_resolution": last_res,
            "rtm_offer": rtm_offer,
        }

    def get_report(self, session_id: str) -> dict[str, Any]:
        state = self.get_session_state(session_id)
        cfg = state["league"]
        with self._conn() as conn:
            purchases = conn.execute(
                """
                SELECT ap.*, p.name, p.country, p.flag, p.role, p.rating, p.category,
                       f.short AS franchise_short, f.primary_color AS franchise_color
                FROM auction_purchases ap
                JOIN auction_players p ON p.id = ap.player_id
                LEFT JOIN auction_franchises f
                    ON f.session_id = ap.session_id AND f.name = ap.franchise_name
                WHERE ap.session_id = ?
                ORDER BY ap.price DESC
                """,
                (session_id,),
            ).fetchall()
            txs = conn.execute(
                """
                SELECT * FROM auction_transactions
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT 100
                """,
                (session_id,),
            ).fetchall()

        sold, retained, unsold = [], [], []
        for r in purchases:
            d = dict(r)
            d["price_formatted"] = format_money(d["price"], cfg) if d["price"] else "—"
            if d["status"] == "SOLD":
                sold.append(d)
            elif d["status"] == "RETAINED":
                retained.append(d)
            else:
                unsold.append(d)

        signed_all = sorted(sold + retained, key=lambda x: x["price"], reverse=True)
        dom_signed = [x for x in signed_all if not x["is_overseas"]]
        ov_signed = [x for x in signed_all if x["is_overseas"]]
        total_spend = sum(float(x["price"]) for x in signed_all)

        tx_list = []
        for t in txs:
            td = dict(t)
            td["amount_formatted"] = format_money(td["amount"], cfg)
            td["balance_after_formatted"] = format_money(td["balance_after"], cfg)
            tx_list.append(td)

        return {
            **state,
            "report": {
                "sold_players": sold,
                "retained_players": retained,
                "unsold_players": unsold,
                "most_expensive_overall": signed_all[0] if signed_all else None,
                "most_expensive_domestic": dom_signed[0] if dom_signed else None,
                "most_expensive_overseas": ov_signed[0] if ov_signed else None,
                "total_spending": total_spend,
                "total_spending_formatted": format_money(total_spend, cfg),
                "transactions": tx_list,
            },
        }

    def update_playing_xi_roles(
        self,
        session_id: str,
        franchise_name: str,
        *,
        captain_player_id: int | None = None,
        vice_captain_player_id: int | None = None,
        wicketkeeper_player_id: int | None = None,
    ) -> dict[str, Any]:
        with self._conn(immediate=True) as conn:
            fr = conn.execute(
                "SELECT id FROM auction_franchises WHERE session_id = ? AND name = ?",
                (session_id, franchise_name),
            ).fetchone()
            if not fr:
                raise ValueError("Franchise not found.")
            for col, pid in (
                ("captain_player_id", captain_player_id),
                ("vice_captain_player_id", vice_captain_player_id),
                ("wicketkeeper_player_id", wicketkeeper_player_id),
            ):
                if pid is not None:
                    owned = conn.execute(
                        """
                        SELECT 1 FROM auction_purchases
                        WHERE session_id = ? AND franchise_name = ? AND player_id = ? AND status IN ('SOLD', 'RETAINED')
                        """,
                        (session_id, franchise_name, int(pid)),
                    ).fetchone()
                    if not owned:
                        raise ValueError("Selected player is not in this franchise's squad.")
                    conn.execute(
                        f"UPDATE auction_franchises SET {col} = ? WHERE id = ?",
                        (int(pid), fr["id"]),
                    )
            ver = self._bump_version(conn, session_id)
        self._hub.publish(session_id, ver)
        return self.get_session_state(session_id)

    def sync_npl_squad_to_game(self, session_id: str, franchise_name: str = "") -> dict[str, Any]:
        """Transfer purchased NPL auction players & purses into the live REAL CRICKET 2026 match DB."""
        state = self.get_session_state(session_id)
        if state["league"]["id"] != "npl":
            raise ValueError("Only Nepal Premier League (NPL) auctions can sync directly into NPL match squads.")

        targets = [
            f for f in state["franchises"]
            if (not franchise_name or f["name"] == franchise_name) and f["name"] in TEAM_NAMES and len(f["squad"]) > 0
        ]
        if not targets:
            raise ValueError("No NPL squads with purchased players found to sync.")

        synced = []
        with self._conn(immediate=True) as conn:
            for fr in targets:
                tname = fr["name"]
                # Keep franchise roster at playable 11 players by topping up from existing players if needed
                existing_rows = conn.execute(
                    "SELECT * FROM players WHERE team = ? ORDER BY order_idx ASC", (tname,)
                ).fetchall()
                bought_names = {p["name"] for p in fr["squad"]}
                cap_id = fr.get("captain_player_id")

                conn.execute("DELETE FROM players WHERE team = ?", (tname,))
                order_idx = 1
                new_captain = ""
                for p in fr["squad"][:11]:
                    is_cap = 1 if (cap_id and p["id"] == cap_id) else 0
                    if is_cap:
                        new_captain = p["name"]
                    conn.execute(
                        """
                        INSERT INTO players(
                            team, name, role, rating, batting_rating, bowling_rating,
                            bat_style, bowl_style, auction_value, is_marquee, order_idx,
                            jersey_no, is_captain, is_overseas, skin_tone
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 7, ?, ?, '#d49c73')
                        """,
                        (
                            tname, p["name"], p["role"], int(p["rating"]),
                            int(p["batting_rating"]), int(p["bowling_rating"]),
                            p["bat_style"], p["bowl_style"], int(round(p["price"])),
                            order_idx, is_cap, 1 if p["is_overseas"] else 0,
                        ),
                    )
                    order_idx += 1

                # Fill up to 11 from previous squad if fewer than 11 bought so matches always stay playable
                for old in existing_rows:
                    if order_idx > 11:
                        break
                    if old["name"] in bought_names:
                        continue
                    conn.execute(
                        """
                        INSERT INTO players(
                            team, name, role, rating, batting_rating, bowling_rating,
                            bat_style, bowl_style, auction_value, is_marquee, order_idx,
                            jersey_no, is_captain, is_overseas, skin_tone
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            tname, old["name"], old["role"], old["rating"],
                            old["batting_rating"], old["bowling_rating"],
                            old["bat_style"], old["bowl_style"], old["auction_value"],
                            old["is_marquee"], order_idx, old["jersey_no"],
                            0 if new_captain else old["is_captain"],
                            old["is_overseas"], old["skin_tone"],
                        ),
                    )
                    if not new_captain and old["is_captain"]:
                        new_captain = old["name"]
                    order_idx += 1

                if not new_captain and fr["squad"]:
                    new_captain = fr["squad"][0]["name"]
                    conn.execute("UPDATE players SET is_captain = 1 WHERE team = ? AND name = ?", (tname, new_captain))
                conn.execute(
                    "UPDATE teams SET purse = ?, captain = ? WHERE name = ?",
                    (max(0, int(round(fr["purse_remaining"]))), new_captain, tname),
                )
                synced.append({"team": tname, "players_synced": min(11, len(fr["squad"])), "captain": new_captain})

        return {"synced": synced, "count": len(synced)}

    def buy_player_direct(
        self,
        session_id: str,
        franchise_name: str,
        player_id: int,
        price: float | None = None,
    ) -> dict[str, Any]:
        """Directly buy any available (not yet sold/retained) player into a franchise squad."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                cfg = self._load_cfg(sess)
                fr = conn.execute(
                    "SELECT * FROM auction_franchises WHERE session_id = ? AND name = ?",
                    (session_id, franchise_name),
                ).fetchone()
                if not fr:
                    raise ValueError(f"Unknown franchise: {franchise_name}")

                p_row = conn.execute("SELECT * FROM auction_players WHERE id = ?", (int(player_id),)).fetchone()
                if not p_row:
                    raise ValueError("Player not found in auction database.")
                player = _format_player_row(p_row, cfg)

                already = conn.execute(
                    "SELECT status, franchise_name FROM auction_purchases WHERE session_id = ? AND player_id = ? AND status IN ('SOLD', 'RETAINED')",
                    (session_id, player["id"]),
                ).fetchone()
                if already:
                    raise ValueError(f"{player['name']} is already {already['status']} to {already['franchise_name']}.")

                buy_price = _round_money(float(player["base_price"]) if price is None else float(price), cfg)
                if buy_price < float(player["base_price"]):
                    raise ValueError(f"Minimum price for {player['name']} is {format_money(player['base_price'], cfg)}.")

                ok, reason = self._validate_bid_eligibility(
                    conn, session_id, fr, bool(player["is_overseas"]), buy_price, cfg
                )
                if not ok:
                    raise ValueError(reason)

                now = _utc_now()
                new_bal = _round_money(float(fr["purse_remaining"]) - buy_price, cfg)
                is_ov = 1 if player["is_overseas"] else 0
                conn.execute(
                    """
                    INSERT INTO auction_purchases(
                        session_id, player_id, franchise_name, status, price, is_overseas, round_no, via_rtm, purchased_at
                    )
                    VALUES (?, ?, ?, 'SOLD', ?, ?, ?, 0, ?)
                    ON CONFLICT(session_id, player_id) DO UPDATE SET
                        franchise_name = excluded.franchise_name,
                        status = 'SOLD',
                        price = excluded.price,
                        is_overseas = excluded.is_overseas,
                        purchased_at = excluded.purchased_at
                    """,
                    (session_id, player["id"], franchise_name, buy_price, is_ov, sess["round_no"], now),
                )
                conn.execute(
                    """
                    UPDATE auction_franchises
                    SET purse_remaining = ?, total_spent = total_spent + ?,
                        overseas_count = overseas_count + ?, domestic_count = domestic_count + ?
                    WHERE session_id = ? AND name = ?
                    """,
                    (new_bal, buy_price, is_ov, 1 - is_ov, session_id, franchise_name),
                )
                conn.execute(
                    """
                    INSERT INTO auction_transactions(
                        session_id, franchise_name, player_id, tx_type, amount, balance_after, note, created_at
                    )
                    VALUES (?, ?, ?, 'PURCHASE', ?, ?, ?, ?)
                    """,
                    (session_id, franchise_name, player["id"], buy_price, new_bal, f"Direct Buy: {player['name']}", now),
                )
                conn.execute(
                    """
                    INSERT INTO auction_bids(session_id, player_id, franchise_name, amount, is_ai, round_no, created_at)
                    VALUES (?, ?, ?, ?, 0, ?, ?)
                    """,
                    (session_id, player["id"], franchise_name, buy_price, sess["round_no"], now),
                )

                # Remove purchased player from unsold queue; if currently on block, advance lot cleanly
                unsold_ids: list[int] = json.loads(sess["unsold_order_json"] or "[]")
                if player["id"] in unsold_ids:
                    unsold_ids.remove(player["id"])
                conn.execute(
                    "UPDATE auction_sessions SET unsold_order_json = ? WHERE id = ?",
                    (json.dumps(unsold_ids), session_id),
                )
                ver = self._bump_version(conn, session_id)

        self._hub.publish(session_id, ver)
        state = self.get_session_state(session_id)
        if state["session"]["current_player_id"] == player["id"] if "current_player_id" in state["session"] else (
            state["current_player"] and state["current_player"]["id"] == player["id"]
        ):
            state = self.next_lot(session_id)
        return state

    def auto_buy_needed_players(
        self,
        session_id: str,
        franchise_name: str = "",
        target_squad_size: int | None = None,
    ) -> dict[str, Any]:
        """Smartly buy all necessary missing players (WK, Batters, All-rounders, Pacers, Spinners)
        to complete a balanced squad within budget and overseas rules.
        """
        with self._lock:
            with self._conn(immediate=True) as conn:
                sess = conn.execute("SELECT * FROM auction_sessions WHERE id = ?", (session_id,)).fetchone()
                if not sess:
                    raise ValueError("Auction session not found.")
                cfg = self._load_cfg(sess)
                target_fr = franchise_name or sess["human_franchise"]
                if not target_fr:
                    first = conn.execute(
                        "SELECT name FROM auction_franchises WHERE session_id = ? ORDER BY id ASC LIMIT 1",
                        (session_id,),
                    ).fetchone()
                    target_fr = first["name"] if first else ""
                fr = conn.execute(
                    "SELECT * FROM auction_franchises WHERE session_id = ? AND name = ?",
                    (session_id, target_fr),
                ).fetchone()
                if not fr:
                    raise ValueError(f"Unknown franchise: {target_fr}")

                goal_size = int(target_squad_size or fr["min_squad"])
                goal_size = max(int(fr["min_squad"]), min(int(fr["max_squad"]), goal_size))

                # Current squad composition
                owned_rows = conn.execute(
                    """
                    SELECT p.id, p.role, ap.is_overseas
                    FROM auction_purchases ap
                    JOIN auction_players p ON p.id = ap.player_id
                    WHERE ap.session_id = ? AND ap.franchise_name = ? AND ap.status IN ('SOLD', 'RETAINED')
                    """,
                    (session_id, target_fr),
                ).fetchall()
                bought_ids = {
                    r["player_id"]
                    for r in conn.execute(
                        "SELECT player_id FROM auction_purchases WHERE session_id = ? AND status IN ('SOLD', 'RETAINED')",
                        (session_id,),
                    ).fetchall()
                }

                role_counts = {
                    "Wicketkeeper": 0,
                    "Batter": 0,
                    "All-rounder": 0,
                    "Fast Bowler": 0,
                    "Spin Bowler": 0,
                }
                total_owned = len(owned_rows)
                ov_owned = sum(1 for r in owned_rows if r["is_overseas"])
                for r in owned_rows:
                    if r["role"] in role_counts:
                        role_counts[r["role"]] += 1

                # Target balanced cricket squad composition
                role_targets = {
                    "Wicketkeeper": 1,
                    "Batter": 3,
                    "All-rounder": 3,
                    "Fast Bowler": 2,
                    "Spin Bowler": 2,
                }

                # Eligible available players not yet sold/retained
                pool_rows = conn.execute("SELECT * FROM auction_players ORDER BY rating DESC, base_price_l ASC").fetchall()
                available = []
                for pr in pool_rows:
                    if pr["id"] in bought_ids:
                        continue
                    pd = _format_player_row(pr, cfg)
                    if pd["eligible_leagues"] and cfg["id"] not in pd["eligible_leagues"]:
                        continue
                    available.append(pd)

                purse = float(fr["purse_remaining"])
                purchased: list[dict[str, Any]] = []
                now = _utc_now()
                min_base = _scaled_base_price(10, cfg)

                while total_owned < goal_size and available:
                    # Pick most urgently needed role first
                    unfilled = [
                        (role_targets[r] - role_counts[r], r)
                        for r in role_targets
                        if role_counts[r] < role_targets[r]
                    ]
                    unfilled.sort(reverse=True)
                    desired_roles = [r for _, r in unfilled]

                    reserve_needed = max(0, goal_size - total_owned - 1) * min_base
                    max_affordable = max(0.0, purse - reserve_needed)

                    chosen = None
                    # 1. Try best affordable player in the top needed role
                    for wanted_role in desired_roles:
                        cands = [
                            p for p in available
                            if p["role"] == wanted_role
                            and p["base_price"] <= max_affordable
                            and (not p["is_overseas"] or ov_owned < int(fr["max_overseas"]))
                        ]
                        if cands:
                            chosen = max(cands, key=lambda x: (not x["is_overseas"] if ov_owned >= int(fr["max_overseas"]) - 1 else True, x["rating"]))
                            break
                    # 2. Fallback: best overall affordable player obeying overseas cap
                    if chosen is None:
                        cands = [
                            p for p in available
                            if p["base_price"] <= max_affordable
                            and (not p["is_overseas"] or ov_owned < int(fr["max_overseas"]))
                        ]
                        if not cands:
                            # Last resort: cheapest eligible player within raw remaining purse
                            cands = [
                                p for p in available
                                if p["base_price"] <= purse
                                and (not p["is_overseas"] or ov_owned < int(fr["max_overseas"]))
                            ]
                            if not cands:
                                break
                            chosen = min(cands, key=lambda x: x["base_price"])
                        else:
                            chosen = max(cands, key=lambda x: x["rating"])

                    price = _round_money(float(chosen["base_price"]), cfg)
                    is_ov = 1 if chosen["is_overseas"] else 0
                    purse = _round_money(purse - price, cfg)
                    total_owned += 1
                    ov_owned += is_ov
                    if chosen["role"] in role_counts:
                        role_counts[chosen["role"]] += 1
                    available.remove(chosen)

                    conn.execute(
                        """
                        INSERT INTO auction_purchases(
                            session_id, player_id, franchise_name, status, price, is_overseas, round_no, via_rtm, purchased_at
                        )
                        VALUES (?, ?, ?, 'SOLD', ?, ?, ?, 0, ?)
                        ON CONFLICT(session_id, player_id) DO UPDATE SET
                            franchise_name = excluded.franchise_name,
                            status = 'SOLD',
                            price = excluded.price,
                            is_overseas = excluded.is_overseas,
                            purchased_at = excluded.purchased_at
                        """,
                        (session_id, chosen["id"], target_fr, price, is_ov, sess["round_no"], now),
                    )
                    conn.execute(
                        """
                        UPDATE auction_franchises
                        SET purse_remaining = ?, total_spent = total_spent + ?,
                            overseas_count = overseas_count + ?, domestic_count = domestic_count + ?
                        WHERE session_id = ? AND name = ?
                        """,
                        (purse, price, is_ov, 1 - is_ov, session_id, target_fr),
                    )
                    conn.execute(
                        """
                        INSERT INTO auction_transactions(
                            session_id, franchise_name, player_id, tx_type, amount, balance_after, note, created_at
                        )
                        VALUES (?, ?, ?, 'PURCHASE', ?, ?, ?, ?)
                        """,
                        (session_id, target_fr, chosen["id"], price, purse, f"Auto-Buy Needed: {chosen['name']}", now),
                    )
                    purchased.append({
                        "id": chosen["id"],
                        "name": chosen["name"],
                        "role": chosen["role"],
                        "country": chosen["country"],
                        "flag": chosen["flag"],
                        "price": price,
                        "price_formatted": format_money(price, cfg),
                        "is_overseas": bool(is_ov),
                    })

                ver = self._bump_version(conn, session_id)

        self._hub.publish(session_id, ver)
        state = self.get_session_state(session_id)
        return {
            "franchise": target_fr,
            "purchased": purchased,
            "purchased_count": len(purchased),
            "remaining_purse": purse,
            "remaining_purse_formatted": format_money(purse, cfg),
            "state": state,
        }

    def wait_for_update(self, session_id: str, last_version: int, timeout: float = 15.0) -> int:
        return self._hub.wait_for_update(session_id, last_version, timeout=timeout)
