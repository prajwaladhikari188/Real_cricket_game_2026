"""SQLite persistence layer: 8 NPL teams, real NPL rosters, 32-match Trophy schedule, stats & auction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import (
    AUCTION_FREE_AGENTS,
    DB_FILE,
    FRANCHISE_BY_NAME,
    FRANCHISES,
    REAL_NPL_SQUADS,
    STARTING_PURSE,
    TEAM_NAMES,
)


@contextmanager
def _connect(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path) if db_path else DB_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(
    conn: sqlite3.Connection, table: str, column: str, definition: str
) -> None:
    existing = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _generate_32_match_schedule(overs: int = 5) -> list[dict[str, Any]]:
    """Build exact 32-match NPL Trophy schedule (28 league + Q1, Eliminator, Q2, Final)."""
    teams = list(TEAM_NAMES)  # Always 8 NPL franchises
    fixed = teams[0]
    rotating = teams[1:]
    fixtures: list[dict[str, Any]] = []
    match_no = 1

    # 7 rounds x 4 matches = 28 single round-robin league matches
    for round_idx in range(1, 8):
        order = [fixed] + rotating
        pairs = [
            (order[0], order[7]),
            (order[1], order[6]),
            (order[2], order[5]),
            (order[3], order[4]),
        ]
        # Alternate home/away each round for balanced venue distribution
        for pair_idx, (t1, t2) in enumerate(pairs):
            home, away = (t1, t2) if (round_idx + pair_idx) % 2 == 1 else (t2, t1)
            venue = FRANCHISE_BY_NAME[home]["stadium"]
            fixtures.append(
                {
                    "match_no": match_no,
                    "round_no": round_idx,
                    "stage": "League",
                    "label": f"Match {match_no:02d} • Round {round_idx}",
                    "team_a": home,
                    "team_b": away,
                    "venue": venue,
                    "overs": overs,
                }
            )
            match_no += 1
        rotating = [rotating[-1]] + rotating[:-1]

    # Matches 29-32: Official NPL 4-match Page Playoff system for the Trophy
    playoffs = [
        (29, 8, "Qualifier 1", "Match 29 • Qualifier 1 (#1 vs #2)", "TBD (#1)", "TBD (#2)", "TU International Ground"),
        (30, 8, "Eliminator", "Match 30 • Eliminator (#3 vs #4)", "TBD (#3)", "TBD (#4)", "TU International Ground"),
        (31, 9, "Qualifier 2", "Match 31 • Qualifier 2 (Loser Q1 vs Winner Elim)", "TBD (Loser Q1)", "TBD (Winner Elim)", "TU International Ground"),
        (32, 10, "Final", "Match 32 • GRAND FINAL (NPL Trophy)", "TBD (Winner Q1)", "TBD (Winner Q2)", "TU International Ground"),
    ]
    for m_no, r_no, stage, label, ta, tb, venue in playoffs:
        fixtures.append(
            {
                "match_no": m_no,
                "round_no": r_no,
                "stage": stage,
                "label": label,
                "team_a": ta,
                "team_b": tb,
                "venue": venue,
                "overs": overs,
            }
        )
    return fixtures


def _seed_32_fixtures(conn: sqlite3.Connection, overs: int = 5) -> None:
    conn.execute("DELETE FROM tournament_fixtures")
    for fx in _generate_32_match_schedule(overs=overs):
        conn.execute(
            """
            INSERT INTO tournament_fixtures(
                match_no, round_no, stage, label, team_a, team_b, venue, overs, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'scheduled')
            """,
            (
                fx["match_no"],
                fx["round_no"],
                fx["stage"],
                fx["label"],
                fx["team_a"],
                fx["team_b"],
                fx["venue"],
                fx["overs"],
            ),
        )


def _seed_real_squads(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM players")
    for team in FRANCHISES:
        roster = REAL_NPL_SQUADS[team["name"]]
        for idx, p in enumerate(roster, start=1):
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
                    team["name"],
                    p["name"],
                    p["role"],
                    p["rating"],
                    p["batting_rating"],
                    p["bowling_rating"],
                    p["bat_style"],
                    p["bowl_style"],
                    p["auction_value"],
                    p["is_marquee"],
                    idx,
                    p["jersey_no"],
                    p["is_captain"],
                    p["is_overseas"],
                    p["skin_tone"],
                ),
            )


def _seed_real_auction_pool(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM auction_pool")
    for p in AUCTION_FREE_AGENTS:
        base_price = max(20, min(80, int(p["auction_value"] * 0.65)))
        conn.execute(
            """
            INSERT INTO auction_pool(
                name, role, batting_rating, bowling_rating, rating,
                bat_style, bowl_style, base_price, jersey_no, is_overseas, skin_tone
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                p["name"],
                p["role"],
                p["batting_rating"],
                p["bowling_rating"],
                p["rating"],
                p["bat_style"],
                p["bowl_style"],
                base_price,
                p["jersey_no"],
                p["is_overseas"],
                p["skin_tone"],
            ),
        )


