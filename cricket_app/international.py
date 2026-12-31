"""10 International National Teams & 10 Major World Cricket Tournaments for Real Cricket 2026."""

from __future__ import annotations

from typing import Any

# 10 International National Teams with flags, kit palettes, home grounds, captains & vice-captains.
INTERNATIONAL_TEAMS: list[dict[str, Any]] = [
    {
        "id": 101, "name": "Nepal", "short": "NEP", "flag": "🇳🇵", "region": "Asia",
        "stadium": "TU International Ground, Kirtipur",
        "primary": "#dc2626", "secondary": "#1d4ed8", "accent": "#7f1d1d",
        "captain": "Rohit Paudel", "vice_captain": "Dipendra Singh Airee",
        "strength": 82, "formats": ["ODI", "T20I"],
    },
    {
        "id": 102, "name": "India", "short": "IND", "flag": "🇮🇳", "region": "Asia",
        "stadium": "Narendra Modi Stadium, Ahmedabad",
        "primary": "#1d4ed8", "secondary": "#f97316", "accent": "#1e3a8a",
        "captain": "Rohit Sharma", "vice_captain": "Hardik Pandya",
        "strength": 92, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 103, "name": "Australia", "short": "AUS", "flag": "🇦🇺", "region": "Oceania",
        "stadium": "Melbourne Cricket Ground (MCG)",
        "primary": "#eab308", "secondary": "#15803d", "accent": "#854d0e",
        "captain": "Pat Cummins", "vice_captain": "Mitchell Marsh",
        "strength": 91, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 104, "name": "England", "short": "ENG", "flag": "🏴", "region": "Europe",
        "stadium": "Lord's Cricket Ground, London",
        "primary": "#1e3a8a", "secondary": "#ef4444", "accent": "#0f172a",
        "captain": "Jos Buttler", "vice_captain": "Ben Stokes",
        "strength": 89, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 105, "name": "Pakistan", "short": "PAK", "flag": "🇵🇰", "region": "Asia",
        "stadium": "Gaddafi Stadium, Lahore",
        "primary": "#15803d", "secondary": "#fde047", "accent": "#052e16",
        "captain": "Mohammad Rizwan", "vice_captain": "Shaheen Afridi",
        "strength": 87, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 106, "name": "South Africa", "short": "RSA", "flag": "🇿🇦", "region": "Africa",
        "stadium": "Newlands, Cape Town",
        "primary": "#166534", "secondary": "#facc15", "accent": "#052e16",
        "captain": "Temba Bavuma", "vice_captain": "Aiden Markram",
        "strength": 89, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 107, "name": "New Zealand", "short": "NZL", "flag": "🇳🇿", "region": "Oceania",
        "stadium": "Eden Park, Auckland",
        "primary": "#111827", "secondary": "#e5e7eb", "accent": "#030712",
        "captain": "Mitchell Santner", "vice_captain": "Kane Williamson",
        "strength": 88, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 108, "name": "Sri Lanka", "short": "SL", "flag": "🇱🇰", "region": "Asia",
        "stadium": "R. Premadasa Stadium, Colombo",
        "primary": "#1e40af", "secondary": "#facc15", "accent": "#172554",
        "captain": "Charith Asalanka", "vice_captain": "Wanindu Hasaranga",
        "strength": 85, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 109, "name": "Bangladesh", "short": "BAN", "flag": "🇧🇩", "region": "Asia",
        "stadium": "Sher-e-Bangla Stadium, Dhaka",
        "primary": "#047857", "secondary": "#dc2626", "accent": "#064e3b",
        "captain": "Najmul Hossain Shanto", "vice_captain": "Mehidy Hasan Miraz",
        "strength": 83, "formats": ["Test", "ODI", "T20I"],
    },
    {
        "id": 110, "name": "Afghanistan", "short": "AFG", "flag": "🇦🇫", "region": "Asia",
        "stadium": "Sharjah Cricket Stadium",
        "primary": "#1d4ed8", "secondary": "#ef4444", "accent": "#1e3a8a",
        "captain": "Rashid Khan", "vice_captain": "Hashmatullah Shahidi",
        "strength": 86, "formats": ["Test", "ODI", "T20I"],
    },
]

