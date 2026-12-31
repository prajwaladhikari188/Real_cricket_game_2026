"""League-specific cricket auction configurations, rules, categories, and strategies."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..config import FRANCHISES

PLAYER_CATEGORIES: list[dict[str, str]] = [
    {"id": "marquee", "label": "Marquee Players (Nepal Only)", "short": "MARQUEE", "color": "#f59e0b"},
    {"id": "icon", "label": "Icon Players", "short": "ICON", "color": "#ec4899"},
    {"id": "international", "label": "International Players", "short": "INTL", "color": "#38bdf8"},
    {"id": "nepalese_domestic", "label": "Nepalese Domestic Players", "short": "DOMESTIC", "color": "#ef4444"},
    {"id": "emerging", "label": "Emerging Players", "short": "EMERGING", "color": "#10b981"},
    {"id": "all_rounder", "label": "All-Rounders", "short": "AR", "color": "#a855f7"},
    {"id": "batter", "label": "Specialist Batters", "short": "BAT", "color": "#fbbf24"},
    {"id": "wicketkeeper", "label": "Wicketkeepers", "short": "WK", "color": "#14b8a6"},
    {"id": "fast_bowler", "label": "Fast Bowlers", "short": "PACE", "color": "#f97316"},
    {"id": "spin_bowler", "label": "Spin Bowlers", "short": "SPIN", "color": "#6366f1"},
]

CATEGORY_BY_ID = {c["id"]: c for c in PLAYER_CATEGORIES}

AUCTION_MODES: list[dict[str, Any]] = [
    {
        "id": "npl",
        "label": "NPL Auction Mode",
        "short": "NPL 2026",
        "description": "Official 8-franchise Nepal Premier League auction with Nepalese-only marquee captains, Season 3 retained squads, overseas signings & direct squad sync.",
        "image": "/static/auction/npl_2026_stage.jpg",
    },
    {
        "id": "international",
        "label": "International League Auction",
        "short": "INTL LEAGUES",
        "description": "IPL, PSL, BPL, BBL, SA20, LPL & The Hundred with authentic league-specific purses, overseas caps & currencies.",
        "image": "/static/auction/stage_split.jpg",
    },
    {
        "id": "custom",
        "label": "Custom Tournament Auction",
        "short": "CUSTOM",
        "description": "Configure your own purse, squad limits, overseas cap, bid increments, countdown timer, retentions & player sets.",
        "image": "/static/auction/arena_wide.jpg",
    },
    {
        "id": "practice",
        "label": "Practice Auction Mode",
        "short": "PRACTICE",
        "description": "Low-pressure bidding sandbox against balanced AI franchises without affecting live NPL tournament squads.",
        "image": "/static/auction/game_stage.jpg",
    },
    {
        "id": "ai_vs_ai",
        "label": "AI vs AI Auto Auction",
        "short": "AI VS AI",
        "description": "Sit back and watch all franchises compete live with strategy-driven automated bidding & gavel drops.",
        "image": "/static/auction/confetti_arena.jpg",
    },
    {
        "id": "multiplayer",
        "label": "Multiplayer Auction Room",
        "short": "MULTIPLAYER",
        "description": "Host or join a live server-authoritative auction room with room codes, real-time SSE bids & seat reconnection.",
        "image": "/static/auction/podium_blue.jpg",
    },
]

AI_STRATEGIES: dict[str, dict[str, Any]] = {
    "balanced": {
        "id": "balanced",
        "label": "Balanced",
        "max_ratio": 1.00,
        "marquee_bonus": 1.12,
        "domestic_bonus": 1.05,
        "emerging_bonus": 1.00,
        "aggression": 0.60,
        "description": "Spreads purse evenly across batting, bowling, and all-rounders.",
    },
    "aggressive": {
        "id": "aggressive",
        "label": "Aggressive Bidder",
        "max_ratio": 1.24,
        "marquee_bonus": 1.28,
        "domestic_bonus": 1.10,
        "emerging_bonus": 1.05,
        "aggression": 0.85,
        "description": "Pushes bidding wars high for top match-winners.",
    },
    "star_hunter": {
        "id": "star_hunter",
        "label": "Star Hunter",
        "max_ratio": 1.15,
        "marquee_bonus": 1.38,
        "domestic_bonus": 1.02,
        "emerging_bonus": 0.85,
        "aggression": 0.72,
        "description": "Prioritizes Marquee and Icon superstars early.",
    },
    "moneyball": {
        "id": "moneyball",
        "label": "Value / Moneyball",
        "max_ratio": 0.86,
        "marquee_bonus": 0.92,
        "domestic_bonus": 1.12,
        "emerging_bonus": 1.22,
        "aggression": 0.45,
        "description": "Hunts undervalued all-rounders and emerging talents.",
    },
    "bowling_heavy": {
        "id": "bowling_heavy",
        "label": "Bowling Attack",
        "max_ratio": 1.04,
        "marquee_bonus": 1.06,
        "domestic_bonus": 1.08,
        "emerging_bonus": 1.04,
        "aggression": 0.62,
        "description": "Pays a premium for elite fast bowlers and mystery spinners.",
    },
    "youth_focus": {
        "id": "youth_focus",
        "label": "Youth & Future",
        "max_ratio": 0.96,
        "marquee_bonus": 0.95,
        "domestic_bonus": 1.18,
        "emerging_bonus": 1.35,
        "aggression": 0.56,
        "description": "Builds around high-upside emerging domestic players.",
    },
}


def _npl_franchises() -> list[dict[str, Any]]:
    owners = {
        "Biratnagar Kings": "M.A.D. Sports Group",
        "Chitwan Rhinos": "Chitwan Medical College",
        "Janakpur Bolts": "Dream Sports Nepal",
        "Karnali Yaks": "Himalayan Builders",
        "Kathmandu Gurkhas": "Kathmandu Sports Dev.",
        "Lumbini Lions": "Fortuna Health Care",
        "Pokhara Avengers": "Nepal T20 Ventures",
        "Sudurpaschim Royals": "Empire Sports Mgmt.",
    }
    strategies = {
        "Biratnagar Kings": "star_hunter",
        "Chitwan Rhinos": "balanced",
        "Janakpur Bolts": "bowling_heavy",
        "Karnali Yaks": "youth_focus",
        "Kathmandu Gurkhas": "aggressive",
        "Lumbini Lions": "balanced",
        "Pokhara Avengers": "moneyball",
        "Sudurpaschim Royals": "aggressive",
    }
    out: list[dict[str, Any]] = []
    for f in FRANCHISES:
        slug = f["short"].lower()
        out.append(
            {
                "name": f["name"],
                "short": f["short"],
                "owner": owners.get(f["name"], f"{f['city']} Ownership"),
                "strategy": strategies.get(f["name"], "balanced"),
                "primary_color": f["primary"],
                "secondary_color": f["secondary"],
                "logo_url": f"/static/logos/{slug}.jpg",
                "city": f["city"],
            }
        )
    return out


# Official-inspired league-specific auction regulations
AUCTION_LEAGUES: dict[str, dict[str, Any]] = {
    "npl": {
        "id": "npl",
        "name": "Nepal Premier League",
        "short": "NPL",
        "country": "Nepal",
        "home_country_code": "NP",
        "flag": "🇳🇵",
        "currency_symbol": "NPR ",
        "unit_label": "L",
        "unit_scale": 1.0,  # amounts stored directly in Lakhs
        "starting_purse": 250,
        "min_squad": 15,
        "max_squad": 16,
        "min_domestic": 6,
        "max_overseas": 5,
        "retention_limit": 7,
        "rtm_limit": 1,
        "timer_seconds": 15,
        "accelerated_timer_seconds": 7,
        "min_base_price": 10,
        "increment_tiers": [
            {"up_to": 40, "step": 5},
            {"up_to": 100, "step": 10},
            {"up_to": 999999, "step": 15},
        ],
        "theme_image": "/static/auction/npl_2026_stage.jpg",
        "stage_image": "/static/auction/npl_2026_stage.jpg",
        "sold_image": "/static/auction/confetti_arena.jpg",
        "description": "8 official Nepal Premier League franchises bidding in NPR Lakhs with Nepali domestic marquee stars & overseas signings.",
        "franchises": _npl_franchises(),
    },
    "ipl": {
        "id": "ipl",
        "name": "Indian Premier League",
        "short": "IPL",
        "country": "India",
        "home_country_code": "IN",
        "flag": "🇮🇳",
        "currency_symbol": "₹",
        "unit_label": "L",
        "unit_scale": 10.0,  # 10x NPR Lakhs => INR Lakhs (2500L..12000L)
        "starting_purse": 10000,  # ₹100 Cr
        "min_squad": 14,
        "max_squad": 22,
        "min_domestic": 8,
        "max_overseas": 8,
        "retention_limit": 3,
        "rtm_limit": 2,
        "timer_seconds": 15,
        "accelerated_timer_seconds": 6,
        "min_base_price": 30,
        "increment_tiers": [
            {"up_to": 200, "step": 20},
            {"up_to": 500, "step": 25},
            {"up_to": 999999, "step": 50},
        ],
        "theme_image": "/static/auction/stage_split.jpg",
        "stage_image": "/static/auction/arena_wide.jpg",
        "sold_image": "/static/auction/confetti_arena.jpg",
        "description": "10-franchise mega auction with ₹100 Cr purse, RTM cards, capped/uncapped sets & up to 8 overseas players.",
        "franchises": [
            {"name": "Mumbai Indians", "short": "MI", "owner": "Indiawin Sports", "strategy": "star_hunter", "primary_color": "#004ba0", "secondary_color": "#d1ab3e", "logo_url": "", "city": "Mumbai"},
            {"name": "Chennai Super Kings", "short": "CSK", "owner": "CSK Cricket Ltd", "strategy": "balanced", "primary_color": "#f9cd05", "secondary_color": "#004ba0", "logo_url": "", "city": "Chennai"},
            {"name": "Royal Challengers Bengaluru", "short": "RCB", "owner": "United Spirits", "strategy": "aggressive", "primary_color": "#c8102e", "secondary_color": "#111827", "logo_url": "", "city": "Bengaluru"},
            {"name": "Kolkata Knight Riders", "short": "KKR", "owner": "Knight Riders Sports", "strategy": "bowling_heavy", "primary_color": "#3a225d", "secondary_color": "#f7d54e", "logo_url": "", "city": "Kolkata"},
            {"name": "Sunrisers Hyderabad", "short": "SRH", "owner": "SUN Group", "strategy": "aggressive", "primary_color": "#f26522", "secondary_color": "#111827", "logo_url": "", "city": "Hyderabad"},
            {"name": "Rajasthan Royals", "short": "RR", "owner": "Royal Multisport", "strategy": "youth_focus", "primary_color": "#ea1a85", "secondary_color": "#254aa5", "logo_url": "", "city": "Jaipur"},
            {"name": "Delhi Capitals", "short": "DC", "owner": "JSW & GMR", "strategy": "balanced", "primary_color": "#17479e", "secondary_color": "#ef1b23", "logo_url": "", "city": "Delhi"},
            {"name": "Punjab Kings", "short": "PBKS", "owner": "KPH Dream Cricket", "strategy": "star_hunter", "primary_color": "#d71920", "secondary_color": "#d4af37", "logo_url": "", "city": "Mohali"},
            {"name": "Gujarat Titans", "short": "GT", "owner": "CVC / Torrent", "strategy": "moneyball", "primary_color": "#1b2133", "secondary_color": "#dbbe6e", "logo_url": "", "city": "Ahmedabad"},
            {"name": "Lucknow Super Giants", "short": "LSG", "owner": "RPSG Group", "strategy": "balanced", "primary_color": "#0057e2", "secondary_color": "#f59e0b", "logo_url": "", "city": "Lucknow"},
        ],
    },
    "psl": {
        "id": "psl",
        "name": "Pakistan Super League",
        "short": "PSL",
        "country": "Pakistan",
        "home_country_code": "PK",
        "flag": "🇵🇰",
        "currency_symbol": "$",
        "unit_label": "K",
        "unit_scale": 2.4,
        "starting_purse": 1200,
        "min_squad": 14,
        "max_squad": 18,
        "min_domestic": 9,
        "max_overseas": 6,
        "retention_limit": 2,
        "rtm_limit": 1,
        "timer_seconds": 14,
        "accelerated_timer_seconds": 7,
        "min_base_price": 25,
        "increment_tiers": [
            {"up_to": 120, "step": 10},
            {"up_to": 260, "step": 20},
            {"up_to": 999999, "step": 30},
        ],
        "theme_image": "/static/auction/podium_blue.jpg",
        "stage_image": "/static/auction/podium_blue.jpg",
        "sold_image": "/static/auction/sold_overlay.jpg",
        "description": "6 PSL franchises competing in USD ($K) across Platinum, Diamond, Gold & Emerging pools.",
        "franchises": [
            {"name": "Lahore Qalandars", "short": "LQ", "owner": "Qalandars Pvt", "strategy": "bowling_heavy", "primary_color": "#16a34a", "secondary_color": "#fef08a", "logo_url": "", "city": "Lahore"},
            {"name": "Islamabad United", "short": "IU", "owner": "Leonine Global", "strategy": "moneyball", "primary_color": "#dc2626", "secondary_color": "#facc15", "logo_url": "", "city": "Islamabad"},
            {"name": "Karachi Kings", "short": "KK", "owner": "ARY Group", "strategy": "star_hunter", "primary_color": "#1d4ed8", "secondary_color": "#ef4444", "logo_url": "", "city": "Karachi"},
            {"name": "Peshawar Zalmi", "short": "PZ", "owner": "Haier / Javed Afridi", "strategy": "aggressive", "primary_color": "#eab308", "secondary_color": "#111827", "logo_url": "", "city": "Peshawar"},
            {"name": "Multan Sultans", "short": "MS", "owner": "Multan Consortium", "strategy": "balanced", "primary_color": "#0ea5e9", "secondary_color": "#16a34a", "logo_url": "", "city": "Multan"},
            {"name": "Quetta Gladiators", "short": "QG", "owner": "Omar Associates", "strategy": "youth_focus", "primary_color": "#6d28d9", "secondary_color": "#f59e0b", "logo_url": "", "city": "Quetta"},
        ],
    },
    "bpl": {
        "id": "bpl",
        "name": "Bangladesh Premier League",
        "short": "BPL",
        "country": "Bangladesh",
        "home_country_code": "BD",
        "flag": "🇧🇩",
        "currency_symbol": "$",
        "unit_label": "K",
        "unit_scale": 1.8,
        "starting_purse": 900,
        "min_squad": 12,
        "max_squad": 18,
        "min_domestic": 8,
        "max_overseas": 6,
        "retention_limit": 2,
        "rtm_limit": 0,
        "timer_seconds": 14,
        "accelerated_timer_seconds": 6,
        "min_base_price": 20,
        "increment_tiers": [
            {"up_to": 100, "step": 10},
            {"up_to": 250, "step": 15},
            {"up_to": 999999, "step": 25},
        ],
        "theme_image": "/static/auction/card_theme.jpg",
        "stage_image": "/static/auction/card_theme.jpg",
        "sold_image": "/static/auction/confetti_arena.jpg",
        "description": "7 BPL franchises with USD purse, strong spin-bowling value & overseas caps.",
        "franchises": [
            {"name": "Fortune Barishal", "short": "FB", "owner": "Fortune Group", "strategy": "star_hunter", "primary_color": "#059669", "secondary_color": "#fbbf24", "logo_url": "", "city": "Barishal"},
            {"name": "Comilla Victorians", "short": "CV", "owner": "Legends Sports", "strategy": "balanced", "primary_color": "#b91c1c", "secondary_color": "#f8fafc", "logo_url": "", "city": "Comilla"},
            {"name": "Rangpur Riders", "short": "RRD", "owner": "Bashundhara Group", "strategy": "aggressive", "primary_color": "#0284c7", "secondary_color": "#facc15", "logo_url": "", "city": "Rangpur"},
            {"name": "Dhaka Capitals", "short": "DHC", "owner": "Remark / HB", "strategy": "star_hunter", "primary_color": "#1e3a8a", "secondary_color": "#f97316", "logo_url": "", "city": "Dhaka"},
            {"name": "Khulna Tigers", "short": "KT", "owner": "Mindtree Sports", "strategy": "moneyball", "primary_color": "#0f766e", "secondary_color": "#fde047", "logo_url": "", "city": "Khulna"},
            {"name": "Chittagong Kings", "short": "CK", "owner": "SQ Sports", "strategy": "bowling_heavy", "primary_color": "#7c3aed", "secondary_color": "#e2e8f0", "logo_url": "", "city": "Chattogram"},
            {"name": "Sylhet Strikers", "short": "SS", "owner": "Future Sports", "strategy": "youth_focus", "primary_color": "#2563eb", "secondary_color": "#38bdf8", "logo_url": "", "city": "Sylhet"},
        ],
    },
    "bbl": {
        "id": "bbl",
        "name": "Big Bash League",
        "short": "BBL",
        "country": "Australia",
        "home_country_code": "AU",
        "flag": "🇦🇺",
        "currency_symbol": "A$",
        "unit_label": "K",
        "unit_scale": 3.2,
        "starting_purse": 2100,
        "min_squad": 14,
        "max_squad": 18,
        "min_domestic": 10,
        "max_overseas": 4,
        "retention_limit": 2,
        "rtm_limit": 1,
        "timer_seconds": 15,
        "accelerated_timer_seconds": 7,
        "min_base_price": 40,
        "increment_tiers": [
            {"up_to": 200, "step": 20},
            {"up_to": 400, "step": 30},
            {"up_to": 999999, "step": 50},
        ],
        "theme_image": "/static/auction/arena_wide.jpg",
        "stage_image": "/static/auction/arena_wide.jpg",
        "sold_image": "/static/auction/table_sold.jpg",
        "description": "8 iconic Australian Big Bash franchises bidding in AUD ($K) with tight overseas slots.",
        "franchises": [
            {"name": "Sydney Sixers", "short": "SIX", "owner": "Cricket NSW", "strategy": "balanced", "primary_color": "#ec4899", "secondary_color": "#111827", "logo_url": "", "city": "Sydney"},
            {"name": "Melbourne Stars", "short": "STA", "owner": "Cricket Victoria", "strategy": "star_hunter", "primary_color": "#16a34a", "secondary_color": "#f8fafc", "logo_url": "", "city": "Melbourne"},
            {"name": "Perth Scorchers", "short": "SCO", "owner": "WA Cricket", "strategy": "bowling_heavy", "primary_color": "#f97316", "secondary_color": "#111827", "logo_url": "", "city": "Perth"},
            {"name": "Brisbane Heat", "short": "HEA", "owner": "Queensland Cricket", "strategy": "aggressive", "primary_color": "#06b6d4", "secondary_color": "#1e293b", "logo_url": "", "city": "Brisbane"},
            {"name": "Adelaide Strikers", "short": "STR", "owner": "SACA", "strategy": "moneyball", "primary_color": "#0284c7", "secondary_color": "#facc15", "logo_url": "", "city": "Adelaide"},
            {"name": "Melbourne Renegades", "short": "REN", "owner": "Cricket Victoria", "strategy": "youth_focus", "primary_color": "#dc2626", "secondary_color": "#111827", "logo_url": "", "city": "Melbourne"},
            {"name": "Hobart Hurricanes", "short": "HUR", "owner": "Cricket Tasmania", "strategy": "balanced", "primary_color": "#7c3aed", "secondary_color": "#f8fafc", "logo_url": "", "city": "Hobart"},
            {"name": "Sydney Thunder", "short": "THU", "owner": "Cricket NSW", "strategy": "aggressive", "primary_color": "#84cc16", "secondary_color": "#0f172a", "logo_url": "", "city": "Sydney"},
        ],
    },
    "sa20": {
        "id": "sa20",
        "name": "Betway SA20",
        "short": "SA20",
        "country": "South Africa",
        "home_country_code": "ZA",
        "flag": "🇿🇦",
        "currency_symbol": "R",
        "unit_label": "M",
        "unit_scale": 0.14,
        "starting_purse": 39.1,
        "min_squad": 14,
        "max_squad": 19,
        "min_domestic": 9,
        "max_overseas": 7,
        "retention_limit": 2,
        "rtm_limit": 1,
        "timer_seconds": 15,
        "accelerated_timer_seconds": 7,
        "min_base_price": 0.5,
        "increment_tiers": [
            {"up_to": 3.0, "step": 0.25},
            {"up_to": 8.0, "step": 0.5},
            {"up_to": 999999, "step": 1.0},
        ],
        "theme_image": "/static/auction/top_sales.jpg",
        "stage_image": "/static/auction/top_sales.jpg",
        "sold_image": "/static/auction/confetti_arena.jpg",
        "description": "6 SA20 franchises bidding in South African Rand (R M) with iconic Top Sales leaderboard graphics.",
        "franchises": [
            {"name": "MI Cape Town", "short": "MICT", "owner": "Reliance Industries", "strategy": "star_hunter", "primary_color": "#1d4ed8", "secondary_color": "#facc15", "logo_url": "", "city": "Cape Town"},
            {"name": "Sunrisers Eastern Cape", "short": "SEC", "owner": "SUN Group", "strategy": "balanced", "primary_color": "#ea580c", "secondary_color": "#111827", "logo_url": "", "city": "Gqeberha"},
            {"name": "Joburg Super Kings", "short": "JSK", "owner": "CSK Group", "strategy": "balanced", "primary_color": "#facc15", "secondary_color": "#1e3a8a", "logo_url": "", "city": "Johannesburg"},
            {"name": "Pretoria Capitals", "short": "PC", "owner": "JSW Sports", "strategy": "aggressive", "primary_color": "#0284c7", "secondary_color": "#ef4444", "logo_url": "", "city": "Centurion"},
            {"name": "Durban's Super Giants", "short": "DSG", "owner": "RPSG Group", "strategy": "bowling_heavy", "primary_color": "#0369a1", "secondary_color": "#fde047", "logo_url": "", "city": "Durban"},
            {"name": "Paarl Royals", "short": "PR", "owner": "Royals Group", "strategy": "moneyball", "primary_color": "#db2777", "secondary_color": "#1e3a8a", "logo_url": "", "city": "Paarl"},
        ],
    },
    "lpl": {
        "id": "lpl",
        "name": "Lanka Premier League",
        "short": "LPL",
        "country": "Sri Lanka",
        "home_country_code": "LK",
        "flag": "🇱🇰",
        "currency_symbol": "$",
        "unit_label": "K",
        "unit_scale": 1.1,
        "starting_purse": 500,
        "min_squad": 14,
        "max_squad": 20,
        "min_domestic": 10,
        "max_overseas": 6,
        "retention_limit": 2,
        "rtm_limit": 1,
        "timer_seconds": 14,
        "accelerated_timer_seconds": 6,
        "min_base_price": 10,
        "increment_tiers": [
            {"up_to": 50, "step": 5},
            {"up_to": 120, "step": 10},
            {"up_to": 999999, "step": 15},
        ],
        "theme_image": "/static/auction/sold_overlay.jpg",
        "stage_image": "/static/auction/sold_overlay.jpg",
        "sold_image": "/static/auction/table_sold.jpg",
        "description": "5 Sri Lankan franchises bidding in USD ($K) featuring Icon Players & RTM cards.",
        "franchises": [
            {"name": "Jaffna Kings", "short": "JK", "owner": "Lyca Group", "strategy": "star_hunter", "primary_color": "#1d4ed8", "secondary_color": "#f59e0b", "logo_url": "", "city": "Jaffna"},
            {"name": "Colombo Strikers", "short": "CS", "owner": "SKKY Group", "strategy": "aggressive", "primary_color": "#0284c7", "secondary_color": "#e11d48", "logo_url": "", "city": "Colombo"},
            {"name": "Galle Marvels", "short": "GM", "owner": "Galle Consortium", "strategy": "balanced", "primary_color": "#dc2626", "secondary_color": "#facc15", "logo_url": "", "city": "Galle"},
            {"name": "Kandy Falcons", "short": "KF", "owner": "Kandy Sports", "strategy": "bowling_heavy", "primary_color": "#15803d", "secondary_color": "#fde047", "logo_url": "", "city": "Kandy"},
            {"name": "Dambulla Sixers", "short": "DS", "owner": "Sequoia Sports", "strategy": "moneyball", "primary_color": "#7c2d12", "secondary_color": "#f59e0b", "logo_url": "", "city": "Dambulla"},
        ],
    },
    "hundred": {
        "id": "hundred",
        "name": "The Hundred",
        "short": "100",
        "country": "United Kingdom",
        "home_country_code": "GB",
        "flag": "🇬🇧",
        "currency_symbol": "£",
        "unit_label": "K",
        "unit_scale": 1.6,
        "starting_purse": 1250,
        "min_squad": 14,
        "max_squad": 16,
        "min_domestic": 10,
        "max_overseas": 3,
        "retention_limit": 2,
        "rtm_limit": 1,
        "timer_seconds": 14,
        "accelerated_timer_seconds": 6,
        "min_base_price": 30,
        "increment_tiers": [
            {"up_to": 100, "step": 10},
            {"up_to": 200, "step": 15},
            {"up_to": 999999, "step": 25},
        ],
        "theme_image": "/static/auction/draft_board.jpg",
        "stage_image": "/static/auction/podium_blue.jpg",
        "sold_image": "/static/auction/confetti_arena.jpg",
        "description": "8 English city franchises bidding in GBP (£K) with strict 3-overseas salary bands.",
        "franchises": [
            {"name": "Oval Invincibles", "short": "OVI", "owner": "Surrey CCC", "strategy": "balanced", "primary_color": "#14b8a6", "secondary_color": "#111827", "logo_url": "", "city": "London"},
            {"name": "London Spirit", "short": "LNS", "owner": "MCC Lord's", "strategy": "star_hunter", "primary_color": "#1e3a8a", "secondary_color": "#f8fafc", "logo_url": "", "city": "London"},
            {"name": "Manchester Originals", "short": "MNO", "owner": "Lancashire CCC", "strategy": "aggressive", "primary_color": "#111827", "secondary_color": "#ef4444", "logo_url": "", "city": "Manchester"},
            {"name": "Southern Brave", "short": "SOB", "owner": "Hampshire CCC", "strategy": "bowling_heavy", "primary_color": "#84cc16", "secondary_color": "#0f172a", "logo_url": "", "city": "Southampton"},
            {"name": "Trent Rockets", "short": "TRT", "owner": "Notts CCC", "strategy": "balanced", "primary_color": "#facc15", "secondary_color": "#111827", "logo_url": "", "city": "Nottingham"},
            {"name": "Birmingham Phoenix", "short": "BPH", "owner": "Warwickshire CCC", "strategy": "aggressive", "primary_color": "#f97316", "secondary_color": "#111827", "logo_url": "", "city": "Birmingham"},
            {"name": "Northern Superchargers", "short": "NOS", "owner": "Yorkshire CCC", "strategy": "moneyball", "primary_color": "#7c3aed", "secondary_color": "#e2e8f0", "logo_url": "", "city": "Leeds"},
            {"name": "Welsh Fire", "short": "WEF", "owner": "Glamorgan CCC", "strategy": "youth_focus", "primary_color": "#dc2626", "secondary_color": "#f8fafc", "logo_url": "", "city": "Cardiff"},
        ],
    },
    "custom": {
        "id": "custom",
        "name": "Custom League Auction",
        "short": "CUST",
        "country": "Global",
        "home_country_code": "NP",
        "flag": "🌐",
        "currency_symbol": "NPR ",
        "unit_label": "L",
        "unit_scale": 1.0,
        "starting_purse": 300,
        "min_squad": 11,
        "max_squad": 18,
        "min_domestic": 4,
        "max_overseas": 6,
        "retention_limit": 2,
        "rtm_limit": 1,
        "timer_seconds": 15,
        "accelerated_timer_seconds": 7,
        "min_base_price": 10,
        "increment_tiers": [
            {"up_to": 50, "step": 5},
            {"up_to": 120, "step": 10},
            {"up_to": 999999, "step": 20},
        ],
        "theme_image": "/static/auction/arena_wide.jpg",
        "stage_image": "/static/auction/hall_circle.jpg",
        "sold_image": "/static/auction/confetti_arena.jpg",
        "description": "Fully customizable tournament auction rules with editable purses, squad limits, overseas cap & players.",
        "franchises": _npl_franchises(),
    },
}


def get_league_config(league_id: str, custom_rules: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return a mutable copy of the league configuration with optional safe overrides."""
    base = deepcopy(AUCTION_LEAGUES.get((league_id or "npl").lower(), AUCTION_LEAGUES["npl"]))
    if custom_rules:
        for int_key, lo, hi in (
            ("min_squad", 5, 25),
            ("max_squad", 5, 30),
            ("min_domestic", 0, 25),
            ("max_overseas", 0, 15),
            ("retention_limit", 0, 6),
            ("rtm_limit", 0, 4),
            ("timer_seconds", 5, 60),
            ("accelerated_timer_seconds", 3, 20),
        ):
            if int_key in custom_rules and custom_rules[int_key] is not None:
                try:
                    base[int_key] = max(lo, min(hi, int(custom_rules[int_key])))
                except (TypeError, ValueError):
                    pass
        if base["max_squad"] < base["min_squad"]:
            base["max_squad"] = base["min_squad"]
        if custom_rules.get("starting_purse") is not None:
            try:
                p = float(custom_rules["starting_purse"])
                if p > 0:
                    base["starting_purse"] = round(p, 2) if base["unit_label"] == "M" else int(round(p))
            except (TypeError, ValueError):
                pass
        if custom_rules.get("currency_symbol"):
            base["currency_symbol"] = str(custom_rules["currency_symbol"])[:8]
        if custom_rules.get("unit_label"):
            base["unit_label"] = str(custom_rules["unit_label"])[:4]
        if custom_rules.get("bid_step"):
            try:
                step = float(custom_rules["bid_step"])
                if step > 0:
                    base["increment_tiers"] = [{"up_to": 999999, "step": step}]
            except (TypeError, ValueError):
                pass
    return base


def next_bid_increment(current_bid: float, league_cfg: dict[str, Any]) -> float:
    tiers = league_cfg.get("increment_tiers") or [{"up_to": 999999, "step": 5}]
    for tier in tiers:
        if current_bid < float(tier["up_to"]):
            return float(tier["step"])
    return float(tiers[-1]["step"])


def format_money(amount: float, league_cfg: dict[str, Any]) -> str:
    sym = league_cfg.get("currency_symbol", "NPR ")
    unit = league_cfg.get("unit_label", "L")
    if unit == "M":
        return f"{sym}{float(amount):.2f}{unit}"
    val = float(amount)
    if abs(val - round(val)) < 1e-6:
        return f"{sym}{int(round(val)):,}{unit}"
    return f"{sym}{val:,.1f}{unit}"