def create_database(db_path: Path | str | None = None, seed: int = 2026) -> Path:
    """Initialize or migrate SQLite DB with 8 NPL teams, real NPL players & 32-match Trophy schedule."""
    del seed  # deterministic real NPL squads
    path = Path(db_path) if db_path else DB_FILE

    with _connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE NOT NULL
            )
            """
        )
        team_columns = {
            "short": "TEXT DEFAULT 'NPL'",
            "city": "TEXT DEFAULT 'Nepal'",
            "stadium": "TEXT DEFAULT 'TU International Ground'",
            "primary_color": "TEXT DEFAULT '#2463eb'",
            "secondary_color": "TEXT DEFAULT '#f9c74f'",
            "accent_color": "TEXT DEFAULT '#133585'",
            "slogan": "TEXT DEFAULT 'Play Bold'",
            "strength": "INTEGER DEFAULT 82",
            "home_pitch": "TEXT DEFAULT 'balanced'",
            "captain": "TEXT DEFAULT ''",
            "coach": "TEXT DEFAULT 'Head Coach'",
            "purse": f"INTEGER DEFAULT {STARTING_PURSE}",
            "played": "INTEGER DEFAULT 0",
            "won": "INTEGER DEFAULT 0",
            "lost": "INTEGER DEFAULT 0",
            "tied": "INTEGER DEFAULT 0",
            "points": "INTEGER DEFAULT 0",
            "runs_for": "INTEGER DEFAULT 0",
            "balls_faced": "INTEGER DEFAULT 0",
            "runs_against": "INTEGER DEFAULT 0",
            "balls_bowled": "INTEGER DEFAULT 0",
        }
        for col, definition in team_columns.items():
            _ensure_column(conn, "teams", col, definition)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                rating INTEGER NOT NULL
            )
            """
        )
        player_columns = {
            "batting_rating": "INTEGER DEFAULT 75",
            "bowling_rating": "INTEGER DEFAULT 65",
            "bat_style": "TEXT DEFAULT 'Right-hand classic'",
            "bowl_style": "TEXT DEFAULT 'Right-arm medium'",
            "auction_value": "INTEGER DEFAULT 35",
            "is_marquee": "INTEGER DEFAULT 0",
            "career_runs": "INTEGER DEFAULT 0",
            "career_balls": "INTEGER DEFAULT 0",
            "career_fours": "INTEGER DEFAULT 0",
            "career_sixes": "INTEGER DEFAULT 0",
            "career_wickets": "INTEGER DEFAULT 0",
            "career_runs_conceded": "INTEGER DEFAULT 0",
            "career_balls_bowled": "INTEGER DEFAULT 0",
            "order_idx": "INTEGER DEFAULT 1",
            "jersey_no": "INTEGER DEFAULT 7",
            "is_captain": "INTEGER DEFAULT 0",
            "is_overseas": "INTEGER DEFAULT 0",
            "skin_tone": "TEXT DEFAULT '#d49c73'",
        }
        for col, definition in player_columns.items():
            _ensure_column(conn, "players", col, definition)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auction_pool (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL,
                batting_rating INTEGER NOT NULL,
                bowling_rating INTEGER NOT NULL,
                rating INTEGER NOT NULL,
                bat_style TEXT NOT NULL,
                bowl_style TEXT NOT NULL,
                base_price INTEGER NOT NULL,
                sold_to TEXT,
                sold_price INTEGER
            )
            """
        )
        _ensure_column(conn, "auction_pool", "jersey_no", "INTEGER DEFAULT 12")
        _ensure_column(conn, "auction_pool", "is_overseas", "INTEGER DEFAULT 0")
        _ensure_column(conn, "auction_pool", "skin_tone", "TEXT DEFAULT '#d49c73'")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_a TEXT NOT NULL,
                team_b TEXT NOT NULL,
                score_a INTEGER NOT NULL,
                wickets_a INTEGER NOT NULL,
                score_b INTEGER NOT NULL,
                wickets_b INTEGER NOT NULL,
                result TEXT NOT NULL
            )
            """
        )
        match_columns = {
            "player_team": "TEXT DEFAULT ''",
            "overs": "INTEGER DEFAULT 2",
            "difficulty": "TEXT DEFAULT 'pro'",
            "pitch_type": "TEXT DEFAULT 'balanced'",
            "weather": "TEXT DEFAULT 'clear'",
            "toss_winner": "TEXT DEFAULT ''",
            "toss_decision": "TEXT DEFAULT 'bat'",
            "bat_first": "TEXT DEFAULT ''",
            "balls_a": "INTEGER DEFAULT 0",
            "balls_b": "INTEGER DEFAULT 0",
            "winner": "TEXT DEFAULT ''",
            "motm_name": "TEXT DEFAULT ''",
            "motm_summary": "TEXT DEFAULT ''",
            "scorecard_json": "TEXT DEFAULT '{}'",
            "is_tournament": "INTEGER DEFAULT 0",
            "fixture_no": "INTEGER",
            "ceremony_json": "TEXT DEFAULT '{}'",
            "played_at": "TEXT DEFAULT ''",
        }
        for col, definition in match_columns.items():
            _ensure_column(conn, "matches", col, definition)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tournament_fixtures (
                match_no INTEGER PRIMARY KEY,
                round_no INTEGER NOT NULL,
                stage TEXT NOT NULL,
                label TEXT NOT NULL,
                team_a TEXT NOT NULL,
                team_b TEXT NOT NULL,
                venue TEXT NOT NULL,
                overs INTEGER DEFAULT 5,
                status TEXT DEFAULT 'scheduled',
                score_a INTEGER DEFAULT 0,
                wickets_a INTEGER DEFAULT 0,
                score_b INTEGER DEFAULT 0,
                wickets_b INTEGER DEFAULT 0,
                winner TEXT DEFAULT '',
                loser TEXT DEFAULT '',
                result TEXT DEFAULT '',
                motm_name TEXT DEFAULT '',
                match_record_id INTEGER
            )
            """
        )

        # Ensure strictly the 8 NPL teams exist & are synced
        for team in FRANCHISES:
            conn.execute(
                "INSERT OR IGNORE INTO teams(id, name) VALUES (?, ?)",
                (team["id"], team["name"]),
            )
            conn.execute(
                """
                UPDATE teams
                SET short = ?, city = ?, stadium = ?,
                    primary_color = ?, secondary_color = ?, accent_color = ?,
                    slogan = ?, strength = ?, home_pitch = ?, captain = ?, coach = ?
                WHERE name = ?
                """,
                (
                    team["short"],
                    team["city"],
                    team["stadium"],
                    team["primary"],
                    team["secondary"],
                    team["accent"],
                    team["slogan"],
                    team["strength"],
                    team["home_pitch"],
                    team["captain"],
                    team["coach"],
                    team["name"],
                ),
            )

        # Migrate old placeholder or non-real rosters to authentic NPL rosters automatically
        player_count = conn.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        has_sandeep = conn.execute(
            "SELECT COUNT(*) FROM players WHERE name = 'Sandeep Lamichhane'"
        ).fetchone()[0]
        if player_count == 0 or has_sandeep == 0:
            _seed_real_squads(conn)

        pool_count = conn.execute("SELECT COUNT(*) FROM auction_pool").fetchone()[0]
        has_russell = conn.execute(
            "SELECT COUNT(*) FROM auction_pool WHERE name = 'Andre Russell'"
        ).fetchone()[0]
        if pool_count == 0 or has_russell == 0:
            _seed_real_auction_pool(conn)

        fx_count = conn.execute("SELECT COUNT(*) FROM tournament_fixtures").fetchone()[0]
        if fx_count != 32:
            _seed_32_fixtures(conn, overs=5)

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_players_team ON players(team, order_idx)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_matches_played_at ON matches(played_at DESC)"
        )
    # Also ensure v2 Auction System & 7-Team NPL Auction tables exist cleanly in the same SQLite DB
    from .auction.schema import init_auction_schema
    from .npl7_auction.schema import init_npl7_schema
    init_auction_schema(path)
    init_npl7_schema(path)
    return path


def get_teams(db_path: Path | str | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, name, short, city, stadium, primary_color, secondary_color,
                   accent_color, slogan, strength, home_pitch, captain, coach, purse,
                   played, won, lost, tied, points, runs_for, balls_faced,
                   runs_against, balls_bowled
            FROM teams
            ORDER BY id ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_squad(team: str, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Return full 11-player NPL squad ordered by batting line-up."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, team, name, role, rating, batting_rating, bowling_rating,
                   bat_style, bowl_style, auction_value, is_marquee, order_idx,
                   jersey_no, is_captain, is_overseas, skin_tone,
                   career_runs, career_balls, career_fours, career_sixes,
                   career_wickets, career_runs_conceded, career_balls_bowled
            FROM players
            WHERE team = ?
            ORDER BY order_idx ASC, rating DESC
            """,
            (team,),
        ).fetchall()
    return [dict(row) for row in rows]


