"""Player seed generator for the 7-team NPL 2026 Auction (165+ players).

Combines verified real-world cricketer identities (with illustrative base prices)
and clearly labelled SAMPLE demonstration players so all 7 teams can retain 6
players (42) AND each purchase up to 15 auction players (15 x 7 = 105) without
inventing fake real-world player identities or claiming unofficial registrations.
"""

from __future__ import annotations

from typing import Any

from ..auction.players_db import COUNTRY_FLAGS, VERIFIED_AUCTION_PLAYERS

ROLES = ("Batter", "Wicketkeeper", "All-rounder", "Fast Bowler", "Spin Bowler")

BAT_STYLES = {
    "Batter": "Right-hand classic",
    "Wicketkeeper": "Right-hand aggressive",
    "All-rounder": "Left-hand power",
    "Fast Bowler": "Right-hand lower-order",
    "Spin Bowler": "Right-hand tail",
}

BOWL_STYLES = {
    "Batter": "Right-arm offbreak",
    "Wicketkeeper": "Wicketkeeper",
    "All-rounder": "Right-arm medium",
    "Fast Bowler": "Right-arm fast-medium",
    "Spin Bowler": "Left-arm orthodox",
}

SAMPLE_OVERSEAS_COUNTRIES = [
    ("India", "IN"),
    ("Australia", "AU"),
    ("England", "GB"),
    ("South Africa", "ZA"),
    ("West Indies", "WI"),
    ("Sri Lanka", "LK"),
    ("Pakistan", "PK"),
    ("Bangladesh", "BD"),
    ("New Zealand", "NZ"),
    ("Afghanistan", "AF"),
]


def build_npl7_seed_players() -> list[dict[str, Any]]:
    players: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    # 1. Include all verified cricketer identities from the existing auction DB
    for p in VERIFIED_AUCTION_PLAYERS:
        name = p["name"]
        if name in seen_names:
            continue
        seen_names.add(name)
        is_dom = 1 if p["country"] == "Nepal" else 0
        players.append(
            {
                "name": name,
                "country": p["country"],
                "country_code": p["country_code"],
                "flag": p["flag"],
                "is_overseas": 0 if is_dom else 1,
                "age": int(p["age"]),
                "role": p["role"],
                "category": p["category"].replace("_", " ").title(),
                "bat_style": p["bat_style"],
                "bowl_style": p["bowl_style"],
                "base_price": max(10, int(p["base_price_l"])),
                "rating": int(p["rating"]),
                "matches": int(p["matches"]),
                "runs": int(p["runs"]),
                "wickets": int(p["wickets"]),
                "data_source": "VERIFIED_IDENTITY (Sample Price)",
            }
        )

    # 2. Add clearly-marked SAMPLE Nepalese domestic players (enough for 6*7=42 retentions + 15*7=105 sold + spare pool)
    for i in range(1, 95):
        role = ROLES[(i - 1) % len(ROLES)]
        name = f"SAMPLE Nepal {role.split()[0]} #{i:02d}"
        players.append(
            {
                "name": name,
                "country": "Nepal",
                "country_code": "NP",
                "flag": "🇳🇵",
                "is_overseas": 0,
                "age": 19 + (i % 13),
                "role": role,
                "category": "Domestic Emerging" if i > 35 else "Nepalese Domestic",
                "bat_style": BAT_STYLES[role],
                "bowl_style": BOWL_STYLES[role],
                "base_price": 10 if i > 45 else 15 if i > 20 else 20,
                "rating": 68 + (i % 15),
                "matches": 10 + (i % 34),
                "runs": 120 + (i * 19) % 850 if role in ("Batter", "Wicketkeeper", "All-rounder") else 40 + (i * 7) % 140,
                "wickets": 12 + (i * 5) % 45 if role in ("Fast Bowler", "Spin Bowler", "All-rounder") else i % 4,
                "data_source": "SAMPLE",
            }
        )

    # 3. Add clearly-marked SAMPLE International overseas players across all requested nations
    for i in range(1, 21):
        country, code = SAMPLE_OVERSEAS_COUNTRIES[(i - 1) % len(SAMPLE_OVERSEAS_COUNTRIES)]
        _, flag = COUNTRY_FLAGS.get(country, (code, "🌍"))
        role = ROLES[(i * 2) % len(ROLES)]
        name = f"SAMPLE {country} {role.split()[0]} #{i:02d}"
        players.append(
            {
                "name": name,
                "country": country,
                "country_code": code,
                "flag": flag,
                "is_overseas": 1,
                "age": 22 + (i % 12),
                "role": role,
                "category": "International",
                "bat_style": BAT_STYLES[role],
                "bowl_style": BOWL_STYLES[role],
                "base_price": 20 if i % 2 == 0 else 25,
                "rating": 74 + (i % 12),
                "matches": 25 + (i * 3) % 70,
                "runs": 450 + (i * 53) % 1900 if role in ("Batter", "Wicketkeeper", "All-rounder") else 85 + (i * 11) % 210,
                "wickets": 24 + (i * 7) % 85 if role in ("Fast Bowler", "Spin Bowler", "All-rounder") else i % 5,
                "data_source": "SAMPLE",
            }
        )

    return players
