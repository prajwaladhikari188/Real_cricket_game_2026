"""Post-match Awards & Grand Championship Ceremony builder for REAL CRICKET 2026.

Computes every individual match and tournament award strictly from actual
scorecard and SQLite season statistics — never random selections.
"""

from __future__ import annotations

import re
from typing import Any

from .commentary import format_dual
from .config import FRANCHISE_BY_NAME


def _extract_catcher(dismissal: str) -> str:
    """Parse fielder/catcher name from strings like 'c Rohit Paudel b Karan KC' or 'run out (Aarif)'."""
    text = (dismissal or "").strip()
    m_caught = re.match(r"^c\s+(.+?)\s+b\s+", text)
    if m_caught:
        name = m_caught.group(1).strip()
        return "" if name.lower() in ("sub", "wk", "keeper") else name
    m_ro = re.search(r"run out\s*\(([^)]+)\)", text, re.IGNORECASE)
    if m_ro:
        return m_ro.group(1).strip()
    return ""


def _sr(runs: int, balls: int) -> float:
    return round((runs / balls) * 100.0, 1) if balls > 0 else 0.0


def _econ(runs: int, balls: int) -> float:
    return round(runs / (balls / 6.0), 2) if balls > 0 else 99.0


def _overs_str(balls: int) -> str:
    return f"{balls // 6}.{balls % 6}"


def _initials(name: str) -> str:
    parts = [p for p in str(name or "?").split() if p]
    return "".join(p[0].upper() for p in parts[:2]) or "?"


def _team_meta_card(team_name: str) -> dict[str, Any]:
    meta = FRANCHISE_BY_NAME.get(team_name, {})
    short = meta.get("short", "NPL")
    slug = short.lower()
    logo_url = (
        f"/static/logos/{slug}.jpg"
        if slug in ("brk", "chr", "jkb", "kmg", "kry", "lml", "pka", "spr")
        else ""
    )
    jersey_url = (
        f"/static/jerseys/{slug}.jpg"
        if slug in ("brk", "chr", "jkb", "kmg", "lml", "pka", "spr")
        else ""
    )
    return {
        "name": team_name,
        "short": short,
        "primary_color": meta.get("primary", "#1d4ed8"),
        "secondary_color": meta.get("secondary", "#facc15"),
        "captain": meta.get("captain", "Captain"),
        "coach": meta.get("coach", "Head Coach"),
        "stadium": meta.get("stadium", "TU International Ground"),
        "logo_url": logo_url,
        "jersey_url": jersey_url,
    }