def swap_squad_order(
    team_name: str, player_id_a: int, player_id_b: int, db_path: Path | str | None = None
) -> list[dict[str, Any]]:
    """Swap two players' batting order positions in a team's Playing XI."""
    with _connect(db_path) as conn:
        pa = conn.execute(
            "SELECT id, order_idx FROM players WHERE id = ? AND team = ?",
            (player_id_a, team_name),
        ).fetchone()
        pb = conn.execute(
            "SELECT id, order_idx FROM players WHERE id = ? AND team = ?",
            (player_id_b, team_name),
        ).fetchone()
        if not pa or not pb:
            raise ValueError("Players must belong to the selected franchise.")
        conn.execute("UPDATE players SET order_idx = ? WHERE id = ?", (pb["order_idx"], pa["id"]))
        conn.execute("UPDATE players SET order_idx = ? WHERE id = ?", (pa["order_idx"], pb["id"]))
    return get_squad(team_name, db_path)


def set_team_captain(
    team_name: str, player_id: int, db_path: Path | str | None = None
) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        target = conn.execute(
            "SELECT id, name FROM players WHERE id = ? AND team = ?",
            (player_id, team_name),
        ).fetchone()
        if not target:
            raise ValueError("Player not found in selected team.")
        conn.execute("UPDATE players SET is_captain = 0 WHERE team = ?", (team_name,))
        conn.execute("UPDATE players SET is_captain = 1 WHERE id = ?", (player_id,))
        conn.execute("UPDATE teams SET captain = ? WHERE name = ?", (target["name"], team_name))
    return get_squad(team_name, db_path)


