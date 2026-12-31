"""Configuration for the Custom 7-Team NPL 2026 Live Player Auction Management System.

IMPORTANT: The 7-team lineup, 6 retained players per team (6 x 7 = 42), and
15 auction-sold players per team (15 x 7 = 105) reflect the user's requested
custom auction configuration — NOT a claim about official NPL regulations.
"""

from __future__ import annotations

from typing import Any

TEAM_COUNT = 7
MAX_RETAINED_PER_TEAM = 6
MAX_SOLD_PER_TEAM = 15
MAX_SQUAD_PER_TEAM = MAX_RETAINED_PER_TEAM + MAX_SOLD_PER_TEAM  # 21 per team

TOTAL_RETAINED_SLOTS = MAX_RETAINED_PER_TEAM * TEAM_COUNT  # 6 * 7 = 42
TOTAL_SOLD_SLOTS = MAX_SOLD_PER_TEAM * TEAM_COUNT          # 15 * 7 = 105
TOTAL_SQUAD_SLOTS = MAX_SQUAD_PER_TEAM * TEAM_COUNT        # 21 * 7 = 147

DEFAULT_STARTING_PURSE_LAKHS = 1200  # NPR 120.0M (= 1200 Lakhs)
DEFAULT_MAX_OVERSEAS = 5
DEFAULT_MIN_NEPALESE = 10
MAX_BID_CAP_LAKHS = 204  # Maximum single-player bid cap in serial untimed mode (NPR 204L)
DEFAULT_BID_INCREMENT_TIERS: list[tuple[int, int]] = [
    (30, 2),     # up to 30L -> +2L
    (80, 5),     # 30L-80L -> +5L
    (150, 10),   # 80L-150L -> +10L
    (999999, 15),
]

# Exactly seven requested NPL franchises (in exact official order requested)
NPL7_FRANCHISES: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "Biratnagar Kings",
        "short": "BRK",
        "city": "Biratnagar",
        "primary_color": "#d93226",
        "secondary_color": "#ffd166",
        "logo_url": "/static/logos/brk.jpg",
        "representative": "Biratnagar Representative",
    },
    {
        "id": 2,
        "name": "Chitwan Rhinos",
        "short": "CHR",
        "city": "Chitwan",
        "primary_color": "#2e9e4f",
        "secondary_color": "#f4d35e",
        "logo_url": "/static/logos/chr.jpg",
        "representative": "Chitwan Representative",
    },
    {
        "id": 3,
        "name": "Janakpur Bolts",
        "short": "JKB",
        "city": "Janakpur",
        "primary_color": "#2463eb",
        "secondary_color": "#f9c74f",
        "logo_url": "/static/logos/jkb.jpg",
        "representative": "Janakpur Representative",
    },
    {
        "id": 4,
        "name": "Karnali Yaks",
        "short": "KRY",
        "city": "Surkhet",
        "primary_color": "#c79a2e",
        "secondary_color": "#f8fafc",
        "logo_url": "/static/logos/kry.jpg",
        "representative": "Karnali Representative",
    },
    {
        "id": 5,
        "name": "Kathmandu Gurkhas",
        "short": "KMG",
        "city": "Kathmandu",
        "primary_color": "#3a4563",
        "secondary_color": "#f59e0b",
        "logo_url": "/static/logos/kmg.jpg",
        "representative": "Kathmandu Representative",
    },
    {
        "id": 6,
        "name": "Lumbini Lions",
        "short": "LML",
        "city": "Lumbini",
        "primary_color": "#e05a2b",
        "secondary_color": "#fde047",
        "logo_url": "/static/logos/lml.jpg",
        "representative": "Lumbini Representative",
    },
    {
        "id": 7,
        "name": "Pokhara Avengers",
        "short": "PKA",
        "city": "Pokhara",
        "primary_color": "#0e90c9",
        "secondary_color": "#e0f2fe",
        "logo_url": "/static/logos/pka.jpg",
        "representative": "Pokhara Representative",
    },
]

NPL7_TEAM_NAMES: list[str] = [f["name"] for f in NPL7_FRANCHISES]
NPL7_TEAM_BY_NAME: dict[str, dict[str, Any]] = {f["name"]: f for f in NPL7_FRANCHISES}


def calc_bid_increment(current_bid: int) -> int:
    for limit, step in DEFAULT_BID_INCREMENT_TIERS:
        if current_bid < limit:
            return step
    return 15


def format_npr(lakhs: int | float) -> str:
    val = int(round(float(lakhs)))
    return f"NPR {val:,}L"