INTERNATIONAL_BY_NAME: dict[str, dict[str, Any]] = {t["name"]: t for t in INTERNATIONAL_TEAMS}

# 10 Major Real-World Tournaments + Trophy Branding
MAJOR_TOURNAMENTS: list[dict[str, Any]] = [
    {
        "id": "npl_2026", "name": "Nepal Premier League (NPL) 2026", "founded": 2024,
        "format": "T20", "teams_count": 8, "total_matches": 32,
        "trophy_name": "NPL Championship Trophy", "trophy_color": "#fbbf24",
        "description": "8 NPL franchises, 28 league matches + Qualifier 1, Eliminator, Qualifier 2 & Final.",
    },
    {
        "id": "ashes_1882", "name": "The Ashes", "founded": 1882,
        "format": "Test", "teams_count": 2, "total_matches": 5,
        "trophy_name": "The Ashes Urn", "trophy_color": "#d97706",
        "description": "Iconic 5-match Test series between England and Australia.",
    },
    {
        "id": "odi_wc_1975", "name": "ICC Cricket World Cup (ODI)", "founded": 1975,
        "format": "ODI", "teams_count": 10, "total_matches": 48,
        "trophy_name": "ICC Cricket World Cup Trophy", "trophy_color": "#facc15",
        "description": "50-over world championship with round-robin league and knockouts.",
    },
    {
        "id": "asia_cup_1984", "name": "Asia Cup", "founded": 1984,
        "format": "ODI / T20", "teams_count": 6, "total_matches": 13,
        "trophy_name": "Asia Cup Trophy", "trophy_color": "#38bdf8",
        "description": "Premier Asian championship featuring Nepal, India, Pakistan, Sri Lanka, Bangladesh & Afghanistan.",
    },
    {
        "id": "champions_trophy_1998", "name": "ICC Champions Trophy", "founded": 1998,
        "format": "ODI", "teams_count": 8, "total_matches": 15,
        "trophy_name": "ICC Champions Trophy", "trophy_color": "#e2e8f0",
        "description": "Elite 8-team ODI tournament featuring group stage, semi-finals & final.",
    },
    {
        "id": "t20_wc_2007", "name": "ICC Men's T20 World Cup", "founded": 2007,
        "format": "T20", "teams_count": 10, "total_matches": 23,
        "trophy_name": "ICC T20 World Cup Trophy", "trophy_color": "#cbd5e1",
        "description": "High-octane 20-over global tournament with Super Over tie-breakers.",
    },
    {
        "id": "wtc_2019", "name": "ICC World Test Championship", "founded": 2019,
        "format": "Test", "teams_count": 9, "total_matches": 36,
        "trophy_name": "ICC Test Mace", "trophy_color": "#f59e0b",
        "description": "Five-day red-ball championship crowning the world's top Test nation.",
    },
    {
        "id": "womens_odi_wc_1973", "name": "ICC Women's Cricket World Cup", "founded": 1973,
        "format": "ODI", "teams_count": 8, "total_matches": 31,
        "trophy_name": "Women's World Cup Trophy", "trophy_color": "#a855f7",
        "description": "Historic 50-over women's world championship.",
    },
    {
        "id": "womens_t20_wc_2009", "name": "ICC Women's T20 World Cup", "founded": 2009,
        "format": "T20", "teams_count": 10, "total_matches": 23,
        "trophy_name": "Women's T20 World Cup Trophy", "trophy_color": "#ec4899",
        "description": "Global women's T20 championship tournament.",
    },
    {
        "id": "u19_wc_1988", "name": "ICC Under-19 Cricket World Cup", "founded": 1988,
        "format": "ODI", "teams_count": 10, "total_matches": 24,
        "trophy_name": "ICC U19 World Cup Trophy", "trophy_color": "#10b981",
        "description": "Rising stars world championship showcasing future international icons.",
    },
    {
        "id": "wtc_final_2021", "name": "ICC World Test Championship Final", "founded": 2021,
        "format": "Test", "teams_count": 2, "total_matches": 1,
        "trophy_name": "ICC World Test Mace", "trophy_color": "#fbbf24",
        "description": "One-off 5-day grand final between the top two Test nations.",
    },
]