def _format_overs_float(runs: int, balls: int) -> float:
    return runs / (balls / 6.0) if balls > 0 else 0.0


def get_standings(db_path: Path | str | None = None) -> list[dict[str, Any]]:
    teams = get_teams(db_path)
    for t in teams:
        for_rate = _format_overs_float(t["runs_for"], t["balls_faced"])
        against_rate = _format_overs_float(t["runs_against"], t["balls_bowled"])
        t["nrr"] = round(for_rate - against_rate, 3)
    teams.sort(key=lambda t: (t["points"], t["nrr"], t["won"], t["strength"]), reverse=True)
    for pos, t in enumerate(teams, start=1):
        t["position"] = pos
    return teams


def _sync_playoff_bracket_locked(conn: sqlite3.Connection) -> None:
    """Resolve Top 4 -> Qualifier 1 & Eliminator -> Qualifier 2 -> Grand Final automatically."""
    # Check if all 28 league matches are completed
    league_done = conn.execute(
        "SELECT COUNT(*) FROM tournament_fixtures WHERE match_no <= 28 AND status = 'completed'"
    ).fetchone()[0]

    if league_done == 28:
        q1 = conn.execute(
            "SELECT * FROM tournament_fixtures WHERE match_no = 29"
        ).fetchone()
        elim = conn.execute(
            "SELECT * FROM tournament_fixtures WHERE match_no = 30"
        ).fetchone()

        if q1 and q1["status"] == "scheduled" and q1["team_a"].startswith("TBD"):
            teams = [dict(r) for r in conn.execute("SELECT * FROM teams").fetchall()]
            for t in teams:
                fr = _format_overs_float(t["runs_for"], t["balls_faced"])
                ar = _format_overs_float(t["runs_against"], t["balls_bowled"])
                t["nrr"] = round(fr - ar, 3)
            teams.sort(key=lambda t: (t["points"], t["nrr"], t["won"], t["strength"]), reverse=True)
            top4 = [t["name"] for t in teams[:4]]
            conn.execute(
                "UPDATE tournament_fixtures SET team_a = ?, team_b = ? WHERE match_no = 29",
                (top4[0], top4[1]),
            )
            conn.execute(
                "UPDATE tournament_fixtures SET team_a = ?, team_b = ? WHERE match_no = 30",
                (top4[2], top4[3]),
            )

        q1 = conn.execute("SELECT * FROM tournament_fixtures WHERE match_no = 29").fetchone()
        elim = conn.execute("SELECT * FROM tournament_fixtures WHERE match_no = 30").fetchone()
        q2 = conn.execute("SELECT * FROM tournament_fixtures WHERE match_no = 31").fetchone()
        fin = conn.execute("SELECT * FROM tournament_fixtures WHERE match_no = 32").fetchone()

        if (
            q1 and elim and q2
            and q1["status"] == "completed"
            and elim["status"] == "completed"
            and q2["status"] == "scheduled"
            and q2["team_a"].startswith("TBD")
        ):
            conn.execute(
                "UPDATE tournament_fixtures SET team_a = ?, team_b = ? WHERE match_no = 31",
                (q1["loser"], elim["winner"]),
            )

        q2 = conn.execute("SELECT * FROM tournament_fixtures WHERE match_no = 31").fetchone()
        if (
            q1 and q2 and fin
            and q1["status"] == "completed"
            and q2["status"] == "completed"
            and fin["status"] == "scheduled"
            and fin["team_a"].startswith("TBD")
        ):
            conn.execute(
                "UPDATE tournament_fixtures SET team_a = ?, team_b = ? WHERE match_no = 32",
                (q1["winner"], q2["winner"]),
            )