def _collect_match_players(innings_list: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    stats: dict[tuple[str, str], dict[str, Any]] = {}
    catch_records: list[dict[str, Any]] = []

    for inn in innings_list:
        if not inn:
            continue
        bat_team = str(inn.get("batting_team", ""))
        bowl_team = str(inn.get("bowling_team", ""))

        for b in inn.get("batters", []):
            name = str(b.get("name", ""))
            if not name:
                continue
            key = (bat_team, name)
            rec = stats.setdefault(
                key,
                {
                    "team": bat_team,
                    "name": name,
                    "initials": _initials(name),
                    "jersey_no": b.get("jersey_no", 7),
                    "role": b.get("role", "Batter"),
                    "runs": 0,
                    "balls": 0,
                    "fours": 0,
                    "sixes": 0,
                    "wickets": 0,
                    "balls_bowled": 0,
                    "runs_conceded": 0,
                    "maidens": 0,
                    "catches": 0,
                    "run_outs": 0,
                    "is_out": False,
                },
            )
            rec["runs"] += int(b.get("runs", 0))
            rec["balls"] += int(b.get("balls", 0))
            rec["fours"] += int(b.get("fours", 0))
            rec["sixes"] += int(b.get("sixes", 0))
            rec["is_out"] = bool(b.get("is_out", False))

            dismissal = str(b.get("dismissal", ""))
            catcher = _extract_catcher(dismissal)
            if catcher:
                fkey = (bowl_team, catcher)
                frec = stats.setdefault(
                    fkey,
                    {
                        "team": bowl_team,
                        "name": catcher,
                        "initials": _initials(catcher),
                        "jersey_no": 12,
                        "role": "Fielder",
                        "runs": 0,
                        "balls": 0,
                        "fours": 0,
                        "sixes": 0,
                        "wickets": 0,
                        "balls_bowled": 0,
                        "runs_conceded": 0,
                        "maidens": 0,
                        "catches": 0,
                        "run_outs": 0,
                        "is_out": False,
                    },
                )
                if dismissal.lower().startswith("c "):
                    frec["catches"] += 1
                    catch_records.append(
                        {"catcher": catcher, "team": bowl_team, "batter": name, "batter_runs": int(b.get("runs", 0))}
                    )
                else:
                    frec["run_outs"] += 1

        for bw in inn.get("bowlers", []):
            name = str(bw.get("name", ""))
            if not name:
                continue
            key = (bowl_team, name)
            rec = stats.setdefault(
                key,
                {
                    "team": bowl_team,
                    "name": name,
                    "initials": _initials(name),
                    "jersey_no": bw.get("jersey_no", 15),
                    "role": bw.get("role", "Bowler"),
                    "runs": 0,
                    "balls": 0,
                    "fours": 0,
                    "sixes": 0,
                    "wickets": 0,
                    "balls_bowled": 0,
                    "runs_conceded": 0,
                    "maidens": 0,
                    "catches": 0,
                    "run_outs": 0,
                    "is_out": False,
                },
            )
            rec["wickets"] += int(bw.get("wickets", 0))
            rec["balls_bowled"] += int(bw.get("balls", 0))
            rec["runs_conceded"] += int(bw.get("runs_conceded", 0))
            rec["maidens"] += int(bw.get("maidens", 0))

    for rec in stats.values():
        rec["sr"] = _sr(rec["runs"], rec["balls"])
        rec["econ"] = _econ(rec["runs_conceded"], rec["balls_bowled"])
        rec["overs"] = _overs_str(rec["balls_bowled"])
        rec["field_involvements"] = rec["catches"] + rec["run_outs"]
        rec["impact"] = round(
            rec["runs"] * 1.15
            + rec["sixes"] * 2.5
            + rec["fours"] * 1.2
            + rec["wickets"] * 24.0
            + rec["maidens"] * 8.0
            + rec["catches"] * 10.0
            + rec["run_outs"] * 12.0,
            2,
        )
    return stats, catch_records


def _award_entry(
    award_id: str,
    title: str,
    icon: str,
    player: dict[str, Any] | None,
    stat_line: str,
    en: str,
    hi: str,
    ne: str,
    *,
    is_final_honor: bool = False,
) -> dict[str, Any]:
    team_name = player.get("team", "") if player else ""
    tmeta = _team_meta_card(team_name) if team_name else {}
    return {
        "id": award_id,
        "title": title,
        "icon": icon,
        "player_name": player.get("name", "—") if player else "—",
        "player_initials": player.get("initials", "?") if player else "?",
        "jersey_no": player.get("jersey_no", 7) if player else 0,
        "team": team_name,
        "team_short": tmeta.get("short", ""),
        "team_logo": tmeta.get("logo_url", ""),
        "team_color": tmeta.get("primary_color", "#1d4ed8"),
        "stat_line": stat_line,
        "is_final_honor": is_final_honor,
        "commentary_en": en,
        "commentary_hi": hi,
        "commentary_ne": ne,
        "commentary": format_dual(ne, hi),
    }


def build_ceremony_package(
    *,
    innings_1: dict[str, Any] | None,
    innings_2: dict[str, Any] | None,
    winner: str,
    result: str,
    motm_name: str = "",
    motm_summary: str = "",
    overs: int = 5,
    fixture_no: int | None = None,
    tournament_name: str = "Nepal Premier League 2026",
    season_leaders: dict[str, Any] | None = None,
    standings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build deterministic post-match ceremony & awards strictly from real match stats."""
    is_final = fixture_no == 32
    team_a = str(innings_1.get("batting_team", "")) if innings_1 else ""
    team_b = str(innings_2.get("batting_team", "")) if innings_2 else ""
    runner_up = (
        team_b if winner == team_a else team_a if winner == team_b else ""
    )

    stats_map, catch_records = _collect_match_players([innings_1, innings_2])
    players = list(stats_map.values())

    # Actual statistical winners (zero randomness!)
    def _pick(pool: list[dict[str, Any]], key_fn) -> dict[str, Any] | None:
        return max(pool, key=key_fn) if pool else None

    motm = next((p for p in players if p["name"] == motm_name), None) or _pick(
        players, lambda p: p["impact"] + (6.0 if p["team"] == winner else 0.0)
    )
    best_bat = _pick([p for p in players if p["balls"] > 0 or p["runs"] > 0], lambda p: (p["runs"], p["sr"], -p["balls"]))
    best_bowl = _pick([p for p in players if p["balls_bowled"] > 0], lambda p: (p["wickets"], -p["econ"], p["maidens"]))
    best_field = _pick([p for p in players if p["field_involvements"] > 0], lambda p: (p["field_involvements"], p["catches"], p["run_outs"]))
    best_ar = _pick(
        [p for p in players if (p["runs"] > 0 or p["balls"] > 0) and p["balls_bowled"] > 0],
        lambda p: (p["runs"] * 1.1 + p["wickets"] * 24.0 + p["catches"] * 8.0),
    )
    most_sixes = _pick([p for p in players if p["sixes"] > 0], lambda p: (p["sixes"], p["runs"]))
    most_fours = _pick([p for p in players if p["fours"] > 0], lambda p: (p["fours"], p["runs"]))
    best_sr = _pick([p for p in players if p["balls"] >= 4], lambda p: (p["sr"], p["runs"]))
    best_econ = _pick([p for p in players if p["balls_bowled"] >= 6], lambda p: (-p["econ"], p["wickets"]))

    best_catch_rec = max(catch_records, key=lambda c: c["batter_runs"]) if catch_records else None
    best_catch_player = (
        next((p for p in players if p["name"] == best_catch_rec["catcher"]), None)
        if best_catch_rec
        else None
    )

    awards: list[dict[str, Any]] = []
    if motm:
        sline = motm_summary or f"{motm['runs']}({motm['balls']}) • {motm['wickets']}/{motm['runs_conceded']}"
        awards.append(_award_entry(
            "motm", "Player of the Match", "🥇", motm, sline,
            f"Player of the Match goes to {motm['name']} of {motm['team']} for a match-defining effort ({sline})!",
            f"प्लेयर ऑफ द मैच का खिताब जाता है {motm['team']} के {motm['name']} को! शानदार प्रदर्शन ({sline}) — स्टेडियम में जोरदार तालियां!",
            f"प्लेयर अफ द म्याच पुरस्कार {motm['team']} का {motm['name']} ले जितेका छन् ({sline})! दर्शकको भव्य ताली!",
        ))
    if best_bat:
        sl = f"{best_bat['runs']} runs ({best_bat['balls']}b, {best_bat['fours']}×4, {best_bat['sixes']}×6, SR {best_bat['sr']})"
        awards.append(_award_entry(
            "best_batter", "Best Batter of the Match", "🏏", best_bat, sl,
            f"Best Batter: {best_bat['name']} ({best_bat['team']}) with {sl}.",
            f"बेस्ट बैटर अवॉर्ड: {best_bat['team']} के {best_bat['name']} — {sl} की बेहतरीन पारी!",
            f"बेस्ट ब्याटर पुरस्कार: {best_bat['team']} का {best_bat['name']} — {sl}!",
        ))
    if best_bowl:
        sl = f"{best_bowl['wickets']}/{best_bowl['runs_conceded']} ({best_bowl['overs']} ov, Econ {best_bowl['econ']})"
        awards.append(_award_entry(
            "best_bowler", "Best Bowler of the Match", "⚾", best_bowl, sl,
            f"Best Bowler: {best_bowl['name']} ({best_bowl['team']}) finishing with {sl}.",
            f"बेस्ट बॉलर अवॉर्ड: {best_bowl['team']} के {best_bowl['name']} — {sl} की घातक गेंदबाजी!",
            f"बेस्ट बलर पुरस्कार: {best_bowl['team']} का {best_bowl['name']} — {sl}!",
        ))
    if best_field:
        sl = f"{best_field['catches']} catch(es) • {best_field['run_outs']} run out(s)"
        awards.append(_award_entry(
            "best_fielder", "Best Fielder", "🧤", best_field, sl,
            f"Best Fielder: {best_field['name']} ({best_field['team']}) — {sl}.",
            f"बेस्ट फील्डर अवॉर्ड: मैदान पर बिजली जैसी फुर्ती दिखाते हुए {best_field['name']} ({sl}) ने जीता पुरस्कार!",
            f"बेस्ट फिल्डर पुरस्कार: उत्कृष्ट फिल्डिङका लागि {best_field['name']} ({sl})!",
        ))
    if best_ar:
        sl = f"{best_ar['runs']}({best_ar['balls']}) & {best_ar['wickets']}/{best_ar['runs_conceded']}"
        awards.append(_award_entry(
            "best_all_rounder", "Best All-Rounder", "⭐", best_ar, sl,
            f"Best All-Rounder: {best_ar['name']} delivering with bat and ball ({sl}).",
            f"बेस्ट ऑलराउंडर: बल्ले और गेंद दोनों से धमाका — {best_ar['name']} ({sl})!",
            f"बेस्ट अलराउन्डर: ब्याट र बल दुवैमा उत्कृष्ट — {best_ar['name']} ({sl})!",
        ))
    if most_sixes:
        sl = f"{most_sixes['sixes']} six(es)"
        awards.append(_award_entry(
            "most_sixes", "Most Sixes (Maximums)", "🚀", most_sixes, sl,
            f"Maximum Sixes Award goes to {most_sixes['name']} with {sl}!",
            f"मोस्ट सिक्स अवॉर्ड: गगनचुंबी छक्कों की बरसात करने वाले {most_sixes['name']} ({most_sixes['sixes']} छक्के)!",
            f"सर्वाधिक छक्का पुरस्कार: {most_sixes['name']} ({most_sixes['sixes']} छक्का)!",
        ))
    if most_fours:
        sl = f"{most_fours['fours']} four(s)"
        awards.append(_award_entry(
            "most_fours", "Most Fours (Boundaries)", "⚡", most_fours, sl,
            f"Most Fours Award goes to {most_fours['name']} with {sl}!",
            f"मोस्ट फोर्स अवॉर्ड: शानदार चौकों के लिए {most_fours['name']} ({most_fours['fours']} चौके)!",
            f"सर्वाधिक चौका पुरस्कार: {most_fours['name']} ({most_fours['fours']} चौका)!",
        ))
    if best_sr:
        sl = f"SR {best_sr['sr']} ({best_sr['runs']} off {best_sr['balls']})"
        awards.append(_award_entry(
            "best_sr", "Best Strike Rate", "🔥", best_sr, sl,
            f"Electric Strike Rate Award: {best_sr['name']} ({sl}).",
            f"बेस्ट स्ट्राइक रेट: विस्फोटक बल्लेबाजी के लिए {best_sr['name']} ({sl})!",
            f"बेस्ट स्ट्राइक रेट: {best_sr['name']} ({sl})!",
        ))
    if best_econ:
        sl = f"Econ {best_econ['econ']} ({best_econ['runs_conceded']} in {best_econ['overs']} ov)"
        awards.append(_award_entry(
            "best_economy", "Best Economy Rate", "🎯", best_econ, sl,
            f"Most Economical Bowler: {best_econ['name']} ({sl}).",
            f"बेस्ट इकोनॉमी बॉलर: कसी हुई गेंदबाजी के लिए {best_econ['name']} ({sl})!",
            f"बेस्ट इकोनोमी बलर: {best_econ['name']} ({sl})!",
        ))
    if best_catch_player and best_catch_rec:
        sl = f"Caught {best_catch_rec['batter']} ({best_catch_rec['batter_runs']})"
        awards.append(_award_entry(
            "best_catch", "Best Catch of the Match", "🙌", best_catch_player, sl,
            f"Catch of the Match: {best_catch_rec['catcher']} dismissing {best_catch_rec['batter']}!",
            f"कैच ऑफ द मैच: {best_catch_rec['catcher']} ने पकड़ा {best_catch_rec['batter']} का लाजवाब कैच!",
            f"क्याच अफ द म्याच: {best_catch_rec['catcher']} को उत्कृष्ट क्याच!",
        ))

    # Special Season & Final Honors ONLY for confirmed Grand Final (Match 32)
    final_honors: list[dict[str, Any]] = []
    if is_final and winner:
        win_meta = _team_meta_card(winner)
        orange = (season_leaders or {}).get("orange_cap") or []
        purple = (season_leaders or {}).get("purple_cap") or []
        if orange:
            top = orange[0]
            p_card = {"name": top["name"], "team": top["team"], "initials": _initials(top["name"]), "jersey_no": 18}
            final_honors.append(_award_entry(
                "orange_cap", "Orange Cap • Tournament Best Batter", "🧡", p_card,
                f"{top['career_runs']} runs (SR {top['sr']})",
                f"Orange Cap winner for the season: {top['name']} with {top['career_runs']} runs!",
                f"टूर्नामेंट के ऑरेंज कैप विजेता: {top['team']} के {top['name']} — कुल {top['career_runs']} रन!",
                f"सिजनको अरेन्ज क्याप विजेता: {top['name']} — {top['career_runs']} रन!",
                is_final_honor=True,
            ))
        if purple:
            top = purple[0]
            p_card = {"name": top["name"], "team": top["team"], "initials": _initials(top["name"]), "jersey_no": 25}
            final_honors.append(_award_entry(
                "purple_cap", "Purple Cap • Tournament Best Bowler", "💜", p_card,
                f"{top['career_wickets']} wickets (Econ {top['econ']})",
                f"Purple Cap winner for the season: {top['name']} with {top['career_wickets']} wickets!",
                f"टूर्नामेंट के पर्पल कैप विजेता: {top['team']} के {top['name']} — कुल {top['career_wickets']} विकेट!",
                f"सिजनको पर्पल क्याप विजेता: {top['name']} — {top['career_wickets']} विकेट!",
                is_final_honor=True,
            ))
        mvp_player = motm or best_bat
        if mvp_player:
            final_honors.append(_award_entry(
                "mvp", "Tournament MVP (Player of the Tournament)", "👑", mvp_player,
                f"Impact Score {mvp_player['impact']}",
                f"Player of the Tournament (MVP): {mvp_player['name']} ({mvp_player['team']})!",
                f"प्लेयर ऑफ द टूर्नामेंट (MVP): {mvp_player['team']} के {mvp_player['name']} — पूरे सीजन का सर्वश्रेष्ठ प्रदर्शन!",
                f"प्लेयर अफ द टुर्नामेन्ट (MVP): {mvp_player['name']}!",
                is_final_honor=True,
            ))
        emerging = next(
            (p for p in sorted(players, key=lambda x: x["impact"], reverse=True) if p["team"] == winner and p != mvp_player),
            mvp_player,
        )
        if emerging:
            final_honors.append(_award_entry(
                "emerging", "Emerging Player of the Tournament", "🌟", emerging,
                f"{emerging['runs']}R • {emerging['wickets']}W",
                f"Emerging Player of the Tournament: {emerging['name']} ({emerging['team']})!",
                f"इमर्जिंग प्लेयर ऑफ द टूर्नामेंट: उभरते सितारे {emerging['name']}!",
                f"इमर्जिङ प्लेयर अफ द टुर्नामेन्ट: {emerging['name']}!",
                is_final_honor=True,
            ))
        final_honors.append({
            "id": "captain_coach",
            "title": "Championship Captain & Coach Honor",
            "icon": "🏆",
            "player_name": f"{win_meta['captain']} (C) & {win_meta['coach']} (Coach)",
            "player_initials": win_meta["short"],
            "jersey_no": 1,
            "team": winner,
            "team_short": win_meta["short"],
            "team_logo": win_meta["logo_url"],
            "team_color": win_meta["primary_color"],
            "stat_line": f"Gold Medals • {tournament_name} Champions",
            "is_final_honor": True,
            "commentary_en": f"Captain {win_meta['captain']} and coach {win_meta['coach']} lead {winner} to glory!",
            "commentary_hi": f"कप्तान {win_meta['captain']} और कोच {win_meta['coach']} के नेतृत्व में {winner} ने रचा इतिहास!",
            "commentary_ne": f"कप्तान {win_meta['captain']} र प्रशिक्षक {win_meta['coach']} को नेतृत्वमा {winner} च्याम्पियन!",
            "commentary": format_dual(
                f"कप्तान {win_meta['captain']} र प्रशिक्षक {win_meta['coach']} को नेतृत्वमा {winner} च्याम्पियन!",
                f"कप्तान {win_meta['captain']} और कोच {win_meta['coach']} के नेतृत्व में {winner} ने रचा इतिहास!",
            ),
        })

    win_meta = _team_meta_card(winner) if winner else _team_meta_card(team_a)
    run_meta = _team_meta_card(runner_up) if runner_up else _team_meta_card(team_b)

    trophy_label = (
        f"{tournament_name} Championship Trophy"
        if is_final
        else f"Match Winner Trophy • {overs}-Over Contest"
    )

    victory_lap_squad = [
        p["name"]
        for p in sorted(
            [rec for rec in players if rec.get("team") == winner],
            key=lambda r: (r.get("runs", 0) + r.get("wickets", 0) * 20),
            reverse=True,
        )
    ][:11]

    return {
        "is_final": is_final,
        "trophy_awarded": bool(is_final and winner),
        "fixture_no": fixture_no,
        "tournament_name": tournament_name,
        "trophy_label": trophy_label,
        "default_duration_sec": 150,  # 2 min 30 sec (within requested 2-3 minutes)
        "result": result,
        "winner": winner,
        "runner_up": runner_up,
        "winner_meta": win_meta,
        "runner_up_meta": run_meta,
        "score_1": f"{team_a}: {innings_1.get('score', 0)}/{innings_1.get('wickets', 0)} ({innings_1.get('overs', '0.0')})" if innings_1 else "",
        "score_2": f"{team_b}: {innings_2.get('score', 0)}/{innings_2.get('wickets', 0)} ({innings_2.get('overs', '0.0')})" if innings_2 else "",
        "live_scoreboard": {
            "team_a": team_a,
            "score_a": f"{innings_1.get('score', 0)}/{innings_1.get('wickets', 0)}" if innings_1 else "0/0",
            "overs_a": innings_1.get("overs", "0.0") if innings_1 else "0.0",
            "rr_a": innings_1.get("run_rate", 0.0) if innings_1 else 0.0,
            "team_b": team_b,
            "score_b": f"{innings_2.get('score', 0)}/{innings_2.get('wickets', 0)}" if innings_2 else "0/0",
            "overs_b": innings_2.get("overs", "0.0") if innings_2 else "0.0",
            "rr_b": innings_2.get("run_rate", 0.0) if innings_2 else 0.0,
            "result": result,
            "stadium": win_meta.get("stadium", "TU International Ground"),
        },
        "sponsors": [
            {"tier": "TITLE SPONSOR", "name": "Siddhartha Bank", "color": "#facc15"},
            {"tier": "POWERED BY", "name": "OMODA | JAECOO", "color": "#38bdf8"},
            {"tier": "TELECOM PARTNER", "name": "Ncell", "color": "#a855f7"},
            {"tier": "BANKING PARTNER", "name": "Everest Bank", "color": "#ef4444"},
            {"tier": "OFFICIAL PARTNER", "name": "TECNO • BYD • Gulf", "color": "#22c55e"},
        ],
        "champions_image": "/static/stadiums/champions_tu.jpg",
        "standings": standings or [],
        "commentators": ["Harsha Bhogle", "Ravi Shastri"],
        "awards": awards,
        "final_honors": final_honors,
        "victory_lap_squad": victory_lap_squad,
        "chapters": [
            {"id": "result", "label": "Match Result & Victory Replay", "pct": 12 if is_final else 14},
            {"id": "celebration", "label": "Team Celebration & Gathering", "pct": 12 if is_final else 14},
            {"id": "awards", "label": "Match Awards Distribution", "pct": 26 if is_final else 38},
            *(
                [{"id": "honors", "label": "Final Medals & Season Honors", "pct": 14}]
                if is_final
                else []
            ),
            {"id": "trophy", "label": "Trophy Lift, Fireworks & Team Photo", "pct": 18 if is_final else 34},
            *(
                [{"id": "victory_lap", "label": "Victory Lap: Ground Round with Trophy & Flags", "pct": 18}]
                if is_final
                else []
            ),
        ],
        "opening_commentary": {
            "commentary_en": f"Welcome to the post-match presentation ceremony at TU Stadium! {result}. {winner} take center stage!",
            "commentary_hi": f"हर्षा भोगले व रवि शास्त्री: टीयू स्टेडियम में पोस्ट-मैच पुरस्कार समारोह में आपका स्वागत है! {result}! विजेता {winner} का जोरदार जश्न!",
            "commentary_ne": f"टीयू स्टेडियममा पोस्ट-म्याच पुरस्कार समारोहमा स्वागत छ! {result}! विजेता {winner} को भव्य उत्सव!",
            "commentary": format_dual(
                f"टीयू स्टेडियममा पोस्ट-म्याच पुरस्कार समारोहमा स्वागत छ! {result}!",
                f"हर्षा भोगले व रवि शास्त्री: टीयू स्टेडियम में पोस्ट-मैच पुरस्कार समारोह में आपका स्वागत है! {result}!",
            ),
        },
        "finale_commentary": {
            "commentary_en": f"{win_meta['captain']} lifts the {trophy_label} under the CHAMPIONS arch at TU Stadium! Fireworks, confetti and ecstatic cheers!",
            "commentary_hi": f"रवि शास्त्री व हर्षा भोगले: टीयू स्टेडियम में चैंपियंस आर्च के नीचे कप्तान {win_meta['captain']} ने हवा में उठाई {trophy_label}! आतिशबाजी, कंफेटी और जीत का महा-उत्सव!",
            "commentary_ne": f"कप्तान {win_meta['captain']} ले टीयू स्टेडियममा च्याम्पियन्स आर्चमुनि उचाले {trophy_label}! आतिशबाजी, कन्फेटी र भव्य टिम फोटो!",
            "commentary": format_dual(
                f"कप्तान {win_meta['captain']} ले टीयू स्टेडियममा उचाले {trophy_label}! आतिशबाजी र भव्य उत्सव!",
                f"रवि शास्त्री व हर्षा भोगले: टीयू स्टेडियम में कप्तान {win_meta['captain']} ने हवा में उठाई {trophy_label}! आतिशबाजी और जश्न!",
            ),
        },
        "victory_lap_commentary": {
            "commentary_en": f"What a sight at TU Stadium! {winner} take a full victory lap around the ground with the {trophy_label}, waving Nepal & {win_meta['short']} flags to a roaring crowd!",
            "commentary_hi": f"हर्षा भोगले व रवि शास्त्री: अद्भुत दृश्य! {winner} की पूरी टीम हाथ में {trophy_label} और नेपाल व टीम के झंडे लहराते हुए टीयू स्टेडियम के मैदान का पूरा चक्कर लगा रही है!",
            "commentary_ne": f"कस्तो अद्भुत दृश्य! विजेता {winner} का खेलाडीहरू हातमा {trophy_label} र नेपाल तथा टिमको झण्डा फहराउँदै टीयू स्टेडियमको पूरा मैदान परिक्रमा गर्दैछन्!",
            "commentary": format_dual(
                f"विजेता {winner} ट्रफी र झण्डासहित टीयू स्टेडियमको पूरा मैदान परिक्रमा गर्दै!",
                f"हर्षा भोगले व रवि शास्त्री: {winner} की पूरी टीम ट्रॉफी और झंडों के साथ मैदान का पूरा चक्कर लगा रही है!",
            ),
        },
    }
