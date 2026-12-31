"""Realistic server-authoritative cricket simulation engine for Real Cricket 2026."""

from __future__ import annotations

import math
import random
import uuid
from dataclasses import dataclass, field
from typing import Any

from .commentary import (
    ball_commentary,
    century_commentary,
    drs_commentary,
    half_century_commentary,
    hat_trick_commentary,
    innings_start_commentary,
    toss_coin_landed_commentary,
    toss_commentary,
    toss_intro_commentary,
    wide_commentary,
)
from .config import (
    DELIVERY_CATALOG,
    DIFFICULTY_PROFILES,
    FIELD_PRESETS,
    FRANCHISE_BY_NAME,
    OVERS_OPTIONS,
    PITCH_PROFILES,
    SHOT_CATALOG,
    WEATHER_PROFILES,
    powerplay_overs_for_match,
)


def overs_text(balls: int) -> str:
    return f"{balls // 6}.{balls % 6}"


def strike_rate(runs: int, balls: int) -> float:
    return round((runs / balls) * 100.0, 1) if balls > 0 else 0.0


def economy_rate(runs: int, balls: int) -> float:
    return round(runs / (balls / 6.0), 2) if balls > 0 else 0.0


def _clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


@dataclass
class BatterState:
    name: str
    role: str
    batting_rating: int
    bat_style: str
    order_idx: int
    jersey_no: int = 7
    is_captain: int = 0
    skin_tone: str = "#d49c73"
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    is_out: bool = False
    dismissal: str = "not out"
    confidence: float = 0.42  # 0.0 -> 1.0 settled batter bonus

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role,
            "batting_rating": self.batting_rating,
            "bat_style": self.bat_style,
            "order_idx": self.order_idx,
            "jersey_no": self.jersey_no,
            "is_captain": self.is_captain,
            "skin_tone": self.skin_tone,
            "runs": self.runs,
            "balls": self.balls,
            "fours": self.fours,
            "sixes": self.sixes,
            "strike_rate": strike_rate(self.runs, self.balls),
            "is_out": self.is_out,
            "dismissal": self.dismissal,
            "confidence": round(self.confidence, 2),
        }


@dataclass
class BowlerState:
    name: str
    role: str
    bowling_rating: int
    bowl_style: str
    jersey_no: int = 10
    skin_tone: str = "#d49c73"
    balls: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    wides: int = 0
    no_balls: int = 0
    maidens: int = 0
    current_over_runs: int = 0
    stamina: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role,
            "bowling_rating": self.bowling_rating,
            "bowl_style": self.bowl_style,
            "jersey_no": self.jersey_no,
            "skin_tone": self.skin_tone,
            "balls": self.balls,
            "overs": overs_text(self.balls),
            "runs_conceded": self.runs_conceded,
            "wickets": self.wickets,
            "wides": self.wides,
            "no_balls": self.no_balls,
            "maidens": self.maidens,
            "economy": economy_rate(self.runs_conceded, self.balls),
            "stamina": round(self.stamina, 2),
        }


@dataclass
class InningsState:
    number: int
    batting_team: str
    bowling_team: str
    batters: list[BatterState]
    bowlers: list[BowlerState]
    striker_idx: int = 0
    non_striker_idx: int = 1
    next_batter_idx: int = 2
    current_bowler_idx: int = 0
    last_bowler_idx: int = -1
    score: int = 0
    wickets: int = 0
    legal_balls: int = 0
    wides: int = 0
    no_balls: int = 0
    partnership_runs: int = 0
    partnership_balls: int = 0
    free_hit: bool = False
    batting_reviews_left: int = 2
    bowling_reviews_left: int = 2
    drs_history: list[dict[str, Any]] = field(default_factory=list)
    last_balls: list[str] = field(default_factory=list)
    current_over: list[str] = field(default_factory=list)
    fall_of_wickets: list[dict[str, Any]] = field(default_factory=list)
    timeline: list[dict[str, Any]] = field(default_factory=list)
    wagon_wheel: list[dict[str, Any]] = field(default_factory=list)
    pitch_map: list[dict[str, Any]] = field(default_factory=list)
    over_summaries: list[dict[str, Any]] = field(default_factory=list)
    milestones_hit: set[str] = field(default_factory=set)
    consecutive_bowler_wickets: int = 0
    last_wicket_bowler: str = ""
    current_over_runs_total: int = 0
    current_over_wickets: int = 0

    @property
    def extras(self) -> int:
        return self.wides + self.no_balls

    @property
    def run_rate(self) -> float:
        return round(self.score / (self.legal_balls / 6.0), 2) if self.legal_balls > 0 else 0.0

    def swap_strike(self) -> None:
        self.striker_idx, self.non_striker_idx = self.non_striker_idx, self.striker_idx

    def to_dict(self) -> dict[str, Any]:
        striker = self.batters[self.striker_idx] if self.striker_idx < len(self.batters) else None
        non_striker = (
            self.batters[self.non_striker_idx]
            if self.non_striker_idx < len(self.batters)
            else None
        )
        bowler = (
            self.bowlers[self.current_bowler_idx]
            if self.current_bowler_idx < len(self.bowlers)
            else None
        )
        return {
            "number": self.number,
            "batting_team": self.batting_team,
            "bowling_team": self.bowling_team,
            "score": self.score,
            "wickets": self.wickets,
            "legal_balls": self.legal_balls,
            "overs": overs_text(self.legal_balls),
            "extras": self.extras,
            "wides": self.wides,
            "no_balls": self.no_balls,
            "run_rate": self.run_rate,
            "partnership_runs": self.partnership_runs,
            "partnership_balls": self.partnership_balls,
            "free_hit": self.free_hit,
            "batting_reviews_left": self.batting_reviews_left,
            "bowling_reviews_left": self.bowling_reviews_left,
            "drs_reviews_left": self.batting_reviews_left,
            "drs_history": list(self.drs_history),
            "last_balls": list(self.last_balls[-12:]),
            "current_over": list(self.current_over),
            "striker_idx": self.striker_idx,
            "non_striker_idx": self.non_striker_idx,
            "current_bowler_idx": self.current_bowler_idx,
            "last_bowler_idx": self.last_bowler_idx,
            "striker": striker.to_dict() if striker else None,
            "non_striker": non_striker.to_dict() if non_striker else None,
            "bowler": bowler.to_dict() if bowler else None,
            "batters": [b.to_dict() for b in self.batters],
            "bowlers": [bw.to_dict() for bw in self.bowlers],
            "fall_of_wickets": list(self.fall_of_wickets),
            "recent_commentary": list(self.timeline[-8:])[::-1],
            "wagon_wheel": list(self.wagon_wheel),
            "pitch_map": list(self.pitch_map),
            "over_summaries": list(self.over_summaries),
        }


def _default_squad(team_name: str) -> list[dict[str, Any]]:
    strength = FRANCHISE_BY_NAME.get(team_name, {}).get("strength", 80)
    short = FRANCHISE_BY_NAME.get(team_name, {}).get("short", "NPL")
    roles = [
        "Batter", "Batter", "Wicketkeeper", "Batter",
        "All-rounder", "All-rounder", "All-rounder",
        "Fast Bowler", "Spin Bowler", "Spin Bowler", "Fast Bowler",
    ]
    squad = []
    for i, role in enumerate(roles, start=1):
        bat = strength if i <= 7 else max(42, strength - 26)
        bowl = strength if i >= 5 else max(35, strength - 32)
        squad.append(
            {
                "name": f"{short} Star {i:02d}",
                "role": role,
                "batting_rating": bat,
                "bowling_rating": bowl,
                "bat_style": "Right-hand classic",
                "bowl_style": "Right-arm fast" if "Fast" in role else "Right-arm offbreak",
                "order_idx": i,
            }
        )
    return squad


def _build_batters(squad: list[dict[str, Any]]) -> list[BatterState]:
    return [
        BatterState(
            name=p["name"],
            role=p.get("role", "Batter"),
            batting_rating=int(p.get("batting_rating", p.get("rating", 75))),
            bat_style=p.get("bat_style", "Right-hand classic"),
            order_idx=int(p.get("order_idx", idx + 1)),
            jersey_no=int(p.get("jersey_no", idx + 1)),
            is_captain=int(p.get("is_captain", 0)),
            skin_tone=str(p.get("skin_tone", "#d49c73")),
        )
        for idx, p in enumerate(squad[:11])
    ]