def get_tournament_state(db_path: Path | str | None = None) -> dict[str, Any]:
    with _connect(db_path) as conn:
        _sync_playoff_bracket_locked(conn)
        rows = conn.execute(
            "SELECT * FROM tournament_fixtures ORDER BY match_no ASC"
        ).fetchall()
        fixtures = [dict(r) for r in rows]

    completed_count = sum(1 for f in fixtures if f["status"] == "completed")
    final_fx = fixtures[-1] if len(fixtures) == 32 else None
    champion = final_fx["winner"] if final_fx and final_fx["status"] == "completed" else ""
    runner_up = final_fx["loser"] if final_fx and final_fx["status"] == "completed" else ""

    return {
        "total_matches": 32,
        "league_matches": 28,
        "playoff_matches": 4,
        "completed_count": completed_count,
        "champion": champion,
        "runner_up": runner_up,
        "fixtures": fixtures,
        "standings": get_standings(db_path),
    }


def get_fixture(match_no: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as conn:
        _sync_playoff_bracket_locked(conn)
        row = conn.execute(
            "SELECT * FROM tournament_fixtures WHERE match_no = ?", (match_no,)
        ).fetchone()
    return dict(row) if row else None


def reset_tournament(overs: int = 5, db_path: Path | str | None = None) -> dict[str, Any]:
    with _connect(db_path) as conn:
        conn.execute(
            """
            UPDATE teams
            SET played = 0, won = 0, lost = 0, tied = 0, points = 0,
                runs_for = 0, balls_faced = 0, runs_against = 0, balls_bowled = 0
            """
        )
        _seed_32_fixtures(conn, overs=overs)
    return get_tournament_state(db_path)


def save_match(
    team_a: str,
    team_b: str,
    score_a: int,
    wickets_a: int,
    score_b: int,
    wickets_b: int,
    result: str,
    *,
    player_team: str = "",
    overs: int = 2,
    difficulty: str = "pro",
    pitch_type: str = "balanced",
    weather: str = "clear",
    toss_winner: str = "",
    toss_decision: str = "bat",
    bat_first: str = "",
    balls_a: int = 0,
    balls_b: int = 0,
    winner: str = "",
    motm_name: str = "",
    motm_summary: str = "",
    scorecard: dict[str, Any] | None = None,
    ceremony: dict[str, Any] | None = None,
    is_tournament: bool = False,
    fixture_no: int | None = None,
    db_path: Path | str | None = None,
) -> int:
    """Persist completed match, update career stats, points table (league matches), and 32-match bracket."""
    played_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    scorecard_json = json.dumps(scorecard or {})
    ceremony_json = json.dumps(ceremony or {})
    first_team = bat_first or team_a
    second_team = team_b if first_team == team_a else team_a

    # Guarantee a winner for playoff knockout ties (Super Over tiebreaker fallback if tied)
    eff_winner = winner
    if fixture_no and fixture_no >= 29 and not eff_winner:
        eff_winner = first_team
        result = f"{result} ({eff_winner} won Super Over)"
    eff_loser = (
        second_team if eff_winner == first_team else first_team if eff_winner == second_team else ""
    )

    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO matches(
                team_a, team_b, score_a, wickets_a, score_b, wickets_b, result,
                player_team, overs, difficulty, pitch_type, weather, toss_winner,
                toss_decision, bat_first, balls_a, balls_b, winner, motm_name,
                motm_summary, scorecard_json, ceremony_json, is_tournament, fixture_no, played_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                team_a,
                team_b,
                score_a,
                wickets_a,
                score_b,
                wickets_b,
                result,
                player_team,
                overs,
                difficulty,
                pitch_type,
                weather,
                toss_winner,
                toss_decision,
                first_team,
                balls_a,
                balls_b,
                eff_winner,
                motm_name,
                motm_summary,
                scorecard_json,
                ceremony_json,
                1 if (is_tournament or fixture_no is not None) else 0,
                fixture_no,
                played_at,
            ),
        )
        match_id = int(cur.lastrowid)

        if scorecard:
            for inn_key in ("innings_1", "innings_2"):
                inn = scorecard.get(inn_key)
                if not inn:
                    continue
                for b in inn.get("batters", []):
                    if b.get("balls", 0) > 0 or b.get("runs", 0) > 0:
                        conn.execute(
                            """
                            UPDATE players
                            SET career_runs = career_runs + ?,
                                career_balls = career_balls + ?,
                                career_fours = career_fours + ?,
                                career_sixes = career_sixes + ?
                            WHERE name = ? AND team = ?
                            """,
                            (
                                b.get("runs", 0),
                                b.get("balls", 0),
                                b.get("fours", 0),
                                b.get("sixes", 0),
                                b.get("name", ""),
                                inn.get("batting_team", ""),
                            ),
                        )
                for bw in inn.get("bowlers", []):
                    if bw.get("balls", 0) > 0 or bw.get("wickets", 0) > 0:
                        conn.execute(
                            """
                            UPDATE players
                            SET career_wickets = career_wickets + ?,
                                career_runs_conceded = career_runs_conceded + ?,
                                career_balls_bowled = career_balls_bowled + ?
                            WHERE name = ? AND team = ?
                            """,
                            (
                                bw.get("wickets", 0),
                                bw.get("runs_conceded", 0),
                                bw.get("balls", 0),
                                bw.get("name", ""),
                                inn.get("bowling_team", ""),
                            ),
                        )

        # League table standings update for exhibition tournament matches or league fixtures 1-28
        counts_for_table = (is_tournament and (fixture_no is None or fixture_no <= 28))
        if counts_for_table and first_team in TEAM_NAMES and second_team in TEAM_NAMES:
            max_balls = max(6, overs * 6)
            eff_balls_a = max_balls if wickets_a >= 10 else max(1, balls_a)
            eff_balls_b = max_balls if wickets_b >= 10 else max(1, balls_b)

            if eff_winner == first_team:
                pts_a, pts_b, won_a, won_b, lost_a, lost_b, tied_val = 2, 0, 1, 0, 0, 1, 0
            elif eff_winner == second_team:
                pts_a, pts_b, won_a, won_b, lost_a, lost_b, tied_val = 0, 2, 0, 1, 1, 0, 0
            else:
                pts_a, pts_b, won_a, won_b, lost_a, lost_b, tied_val = 1, 1, 0, 0, 0, 0, 1

            conn.execute(
                """
                UPDATE teams
                SET played = played + 1, won = won + ?, lost = lost + ?,
                    tied = tied + ?, points = points + ?,
                    runs_for = runs_for + ?, balls_faced = balls_faced + ?,
                    runs_against = runs_against + ?, balls_bowled = balls_bowled + ?
                WHERE name = ?
                """,
                (won_a, lost_a, tied_val, pts_a, score_a, eff_balls_a, score_b, eff_balls_b, first_team),
            )
            conn.execute(
                """
                UPDATE teams
                SET played = played + 1, won = won + ?, lost = lost + ?,
                    tied = tied + ?, points = points + ?,
                    runs_for = runs_for + ?, balls_faced = balls_faced + ?,
                    runs_against = runs_against + ?, balls_bowled = balls_bowled + ?
                WHERE name = ?
                """,
                (won_b, lost_b, tied_val, pts_b, score_b, eff_balls_b, score_a, eff_balls_a, second_team),
            )

        if fixture_no is not None:
            conn.execute(
                """
                UPDATE tournament_fixtures
                SET status = 'completed',
                    team_a = ?, team_b = ?,
                    score_a = ?, wickets_a = ?,
                    score_b = ?, wickets_b = ?,
                    winner = ?, loser = ?,
                    result = ?, motm_name = ?,
                    match_record_id = ?
                WHERE match_no = ?
                """,
                (
                    first_team,
                    second_team,
                    score_a,
                    wickets_a,
                    score_b,
                    wickets_b,
                    eff_winner,
                    eff_loser,
                    result,
                    motm_name,
                    match_id,
                    fixture_no,
                ),
            )
            _sync_playoff_bracket_locked(conn)

    return match_id


