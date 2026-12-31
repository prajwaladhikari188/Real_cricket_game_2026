"""Configuration, 8 NPL franchises, real-inspired NPL squads, pitch/weather, field presets, shots & deliveries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

GAME_NAME = "REAL CRICKET 2026"
GAME_SUBTITLE = "NEPAL PREMIER LEAGUE • 8 TEAMS • 32-MATCH TROPHY EDITION"
VERSION = "3.0.0"

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "real_cricket_2026.db"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5026
STARTING_PURSE = 250  # Lakhs (game credits)

# Strictly the 8 official Nepal Premier League (NPL) franchises.
FRANCHISES: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "Biratnagar Kings",
        "short": "BRK",
        "city": "Biratnagar",
        "stadium": "Sahid Maidan Arena",
        "primary": "#d93226",
        "secondary": "#ffd166",
        "accent": "#8e1c14",
        "slogan": "Eastern Fire",
        "strength": 85,
        "home_pitch": "flat",
        "captain": "Sandeep Lamichhane",
        "coach": "Kevin O'Brien",
    },
    {
        "id": 2,
        "name": "Chitwan Rhinos",
        "short": "CHR",
        "city": "Chitwan",
        "stadium": "Gautam Buddha Oval",
        "primary": "#2e9e4f",
        "secondary": "#f4d35e",
        "accent": "#165c2b",
        "slogan": "Charge Together",
        "strength": 84,
        "home_pitch": "balanced",
        "captain": "Kushal Malla",
        "coach": "Sohail Tanvir",
    },
    {
        "id": 3,
        "name": "Janakpur Bolts",
        "short": "JKB",
        "city": "Janakpur",
        "stadium": "Mithila Thunder Ground",
        "primary": "#2463eb",
        "secondary": "#f9c74f",
        "accent": "#133585",
        "slogan": "Strike With Lightning",
        "strength": 87,
        "home_pitch": "dusty",
        "captain": "Anil Sah",
        "coach": "Pubudu Dassanayake",
    },
    {
        "id": 4,
        "name": "Karnali Yaks",
        "short": "KRY",
        "city": "Surkhet",
        "stadium": "Himalayan Ridge Park",
        "primary": "#c79a2e",
        "secondary": "#f8fafc",
        "accent": "#694e10",
        "slogan": "Summit Guardians",
        "strength": 83,
        "home_pitch": "green",
        "captain": "Sompal Kami",
        "coach": "Gyanendra Malla",
    },
    {
        "id": 5,
        "name": "Kathmandu Gurkhas",
        "short": "KMG",
        "city": "Kathmandu",
        "stadium": "TU International Ground",
        "primary": "#3a4563",
        "secondary": "#f59e0b",
        "accent": "#1d2335",
        "slogan": "Fearless Spirit",
        "strength": 86,
        "home_pitch": "balanced",
        "captain": "Karan KC",
        "coach": "Monty Desai",
    },
    {
        "id": 6,
        "name": "Lumbini Lions",
        "short": "LML",
        "city": "Lumbini",
        "stadium": "Siddhartha Stadium",
        "primary": "#e05a2b",
        "secondary": "#fde047",
        "accent": "#7c2d12",
        "slogan": "Roar of Peace",
        "strength": 83,
        "home_pitch": "dusty",
        "captain": "Rohit Paudel",
        "coach": "Tinu Yohannan",
    },
    {
        "id": 7,
        "name": "Pokhara Avengers",
        "short": "PKA",
        "city": "Pokhara",
        "stadium": "Phewa Lake Bowl",
        "primary": "#0e90c9",
        "secondary": "#e0f2fe",
        "accent": "#084c6b",
        "slogan": "Ride the Storm",
        "strength": 84,
        "home_pitch": "green",
        "captain": "Kushal Bhurtel",
        "coach": "Rajiv Kumar",
    },
    {
        "id": 8,
        "name": "Sudurpaschim Royals",
        "short": "SPR",
        "city": "Dhangadhi",
        "stadium": "Fapla Royal Ground",
        "primary": "#7c3aed",
        "secondary": "#fbbf24",
        "accent": "#431887",
        "slogan": "Crown the West",
        "strength": 88,
        "home_pitch": "flat",
        "captain": "Dipendra Singh Airee",
        "coach": "Jagat Tamatta",
    },
]

TEAM_NAMES: list[str] = [team["name"] for team in FRANCHISES]
FRANCHISE_BY_NAME: dict[str, dict[str, Any]] = {team["name"]: team for team in FRANCHISES}
FRANCHISE_BY_ID: dict[int, dict[str, Any]] = {team["id"]: team for team in FRANCHISES}


def _p(
    name: str,
    role: str,
    bat: int,
    bowl: int,
    bat_style: str,
    bowl_style: str,
    jersey: int,
    *,
    captain: bool = False,
    marquee: bool = False,
    overseas: bool = False,
    skin: str = "#d49c73",
) -> dict[str, Any]:
    overall = int(round(max(bat, bowl) * 0.68 + min(bat, bowl) * 0.32))
    val = max(20, min(140, int((overall - 45) * 2.3)))
    return {
        "name": name,
        "role": role,
        "batting_rating": bat,
        "bowling_rating": bowl,
        "rating": overall,
        "bat_style": bat_style,
        "bowl_style": bowl_style,
        "jersey_no": jersey,
        "is_captain": 1 if captain else 0,
        "is_marquee": 1 if (marquee or captain) else 0,
        "is_overseas": 1 if overseas else 0,
        "skin_tone": skin,
        "auction_value": val,
    }


# Authentic 11-player NPL franchise squads (domestic stars + overseas signings).
REAL_NPL_SQUADS: dict[str, list[dict[str, Any]]] = {
    "Biratnagar Kings": [
        _p("Lokesh Bam", "Wicketkeeper", 84, 28, "Right-hand explosive", "Wicketkeeper", 17, marquee=True),
        _p("Martin Guptill", "Batter", 89, 32, "Right-hand classic", "Right-arm offbreak", 31, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Nicholas Kirton", "Batter", 84, 52, "Left-hand dynamic", "Right-arm offbreak", 21, overseas=True, skin="#9e6442"),
        _p("Aqib Ilyas", "All-rounder", 82, 76, "Right-hand classic", "Right-arm offbreak", 14, overseas=True, skin="#d8a27b"),
        _p("Bashir Ahmad", "All-rounder", 78, 76, "Left-hand anchor", "Left-arm orthodox", 44),
        _p("Rajesh Pulami Magar", "Batter", 76, 40, "Right-hand finisher", "Legbreak", 11),
        _p("Ismat Alam", "All-rounder", 77, 78, "Right-hand power", "Right-arm medium", 55, overseas=True, skin="#d49c73"),
        _p("Pratish GC", "Fast Bowler", 62, 83, "Right-hand hitter", "Left-arm fast-medium", 27),
        _p("Sandeep Lamichhane", "Spin Bowler", 54, 94, "Right-hand handy", "Legbreak googly", 25, captain=True, marquee=True),
        _p("Chris Sole", "Fast Bowler", 46, 86, "Right-hand tail", "Right-arm express", 71, overseas=True, skin="#f0c3a5"),
        _p("Jitendra Mukhiya", "Fast Bowler", 42, 79, "Right-hand tail", "Right-arm fast-medium", 99),
    ],
    "Chitwan Rhinos": [
        _p("Dawid Malan", "Batter", 91, 36, "Left-hand classic", "Legbreak", 29, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Arjun Saud", "Wicketkeeper", 79, 28, "Right-hand aggressive", "Wicketkeeper", 7),
        _p("Dev Khanal", "Batter", 80, 42, "Right-hand anchor", "Right-arm offbreak", 18),
        _p("Kushal Malla", "All-rounder", 87, 81, "Left-hand power", "Left-arm orthodox", 2, captain=True, marquee=True),
        _p("Ravi Bopara", "All-rounder", 84, 75, "Right-hand classic", "Right-arm medium", 42, overseas=True, skin="#c68a63"),
        _p("Sikandar Raza", "All-rounder", 88, 86, "Right-hand explosive", "Right-arm offbreak", 24, marquee=True, overseas=True, skin="#c68a63"),
        _p("Bibek Yadav", "All-rounder", 76, 74, "Right-hand finisher", "Right-arm medium", 33),
        _p("Tom Taylor", "Fast Bowler", 60, 82, "Right-hand tail", "Right-arm fast-medium", 19, overseas=True, skin="#f0c3a5"),
        _p("Kamal Singh Airee", "Fast Bowler", 55, 83, "Right-hand handy", "Right-arm fast-medium", 90),
        _p("Usama Mir", "Spin Bowler", 52, 86, "Right-hand tail", "Legbreak googly", 61, overseas=True, skin="#d49c73"),
        _p("Rijan Dhakal", "Fast Bowler", 44, 80, "Left-hand tail", "Left-arm fast-medium", 16),
    ],
    "Janakpur Bolts": [
        _p("Aasif Sheikh", "Wicketkeeper", 87, 28, "Right-hand classic", "Wicketkeeper", 9, marquee=True),
        _p("Lahiru Milantha", "Batter", 85, 30, "Left-hand aggressive", "Wicketkeeper", 12, overseas=True, skin="#b87b56"),
        _p("Anil Sah", "Batter", 85, 40, "Right-hand explosive", "Right-arm offbreak", 15, captain=True, marquee=True),
        _p("Harsh Thaker", "All-rounder", 81, 80, "Right-hand classic", "Right-arm offbreak", 28, overseas=True, skin="#c68a63"),
        _p("James Neesham", "All-rounder", 86, 84, "Left-hand power", "Right-arm fast-medium", 50, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Sohaib Maqsood", "Batter", 82, 42, "Right-hand power", "Right-arm offbreak", 92, overseas=True, skin="#d8a27b"),
        _p("Shubh Kansakar", "Batter", 75, 38, "Right-hand dynamic", "Legbreak", 23),
        _p("Sher Malla", "Spin Bowler", 64, 82, "Left-hand handy", "Right-arm offbreak", 88),
        _p("Mohammad Mohsin", "Spin Bowler", 56, 83, "Right-hand handy", "Legbreak", 77, overseas=True, skin="#d49c73"),
        _p("Kishore Mahato", "Fast Bowler", 48, 84, "Right-hand tail", "Right-arm fast-medium", 13),
        _p("Lalit Rajbanshi", "Spin Bowler", 42, 91, "Right-hand tail", "Left-arm orthodox", 22, marquee=True),
    ],
    "Karnali Yaks": [
        _p("Sahibzada Farhan", "Batter", 86, 32, "Right-hand aggressive", "Right-arm medium", 51, marquee=True, overseas=True, skin="#d8a27b"),
        _p("Deepak Dumre", "Wicketkeeper", 76, 28, "Right-hand anchor", "Wicketkeeper", 5),
        _p("Devendra Khadka", "Batter", 75, 42, "Right-hand classic", "Right-arm offbreak", 14),
        _p("David Miller", "Batter", 92, 34, "Left-hand explosive", "Right-arm offbreak", 10, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Gulshan Jha", "All-rounder", 81, 82, "Left-hand power", "Right-arm fast-medium", 66, marquee=True),
        _p("Pawan Sarraf", "All-rounder", 79, 78, "Right-hand dynamic", "Right-arm offbreak", 45),
        _p("Sompal Kami", "Fast Bowler", 72, 88, "Right-hand hitter", "Right-arm fast", 10, captain=True, marquee=True),
        _p("Mark Watt", "Spin Bowler", 64, 85, "Left-hand handy", "Left-arm orthodox", 39, overseas=True, skin="#f0c3a5"),
        _p("Nandan Yadav", "Fast Bowler", 56, 82, "Right-hand tail", "Right-arm fast-medium", 81),
        _p("Bipin Sharma", "Spin Bowler", 48, 84, "Left-hand tail", "Left-arm orthodox", 3),
        _p("Surya Tamang", "Spin Bowler", 42, 81, "Left-hand tail", "Left-arm orthodox", 37),
    ],
    "Kathmandu Gurkhas": [
        _p("David Warner", "Batter", 93, 34, "Left-hand explosive", "Legbreak", 31, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("KS Bharat", "Wicketkeeper", 82, 28, "Right-hand classic", "Wicketkeeper", 4, overseas=True, skin="#c68a63"),
        _p("Bhim Sharki", "Batter", 83, 44, "Right-hand anchor", "Right-arm offbreak", 52, marquee=True),
        _p("Sumit Maharjan", "Batter", 77, 40, "Right-hand dynamic", "Right-arm offbreak", 19),
        _p("William Bosisto", "All-rounder", 80, 77, "Right-hand classic", "Right-arm offbreak", 26, overseas=True, skin="#f0c3a5"),
        _p("Mohammad Aadil Alam", "All-rounder", 79, 79, "Right-hand power", "Right-arm fast-medium", 78),
        _p("Karan KC", "Fast Bowler", 74, 89, "Right-hand hitter", "Right-arm fast", 33, captain=True, marquee=True),
        _p("Dushan Hemantha", "All-rounder", 72, 84, "Right-hand handy", "Legbreak googly", 82, overseas=True, skin="#b87b56"),
        _p("Rashid Khan", "Fast Bowler", 56, 82, "Right-hand tail", "Right-arm fast-medium", 17),
        _p("Ripon Mondol", "Fast Bowler", 48, 83, "Right-hand tail", "Right-arm fast-medium", 91, overseas=True, skin="#c68a63"),
        _p("Shahab Alam", "Spin Bowler", 44, 85, "Left-hand tail", "Left-arm orthodox", 73),
    ],
    "Lumbini Lions": [
        _p("D'Arcy Short", "Batter", 87, 68, "Left-hand explosive", "Left-arm wrist-spin", 23, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Niroshan Dickwella", "Wicketkeeper", 84, 28, "Left-hand aggressive", "Wicketkeeper", 48, overseas=True, skin="#b87b56"),
        _p("Rohit Paudel", "Batter", 88, 56, "Right-hand classic", "Right-arm offbreak", 17, captain=True, marquee=True),
        _p("Sundeep Jora", "Batter", 82, 36, "Right-hand power", "Right-arm medium", 21),
        _p("Dilip Nath", "Wicketkeeper", 77, 28, "Left-hand dynamic", "Wicketkeeper", 8),
        _p("Shamim Hossain", "All-rounder", 80, 76, "Left-hand finisher", "Right-arm offbreak", 54, overseas=True, skin="#c68a63"),
        _p("Grant Stewart", "All-rounder", 76, 81, "Right-hand power", "Right-arm fast-medium", 35, overseas=True, skin="#f0c3a5"),
        _p("Ruben Trumpelmann", "Fast Bowler", 62, 87, "Right-hand hitter", "Left-arm fast", 9, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Durgesh Gupta", "Fast Bowler", 50, 80, "Right-hand tail", "Right-arm fast-medium", 64),
        _p("Tilak Bhandari", "Spin Bowler", 46, 81, "Right-hand tail", "Left-arm orthodox", 41),
        _p("Abhishesh Gautam", "Spin Bowler", 42, 79, "Left-hand tail", "Left-arm orthodox", 12),
    ],
    "Pokhara Avengers": [
        _p("Kushal Bhurtel", "Batter", 87, 66, "Right-hand explosive", "Legbreak", 14, captain=True, marquee=True),
        _p("Andries Gous", "Wicketkeeper", 86, 28, "Right-hand aggressive", "Wicketkeeper", 20, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Aakash Tripathi", "Batter", 77, 38, "Right-hand classic", "Right-arm offbreak", 30),
        _p("Bas de Leede", "All-rounder", 84, 85, "Right-hand dynamic", "Right-arm fast-medium", 5, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Raymon Reifer", "All-rounder", 79, 80, "Left-hand power", "Left-arm fast-medium", 87, overseas=True, skin="#7a4c32"),
        _p("Michael Leask", "All-rounder", 78, 80, "Right-hand hitter", "Right-arm offbreak", 29, overseas=True, skin="#f0c3a5"),
        _p("Matt Critchley", "All-rounder", 77, 82, "Right-hand classic", "Legbreak", 16, overseas=True, skin="#f0c3a5"),
        _p("Narayan Joshi", "All-rounder", 73, 76, "Right-hand finisher", "Right-arm medium", 49),
        _p("Aakash Chand", "Fast Bowler", 50, 82, "Right-hand tail", "Right-arm fast-medium", 68),
        _p("Bipin Khatri", "Spin Bowler", 46, 82, "Right-hand tail", "Left-arm orthodox", 11),
        _p("Sagar Dhakal", "Spin Bowler", 42, 85, "Right-hand tail", "Left-arm orthodox", 7),
    ],
    "Sudurpaschim Royals": [
        _p("Binod Bhandari", "Wicketkeeper", 82, 28, "Right-hand aggressive", "Wicketkeeper", 7, marquee=True),
        _p("Saif Zaib", "Batter", 85, 72, "Left-hand aggressive", "Left-arm orthodox", 36, overseas=True, skin="#d49c73"),
        _p("Ishan Pandey", "Batter", 80, 42, "Left-hand classic", "Right-arm offbreak", 22),
        _p("Brandon McMullen", "All-rounder", 86, 82, "Right-hand classic", "Right-arm medium", 46, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Dipendra Singh Airee", "All-rounder", 92, 86, "Right-hand explosive", "Right-arm offbreak", 45, captain=True, marquee=True),
        _p("Aarif Sheikh", "All-rounder", 82, 74, "Right-hand anchor", "Right-arm medium", 6),
        _p("Rohan Mustafa", "All-rounder", 80, 81, "Left-hand dynamic", "Right-arm offbreak", 34, overseas=True, skin="#d8a27b"),
        _p("Scott Kuggeleijn", "Fast Bowler", 72, 88, "Right-hand power", "Right-arm fast", 15, marquee=True, overseas=True, skin="#f0c3a5"),
        _p("Abinash Bohara", "Fast Bowler", 48, 86, "Right-hand tail", "Right-arm fast-medium", 18),
        _p("Naren Saud", "Spin Bowler", 46, 80, "Left-hand tail", "Left-arm orthodox", 25),
        _p("Bhoj Raj Bhatta", "Fast Bowler", 42, 78, "Right-hand tail", "Right-arm fast-medium", 94),
    ],
}

# Star free-agent auction pool (unique players not duplicated in any starting XI above)
AUCTION_FREE_AGENTS: list[dict[str, Any]] = [
    _p("Andre Russell", "All-rounder", 92, 86, "Right-hand explosive", "Right-arm fast", 12, marquee=True, overseas=True, skin="#7a4c32"),
    _p("Angelo Mathews", "All-rounder", 85, 80, "Right-hand classic", "Right-arm medium", 69, overseas=True, skin="#b87b56"),
    _p("Charith Asalanka", "Batter", 88, 62, "Left-hand dynamic", "Right-arm offbreak", 72, marquee=True, overseas=True, skin="#b87b56"),
    _p("Isuru Udana", "Fast Bowler", 68, 85, "Right-hand hitter", "Left-arm fast-medium", 17, overseas=True, skin="#b87b56"),
    _p("Gyanendra Malla", "Batter", 84, 34, "Right-hand classic", "Right-arm offbreak", 11, marquee=True),
    _p("Sandeep Jora", "Batter", 80, 38, "Right-hand power", "Right-arm medium", 28),
    _p("Arjun Kumal", "Batter", 78, 36, "Right-hand anchor", "Right-arm offbreak", 38),
    _p("Hemant Dhami", "Fast Bowler", 54, 82, "Right-hand tail", "Right-arm fast-medium", 65),
    _p("Gautam KC", "Fast Bowler", 52, 81, "Right-hand tail", "Right-arm fast-medium", 57),
    _p("Mousom Dhakal", "Spin Bowler", 48, 82, "Right-hand tail", "Legbreak googly", 84),
    _p("Shadley Schalkwyk", "All-rounder", 76, 82, "Left-hand power", "Right-arm medium", 60, overseas=True, skin="#f0c3a5"),
    _p("Harmeet Singh", "All-rounder", 80, 84, "Left-hand dynamic", "Left-arm orthodox", 47, overseas=True, skin="#d8a27b"),
]

# Pitch surfaces
PITCH_PROFILES: dict[str, dict[str, Any]] = {
    "balanced": {
        "id": "balanced",
        "label": "Balanced",
        "color": "#d7bc8a",
        "pace_mult": 1.00,
        "spin_mult": 1.00,
        "bat_bonus": 0.00,
        "bounce": 1.00,
        "description": "True TU Ground surface offering fair contest for bat and ball.",
    },
    "flat": {
        "id": "flat",
        "label": "Flat Deck",
        "color": "#e3c99b",
        "pace_mult": 0.84,
        "spin_mult": 0.82,
        "bat_bonus": 0.06,
        "bounce": 0.96,
        "description": "Hard batting paradise — ball comes onto the bat cleanly.",
    },
    "green": {
        "id": "green",
        "label": "Green Seam",
        "color": "#9db87b",
        "pace_mult": 1.24,
        "spin_mult": 0.84,
        "bat_bonus": -0.04,
        "bounce": 1.12,
        "description": "Live grass offers extra seam, swing, and steep bounce for pacers.",
    },
    "dusty": {
        "id": "dusty",
        "label": "Dusty Turner",
        "color": "#c9a06c",
        "pace_mult": 0.88,
        "spin_mult": 1.32,
        "bat_bonus": -0.03,
        "bounce": 0.86,
        "description": "Dry abrasive pitch with sharp grip, turn, and low skidding bounce.",
    },
}

# Weather conditions
WEATHER_PROFILES: dict[str, dict[str, Any]] = {
    "clear": {
        "id": "clear",
        "label": "Clear Sky",
        "swing_mult": 1.00,
        "outfield_mult": 1.00,
        "dew_grip_penalty": 0.0,
        "default_theme": "day",
        "description": "Crisp visibility and reliable ball grip all game.",
    },
    "humid": {
        "id": "humid",
        "label": "Humid Overcast",
        "swing_mult": 1.28,
        "outfield_mult": 0.96,
        "dew_grip_penalty": 0.0,
        "default_theme": "sunset",
        "description": "Heavy air bends outswingers and nip-backers late.",
    },
    "dew": {
        "id": "dew",
        "label": "Night Dew",
        "swing_mult": 0.86,
        "outfield_mult": 1.10,
        "dew_grip_penalty": 0.04,
        "default_theme": "night",
        "description": "Lightning wet outfield and slippery ball harder for spinners to grip.",
    },
}

# 4 Tactical Field Presets
FIELD_PRESETS: dict[str, dict[str, Any]] = {
    "balanced": {
        "id": "balanced",
        "label": "Balanced",
        "short": "BAL",
        "boundary_stop": 1.00,
        "catch_mult": 1.00,
        "edge_catch_mult": 1.00,
        "positions": [
            [-14, -7], [14, -7], [-21, 5], [21, 5], [-13, 21],
            [13, 21], [-31, 18], [31, 18], [0, 38],
        ],
        "description": "Even ring and boundary protection across both sides.",
    },
    "attacking": {
        "id": "attacking",
        "label": "Attacking Slips",
        "short": "ATK",
        "boundary_stop": 0.78,
        "catch_mult": 1.22,
        "edge_catch_mult": 1.55,
        "positions": [
            [-4.2, -13.6], [-6.8, -12.6], [-11, -3], [11, -5], [-16, 8],
            [16, 8], [-11, 20], [12, 20], [0, 33],
        ],
        "description": "Two slips and close ring catchers hunt wickets relentlessly.",
    },
    "powerplay": {
        "id": "powerplay",
        "label": "Powerplay Ring",
        "short": "PP",
        "boundary_stop": 0.84,
        "catch_mult": 1.08,
        "edge_catch_mult": 1.22,
        "positions": [
            [-4.8, -13.4], [-15, -5], [15, -5], [-20, 4], [20, 4],
            [-15, 16], [15, 16], [-28, 28], [28, 28],
        ],
        "description": "Only 2 fielders outside the 30-yard circle — classic powerplay.",
    },
    "defensive": {
        "id": "defensive",
        "label": "Boundary Riders",
        "short": "DEF",
        "boundary_stop": 1.28,
        "catch_mult": 1.15,
        "edge_catch_mult": 0.65,
        "positions": [
            [-18, -3], [18, -3], [-24, 10], [24, 10], [-36, -10],
            [36, -10], [-34, 24], [34, 24], [0, 44],
        ],
        "description": "Deep boundary sweepers choke 4s and 6s at the death.",
    },
}

# Batting shots (keys 1-6)
SHOT_CATALOG: dict[int, dict[str, Any]] = {
    1: {
        "id": 1,
        "name": "Straight Drive",
        "short": "STRAIGHT",
        "base_angle": 0.0,
        "power_mult": 1.04,
        "loft": 0.18,
        "risk": 0.09,
        "timing_bonus": 0.06,
        "footwork": "front",
        "description": "Classic V drive down the ground past the bowler",
    },
    2: {
        "id": 2,
        "name": "Cover Drive",
        "short": "COVER",
        "base_angle": -0.58,
        "power_mult": 1.10,
        "loft": 0.15,
        "risk": 0.12,
        "timing_bonus": 0.05,
        "footwork": "front",
        "description": "Crisp off-side stroke through extra cover",
    },
    3: {
        "id": 3,
        "name": "Pull Shot",
        "short": "PULL",
        "base_angle": 0.72,
        "power_mult": 1.20,
        "loft": 0.48,
        "risk": 0.19,
        "timing_bonus": 0.00,
        "footwork": "back",
        "description": "Aggressive cross-bat hit targeting mid-wicket",
    },
    4: {
        "id": 4,
        "name": "Square Cut",
        "short": "CUT",
        "base_angle": -0.96,
        "power_mult": 1.06,
        "loft": 0.20,
        "risk": 0.14,
        "timing_bonus": 0.03,
        "footwork": "back",
        "description": "Late horizontal slash racing behind point",
    },
    5: {
        "id": 5,
        "name": "Slog Sweep",
        "short": "SLOG",
        "base_angle": 0.42,
        "power_mult": 1.36,
        "loft": 0.84,
        "risk": 0.28,
        "timing_bonus": -0.05,
        "footwork": "front",
        "description": "Big cow-corner heave trying to clear the stands",
    },
    6: {
        "id": 6,
        "name": "Defensive Block",
        "short": "DEFEND",
        "base_angle": 0.0,
        "power_mult": 0.34,
        "loft": 0.04,
        "risk": 0.02,
        "timing_bonus": 0.18,
        "footwork": "front",
        "description": "Solid dead-bat defense to protect your wicket",
    },
}

# Bowling deliveries (keys 1-6)
DELIVERY_CATALOG: dict[int, dict[str, Any]] = {
    1: {
        "id": 1,
        "name": "Yorker",
        "short": "YORKER",
        "speed_kph": 144,
        "default_length": 0.90,
        "swing": 0.07,
        "type": "pace",
        "wicket_mult": 1.32,
        "run_mult": 0.72,
        "description": "Toe-crushing delivery right inside the blockhole",
    },
    2: {
        "id": 2,
        "name": "Good Length",
        "short": "GOOD",
        "speed_kph": 139,
        "default_length": 0.56,
        "swing": 0.10,
        "type": "pace",
        "wicket_mult": 1.14,
        "run_mult": 0.87,
        "description": "Fourth-stump channel testing batter judgment",
    },
    3: {
        "id": 3,
        "name": "Bouncer",
        "short": "BOUNCER",
        "speed_kph": 147,
        "default_length": 0.22,
        "swing": -0.03,
        "type": "pace",
        "wicket_mult": 1.20,
        "run_mult": 1.16,
        "description": "Sharp short-pitched riser climbing at the helmet",
    },
    4: {
        "id": 4,
        "name": "Outswinger",
        "short": "SWING",
        "speed_kph": 135,
        "default_length": 0.68,
        "swing": -0.36,
        "type": "pace",
        "wicket_mult": 1.26,
        "run_mult": 0.91,
        "description": "Full seam delivery shaping late past the outside edge",
    },
    5: {
        "id": 5,
        "name": "Off-Spin",
        "short": "SPIN",
        "speed_kph": 89,
        "default_length": 0.62,
        "swing": 0.42,
        "type": "spin",
        "wicket_mult": 1.18,
        "run_mult": 0.86,
        "description": "Flighted turner gripping sharply across the stumps",
    },
    6: {
        "id": 6,
        "name": "Slower Cutter",
        "short": "SLOWER",
        "speed_kph": 113,
        "default_length": 0.54,
        "swing": 0.18,
        "type": "spin",
        "wicket_mult": 1.24,
        "run_mult": 0.93,
        "description": "Deceptive back-of-the-hand pace-off cutter",
    },
}

OVERS_OPTIONS: list[int] = [2, 5, 10, 20]

DIFFICULTY_PROFILES: dict[str, dict[str, Any]] = {
    "rookie": {
        "label": "Rookie",
        "timing_window": 1.25,
        "ai_bat_skill": 0.82,
        "ai_bowl_skill": 0.82,
        "wicket_risk_mult": 0.72,
    },
    "pro": {
        "label": "Pro",
        "timing_window": 1.00,
        "ai_bat_skill": 1.00,
        "ai_bowl_skill": 1.00,
        "wicket_risk_mult": 1.00,
    },
    "legend": {
        "label": "Legend",
        "timing_window": 0.78,
        "ai_bat_skill": 1.16,
        "ai_bowl_skill": 1.18,
        "wicket_risk_mult": 1.24,
    },
}

COMMENTARY_LANGUAGES = [
    {"id": "dual", "label": "नेपाली + हिन्दी (Dual)"},
    {"id": "ne", "label": "नेपाली (Nepali)"},
    {"id": "hi", "label": "हिन्दी (Hindi)"},
    {"id": "en", "label": "English"},
]


def powerplay_overs_for_match(total_overs: int) -> int:
    if total_overs <= 2:
        return 1
    if total_overs <= 5:
        return 2
    if total_overs <= 10:
        return 3
    return 6


# NPL Season 3 (2026) reported retained players & 8x6=48 game setup selection
from .npl7_auction.s3_retentions import (  # noqa: E402,F401
    NPL8_GAME_RETENTIONS_2026,
    NPL_S3_RETAINED_2026,
)