def _build_bowlers(squad: list[dict[str, Any]]) -> list[BowlerState]:
    indexed = sorted(
        squad[:11],
        key=lambda p: (
            1 if p.get("role") in ("Fast Bowler", "Spin Bowler") else 0,
            1 if p.get("role") == "All-rounder" else 0,
            int(p.get("bowling_rating", p.get("rating", 60))),
        ),
        reverse=True,
    )
    selected = indexed[:6]
    return [
        BowlerState(
            name=p["name"],
            role=p.get("role", "All-rounder"),
            bowling_rating=int(p.get("bowling_rating", p.get("rating", 70))),
            bowl_style=p.get("bowl_style", "Right-arm medium"),
            jersey_no=int(p.get("jersey_no", 10)),
            skin_tone=str(p.get("skin_tone", "#d49c73")),
        )
        for p in selected
    ]


class CricketMatch:
    """Realistic 2-innings cricket match engine with pitch/weather, DRS, fields & analytics."""

    def __init__(
        self,
        team_a: str,
        team_b: str,
        squad_a: list[dict[str, Any]] | None = None,
        squad_b: list[dict[str, Any]] | None = None,
        *,
        player_team: str | None = None,
        overs: int = 2,
        difficulty: str = "pro",
        pitch_type: str = "balanced",
        weather: str = "clear",
        is_tournament: bool = False,
        fixture_no: int | None = None,
        seed: int | None = None,
    ) -> None:
        if team_a == team_b:
            raise ValueError("Teams must be different.")
        if overs not in OVERS_OPTIONS and not (1 <= overs <= 20):
            raise ValueError("Overs must be between 1 and 20.")

        self.match_id = str(uuid.uuid4())[:12]
        self.rng = random.Random(seed)
        self.team_a = team_a
        self.team_b = team_b
        self.player_team = player_team or team_a
        self.overs = overs
        self.max_balls = overs * 6
        self.powerplay_overs = powerplay_overs_for_match(overs)

        self.difficulty = difficulty if difficulty in DIFFICULTY_PROFILES else "pro"
        self.diff_profile = DIFFICULTY_PROFILES[self.difficulty]
        self.pitch_type = pitch_type if pitch_type in PITCH_PROFILES else "balanced"
        self.pitch_profile = PITCH_PROFILES[self.pitch_type]
        self.weather = weather if weather in WEATHER_PROFILES else "clear"
        self.weather_profile = WEATHER_PROFILES[self.weather]
        self.field_preset = "powerplay"
        self.is_tournament = is_tournament or (fixture_no is not None)
        self.fixture_no = fixture_no

        self.squads: dict[str, list[dict[str, Any]]] = {
            team_a: squad_a if squad_a else _default_squad(team_a),
            team_b: squad_b if squad_b else _default_squad(team_b),
        }

        self.status = "toss"  # toss | toss_decision | live | over_break | innings_break | finished
        self.toss_winner = ""
        self.toss_decision = "bat"
        self.toss_coin = ""
        self.toss_call = "heads"
        self.bat_first = team_a
        self.bat_second = team_b

        self.innings_1: InningsState | None = None
        self.innings_2: InningsState | None = None
        self.current_innings_num = 1
        self.target: int | None = None

        self.result = ""
        self.winner = ""
        self.motm_name = ""
        self.motm_summary = ""
        self.saved_db_id: int | None = None

        stadium = FRANCHISE_BY_NAME.get(team_a, {}).get("stadium", "TU International Ground")
        self.last_event: dict[str, Any] | None = {
            "type": "toss_intro",
            **toss_intro_commentary(
                team_a,
                self._captain_name(team_a),
                team_b,
                self._captain_name(team_b),
                stadium,
                self.pitch_profile["label"],
                self.weather_profile["label"],
            ),
        }
        self.pending_delivery: dict[str, Any] | None = None
        self._pending_drs_ctx: dict[str, Any] | None = None
        self.last_ball_tracking: dict[str, Any] | None = None

    def _captain_name(self, team_name: str) -> str:
        for p in self.squads.get(team_name, []):
            if p.get("is_captain"):
                return str(p["name"])
        return str(FRANCHISE_BY_NAME.get(team_name, {}).get("captain", "Captain"))

    @property
    def current_innings(self) -> InningsState | None:
        return self.innings_1 if self.current_innings_num == 1 else self.innings_2

    @property
    def finished(self) -> bool:
        return self.status == "finished"

    def is_powerplay(self) -> bool:
        inn = self.current_innings
        if not inn:
            return True
        return inn.legal_balls < self.powerplay_overs * 6

    def player_is_batting(self) -> bool:
        inn = self.current_innings
        return True if not inn else inn.batting_team == self.player_team

    def set_field_preset(self, preset_id: str) -> dict[str, Any]:
        if preset_id not in FIELD_PRESETS:
            raise ValueError(f"Unknown field preset: {preset_id}")
        self.field_preset = preset_id
        return FIELD_PRESETS[preset_id]

    def _recommended_pitch_advice(self) -> str:
        if self.pitch_type == "green":
            return "Green seam track — captains love bowling first under overcast skies."
        if self.pitch_type == "dusty":
            return "Dry surface expected to turn late — batting first could pay off."
        if self.pitch_type == "flat":
            return "Flat batting deck — expect fireworks and big chases!"
        return "True TU Ground pitch — an even contest with bat and ball."

    def _finalize_toss_innings(self) -> dict[str, Any]:
        if self.toss_decision == "bat":
            self.bat_first = self.toss_winner
        else:
            self.bat_first = self.team_b if self.toss_winner == self.team_a else self.team_a
        self.bat_second = self.team_b if self.bat_first == self.team_a else self.team_a

        self.field_preset = "powerplay"
        self.current_innings_num = 1
        self.innings_1 = InningsState(
            number=1,
            batting_team=self.bat_first,
            bowling_team=self.bat_second,
            batters=_build_batters(self.squads[self.bat_first]),
            bowlers=_build_bowlers(self.squads[self.bat_second]),
        )
        self.status = "live"
        self.pending_delivery = self._create_ai_delivery() if self.player_is_batting() else None

        loser = self.team_b if self.toss_winner == self.team_a else self.team_a
        comm = toss_commentary(
            self.toss_coin or "heads",
            self.toss_winner,
            self.toss_decision,
            self._recommended_pitch_advice(),
            winner_cap=self._captain_name(self.toss_winner),
            loser=loser,
            loser_cap=self._captain_name(loser),
        )
        self.last_event = {
            "type": "toss",
            "coin": self.toss_coin or "heads",
            "call": self.toss_call,
            "winner": self.toss_winner,
            "winner_captain": self._captain_name(self.toss_winner),
            "loser": loser,
            "loser_captain": self._captain_name(loser),
            "decision": self.toss_decision,
            "player_won": self.toss_winner == self.player_team,
            **comm,
        }
        return self.last_event

    def spin_toss(self, player_call: str = "heads") -> dict[str, Any]:
        """Step 1 of IPL-style toss: spin coin and either await player's Bat/Bowl choice or resolve AI choice."""
        if self.status != "toss":
            raise ValueError("Coin has already been tossed.")
        call = "tails" if str(player_call).lower() == "tails" else "heads"
        coin = self.rng.choice(["heads", "tails"])
        self.toss_call = call
        self.toss_coin = coin
        opponent = self.team_b if self.player_team == self.team_a else self.team_a

        if coin == call:
            self.toss_winner = self.player_team
            self.status = "toss_decision"
            winner_cap = self._captain_name(self.toss_winner)
            comm = toss_coin_landed_commentary(
                coin, self.toss_winner, winner_cap, True, self._recommended_pitch_advice()
            )
            self.last_event = {
                "type": "toss_spin",
                "coin": coin,
                "call": call,
                "winner": self.toss_winner,
                "winner_captain": winner_cap,
                "player_won": True,
                "awaiting_decision": True,
                **comm,
            }
            return self.last_event

        self.toss_winner = opponent
        if self.weather == "dew" or self.pitch_type == "green":
            self.toss_decision = "bowl"
        elif self.pitch_type == "dusty":
            self.toss_decision = "bat"
        else:
            self.toss_decision = self.rng.choice(["bat", "bowl"])
        return self._finalize_toss_innings()

    def choose_toss_decision(self, player_decision: str = "bat") -> dict[str, Any]:
        """Step 2 of IPL-style toss: winning captain elects to Bat or Bowl first."""
        if self.status != "toss_decision":
            raise ValueError("Toss is not awaiting a decision.")
        self.toss_decision = "bowl" if str(player_decision).lower() == "bowl" else "bat"
        return self._finalize_toss_innings()

    def perform_toss(
        self, player_call: str = "heads", player_decision: str = "bat"
    ) -> dict[str, Any]:
        call = "tails" if str(player_call).lower() == "tails" else "heads"
        decision = "bowl" if str(player_decision).lower() == "bowl" else "bat"
        coin = self.rng.choice(["heads", "tails"])
        self.toss_call = call
        self.toss_coin = coin

        opponent = self.team_b if self.player_team == self.team_a else self.team_a
        if coin == call:
            self.toss_winner = self.player_team
            self.toss_decision = decision
        else:
            self.toss_winner = opponent
            if self.weather == "dew" or self.pitch_type == "green":
                self.toss_decision = "bowl"
            elif self.pitch_type == "dusty":
                self.toss_decision = "bat"
            else:
                self.toss_decision = self.rng.choice(["bat", "bowl"])

        return self._finalize_toss_innings()

    def set_toss_direct(self, bat_first: str, decision: str = "bat") -> None:
        self.bat_first = bat_first if bat_first in (self.team_a, self.team_b) else self.team_a
        self.bat_second = self.team_b if self.bat_first == self.team_a else self.team_a
        self.toss_winner = self.bat_first if decision == "bat" else self.bat_second
        self.toss_decision = decision
        self.field_preset = "powerplay"
        self.current_innings_num = 1
        self.innings_1 = InningsState(
            number=1,
            batting_team=self.bat_first,
            bowling_team=self.bat_second,
            batters=_build_batters(self.squads[self.bat_first]),
            bowlers=_build_bowlers(self.squads[self.bat_second]),
        )
        self.status = "live"
        self.pending_delivery = self._create_ai_delivery() if self.player_is_batting() else None

    def start_second_innings(self) -> None:
        if self.status != "innings_break" or not self.innings_1:
            raise ValueError("Match is not at innings break.")
        self.target = self.innings_1.score + 1
        self.current_innings_num = 2
        self.field_preset = "powerplay"
        self._pending_drs_ctx = None
        self.innings_2 = InningsState(
            number=2,
            batting_team=self.bat_second,
            bowling_team=self.bat_first,
            batters=_build_batters(self.squads[self.bat_second]),
            bowlers=_build_bowlers(self.squads[self.bat_first]),
        )
        self.status = "live"
        self.pending_delivery = self._create_ai_delivery() if self.player_is_batting() else None
        self.last_event = {
            "type": "innings_start",
            **innings_start_commentary(self.bat_second, self.target, self.overs),
        }

    def select_bowler(self, bowler_idx: int) -> None:
        inn = self.current_innings
        if not inn:
            raise ValueError("Match has not started.")
        if not (0 <= bowler_idx < len(inn.bowlers)):
            raise ValueError("Invalid bowler index.")
        if bowler_idx == inn.last_bowler_idx and len(inn.bowlers) > 1:
            raise ValueError("Same bowler cannot bowl consecutive overs.")
        inn.current_bowler_idx = bowler_idx
        if self.status == "over_break":
            self.status = "live"
            self.pending_delivery = self._create_ai_delivery() if self.player_is_batting() else None

    def _create_ai_delivery(self) -> dict[str, Any]:
        inn = self.current_innings
        bowler = inn.bowlers[inn.current_bowler_idx] if inn else None
        if bowler and "Spin" in bowler.role:
            weights = [5, 18, 3, 6, 48, 20]
        elif bowler and "Fast" in bowler.role:
            weights = [24, 26, 18, 22, 1, 9]
        else:
            weights = [15, 28, 12, 18, 10, 17]

        delivery_id = self.rng.choices([1, 2, 3, 4, 5, 6], weights=weights)[0]
        spec = DELIVERY_CATALOG[delivery_id]
        line = round(self.rng.uniform(-1.35, 1.35), 2)
        length = round(_clamp(spec["default_length"] + self.rng.uniform(-0.12, 0.12), 0.12, 0.96), 2)
        swing_mult = self.weather_profile["swing_mult"]
        pitch_mult = (
            self.pitch_profile["pace_mult"]
            if spec["type"] == "pace"
            else self.pitch_profile["spin_mult"]
        )
        speed_kph = int(spec["speed_kph"] + self.rng.randint(-4, 5) - (1 - (bowler.stamina if bowler else 1)) * 6)
        return {
            "delivery_id": delivery_id,
            "name": spec["name"],
            "short": spec["short"],
            "type": spec["type"],
            "line": line,
            "length": length,
            "speed_kph": max(76, speed_kph),
            "swing": round(spec["swing"] * swing_mult * pitch_mult + self.rng.uniform(-0.06, 0.06), 3),
            "bowler_name": bowler.name if bowler else "AI Bowler",
        }

    def _pick_ai_shot(self, delivery: dict[str, Any]) -> tuple[int, float, float, float, bool]:
        inn = self.current_innings
        assert inn is not None
        ai_skill = self.diff_profile["ai_bat_skill"]
        batter = inn.batters[inn.striker_idx]
        skill_norm = _clamp((batter.batting_rating / 82.0) * ai_skill, 0.65, 1.32)

        balls_left = max(1, self.max_balls - inn.legal_balls)
        req_rate = 0.0
        if self.current_innings_num == 2 and self.target is not None:
            needed = max(0, self.target - inn.score)
            req_rate = (needed / balls_left) * 6.0

        loft = False
        if req_rate >= 11 or balls_left <= 6:
            shot_weights = [16, 16, 20, 12, 32, 4]
            power = self.rng.uniform(1.38, 1.88)
            loft = self.rng.random() < 0.58
        elif req_rate >= 7.5:
            shot_weights = [22, 22, 18, 14, 16, 8]
            power = self.rng.uniform(1.08, 1.55)
            loft = self.rng.random() < 0.28
        else:
            shot_weights = [26, 24, 15, 14, 9, 12]
            power = self.rng.uniform(0.85, 1.32)
            loft = self.rng.random() < 0.14

        shot_id = self.rng.choices([1, 2, 3, 4, 5, 6], weights=shot_weights)[0]
        aim = self.rng.uniform(-1.5, 1.5)
        timing = _clamp(self.rng.gauss(0.67 * skill_norm, 0.21), 0.10, 0.99)
        return shot_id, aim, power, timing, loft

    def _pick_next_ai_bowler(self, inn: InningsState) -> int:
        candidates = [i for i in range(len(inn.bowlers)) if i != inn.last_bowler_idx]
        if not candidates:
            return 0
        candidates.sort(
            key=lambda i: (inn.bowlers[i].balls, -inn.bowlers[i].bowling_rating, -inn.bowlers[i].stamina)
        )
        return self.rng.choice(candidates[: min(3, len(candidates))])

    def _build_drs_tracking(
        self,
        dismissal_type: str,
        delivery: dict[str, Any],
        *,
        side: str = "batting",
        batter_name: str = "",
        bowler_name: str = "",
    ) -> dict[str, Any]:
        """Generate realistic Hawk-Eye / UltraEdge data for LBW & caught-behind appeals."""
        pitching_x = delivery["line"]
        pitching = (
            "OUTSIDE LEG"
            if pitching_x > 0.85
            else "OUTSIDE OFF"
            if pitching_x < -0.85
            else "IN LINE"
        )
        impact_x = pitching_x + delivery.get("swing", 0.0) * 0.65
        impact = "OUTSIDE OFF" if abs(impact_x) > 0.72 and impact_x < 0 else "IN LINE"
        wickets_x = impact_x + delivery.get("swing", 0.0) * 0.5

        if side == "bowling":
            original_decision = "NOT OUT"
            if dismissal_type == "lbw":
                if pitching != "OUTSIDE LEG" and abs(wickets_x) <= 0.42:
                    verdict = "OVERTURNED"
                    wickets = "HITTING"
                elif abs(wickets_x) <= 0.66:
                    verdict = "UMPIRES_CALL"
                    wickets = "UMPIRES CALL"
                else:
                    verdict = "UPHELD"
                    wickets = "MISSING"
                ultraedge = False
            else:
                ultraedge = self.rng.random() < 0.38
                verdict = "OVERTURNED" if ultraedge else "UPHELD"
                wickets = "EDGE DETECTED" if ultraedge else "FLAT LINE"
        else:
            original_decision = "OUT"
            if dismissal_type == "lbw":
                if pitching == "OUTSIDE LEG":
                    verdict = "OVERTURNED"
                    wickets = "MISSING"
                elif abs(wickets_x) <= 0.42:
                    verdict = "UPHELD"
                    wickets = "HITTING"
                elif abs(wickets_x) <= 0.66:
                    verdict = "UMPIRES_CALL"
                    wickets = "UMPIRES CALL"
                else:
                    verdict = "OVERTURNED"
                    wickets = "MISSING"
                ultraedge = False
                if verdict == "UPHELD" and self.rng.random() < 0.22:
                    verdict = "OVERTURNED"
                    wickets = "MISSING"
            else:
                ultraedge = self.rng.random() < 0.72
                verdict = "UPHELD" if ultraedge else "OVERTURNED"
                wickets = "EDGE DETECTED" if ultraedge else "FLAT LINE"

        return {
            "eligible": dismissal_type in ("lbw", "caught"),
            "side": side,
            "original_decision": original_decision,
            "dismissal_type": dismissal_type,
            "batter_name": batter_name,
            "bowler_name": bowler_name,
            "delivery_name": delivery.get("name", ""),
            "speed_kph": delivery.get("speed_kph", 135),
            "bounce_line": delivery["line"],
            "bounce_length": delivery["length"],
            "pitching": pitching,
            "impact": impact,
            "wickets": wickets,
            "ultraedge_spike": ultraedge,
            "verdict": verdict,
            "line_x": round(wickets_x, 2),
        }

    def _build_trajectory(
        self,
        shot_spec: dict[str, Any],
        aim: float,
        runs: int,
        is_wicket: bool,
        dismissal_type: str,
        is_wide: bool,
        delivery: dict[str, Any],
        loft: bool,
    ) -> dict[str, Any]:
        base_angle = _clamp(shot_spec["base_angle"] + (aim * 0.28), -1.65, 1.65)
        bounce_factor = self.pitch_profile["bounce"]
        if dismissal_type in ("bowled", "lbw", "stumped"):
            return {
                "hit": False,
                "angle": 0.0,
                "distance": 0.0,
                "max_height": round(1.1 * bounce_factor, 2),
                "hang_time": 0.45,
                "bounce_line": delivery["line"],
                "bounce_length": delivery["length"],
                "swing": delivery.get("swing", 0.0),
                "stumps_broken": dismissal_type in ("bowled", "stumped"),
                "caught": False,
                "loft": False,
            }
        if is_wide:
            return {
                "hit": False,
                "angle": 0.42 if delivery["line"] > 0 else -0.42,
                "distance": 4.2,
                "max_height": 1.1,
                "hang_time": 0.42,
                "bounce_line": delivery["line"],
                "bounce_length": delivery["length"],
                "swing": delivery.get("swing", 0.0),
                "stumps_broken": False,
                "caught": False,
                "loft": False,
            }
        if dismissal_type == "caught":
            # Catch must always occur strictly inside the ground (inside 50m boundary rope)
            dist = self.rng.uniform(16.0, 42.0)
            height = self.rng.uniform(5.5, 13.0)
            return {
                "hit": True,
                "angle": round(base_angle, 3),
                "distance": round(dist, 1),
                "max_height": round(height, 1),
                "hang_time": round(self.rng.uniform(1.18, 1.65), 2),
                "bounce_line": delivery["line"],
                "bounce_length": delivery["length"],
                "swing": delivery.get("swing", 0.0),
                "stumps_broken": False,
                "caught": True,
                "loft": True,
            }
        if runs == 6:
            # Six must strictly cross the 50m boundary rope even from the batting crease (-11.2m)
            dist = self.rng.uniform(66.0, 84.0)
            height = self.rng.uniform(15.0, 24.0)
            hang = self.rng.uniform(1.55, 1.98)
        elif runs == 4:
            # Four must reach & cross the 50m boundary rope
            dist = self.rng.uniform(61.5, 65.5)
            height = self.rng.uniform(5.5, 9.2) if loft else self.rng.uniform(1.4, 3.6)
            hang = self.rng.uniform(1.18, 1.45)
        elif runs == 3:
            dist = self.rng.uniform(38.0, 47.0)
            height = self.rng.uniform(2.4, 6.2)
            hang = self.rng.uniform(1.18, 1.40)
        elif runs == 2:
            dist = self.rng.uniform(27.0, 38.0)
            height = self.rng.uniform(1.8, 5.2)
            hang = self.rng.uniform(1.02, 1.25)
        elif runs == 1:
            dist = self.rng.uniform(15.0, 27.0)
            height = self.rng.uniform(1.2, 3.4)
            hang = self.rng.uniform(0.84, 1.05)
        else:
            dist = self.rng.uniform(3.5, 13.0) if not is_wicket else 2.2
            height = self.rng.uniform(0.8, 2.0)
            hang = self.rng.uniform(0.55, 0.78)

        return {
            "hit": runs > 0 or dismissal_type == "run_out" or shot_spec["id"] == 6 or dist > 3.5,
            "angle": round(base_angle, 3),
            "distance": round(dist, 1),
            "max_height": round(height, 1),
            "hang_time": round(hang, 2),
            "bounce_line": delivery["line"],
            "bounce_length": delivery["length"],
            "swing": delivery.get("swing", 0.0),
            "stumps_broken": False,
            "caught": False,
            "loft": bool(loft or shot_spec["loft"] >= 0.45),
        }

    def _resolve_delivery(
        self,
        *,
        delivery: dict[str, Any],
        shot_id: int,
        aim: float,
        power: float,
        timing: float,
        loft: bool,
        is_player_batting: bool,
        forced_wide: bool = False,
        forced_no_ball: bool = False,
    ) -> dict[str, Any]:
        inn = self.current_innings
        if not inn:
            raise ValueError("Match has not started.")
        if self.status != "live":
            raise ValueError(f"Cannot play a ball in status '{self.status}'.")

        self._pending_drs_ctx = None
        shot_id = int(shot_id) if int(shot_id) in SHOT_CATALOG else 1
        shot_spec = SHOT_CATALOG[shot_id]
        del_spec = DELIVERY_CATALOG[int(delivery["delivery_id"])]
        field_spec = FIELD_PRESETS.get(self.field_preset, FIELD_PRESETS["balanced"])

        power = _clamp(float(power), 0.5, 2.0)
        aim = _clamp(float(aim), -2.0, 2.0)
        timing = _clamp(float(timing), 0.0, 1.0)

        striker = inn.batters[inn.striker_idx]
        bowler = inn.bowlers[inn.current_bowler_idx]
        was_free_hit = inn.free_hit

        is_wide = forced_wide or (abs(delivery["line"]) >= 1.94 and not is_player_batting)
        is_no_ball = forced_no_ball or (not is_wide and self.rng.random() < 0.015 and is_player_batting)

        # Record bounce location on pitch map even for wides
        inn.pitch_map.append(
            {
                "line": delivery["line"],
                "length": delivery["length"],
                "type": del_spec["type"],
                "outcome": "Wd" if is_wide else "",
            }
        )

        if is_wide and not is_no_ball:
            inn.score += 1
            inn.wides += 1
            inn.partnership_runs += 1
            inn.current_over_runs_total += 1
            bowler.runs_conceded += 1
            bowler.wides += 1
            bowler.current_over_runs += 1
            token = "Wd"
            inn.last_balls.append(token)
            inn.current_over.append(token)
            comm = wide_commentary(bowler.name)
            event = {
                "type": "ball",
                "runs": 0,
                "extra_runs": 1,
                "total_runs": 1,
                "extra_type": "wide",
                "is_wicket": False,
                "dismissal_type": "",
                "dismissal_text": "",
                "token": token,
                "umpire_signal": "WIDE",
                "shot_name": "Leave",
                "delivery_name": del_spec["name"],
                "speed_kph": delivery["speed_kph"],
                "timing": round(timing, 2),
                "timing_label": "WIDE",
                "batter_name": striker.name,
                "bowler_name": bowler.name,
                **comm,
                "drs_available": False,
                "trajectory": self._build_trajectory(
                    shot_spec, aim, 0, False, "", True, delivery, False
                ),
            }
            inn.timeline.append(event)
            self._check_match_end(inn, over_just_finished=False)
            self.last_event = event
            if self.status == "live" and self.player_is_batting():
                self.pending_delivery = self._create_ai_delivery()
            return event

        # Condition modifiers (Pitch + Weather + Batter confidence + Bowler stamina)
        pitch_edge_mult = (
            self.pitch_profile["pace_mult"]
            if del_spec["type"] == "pace"
            else self.pitch_profile["spin_mult"]
        )
        dew_penalty = self.weather_profile["dew_grip_penalty"] if del_spec["type"] == "spin" else 0.0
        bat_edge = (striker.batting_rating - bowler.bowling_rating * bowler.stamina) / 100.0
        conf_bonus = (striker.confidence - 0.42) * 0.14
        loft_penalty = -0.05 if loft else 0.0

        eff_timing = _clamp(
            timing
            + shot_spec["timing_bonus"]
            + self.pitch_profile["bat_bonus"]
            + dew_penalty
            + bat_edge * 0.25
            + conf_bonus
            + loft_penalty
            + (0.04 if is_player_batting and self.difficulty == "rookie" else 0.0)
            - (0.04 if is_player_batting and self.difficulty == "legend" else 0.0),
            0.0,
            1.0,
        )

        # Length/line matchup
        matchup = 0.0
        if shot_id == 3 and delivery["length"] < 0.44:
            matchup += 0.14
        elif shot_id in (1, 2) and delivery["length"] >= 0.56:
            matchup += 0.10
        elif shot_id == 4 and delivery["line"] < -0.45:
            matchup += 0.12
        elif shot_id == 5 and delivery["length"] >= 0.72 and del_spec["id"] == 1:
            matchup -= 0.16
        elif shot_id == 6:
            matchup += 0.12

        eff_timing = _clamp(eff_timing + matchup, 0.0, 1.0)
        on_stumps = abs(delivery["line"]) <= 0.72
        eff_loft = bool(loft or shot_spec["loft"] >= 0.45)
        power_score = eff_timing * power * shot_spec["power_mult"] * self.weather_profile["outfield_mult"]
        if loft:
            power_score *= 1.18

        runs = 0
        is_wicket = False
        dismissal_type = ""
        dismissal_text = ""

        risk_mult = self.diff_profile["wicket_risk_mult"] if is_player_batting else 1.0
        field_catch_mult = field_spec["catch_mult"] if eff_loft else field_spec["edge_catch_mult"]
        wicket_chance = (
            shot_spec["risk"]
            * (1.34 if loft else 1.0)
            * del_spec["wicket_mult"]
            * pitch_edge_mult
            * field_catch_mult
            * risk_mult
            * (1.26 - eff_timing * 1.12)
        )
        if eff_timing < 0.24:
            wicket_chance += 0.34 if on_stumps else 0.10
        elif eff_timing < 0.38:
            wicket_chance += 0.14 if on_stumps else 0.05
        elif eff_timing > 0.85:
            wicket_chance *= 0.14

        if shot_id == 6 and not loft:
            wicket_chance *= 0.22

        can_be_out_primary = not (was_free_hit or is_no_ball)

        if can_be_out_primary and self.rng.random() < _clamp(wicket_chance, 0.0, 0.64):
            is_wicket = True
            fielder = self.rng.choice(
                [b.name for b in inn.bowlers if b.name != bowler.name] or ["Fielder"]
            )
            if eff_timing < 0.30 and on_stumps:
                if del_spec["id"] == 5 and self.rng.random() < 0.36:
                    dismissal_type = "stumped"
                    dismissal_text = f"st Wicketkeeper b {bowler.name}"
                elif delivery["length"] > 0.44 and self.rng.random() < 0.42:
                    dismissal_type = "lbw"
                    dismissal_text = f"lbw b {bowler.name}"
                else:
                    dismissal_type = "bowled"
                    dismissal_text = f"b {bowler.name}"
            elif eff_loft or eff_timing >= 0.34:
                dismissal_type = "caught"
                dismissal_text = f"c {fielder} b {bowler.name}"
            else:
                dismissal_type = "run_out"
                dismissal_text = f"run out ({fielder})"
        else:
            run_factor = power_score * del_spec["run_mult"]
            boundary_cutoff = 1.16 * (1.0 + (field_spec["boundary_stop"] - 1.0) * 0.45)
            if shot_id == 6 and not loft:
                runs = 0 if self.rng.random() < 0.72 else 1
            elif eff_timing < 0.22:
                runs = 0
            elif run_factor >= 1.52 and (eff_loft or eff_timing >= 0.85):
                runs = 6
            elif run_factor >= boundary_cutoff:
                runs = 4
            elif run_factor >= 0.92:
                runs = self.rng.choices([1, 2, 3, 4], weights=[28, 38, 12, 22])[0]
            elif run_factor >= 0.65:
                runs = self.rng.choices([0, 1, 2], weights=[22, 54, 24])[0]
            elif run_factor >= 0.40:
                runs = self.rng.choices([0, 1], weights=[56, 44])[0]
            else:
                runs = 0

            if runs in (1, 2) and self.rng.random() < 0.012:
                is_wicket = True
                runs = 0
                dismissal_type = "run_out"
                dismissal_text = "run out (direct hit)"

        # Update confidence & stamina
        if not is_wicket:
            if runs >= 4:
                striker.confidence = min(1.0, striker.confidence + 0.14)
            elif runs > 0:
                striker.confidence = min(1.0, striker.confidence + 0.05)
            else:
                striker.confidence = max(0.28, striker.confidence - 0.02)
        bowler.stamina = max(0.72, bowler.stamina - (0.028 if del_spec["type"] == "pace" else 0.016))

        if eff_timing >= 0.84:
            timing_label = "PERFECT!"
        elif eff_timing >= 0.62:
            timing_label = "GOOD"
        elif eff_timing >= 0.38:
            timing_label = "EARLY / LATE"
        else:
            timing_label = "MISTIMED"

        extra_runs = 1 if is_no_ball else 0
        total_runs = runs + extra_runs

        prev_striker_runs = striker.runs
        striker.runs += runs
        if runs == 4:
            striker.fours += 1
        elif runs == 6:
            striker.sixes += 1

        if not is_no_ball:
            striker.balls += 1
            inn.legal_balls += 1
            bowler.balls += 1
            inn.partnership_balls += 1
            inn.free_hit = False
        else:
            inn.no_balls += 1
            bowler.no_balls += 1
            inn.free_hit = True

        # Detect individual 50 (Half-Century) and 100 (Century) milestones strictly once per player
        milestone_event: dict[str, Any] | None = None
        if runs > 0 and not is_wicket:
            if prev_striker_runs < 100 <= striker.runs and f"{striker.name}:100" not in inn.milestones_hit:
                inn.milestones_hit.add(f"{striker.name}:100")
                inn.milestones_hit.add(f"{striker.name}:50")
                m_comm = century_commentary(
                    striker.name, striker.balls, striker.fours, striker.sixes
                )
                milestone_event = {
                    "type": "hundred",
                    "runs_milestone": 100,
                    "title": "HUNDRED! A MAGNIFICENT CENTURY!",
                    "batter": striker.name,
                    "team": inn.batting_team,
                    "runs": striker.runs,
                    "balls": striker.balls,
                    "fours": striker.fours,
                    "sixes": striker.sixes,
                    "strike_rate": strike_rate(striker.runs, striker.balls),
                    "duration_ms": 2800,
                    **m_comm,
                }
            elif prev_striker_runs < 50 <= striker.runs and f"{striker.name}:50" not in inn.milestones_hit:
                inn.milestones_hit.add(f"{striker.name}:50")
                m_comm = half_century_commentary(
                    striker.name, striker.balls, striker.fours, striker.sixes
                )
                milestone_event = {
                    "type": "fifty",
                    "runs_milestone": 50,
                    "title": "FIFTY! WHAT A BRILLIANT INNINGS!",
                    "batter": striker.name,
                    "team": inn.batting_team,
                    "runs": striker.runs,
                    "balls": striker.balls,
                    "fours": striker.fours,
                    "sixes": striker.sixes,
                    "strike_rate": strike_rate(striker.runs, striker.balls),
                    "duration_ms": 2600,
                    **m_comm,
                }

        inn.score += total_runs
        inn.partnership_runs += total_runs
        inn.current_over_runs_total += total_runs
        bowler.runs_conceded += total_runs
        bowler.current_over_runs += total_runs

        prev_striker_idx = inn.striker_idx
        prev_partnership = (inn.partnership_runs, inn.partnership_balls)

        drs_available = False
        drs_side = ""
        appeal_type = ""
        is_hat_trick = False
        consecutive_wickets = 0
        if is_wicket:
            inn.wickets += 1
            inn.current_over_wickets += 1
            if dismissal_type != "run_out":
                bowler.wickets += 1
                if not is_no_ball:
                    if inn.last_wicket_bowler == bowler.name:
                        inn.consecutive_bowler_wickets += 1
                    else:
                        inn.consecutive_bowler_wickets = 1
                        inn.last_wicket_bowler = bowler.name
                    consecutive_wickets = inn.consecutive_bowler_wickets
                    is_hat_trick = consecutive_wickets >= 3
            else:
                inn.consecutive_bowler_wickets = 0
                inn.last_wicket_bowler = ""
            striker.is_out = True
            striker.dismissal = dismissal_text
            inn.fall_of_wickets.append(
                {
                    "wicket": inn.wickets,
                    "score": inn.score,
                    "overs": overs_text(inn.legal_balls),
                    "batter": striker.name,
                }
            )
            token = "W" if not is_no_ball else "W+nb"
            umpire_signal = "OUT"
            tracking = self._build_drs_tracking(
                dismissal_type if dismissal_type in ("lbw", "caught") else "lbw",
                delivery,
                side="batting",
                batter_name=striker.name,
                bowler_name=bowler.name,
            )
            self.last_ball_tracking = tracking
            if dismissal_type in ("lbw", "caught") and inn.batting_reviews_left > 0 and is_player_batting:
                drs_available = True
                drs_side = "batting"
                self._pending_drs_ctx = {
                    "side": "batting",
                    "striker_idx": prev_striker_idx,
                    "bowler_idx": inn.current_bowler_idx,
                    "dismissal_type": dismissal_type,
                    "prev_partnership": prev_partnership,
                    "tracking": tracking,
                }
        else:
            if not is_no_ball:
                inn.consecutive_bowler_wickets = 0
                inn.last_wicket_bowler = ""
            token = f"{runs}nb" if is_no_ball else ("•" if runs == 0 else str(runs))
            if is_no_ball:
                umpire_signal = "NO_BALL"
            elif runs == 6:
                umpire_signal = "SIX"
            elif runs == 4:
                umpire_signal = "FOUR"
            else:
                umpire_signal = ""

            preview_type = "lbw" if on_stumps else "caught"
            tracking = self._build_drs_tracking(
                preview_type,
                delivery,
                side="bowling",
                batter_name=striker.name,
                bowler_name=bowler.name,
            )
            self.last_ball_tracking = tracking
            # Close NOT OUT appeal when player is bowling & batter misses/defends tightly
            if (
                not is_player_batting
                and not (was_free_hit or is_no_ball)
                and runs == 0
                and inn.bowling_reviews_left > 0
                and (on_stumps or eff_timing < 0.62)
            ):
                drs_available = True
                drs_side = "bowling"
                appeal_type = preview_type
                self._pending_drs_ctx = {
                    "side": "bowling",
                    "striker_idx": prev_striker_idx,
                    "bowler_idx": inn.current_bowler_idx,
                    "dismissal_type": appeal_type,
                    "prev_partnership": prev_partnership,
                    "tracking": tracking,
                }

        # Annotate pitch map outcome
        inn.pitch_map[-1]["outcome"] = token

        traj = self._build_trajectory(
            shot_spec, aim, runs, is_wicket, dismissal_type, False, delivery, eff_loft
        )
        if traj["hit"] and (runs > 0 or dismissal_type == "caught"):
            inn.wagon_wheel.append(
                {
                    "angle": traj["angle"],
                    "distance": traj["distance"],
                    "runs": runs,
                    "is_wicket": is_wicket,
                    "shot": shot_spec["short"],
                    "batter": striker.name,
                }
            )

        inn.last_balls.append(token)
        inn.current_over.append(token)

        comm = ball_commentary(
            self.rng,
            batter=striker.name,
            bowler=bowler.name,
            shot_id=shot_id,
            shot_name=shot_spec["name"],
            delivery_id=del_spec["id"],
            delivery_name=del_spec["name"],
            runs=runs,
            loft=loft,
            is_wicket=is_wicket,
            dismissal_type=dismissal_type,
            dismissal_text=dismissal_text,
            is_no_ball=is_no_ball,
        )
        if is_hat_trick:
            comm = hat_trick_commentary(bowler.name, striker.name, consecutive_wickets)

        if is_wicket:
            inn.partnership_runs = 0
            inn.partnership_balls = 0
            if inn.wickets < 10 and inn.next_batter_idx < len(inn.batters):
                inn.striker_idx = inn.next_batter_idx
                inn.next_batter_idx += 1
        elif runs % 2 == 1:
            inn.swap_strike()

        over_just_finished = (not is_no_ball) and inn.legal_balls > 0 and (inn.legal_balls % 6 == 0)
        if over_just_finished:
            if bowler.current_over_runs == 0:
                bowler.maidens += 1
            bowler.current_over_runs = 0
            inn.over_summaries.append(
                {
                    "over": inn.legal_balls // 6,
                    "runs": inn.current_over_runs_total,
                    "wickets": inn.current_over_wickets,
                    "score": inn.score,
                    "bowler": bowler.name,
                }
            )
            inn.current_over_runs_total = 0
            inn.current_over_wickets = 0
            inn.last_bowler_idx = inn.current_bowler_idx
            inn.swap_strike()
            inn.current_over = []

        event = {
            "type": "ball",
            "runs": runs,
            "extra_runs": extra_runs,
            "total_runs": total_runs,
            "extra_type": "no_ball" if is_no_ball else "",
            "is_wicket": is_wicket,
            "is_hat_trick": is_hat_trick,
            "consecutive_wickets": consecutive_wickets,
            "dismissal_type": dismissal_type,
            "dismissal_text": dismissal_text,
            "token": token,
            "umpire_signal": umpire_signal,
            "shot_id": shot_id,
            "shot_name": f"Lofted {shot_spec['name']}" if loft else shot_spec["name"],
            "loft": loft,
            "delivery_name": del_spec["name"],
            "speed_kph": delivery["speed_kph"],
            "timing": round(eff_timing, 2),
            "timing_label": timing_label,
            "batter_name": striker.name,
            "bowler_name": bowler.name,
            "over_complete": over_just_finished,
            "free_hit_next": inn.free_hit,
            "drs_available": drs_available,
            "drs_side": drs_side,
            "appeal_type": appeal_type,
            "milestone": milestone_event,
            **comm,
            "trajectory": traj,
        }
        inn.timeline.append(event)
        self.last_event = event

        self._check_match_end(inn, over_just_finished=over_just_finished)

        if self.status == "live" and self.player_is_batting():
            self.pending_delivery = self._create_ai_delivery()
        elif self.status == "live":
            self.pending_delivery = None

        return event

    def request_drs_review(self) -> dict[str, Any]:
        """Challenge OUT (Batting) or NOT OUT close appeal (Bowling) via Hawk-Eye / UltraEdge."""
        inn = self.current_innings
        ctx = self._pending_drs_ctx
        if not inn or not ctx:
            raise ValueError("No eligible dismissal or appeal available for DRS review.")

        side = ctx.get("side", "batting")
        if side == "bowling" and inn.bowling_reviews_left <= 0:
            raise ValueError("No bowling DRS reviews remaining in this innings.")
        if side == "batting" and inn.batting_reviews_left <= 0:
            raise ValueError("No batting DRS reviews remaining in this innings.")

        tracking = ctx["tracking"]
        verdict = tracking["verdict"]
        self._pending_drs_ctx = None
        batter = inn.batters[ctx["striker_idx"]]
        bowler = inn.bowlers[ctx["bowler_idx"]]

        if side == "bowling":
            if verdict == "OVERTURNED":
                # Umpire's NOT OUT overturned -> WICKET AWARDED!
                dtype = ctx.get("dismissal_type", "lbw")
                dtext = f"lbw b {bowler.name}" if dtype == "lbw" else f"c Wicketkeeper b {bowler.name}"
                inn.wickets += 1
                bowler.wickets += 1
                batter.is_out = True
                batter.dismissal = dtext
                inn.fall_of_wickets.append(
                    {
                        "wicket": inn.wickets,
                        "score": inn.score,
                        "overs": overs_text(inn.legal_balls),
                        "batter": batter.name,
                    }
                )
                inn.partnership_runs = 0
                inn.partnership_balls = 0
                if inn.last_balls:
                    inn.last_balls[-1] = "W"
                if inn.current_over:
                    inn.current_over[-1] = "W"
                if inn.pitch_map:
                    inn.pitch_map[-1]["outcome"] = "W"
                if inn.wickets < 10 and inn.next_batter_idx < len(inn.batters):
                    if inn.striker_idx == ctx["striker_idx"]:
                        inn.striker_idx = inn.next_batter_idx
                    else:
                        inn.non_striker_idx = inn.next_batter_idx
                    inn.next_batter_idx += 1
                self._check_match_end(inn, over_just_finished=False)
            elif verdict != "UMPIRES_CALL":
                inn.bowling_reviews_left -= 1
            reviews_left = inn.bowling_reviews_left
            umpire_sig = "OUT" if verdict == "OVERTURNED" else "NOT_OUT"
        else:
            if verdict == "OVERTURNED":
                batter.is_out = False
                batter.dismissal = "not out"
                inn.wickets = max(0, inn.wickets - 1)
                bowler.wickets = max(0, bowler.wickets - 1)
                if inn.fall_of_wickets:
                    inn.fall_of_wickets.pop()
                if inn.next_batter_idx > 2 and inn.striker_idx != ctx["striker_idx"]:
                    inn.next_batter_idx -= 1
                inn.striker_idx = ctx["striker_idx"]
                inn.partnership_runs, inn.partnership_balls = ctx["prev_partnership"]
                if inn.last_balls:
                    inn.last_balls[-1] = "•"
                if inn.current_over:
                    inn.current_over[-1] = "•"
                if inn.pitch_map:
                    inn.pitch_map[-1]["outcome"] = "•"
                if self.status == "innings_break" and inn.legal_balls < self.max_balls:
                    self.status = "live"
                    self.pending_delivery = self._create_ai_delivery()
                elif self.status == "finished" and inn.legal_balls < self.max_balls:
                    self.status = "live"
                    self.winner = ""
                    self.result = ""
                    self.pending_delivery = self._create_ai_delivery()
            elif verdict != "UMPIRES_CALL":
                inn.batting_reviews_left -= 1
            reviews_left = inn.batting_reviews_left
            umpire_sig = "NOT_OUT" if verdict == "OVERTURNED" else "OUT"

        comm = drs_commentary(verdict, batter.name, reviews_left, side=side, bowler=bowler.name)
        result = {
            **tracking,
            **comm,
            "side": side,
            "reviews_remaining": reviews_left,
            "batting_reviews_left": inn.batting_reviews_left,
            "bowling_reviews_left": inn.bowling_reviews_left,
        }
        inn.drs_history.append(
            {
                "over": overs_text(inn.legal_balls),
                "side": side,
                "batter": batter.name,
                "bowler": bowler.name,
                "original": tracking["original_decision"],
                "verdict": verdict,
                "wickets": tracking["wickets"],
            }
        )
        self.last_ball_tracking = result
        self.last_event = {
            "type": "drs",
            **comm,
            "drs": result,
            "umpire_signal": umpire_sig,
        }
        return result

    def _check_match_end(self, inn: InningsState, *, over_just_finished: bool) -> None:
        if inn.number == 1:
            if inn.legal_balls >= self.max_balls or inn.wickets >= 10:
                self.target = inn.score + 1
                self.status = "innings_break"
                self.pending_delivery = None
                return
        else:
            assert self.target is not None and self.innings_1 is not None
            if inn.score >= self.target:
                wkts_left = 10 - inn.wickets
                self.winner = inn.batting_team
                self.result = f"{self.winner} won by {wkts_left} {'wicket' if wkts_left == 1 else 'wickets'}"
                self.status = "finished"
                self.pending_delivery = None
                self.calculate_motm()
                return
            if inn.legal_balls >= self.max_balls or inn.wickets >= 10:
                if inn.score == self.innings_1.score:
                    self.winner = ""
                    self.result = "Match Tied!"
                else:
                    margin = self.innings_1.score - inn.score
                    self.winner = self.innings_1.batting_team
                    self.result = f"{self.winner} won by {margin} {'run' if margin == 1 else 'runs'}"
                self.status = "finished"
                self.pending_delivery = None
                self.calculate_motm()
                return

        if over_just_finished:
            if self.player_is_batting():
                inn.current_bowler_idx = self._pick_next_ai_bowler(inn)
                # AI shifts from powerplay to balanced/defensive after powerplay ends
                if not self.is_powerplay():
                    self.field_preset = "balanced" if inn.legal_balls < self.max_balls - 6 else "defensive"
            else:
                self.status = "over_break"

    def play_batting_shot(
        self,
        shot_id: int = 1,
        aim: float = 0.0,
        power: float = 1.2,
        timing: float = 0.75,
        loft: bool = False,
    ) -> dict[str, Any]:
        if not self.player_is_batting():
            raise ValueError("It is currently the player's bowling innings.")
        delivery = self.pending_delivery or self._create_ai_delivery()
        return self._resolve_delivery(
            delivery=delivery,
            shot_id=shot_id,
            aim=aim,
            power=power,
            timing=timing,
            loft=bool(loft),
            is_player_batting=True,
        )

    def bowl_delivery(
        self,
        delivery_id: int = 2,
        line: float = 0.0,
        length: float = 0.56,
        release_timing: float = 0.80,
    ) -> dict[str, Any]:
        if self.player_is_batting():
            raise ValueError("It is currently the player's batting innings.")
        inn = self.current_innings
        if not inn:
            raise ValueError("Match has not started.")
        delivery_id = int(delivery_id) if int(delivery_id) in DELIVERY_CATALOG else 2
        spec = DELIVERY_CATALOG[delivery_id]
        bowler = inn.bowlers[inn.current_bowler_idx]

        line = _clamp(float(line), -2.4, 2.4)
        length = _clamp(float(length), 0.12, 0.96)
        release_timing = _clamp(float(release_timing), 0.0, 1.0)

        forced_wide = abs(line) >= 2.05
        forced_no_ball = release_timing < 0.12

        swing_mult = self.weather_profile["swing_mult"]
        pitch_mult = (
            self.pitch_profile["pace_mult"]
            if spec["type"] == "pace"
            else self.pitch_profile["spin_mult"]
        )
        delivery = {
            "delivery_id": delivery_id,
            "name": spec["name"],
            "short": spec["short"],
            "type": spec["type"],
            "line": round(line, 2),
            "length": round(length, 2),
            "speed_kph": int(
                spec["speed_kph"] + (release_timing - 0.5) * 10 - (1 - bowler.stamina) * 6
            ),
            "swing": round(spec["swing"] * swing_mult * pitch_mult, 3),
            "bowler_name": bowler.name,
        }

        shot_id, aim, power, ai_timing, ai_loft = self._pick_ai_shot(delivery)
        ai_timing = _clamp(ai_timing - (release_timing - 0.65) * 0.38, 0.08, 0.98)

        return self._resolve_delivery(
            delivery=delivery,
            shot_id=shot_id,
            aim=aim,
            power=power,
            timing=ai_timing,
            loft=ai_loft,
            is_player_batting=False,
            forced_wide=forced_wide,
            forced_no_ball=forced_no_ball,
        )

    def simulate_ball(self) -> dict[str, Any]:
        if self.status == "over_break" and self.current_innings:
            self.current_innings.current_bowler_idx = self._pick_next_ai_bowler(self.current_innings)
            self.status = "live"
        if self.status == "innings_break":
            self.start_second_innings()
        delivery = self._create_ai_delivery()
        shot_id, aim, power, ai_timing, ai_loft = self._pick_ai_shot(delivery)
        return self._resolve_delivery(
            delivery=delivery,
            shot_id=shot_id,
            aim=aim,
            power=power,
            timing=ai_timing,
            loft=ai_loft,
            is_player_batting=False,
        )

    def simulate_rest_of_innings(self) -> dict[str, Any]:
        target_inn = self.current_innings_num
        steps = 0
        while (
            self.status in ("live", "over_break")
            and self.current_innings_num == target_inn
            and steps < 250
        ):
            self.simulate_ball()
            steps += 1
        return self.to_dict()

    def calculate_motm(self) -> tuple[str, str]:
        scores: dict[tuple[str, str], dict[str, Any]] = {}
        for inn in (self.innings_1, self.innings_2):
            if not inn:
                continue
            for b in inn.batters:
                if b.balls > 0 or b.runs > 0:
                    key = (inn.batting_team, b.name)
                    rec = scores.setdefault(
                        key, {"pts": 0.0, "runs": 0, "balls": 0, "wkts": 0, "conceded": 0}
                    )
                    rec["runs"] += b.runs
                    rec["balls"] += b.balls
                    sr_bonus = 6.0 if b.balls >= 6 and strike_rate(b.runs, b.balls) >= 160 else 0.0
                    rec["pts"] += b.runs * 1.15 + b.sixes * 2.5 + b.fours * 1.2 + sr_bonus
                    if inn.batting_team == self.winner:
                        rec["pts"] += 6.0
            for bw in inn.bowlers:
                if bw.balls > 0 or bw.wickets > 0:
                    key = (inn.bowling_team, bw.name)
                    rec = scores.setdefault(
                        key, {"pts": 0.0, "runs": 0, "balls": 0, "wkts": 0, "conceded": 0}
                    )
                    rec["wkts"] += bw.wickets
                    rec["conceded"] += bw.runs_conceded
                    econ_bonus = 8.0 if bw.balls >= 6 and economy_rate(bw.runs_conceded, bw.balls) <= 6.0 else 0.0
                    rec["pts"] += bw.wickets * 24.0 + bw.maidens * 8.0 + econ_bonus
                    if inn.bowling_team == self.winner:
                        rec["pts"] += 6.0

        if not scores:
            self.motm_name = "Team Effort"
            self.motm_summary = ""
            return self.motm_name, self.motm_summary

        (team, name), best = max(scores.items(), key=lambda item: item[1]["pts"])
        parts = []
        if best["runs"] > 0 or best["balls"] > 0:
            parts.append(f"{best['runs']}({best['balls']})")
        if best["wkts"] > 0:
            parts.append(f"{best['wkts']}/{best['conceded']}")
        self.motm_name = name
        self.motm_summary = f"{team} • {' & '.join(parts)}" if parts else team
        return self.motm_name, self.motm_summary

    def analytics_dict(self) -> dict[str, Any]:
        """Return Wagon Wheel, Pitch Map, Manhattan & Worm chart datasets."""
        def _worm(inn: InningsState | None) -> list[dict[str, int]]:
            if not inn:
                return []
            pts = [{"over": 0, "score": 0, "wickets": 0}]
            for o in inn.over_summaries:
                pts.append({"over": o["over"], "score": o["score"], "wickets": o["wickets"]})
            if inn.legal_balls % 6 != 0:
                pts.append(
                    {
                        "over": round(inn.legal_balls / 6.0, 1),
                        "score": inn.score,
                        "wickets": inn.wickets,
                    }
                )
            return pts

        return {
            "innings_1": {
                "team": self.innings_1.batting_team if self.innings_1 else "",
                "wagon_wheel": list(self.innings_1.wagon_wheel) if self.innings_1 else [],
                "pitch_map": list(self.innings_1.pitch_map) if self.innings_1 else [],
                "manhattan": list(self.innings_1.over_summaries) if self.innings_1 else [],
                "worm": _worm(self.innings_1),
            },
            "innings_2": {
                "team": self.innings_2.batting_team if self.innings_2 else "",
                "wagon_wheel": list(self.innings_2.wagon_wheel) if self.innings_2 else [],
                "pitch_map": list(self.innings_2.pitch_map) if self.innings_2 else [],
                "manhattan": list(self.innings_2.over_summaries) if self.innings_2 else [],
                "worm": _worm(self.innings_2),
            },
        }

    def scorecard_dict(self) -> dict[str, Any]:
        return {
            "innings_1": self.innings_1.to_dict() if self.innings_1 else None,
            "innings_2": self.innings_2.to_dict() if self.innings_2 else None,
            "analytics": self.analytics_dict(),
        }

    def to_dict(self) -> dict[str, Any]:
        inn = self.current_innings
        balls_remaining = max(0, self.max_balls - inn.legal_balls) if inn else self.max_balls
        runs_needed = None
        req_rate = None
        projected = None

        if inn:
            if self.current_innings_num == 1:
                if inn.legal_balls > 0:
                    projected = int(round((inn.score / inn.legal_balls) * self.max_balls))
            elif self.target is not None:
                runs_needed = max(0, self.target - inn.score)
                req_rate = (
                    round((runs_needed / balls_remaining) * 6.0, 2)
                    if balls_remaining > 0
                    else 0.0
                )

        field_spec = FIELD_PRESETS.get(self.field_preset, FIELD_PRESETS["balanced"])
        return {
            "match_id": self.match_id,
            "saved_db_id": self.saved_db_id,
            "status": self.status,
            "team_a": self.team_a,
            "team_b": self.team_b,
            "team_a_captain": self._captain_name(self.team_a),
            "team_b_captain": self._captain_name(self.team_b),
            "team_a_meta": FRANCHISE_BY_NAME.get(self.team_a),
            "team_b_meta": FRANCHISE_BY_NAME.get(self.team_b),
            "player_team": self.player_team,
            "player_is_batting": self.player_is_batting(),
            "overs": self.overs,
            "powerplay_overs": self.powerplay_overs,
            "is_powerplay": self.is_powerplay(),
            "max_balls": self.max_balls,
            "balls_remaining": balls_remaining,
            "difficulty": self.difficulty,
            "pitch_type": self.pitch_type,
            "pitch_profile": self.pitch_profile,
            "weather": self.weather,
            "weather_profile": self.weather_profile,
            "field_preset": self.field_preset,
            "field_positions": field_spec["positions"],
            "is_tournament": self.is_tournament,
            "fixture_no": self.fixture_no,
            "toss_winner": self.toss_winner,
            "toss_decision": self.toss_decision,
            "toss_coin": self.toss_coin,
            "toss_call": self.toss_call,
            "bat_first": self.bat_first,
            "bat_second": self.bat_second,
            "innings_number": self.current_innings_num,
            "target": self.target,
            "runs_needed": runs_needed,
            "required_rate": req_rate,
            "projected_score": projected,
            "drs_available": bool(
                self._pending_drs_ctx
                and inn
                and (
                    (self._pending_drs_ctx.get("side") == "bowling" and inn.bowling_reviews_left > 0)
                    or (self._pending_drs_ctx.get("side", "batting") == "batting" and inn.batting_reviews_left > 0)
                )
            ),
            "drs_side": self._pending_drs_ctx.get("side", "") if self._pending_drs_ctx else "",
            "drs_appeal_type": self._pending_drs_ctx.get("dismissal_type", "") if self._pending_drs_ctx else "",
            "last_ball_tracking": self.last_ball_tracking,
            "current_innings": inn.to_dict() if inn else None,
            "innings_1": self.innings_1.to_dict() if self.innings_1 else None,
            "innings_2": self.innings_2.to_dict() if self.innings_2 else None,
            "pending_delivery": self.pending_delivery,
            "last_event": self.last_event,
            "result": self.result,
            "winner": self.winner,
            "motm_name": self.motm_name,
            "motm_summary": self.motm_summary,
        }


def simulate_ai_match(
    team_a: str,
    team_b: str,
    squad_a: list[dict[str, Any]],
    squad_b: list[dict[str, Any]],
    *,
    overs: int = 5,
    difficulty: str = "pro",
    pitch_type: str = "balanced",
    weather: str = "clear",
    is_tournament: bool = True,
    fixture_no: int | None = None,
) -> CricketMatch:
    match = CricketMatch(
        team_a,
        team_b,
        squad_a,
        squad_b,
        player_team=team_a,
        overs=overs,
        difficulty=difficulty,
        pitch_type=pitch_type,
        weather=weather,
        is_tournament=is_tournament,
        fixture_no=fixture_no,
    )
    match.set_toss_direct(random.choice([team_a, team_b]), "bat")
    guard = 0
    while not match.finished and guard < 600:
        match.simulate_ball()
        guard += 1
    return match