def get_match_history(limit: int = 25, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, team_a, team_b, score_a, wickets_a, balls_a,
                   score_b, wickets_b, balls_b, result, winner, player_team,
                   overs, difficulty, pitch_type, weather, toss_winner, toss_decision,
                   bat_first, motm_name, motm_summary, is_tournament, fixture_no, played_at
            FROM matches
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_match_detail(match_id: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
    if not row:
        return None
    data = dict(row)
    try:
        data["scorecard"] = json.loads(data.pop("scorecard_json") or "{}")
    except json.JSONDecodeError:
        data["scorecard"] = {}
    try:
        data["ceremony"] = json.loads(data.pop("ceremony_json", "{}") or "{}")
    except json.JSONDecodeError:
        data["ceremony"] = {}
    return data


def get_auction_pool(db_path: Path | str | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, name, role, batting_rating, bowling_rating, rating,
                   bat_style, bowl_style, base_price, sold_to, sold_price,
                   jersey_no, is_overseas, skin_tone
            FROM auction_pool
            ORDER BY CASE WHEN sold_to IS NULL THEN 0 ELSE 1 END, rating DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def sign_auction_player(
    pool_id: int,
    team_name: str,
    bid_amount: int,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    with _connect(db_path) as conn:
        player = conn.execute("SELECT * FROM auction_pool WHERE id = ?", (pool_id,)).fetchone()
        if not player:
            raise ValueError("Auction player not found.")
        if player["sold_to"]:
            raise ValueError(f"{player['name']} was already signed by {player['sold_to']}.")

        team = conn.execute("SELECT * FROM teams WHERE name = ?", (team_name,)).fetchone()
        if not team:
            raise ValueError("Team not found.")
        if bid_amount < player["base_price"]:
            raise ValueError(f"Minimum bid is {player['base_price']}L.")
        if bid_amount > team["purse"]:
            raise ValueError(f"Insufficient purse. Remaining: {team['purse']}L.")

        conn.execute(
            "UPDATE auction_pool SET sold_to = ?, sold_price = ? WHERE id = ?",
            (team_name, bid_amount, pool_id),
        )
        conn.execute(
            "UPDATE teams SET purse = purse - ? WHERE name = ?",
            (bid_amount, team_name),
        )

        same_role = conn.execute(
            """
            SELECT id, order_idx FROM players
            WHERE team = ? AND role = ? AND is_captain = 0
            ORDER BY rating ASC LIMIT 1
            """,
            (team_name, player["role"]),
        ).fetchone()
        if same_role:
            order_idx = same_role["order_idx"]
            conn.execute("DELETE FROM players WHERE id = ?", (same_role["id"],))
        else:
            lowest = conn.execute(
                "SELECT id, order_idx FROM players WHERE team = ? AND is_captain = 0 ORDER BY rating ASC LIMIT 1",
                (team_name,),
            ).fetchone()
            order_idx = lowest["order_idx"] if lowest else 11
            if lowest:
                conn.execute("DELETE FROM players WHERE id = ?", (lowest["id"],))

        conn.execute(
            """
            INSERT INTO players(
                team, name, role, rating, batting_rating, bowling_rating,
                bat_style, bowl_style, auction_value, is_marquee, order_idx,
                jersey_no, is_captain, is_overseas, skin_tone
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 0, ?, ?)
            """,
            (
                team_name,
                player["name"],
                player["role"],
                player["rating"],
                player["batting_rating"],
                player["bowling_rating"],
                player["bat_style"],
                player["bowl_style"],
                bid_amount,
                order_idx,
                player["jersey_no"],
                player["is_overseas"],
                player["skin_tone"],
            ),
        )
        updated_team = conn.execute("SELECT * FROM teams WHERE name = ?", (team_name,)).fetchone()
        updated_player = conn.execute("SELECT * FROM auction_pool WHERE id = ?", (pool_id,)).fetchone()

    return {
        "player": dict(updated_player),
        "team": dict(updated_team),
        "squad": get_squad(team_name, db_path),
    }


def reset_auction(db_path: Path | str | None = None) -> dict[str, Any]:
    with _connect(db_path) as conn:
        _seed_real_auction_pool(conn)
        _seed_real_squads(conn)
        conn.execute("UPDATE teams SET purse = ?", (STARTING_PURSE,))
    return {"pool": get_auction_pool(db_path), "teams": get_teams(db_path)}


def get_season_leaders(limit: int = 8, db_path: Path | str | None = None) -> dict[str, Any]:
    with _connect(db_path) as conn:
        orange = [
            dict(r)
            for r in conn.execute(
                """
                SELECT name, team, role, career_runs, career_balls, career_fours, career_sixes,
                       CASE WHEN career_balls > 0 THEN ROUND(career_runs * 100.0 / career_balls, 1) ELSE 0.0 END AS sr
                FROM players
                WHERE career_runs > 0 OR career_balls > 0
                ORDER BY career_runs DESC, sr DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        ]
        purple = [
            dict(r)
            for r in conn.execute(
                """
                SELECT name, team, role, career_wickets, career_runs_conceded, career_balls_bowled,
                       CASE WHEN career_balls_bowled > 0 THEN ROUND(career_runs_conceded / (career_balls_bowled / 6.0), 2) ELSE 0.0 END AS econ
                FROM players
                WHERE career_wickets > 0 OR career_balls_bowled > 0
                ORDER BY career_wickets DESC, econ ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        ]
        sixes = [
            dict(r)
            for r in conn.execute(
                """
                SELECT name, team, role, career_sixes, career_fours, career_runs
                FROM players
                WHERE career_sixes > 0
                ORDER BY career_sixes DESC, career_runs DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        ]
        totals = conn.execute(
            """
            SELECT COUNT(*) AS matches_played,
                   COALESCE(SUM(score_a + score_b), 0) AS total_runs,
                   COALESCE(SUM(wickets_a + wickets_b), 0) AS total_wickets
            FROM matches
            """
        ).fetchone()
    return {
        "orange_cap": orange,
        "purple_cap": purple,
        "six_kings": sixes,
        "totals": dict(totals) if totals else {"matches_played": 0, "total_runs": 0, "total_wickets": 0},
    }
