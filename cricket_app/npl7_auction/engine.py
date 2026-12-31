"""Transactional SQLite Engine for the 7-Team NPL 2026 Live Player Auction System."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import DB_FILE
from .config import (
    DEFAULT_MAX_OVERSEAS,
    DEFAULT_MIN_NEPALESE,
    DEFAULT_STARTING_PURSE_LAKHS,
    MAX_BID_CAP_LAKHS,
    MAX_RETAINED_PER_TEAM,
    MAX_SOLD_PER_TEAM,
    MAX_SQUAD_PER_TEAM,
    TEAM_COUNT,
    TOTAL_RETAINED_SLOTS,
    TOTAL_SOLD_SLOTS,
    TOTAL_SQUAD_SLOTS,
    calc_bid_increment,
)
from .schema import init_npl7_schema


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Npl7AuctionEngine:
    """Enforces 7 teams, strictly 6 retained/team (42), strictly 15 sold/team (105), 21 total/team (147)."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DB_FILE
        init_npl7_schema(self.db_path)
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

    def _get_setting(self, conn: sqlite3.Connection, key: str, default: str = "") -> str:
        row = conn.execute("SELECT value FROM npl7_settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default

    def _set_setting(self, conn: sqlite3.Connection, key: str, value: Any) -> None:
        conn.execute(
            "INSERT INTO npl7_settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )

    def _recalc_team(self, conn: sqlite3.Connection, team_id: int) -> None:
        t = conn.execute("SELECT starting_purse FROM npl7_teams WHERE id = ?", (team_id,)).fetchone()
        ret_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt, COALESCE(SUM(r.retention_price), 0) AS spent,
                   COALESCE(SUM(CASE WHEN p.is_overseas = 1 THEN 1 ELSE 0 END), 0) AS ov,
                   COALESCE(SUM(CASE WHEN p.is_overseas = 0 THEN 1 ELSE 0 END), 0) AS dom
            FROM npl7_retained_players r
            JOIN npl7_players p ON p.id = r.player_id
            WHERE r.team_id = ?
            """,
            (team_id,),
        ).fetchone()
        sold_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt, COALESCE(SUM(s.sold_price), 0) AS spent,
                   COALESCE(SUM(CASE WHEN p.is_overseas = 1 THEN 1 ELSE 0 END), 0) AS ov,
                   COALESCE(SUM(CASE WHEN p.is_overseas = 0 THEN 1 ELSE 0 END), 0) AS dom
            FROM npl7_sold_players s
            JOIN npl7_players p ON p.id = s.player_id
            WHERE s.team_id = ?
            """,
            (team_id,),
        ).fetchone()
        ret_spent = int(ret_row["spent"])
        auc_spent = int(sold_row["spent"])
        rem = int(t["starting_purse"]) - ret_spent - auc_spent
        if rem < 0:
            raise ValueError("Purse balance cannot be negative.")
        conn.execute(
            """
            UPDATE npl7_teams
            SET retention_spent = ?, auction_spent = ?, remaining_purse = ?,
                retained_count = ?, sold_count = ?,
                overseas_count = ?, domestic_count = ?
            WHERE id = ?
            """,
            (
                ret_spent, auc_spent, rem,
                int(ret_row["cnt"]), int(sold_row["cnt"]),
                int(ret_row["ov"]) + int(sold_row["ov"]),
                int(ret_row["dom"]) + int(sold_row["dom"]),
                team_id,
            ),
        )

        # Keep npl7_squad_records strictly ordered per team (retained 1..6, sold 7..21)
        conn.execute("DELETE FROM npl7_squad_records WHERE team_id = ?", (team_id,))
        now = _now()
        pno = 1
        for r in conn.execute(
            "SELECT player_id, retention_price FROM npl7_retained_players WHERE team_id = ? ORDER BY slot_no ASC",
            (team_id,),
        ).fetchall():
            conn.execute(
                "INSERT INTO npl7_squad_records(team_id, player_id, player_no, status, price, recorded_at) VALUES (?, ?, ?, 'Retained', ?, ?)",
                (team_id, r["player_id"], pno, r["retention_price"], now),
            )
            pno += 1
        for s in conn.execute(
            "SELECT player_id, sold_price FROM npl7_sold_players WHERE team_id = ? ORDER BY id ASC",
            (team_id,),
        ).fetchall():
            conn.execute(
                "INSERT INTO npl7_squad_records(team_id, player_id, player_no, status, price, recorded_at) VALUES (?, ?, ?, 'SOLD', ?, ?)",
                (team_id, s["player_id"], pno, s["sold_price"], now),
            )
            pno += 1

    # === 1. SETTINGS ===
    def update_settings(
        self,
        *,
        starting_purse: int | None = None,
        max_overseas: int | None = None,
        min_nepalese: int | None = None,
        timer_seconds: int | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                if starting_purse is not None:
                    val = max(200, min(10000, int(starting_purse)))
                    for t in conn.execute("SELECT id, retention_spent, auction_spent FROM npl7_teams").fetchall():
                        if val < int(t["retention_spent"]) + int(t["auction_spent"]):
                            raise ValueError("New starting purse is lower than an existing team's spending.")
                    self._set_setting(conn, "starting_purse", val)
                    conn.execute("UPDATE npl7_teams SET starting_purse = ?", (val,))
                    for t in conn.execute("SELECT id FROM npl7_teams").fetchall():
                        self._recalc_team(conn, t["id"])
                if max_overseas is not None:
                    self._set_setting(conn, "max_overseas", max(0, min(10, int(max_overseas))))
                if min_nepalese is not None:
                    self._set_setting(conn, "min_nepalese", max(0, min(21, int(min_nepalese))))
                if timer_seconds is not None:
                    self._set_setting(conn, "timer_seconds", max(5, min(60, int(timer_seconds))))
        return self.get_dashboard()

    # === 2. RETENTION STAGE (EXACTLY 6 PER TEAM = 42 TOTAL) ===
    def retain_player(self, team_id: int, player_id: int, price: int) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                team = conn.execute("SELECT * FROM npl7_teams WHERE id = ?", (int(team_id),)).fetchone()
                player = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(player_id),)).fetchone()
                if not team or not player:
                    raise ValueError("Team or player not found.")
                if player["status"] != "AVAILABLE":
                    raise ValueError(f"{player['name']} is not available (status: {player['status']}).")
                if int(team["retained_count"]) >= MAX_RETAINED_PER_TEAM:
                    raise ValueError(f"{team['name']} already retained the maximum {MAX_RETAINED_PER_TEAM} players!")
                ret_price = int(price)
                if ret_price < 0:
                    raise ValueError("Retention price cannot be negative.")
                if ret_price > int(team["remaining_purse"]):
                    raise ValueError(f"Insufficient purse for {team['name']} (Remaining: {team['remaining_purse']}L).")

                max_ov = int(self._get_setting(conn, "max_overseas", str(DEFAULT_MAX_OVERSEAS)))
                if player["is_overseas"] and int(team["overseas_count"]) >= max_ov:
                    raise ValueError(f"{team['name']} has hit the overseas limit ({max_ov}).")

                used_slots = {
                    r["slot_no"]
                    for r in conn.execute("SELECT slot_no FROM npl7_retained_players WHERE team_id = ?", (team["id"],)).fetchall()
                }
                next_slot = next((s for s in range(1, 7) if s not in used_slots), None)
                if next_slot is None:
                    raise ValueError(f"{team['name']} has no retention slots left.")

                now = _now()
                conn.execute(
                    "INSERT INTO npl7_retained_players(team_id, player_id, retention_price, slot_no, retained_at) VALUES (?, ?, ?, ?, ?)",
                    (team["id"], player["id"], ret_price, next_slot, now),
                )
                conn.execute("UPDATE npl7_players SET status = 'RETAINED' WHERE id = ?", (player["id"],))
                conn.execute(
                    "UPDATE npl7_registrations SET auction_status = 'RETAINED_EXCLUDED' WHERE player_id = ?",
                    (player["id"],),
                )
                self._recalc_team(conn, team["id"])
                new_bal = conn.execute("SELECT remaining_purse FROM npl7_teams WHERE id = ?", (team["id"],)).fetchone()[0]
                conn.execute(
                    "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'RETENTION', ?, ?, ?, ?)",
                    (team["id"], player["id"], ret_price, new_bal, f"Retained {player['name']} (Slot {next_slot}/6)", now),
                )
        return self.get_dashboard()

    def unretain_player(self, player_id: int) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                ret = conn.execute("SELECT * FROM npl7_retained_players WHERE player_id = ?", (int(player_id),)).fetchone()
                if not ret:
                    raise ValueError("Player is not currently retained.")
                team_id = ret["team_id"]
                price = ret["retention_price"]
                pname = conn.execute("SELECT name FROM npl7_players WHERE id = ?", (int(player_id),)).fetchone()[0]
                conn.execute("DELETE FROM npl7_retained_players WHERE player_id = ?", (int(player_id),))
                conn.execute("UPDATE npl7_players SET status = 'AVAILABLE' WHERE id = ?", (int(player_id),))
                conn.execute("UPDATE npl7_registrations SET auction_status = 'QUEUED' WHERE player_id = ?", (int(player_id),))
                self._recalc_team(conn, team_id)
                new_bal = conn.execute("SELECT remaining_purse FROM npl7_teams WHERE id = ?", (team_id,)).fetchone()[0]
                conn.execute(
                    "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'UNRETAIN', ?, ?, ?, ?)",
                    (team_id, int(player_id), price, new_bal, f"Released retention: {pname}", _now()),
                )
        return self.get_dashboard()

    def auto_fill_demo_retentions(self) -> dict[str, Any]:
        """Fill remaining retention slots up to strictly 6 per team (6 x 7 = 42) using available domestic players."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                teams = conn.execute("SELECT * FROM npl7_teams ORDER BY id ASC").fetchall()
                pool = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM npl7_players WHERE status = 'AVAILABLE' AND is_overseas = 0 ORDER BY rating DESC, id ASC"
                    ).fetchall()
                ]
                idx = 0
                now = _now()
                for t in teams:
                    used = {
                        r["slot_no"]
                        for r in conn.execute("SELECT slot_no FROM npl7_retained_players WHERE team_id = ?", (t["id"],)).fetchall()
                    }
                    rem_purse = int(t["remaining_purse"])
                    for slot in range(1, 7):
                        if slot in used or idx >= len(pool):
                            continue
                        p = pool[idx]
                        idx += 1
                        ret_price = min(rem_purse, max(15, int(p["base_price"]) + 10))
                        rem_purse -= ret_price
                        conn.execute(
                            "INSERT INTO npl7_retained_players(team_id, player_id, retention_price, slot_no, retained_at) VALUES (?, ?, ?, ?, ?)",
                            (t["id"], p["id"], ret_price, slot, now),
                        )
                        conn.execute("UPDATE npl7_players SET status = 'RETAINED' WHERE id = ?", (p["id"],))
                        conn.execute("UPDATE npl7_registrations SET auction_status = 'RETAINED_EXCLUDED' WHERE player_id = ?", (p["id"],))
                        conn.execute(
                            "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'RETENTION', ?, ?, ?, ?)",
                            (t["id"], p["id"], ret_price, rem_purse, f"SAMPLE Auto-Retention {p['name']} ({slot}/6)", now),
                        )
                    self._recalc_team(conn, t["id"])
        return self.get_dashboard()

    # === 3. LIVE AUCTION CONTROLS ===
    def start_live_auction(self) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                self._set_setting(conn, "stage", "live")
                self._set_setting(conn, "auction_closed", "0")
                cur = self._get_setting(conn, "current_player_id", "")
                if not cur:
                    nxt = conn.execute(
                        "SELECT id, base_price FROM npl7_players WHERE status = 'AVAILABLE' ORDER BY rating DESC, id ASC LIMIT 1"
                    ).fetchone()
                    if nxt:
                        self._set_setting(conn, "current_player_id", nxt["id"])
                        self._set_setting(conn, "current_bid", nxt["base_price"])
                        self._set_setting(conn, "current_team_id", "")
        return self.get_dashboard()

    def select_player(self, player_id: int) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                p = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(player_id),)).fetchone()
                if not p:
                    raise ValueError("Player not found.")
                if p["status"] == "RETAINED":
                    raise ValueError(f"{p['name']} is RETAINED and cannot enter the auction pool.")
                if p["status"] == "SOLD":
                    raise ValueError(f"{p['name']} is already SOLD.")
                if p["status"] == "WITHDRAWN":
                    raise ValueError(f"{p['name']} is WITHDRAWN from auction.")
                if p["status"] == "UNSOLD":
                    # Re-introduce unsold player
                    conn.execute("DELETE FROM npl7_unsold_players WHERE player_id = ?", (p["id"],))
                    conn.execute("UPDATE npl7_players SET status = 'AVAILABLE' WHERE id = ?", (p["id"],))
                self._set_setting(conn, "stage", "live")
                self._set_setting(conn, "current_player_id", p["id"])
                self._set_setting(conn, "current_bid", p["base_price"])
                self._set_setting(conn, "current_team_id", "")
        return self.get_dashboard()

    def place_bid(self, team_id: int, amount: int | None = None) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                if self._get_setting(conn, "auction_closed", "0") == "1":
                    raise ValueError("Auction is closed.")
                cur_pid = self._get_setting(conn, "current_player_id", "")
                if not cur_pid:
                    raise ValueError("No player is currently on the auction block.")
                player = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(cur_pid),)).fetchone()
                team = conn.execute("SELECT * FROM npl7_teams WHERE id = ?", (int(team_id),)).fetchone()
                if not player or not team:
                    raise ValueError("Invalid team or active player.")
                if player["status"] != "AVAILABLE":
                    raise ValueError(f"{player['name']} is unavailable (status: {player['status']}).")
                if int(team["sold_count"]) >= MAX_SOLD_PER_TEAM:
                    raise ValueError(f"{team['name']} has reached the 15-player SOLD limit (15x7=105)!")
                if int(team["retained_count"]) + int(team["sold_count"]) >= MAX_SQUAD_PER_TEAM:
                    raise ValueError(f"{team['name']} has reached the maximum squad size ({MAX_SQUAD_PER_TEAM}).")

                max_ov = int(self._get_setting(conn, "max_overseas", str(DEFAULT_MAX_OVERSEAS)))
                if player["is_overseas"] and int(team["overseas_count"]) >= max_ov:
                    raise ValueError(f"{team['name']} has reached the overseas player limit ({max_ov}).")

                cur_tid = self._get_setting(conn, "current_team_id", "")
                if cur_tid and int(cur_tid) == int(team["id"]):
                    raise ValueError(f"{team['name']} already holds the highest bid.")

                serial_mode = self._get_setting(conn, "serial_mode", "0") == "1"
                max_bid_cap = int(self._get_setting(conn, "max_bid_cap", str(MAX_BID_CAP_LAKHS)))
                cur_bid = int(self._get_setting(conn, "current_bid", str(player["base_price"])))

                if serial_mode:
                    # Serial untimed mode: no base-price floor restriction, capped strictly at 204L
                    if not cur_tid:
                        min_next = 1
                    else:
                        min_next = cur_bid + 1
                    bid_val = (1 if not cur_tid else cur_bid + calc_bid_increment(cur_bid)) if amount is None else int(amount)
                    bid_val = min(bid_val, max_bid_cap) if amount is None else bid_val
                    if bid_val < 1:
                        raise ValueError("Bid amount must be at least NPR 1L.")
                    if bid_val > max_bid_cap:
                        raise ValueError(f"Maximum allowed bid is NPR {max_bid_cap}L!")
                    if cur_tid and bid_val <= cur_bid:
                        raise ValueError(f"New bid must be greater than current bid (NPR {cur_bid}L).")
                else:
                    min_next = int(player["base_price"]) if not cur_tid else cur_bid + calc_bid_increment(cur_bid)
                    bid_val = min_next if amount is None else int(amount)
                    if bid_val < min_next:
                        raise ValueError(f"Minimum valid bid is NPR {min_next}L.")
                if bid_val > int(team["remaining_purse"]):
                    raise ValueError(f"Insufficient purse! {team['name']} remaining: NPR {team['remaining_purse']}L.")

                conn.execute(
                    "INSERT INTO npl7_bids(player_id, team_id, amount, undone, created_at) VALUES (?, ?, ?, 0, ?)",
                    (player["id"], team["id"], bid_val, _now()),
                )
                self._set_setting(conn, "current_bid", bid_val)
                self._set_setting(conn, "current_team_id", team["id"])
        return self.get_dashboard()

    def undo_last_bid(self) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                cur_pid = self._get_setting(conn, "current_player_id", "")
                if not cur_pid:
                    raise ValueError("No active player.")
                last = conn.execute(
                    "SELECT * FROM npl7_bids WHERE player_id = ? AND undone = 0 ORDER BY id DESC LIMIT 1",
                    (int(cur_pid),),
                ).fetchone()
                if not last:
                    raise ValueError("No bid to undo for the current player.")
                conn.execute("UPDATE npl7_bids SET undone = 1 WHERE id = ?", (last["id"],))
                prev = conn.execute(
                    "SELECT * FROM npl7_bids WHERE player_id = ? AND undone = 0 ORDER BY id DESC LIMIT 1",
                    (int(cur_pid),),
                ).fetchone()
                if prev:
                    self._set_setting(conn, "current_bid", prev["amount"])
                    self._set_setting(conn, "current_team_id", prev["team_id"])
                else:
                    bp = conn.execute("SELECT base_price FROM npl7_players WHERE id = ?", (int(cur_pid),)).fetchone()[0]
                    self._set_setting(conn, "current_bid", bp)
                    self._set_setting(conn, "current_team_id", "")
        return self.get_dashboard()

    def _advance_next_player_locked(self, conn: sqlite3.Connection) -> None:
        serial_mode = self._get_setting(conn, "serial_mode", "0") == "1"
        order_sql = "ORDER BY id ASC" if serial_mode else "ORDER BY rating DESC, id ASC"
        nxt = conn.execute(
            f"SELECT id, base_price FROM npl7_players WHERE status = 'AVAILABLE' {order_sql} LIMIT 1"
        ).fetchone()
        if nxt:
            self._set_setting(conn, "current_player_id", nxt["id"])
            self._set_setting(conn, "current_bid", "0" if serial_mode else str(nxt["base_price"]))
            self._set_setting(conn, "current_team_id", "")
        else:
            self._set_setting(conn, "current_player_id", "")
            self._set_setting(conn, "current_bid", "0")
            self._set_setting(conn, "current_team_id", "")

    def set_serial_mode(self, enabled: bool = True, max_bid_cap: int = MAX_BID_CAP_LAKHS) -> dict[str, Any]:
        """Enable/disable serial player-by-player bidding (no timer, no price floor, max bid cap 204L)."""
        cap = max(1, min(1000, int(max_bid_cap)))
        with self._lock:
            with self._conn(immediate=True) as conn:
                self._set_setting(conn, "serial_mode", "1" if enabled else "0")
                self._set_setting(conn, "max_bid_cap", str(cap))
                if enabled:
                    self._set_setting(conn, "stage", "live")
                    self._set_setting(conn, "timer_seconds", "0")
                    nxt = conn.execute(
                        "SELECT id FROM npl7_players WHERE status = 'AVAILABLE' ORDER BY id ASC LIMIT 1"
                    ).fetchone()
                    if nxt:
                        self._set_setting(conn, "current_player_id", nxt["id"])
                        self._set_setting(conn, "current_bid", "0")
                        self._set_setting(conn, "current_team_id", "")
                else:
                    self._set_setting(conn, "timer_seconds", "15")
        return self.get_dashboard()

    def next_serial_player(self) -> dict[str, Any]:
        """Move serially to the next available player (wrapping around cleanly by id ASC)."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                cur_raw = self._get_setting(conn, "current_player_id", "")
                cur_id = int(cur_raw) if cur_raw else 0
                serial_mode = self._get_setting(conn, "serial_mode", "0") == "1"
                nxt = conn.execute(
                    "SELECT id, base_price FROM npl7_players WHERE status = 'AVAILABLE' AND id > ? ORDER BY id ASC LIMIT 1",
                    (cur_id,),
                ).fetchone()
                if not nxt:
                    nxt = conn.execute(
                        "SELECT id, base_price FROM npl7_players WHERE status = 'AVAILABLE' ORDER BY id ASC LIMIT 1"
                    ).fetchone()
                if not nxt:
                    raise ValueError("No more available players in the pool.")
                self._set_setting(conn, "stage", "live")
                self._set_setting(conn, "current_player_id", nxt["id"])
                self._set_setting(conn, "current_bid", "0" if serial_mode else str(nxt["base_price"]))
                self._set_setting(conn, "current_team_id", "")
        return self.get_dashboard()

    def mark_sold(self, team_id: int | None = None, price: int | None = None) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                cur_pid = self._get_setting(conn, "current_player_id", "")
                if not cur_pid:
                    raise ValueError("No player on the block.")
                player = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(cur_pid),)).fetchone()
                if not player or player["status"] != "AVAILABLE":
                    raise ValueError("Active player is not available for sale.")

                tid_str = str(team_id) if team_id else self._get_setting(conn, "current_team_id", "")
                if not tid_str:
                    raise ValueError("No bidding team selected — place a bid first or mark UNSOLD.")
                team = conn.execute("SELECT * FROM npl7_teams WHERE id = ?", (int(tid_str),)).fetchone()
                if not team:
                    raise ValueError("Bidding team not found.")
                if int(team["sold_count"]) >= MAX_SOLD_PER_TEAM:
                    raise ValueError(f"{team['name']} already purchased the max {MAX_SOLD_PER_TEAM} auction players!")

                sold_price = int(price) if price is not None else int(self._get_setting(conn, "current_bid", str(player["base_price"])))
                if sold_price > int(team["remaining_purse"]):
                    raise ValueError(f"Insufficient purse! {team['name']} remaining: NPR {team['remaining_purse']}L.")

                now = _now()
                conn.execute(
                    "INSERT INTO npl7_sold_players(team_id, player_id, sold_price, sold_at) VALUES (?, ?, ?, ?)",
                    (team["id"], player["id"], sold_price, now),
                )
                conn.execute("UPDATE npl7_players SET status = 'SOLD' WHERE id = ?", (player["id"],))
                conn.execute("UPDATE npl7_registrations SET auction_status = 'SOLD' WHERE player_id = ?", (player["id"],))
                self._recalc_team(conn, team["id"])
                new_bal = conn.execute("SELECT remaining_purse FROM npl7_teams WHERE id = ?", (team["id"],)).fetchone()[0]
                conn.execute(
                    "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'SOLD', ?, ?, ?, ?)",
                    (team["id"], player["id"], sold_price, new_bal, f"SOLD {player['name']} to {team['name']}", now),
                )
                last_event = {"status": "SOLD", "player": player["name"], "team": team["name"], "price": sold_price}
                self._advance_next_player_locked(conn)
        dash = self.get_dashboard()
        dash["last_event"] = last_event
        return dash

    def mark_unsold_or_withdrawn(self, status: str = "UNSOLD", note: str = "") -> dict[str, Any]:
        st = status.upper().strip()
        if st not in ("UNSOLD", "WITHDRAWN"):
            st = "UNSOLD"
        with self._lock:
            with self._conn(immediate=True) as conn:
                cur_pid = self._get_setting(conn, "current_player_id", "")
                if not cur_pid:
                    raise ValueError("No player on the block.")
                player = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(cur_pid),)).fetchone()
                if not player:
                    raise ValueError("Player not found.")
                conn.execute(
                    "INSERT INTO npl7_unsold_players(player_id, status, note, recorded_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(player_id) DO UPDATE SET status = excluded.status, note = excluded.note",
                    (player["id"], st, note, _now()),
                )
                conn.execute("UPDATE npl7_players SET status = ? WHERE id = ?", (st, player["id"]))
                conn.execute("UPDATE npl7_registrations SET auction_status = ? WHERE player_id = ?", (st, player["id"]))
                last_event = {"status": st, "player": player["name"], "team": "", "price": 0}
                self._advance_next_player_locked(conn)
        dash = self.get_dashboard()
        dash["last_event"] = last_event
        return dash

    def reset_player_auction(self, player_id: int) -> dict[str, Any]:
        """Reset a single SOLD/UNSOLD/WITHDRAWN player back to AVAILABLE and refund the team purse."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                p = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(player_id),)).fetchone()
                if not p:
                    raise ValueError("Player not found.")
                if p["status"] == "RETAINED":
                    raise ValueError("Use Unretain in the Retention tab for retained players.")
                sold = conn.execute("SELECT * FROM npl7_sold_players WHERE player_id = ?", (p["id"],)).fetchone()
                if sold:
                    conn.execute("DELETE FROM npl7_sold_players WHERE player_id = ?", (p["id"],))
                    self._recalc_team(conn, sold["team_id"])
                    bal = conn.execute("SELECT remaining_purse FROM npl7_teams WHERE id = ?", (sold["team_id"],)).fetchone()[0]
                    conn.execute(
                        "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'RESET_SALE', ?, ?, ?, ?)",
                        (sold["team_id"], p["id"], sold["sold_price"], bal, f"Admin reset sale of {p['name']}", _now()),
                    )
                conn.execute("DELETE FROM npl7_unsold_players WHERE player_id = ?", (p["id"],))
                conn.execute("UPDATE npl7_bids SET undone = 1 WHERE player_id = ?", (p["id"],))
                conn.execute("UPDATE npl7_players SET status = 'AVAILABLE' WHERE id = ?", (p["id"],))
                conn.execute("UPDATE npl7_registrations SET auction_status = 'QUEUED' WHERE player_id = ?", (p["id"],))
                self._set_setting(conn, "current_player_id", p["id"])
                self._set_setting(conn, "current_bid", p["base_price"])
                self._set_setting(conn, "current_team_id", "")
        return self.get_dashboard()

    def auto_fill_remaining_sold_slots(self) -> dict[str, Any]:
        """Demo helper: fill remaining auction-sold slots up to strictly 15 per team (15 x 7 = 105)."""
        with self._lock:
            with self._conn(immediate=True) as conn:
                teams = [dict(t) for t in conn.execute("SELECT * FROM npl7_teams ORDER BY id ASC").fetchall()]
                max_ov = int(self._get_setting(conn, "max_overseas", str(DEFAULT_MAX_OVERSEAS)))
                pool = [
                    dict(p)
                    for p in conn.execute(
                        "SELECT * FROM npl7_players WHERE status = 'AVAILABLE' ORDER BY rating DESC, id ASC"
                    ).fetchall()
                ]
                now = _now()
                for t in teams:
                    sold_cnt = int(t["sold_count"])
                    ov_cnt = int(t["overseas_count"])
                    purse = int(t["remaining_purse"])
                    while sold_cnt < MAX_SOLD_PER_TEAM and pool:
                        rem_slots = MAX_SOLD_PER_TEAM - sold_cnt - 1
                        max_spend = max(0, purse - rem_slots * 10)
                        chosen_idx = next(
                            (
                                i for i, p in enumerate(pool)
                                if p["base_price"] <= max_spend and (not p["is_overseas"] or ov_cnt < max_ov)
                            ),
                            None,
                        )
                        if chosen_idx is None:
                            chosen_idx = next(
                                (i for i, p in enumerate(pool) if p["base_price"] <= purse and (not p["is_overseas"] or ov_cnt < max_ov)),
                                None,
                            )
                        if chosen_idx is None:
                            break
                        p = pool.pop(chosen_idx)
                        price = int(p["base_price"])
                        purse -= price
                        sold_cnt += 1
                        ov_cnt += int(p["is_overseas"])
                        conn.execute(
                            "INSERT INTO npl7_sold_players(team_id, player_id, sold_price, sold_at) VALUES (?, ?, ?, ?)",
                            (t["id"], p["id"], price, now),
                        )
                        conn.execute("UPDATE npl7_players SET status = 'SOLD' WHERE id = ?", (p["id"],))
                        conn.execute("UPDATE npl7_registrations SET auction_status = 'SOLD' WHERE player_id = ?", (p["id"],))
                        conn.execute(
                            "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'SOLD', ?, ?, ?, ?)",
                            (t["id"], p["id"], price, purse, f"Auto-SOLD {p['name']} ({sold_cnt}/15)", now),
                        )
                    self._recalc_team(conn, t["id"])
                self._advance_next_player_locked(conn)
        return self.get_dashboard()

    def close_auction(self) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                self._set_setting(conn, "auction_closed", "1")
                self._set_setting(conn, "stage", "closed")
        return self.get_dashboard()

    def reset_full_auction(self) -> dict[str, Any]:
        with self._lock:
            with self._conn(immediate=True) as conn:
                purse = int(self._get_setting(conn, "starting_purse", str(DEFAULT_STARTING_PURSE_LAKHS)))
                conn.execute("DELETE FROM npl7_bids")
                conn.execute("DELETE FROM npl7_sold_players")
                conn.execute("DELETE FROM npl7_unsold_players")
                conn.execute("DELETE FROM npl7_retained_players")
                conn.execute("DELETE FROM npl7_squad_records")
                conn.execute("DELETE FROM npl7_transactions")
                conn.execute("UPDATE npl7_players SET status = 'AVAILABLE'")
                conn.execute("UPDATE npl7_registrations SET auction_status = 'QUEUED'")
                conn.execute(
                    """
                    UPDATE npl7_teams
                    SET starting_purse = ?, retention_spent = 0, auction_spent = 0,
                        remaining_purse = ?, retained_count = 0, sold_count = 0,
                        overseas_count = 0, domestic_count = 0
                    """,
                    (purse, purse),
                )
                self._set_setting(conn, "stage", "retention")
                self._set_setting(conn, "auction_closed", "0")
                self._set_setting(conn, "current_player_id", "")
                self._set_setting(conn, "current_bid", "0")
                self._set_setting(conn, "current_team_id", "")
        return self.get_dashboard()

    def get_s3_retentions(self) -> dict[str, Any]:
        from .s3_retentions import (
            NPL8_GAME_RETENTIONS_2026,
            NPL_S3_RETAINED_2026,
            TOTAL_NPL8_NAMED_PLAYERS,
            TOTAL_NPL8_SLOTS,
            TOTAL_S3_LISTED_PLAYERS,
        )

        return {
            "season": "NPL Season 3 (2026)",
            "total_teams": len(NPL_S3_RETAINED_2026),
            "total_listed_players": TOTAL_S3_LISTED_PLAYERS,
            "excluded_team": "Janakpur Bolts",
            "teams": NPL_S3_RETAINED_2026,
            "npl8_setup": {
                "formula": "8 teams × 6 players = 48 selected player slots",
                "total_teams": len(NPL8_GAME_RETENTIONS_2026),
                "total_slots": TOTAL_NPL8_SLOTS,
                "named_players": TOTAL_NPL8_NAMED_PLAYERS,
                "open_slots": TOTAL_NPL8_SLOTS - TOTAL_NPL8_NAMED_PLAYERS,
                "teams": NPL8_GAME_RETENTIONS_2026,
            },
        }

    def load_s3_retentions(self, default_price: int = 25) -> dict[str, Any]:
        """Seed and retain matching NPL Season 3 (2026) players into the 7-team auction tables.

        Respects each table's SQLite slot cap (6 retained slots per team in the
        custom 6-retained / 15-sold mode) and reports any extra 7th players or
        franchises not present in the active 7-team table.
        """
        from .s3_retentions import NPL_S3_RETAINED_2026, NPL_S3_TEAM_ALIASES

        applied: list[dict[str, Any]] = []
        skipped: list[dict[str, str]] = []
        with self._lock:
            with self._conn(immediate=True) as conn:
                team_map = {
                    r["name"]: dict(r)
                    for r in conn.execute("SELECT * FROM npl7_teams").fetchall()
                }
                now = _now()
                for entry in NPL_S3_RETAINED_2026:
                    raw_team = entry["team"]
                    db_team_name = NPL_S3_TEAM_ALIASES.get(raw_team, raw_team)
                    if db_team_name not in team_map:
                        skipped.append({"team": raw_team, "reason": "Not in active 7-team table"})
                        continue
                    team = team_map[db_team_name]
                    used_slots = {
                        r["slot_no"]
                        for r in conn.execute(
                            "SELECT slot_no FROM npl7_retained_players WHERE team_id = ?",
                            (team["id"],),
                        ).fetchall()
                    }
                    rem_purse = int(
                        conn.execute("SELECT remaining_purse FROM npl7_teams WHERE id = ?", (team["id"],)).fetchone()[0]
                    )
                    team_loaded = 0
                    for pname in entry["players"]:
                        existing_p = conn.execute(
                            "SELECT * FROM npl7_players WHERE name = ?", (pname,)
                        ).fetchone()
                        if not existing_p:
                            cur = conn.execute(
                                """
                                INSERT INTO npl7_players(
                                    name, country, country_code, flag, is_overseas, age, role,
                                    category, bat_style, bowl_style, base_price, rating,
                                    matches, runs, wickets, data_source, status
                                )
                                VALUES (?, 'Nepal', 'NP', '🇳🇵', 0, 24, 'All-rounder',
                                        'NPL S3 Retained', 'Right-hand', 'Right-arm medium',
                                        ?, 78, 0, 0, 0, 'NPL_S3_2026_RETENTION', 'AVAILABLE')
                                """,
                                (pname, max(10, int(default_price))),
                            )
                            pid = int(cur.lastrowid)
                            p_status = "AVAILABLE"
                        else:
                            pid = int(existing_p["id"])
                            p_status = str(existing_p["status"])

                        if p_status != "AVAILABLE":
                            continue
                        next_slot = next((s for s in range(1, MAX_RETAINED_PER_TEAM + 1) if s not in used_slots), None)
                        if next_slot is None:
                            skipped.append({"team": raw_team, "player": pname, "reason": f"Max {MAX_RETAINED_PER_TEAM} slots filled"})
                            continue
                        ret_price = min(rem_purse, max(10, int(default_price)))
                        if ret_price > rem_purse:
                            continue
                        used_slots.add(next_slot)
                        rem_purse -= ret_price
                        conn.execute(
                            "INSERT INTO npl7_retained_players(team_id, player_id, retention_price, slot_no, retained_at) VALUES (?, ?, ?, ?, ?)",
                            (team["id"], pid, ret_price, next_slot, now),
                        )
                        conn.execute("UPDATE npl7_players SET status = 'RETAINED' WHERE id = ?", (pid,))
                        conn.execute(
                            "INSERT OR IGNORE INTO npl7_registrations(player_id, lot_no, base_price, auction_status, registered_at) VALUES (?, 999, ?, 'RETAINED_EXCLUDED', ?)",
                            (pid, ret_price, now),
                        )
                        conn.execute(
                            "UPDATE npl7_registrations SET auction_status = 'RETAINED_EXCLUDED' WHERE player_id = ?",
                            (pid,),
                        )
                        conn.execute(
                            "INSERT INTO npl7_transactions(team_id, player_id, tx_type, amount, balance_after, note, created_at) VALUES (?, ?, 'RETENTION', ?, ?, ?, ?)",
                            (team["id"], pid, ret_price, rem_purse, f"NPL S3 Retention: {pname} ({next_slot}/6)", now),
                        )
                        team_loaded += 1
                    self._recalc_team(conn, team["id"])
                    applied.append({"team": db_team_name, "loaded": team_loaded})

        dash = self.get_dashboard()
        dash["s3_load_summary"] = {"applied": applied, "skipped": skipped}
        return dash

    # === 4. FULL DASHBOARD READ ===
    def get_dashboard(self) -> dict[str, Any]:
        with self._conn() as conn:
            settings = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM npl7_settings").fetchall()}
            team_rows = conn.execute("SELECT * FROM npl7_teams ORDER BY id ASC").fetchall()
            teams: list[dict[str, Any]] = []
            total_retained_done = 0
            total_sold_done = 0
            all_sold_flat: list[dict[str, Any]] = []

            for tr in team_rows:
                td = dict(tr)
                sq_rows = conn.execute(
                    """
                    SELECT sr.player_no, sr.status, sr.price,
                           p.id AS player_id, p.name, p.country, p.flag,
                           p.is_overseas, p.role, p.category, p.data_source
                    FROM npl7_squad_records sr
                    JOIN npl7_players p ON p.id = sr.player_id
                    WHERE sr.team_id = ?
                    ORDER BY sr.player_no ASC
                    """,
                    (td["id"],),
                ).fetchall()
                all_p = [dict(r) for r in sq_rows]
                retained = [p for p in all_p if p["status"] == "Retained"]
                purchased = [p for p in all_p if p["status"] == "SOLD"]
                for sp in purchased:
                    all_sold_flat.append({**sp, "team_name": td["name"], "team_short": td["short"]})
                td["retained_players"] = retained
                td["purchased_players"] = purchased
                td["all_players"] = all_p
                td["total_spent"] = int(td["retention_spent"]) + int(td["auction_spent"])
                td["total_squad"] = int(td["retained_count"]) + int(td["sold_count"])
                td["retained_slots_left"] = max(0, MAX_RETAINED_PER_TEAM - int(td["retained_count"]))
                td["sold_slots_left"] = max(0, MAX_SOLD_PER_TEAM - int(td["sold_count"]))
                td["total_slots_left"] = max(0, MAX_SQUAD_PER_TEAM - td["total_squad"])
                total_retained_done += int(td["retained_count"])
                total_sold_done += int(td["sold_count"])
                teams.append(td)

            cur_pid = settings.get("current_player_id", "")
            cur_tid = settings.get("current_team_id", "")
            cur_bid = int(settings.get("current_bid", "0") or 0)
            current_player = None
            bid_history: list[dict[str, Any]] = []
            next_bid = 0
            if cur_pid:
                prow = conn.execute("SELECT * FROM npl7_players WHERE id = ?", (int(cur_pid),)).fetchone()
                if prow:
                    current_player = dict(prow)
                    next_bid = int(current_player["base_price"]) if not cur_tid else cur_bid + calc_bid_increment(cur_bid)
                    bid_history = [
                        dict(b)
                        for b in conn.execute(
                            """
                            SELECT b.id, b.amount, b.undone, b.created_at, t.name AS team_name, t.short AS team_short, t.primary_color
                            FROM npl7_bids b
                            JOIN npl7_teams t ON t.id = b.team_id
                            WHERE b.player_id = ? AND b.undone = 0
                            ORDER BY b.id DESC
                            LIMIT 20
                            """,
                            (int(cur_pid),),
                        ).fetchall()
                    ]

            current_team_name = ""
            if cur_tid:
                tr = conn.execute("SELECT name FROM npl7_teams WHERE id = ?", (int(cur_tid),)).fetchone()
                current_team_name = tr["name"] if tr else ""

            unsold = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT p.id, p.name, p.country, p.flag, p.role, p.base_price, u.status, u.note
                    FROM npl7_unsold_players u
                    JOIN npl7_players p ON p.id = u.player_id
                    ORDER BY u.id DESC
                    """
                ).fetchall()
            ]
            players_available = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM npl7_players WHERE status = 'AVAILABLE' ORDER BY rating DESC, id ASC"
                ).fetchall()
            ]
            txs = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT tx.*, t.name AS team_name, t.short AS team_short
                    FROM npl7_transactions tx
                    JOIN npl7_teams t ON t.id = tx.team_id
                    ORDER BY tx.id DESC
                    LIMIT 40
                    """
                ).fetchall()
            ]

            highest = max(all_sold_flat, key=lambda x: x["price"], default=None)
            total_pool_counts = {
                r["status"]: r["c"]
                for r in conn.execute("SELECT status, COUNT(*) AS c FROM npl7_players GROUP BY status").fetchall()
            }

        return {
            "settings": {
                "stage": settings.get("stage", "retention"),
                "auction_closed": settings.get("auction_closed", "0") == "1",
                "serial_mode": settings.get("serial_mode", "0") == "1",
                "max_bid_cap": int(settings.get("max_bid_cap", str(MAX_BID_CAP_LAKHS))),
                "starting_purse": int(settings.get("starting_purse", str(DEFAULT_STARTING_PURSE_LAKHS))),
                "max_overseas": int(settings.get("max_overseas", str(DEFAULT_MAX_OVERSEAS))),
                "min_nepalese": int(settings.get("min_nepalese", str(DEFAULT_MIN_NEPALESE))),
                "timer_seconds": int(settings.get("timer_seconds", "15")),
                "current_bid": cur_bid,
                "current_team_id": int(cur_tid) if cur_tid else None,
                "current_team_name": current_team_name,
                "next_bid": next_bid,
                "bid_increment": calc_bid_increment(cur_bid),
            },
            "capacity": {
                "team_count": TEAM_COUNT,
                "max_retained_per_team": MAX_RETAINED_PER_TEAM,
                "max_sold_per_team": MAX_SOLD_PER_TEAM,
                "max_squad_per_team": MAX_SQUAD_PER_TEAM,
                "total_retained_slots": TOTAL_RETAINED_SLOTS,   # 6 * 7 = 42
                "total_sold_slots": TOTAL_SOLD_SLOTS,           # 15 * 7 = 105
                "total_squad_slots": TOTAL_SQUAD_SLOTS,         # 21 * 7 = 147
                "retained_filled": total_retained_done,
                "sold_filled": total_sold_done,
                "retained_remaining": TOTAL_RETAINED_SLOTS - total_retained_done,
                "sold_remaining": TOTAL_SOLD_SLOTS - total_sold_done,
                "total_filled": total_retained_done + total_sold_done,
                "formula_retained": f"{MAX_RETAINED_PER_TEAM} × {TEAM_COUNT} = {TOTAL_RETAINED_SLOTS}",
                "formula_sold": f"{MAX_SOLD_PER_TEAM} × {TEAM_COUNT} = {TOTAL_SOLD_SLOTS}",
                "formula_total": f"{MAX_SQUAD_PER_TEAM} × {TEAM_COUNT} = {TOTAL_SQUAD_SLOTS}",
            },
            "teams": teams,
            "current_player": current_player,
            "bid_history": bid_history,
            "available_players": players_available,
            "unsold_players": unsold,
            "transactions": txs,
            "highest_priced_player": highest,
            "pool_counts": total_pool_counts,
            "note": "Custom 7-team / 6 retained / 15 auction-sold (15×7=105) configuration. Demonstration players are clearly marked SAMPLE.",
        }
