"""NPL Season 3 (2026) reported retained players list as provided by the user.

Note:
- The published NPL Season 3 retention report covers 8 franchises; this constant
  stores the exact 7 franchises requested (excluding Janakpur Bolts).
- Kathmandu Gorkhas lists 5 player names in the provided source (1 slot unpopulated;
  no player name has been invented).
- Exact spelling is preserved verbatim from the user's request.
"""

from __future__ import annotations

from typing import Any

NPL_S3_RETAINED_2026: list[dict[str, Any]] = [
    {
        "team": "Lumbini Lions",
        "short": "LML",
        "reported_count": 7,
        "players": [
            "Rohit Kumar Paudel",
            "Sher Malla",
            "Dilip Nath",
            "Sundeep Jora",
            "Dinesh Adhikari",
            "Abhisesh Gautam",
            "Tilak Bhandari",
        ],
    },
    {
        "team": "Sudurpashchim Royals",
        "short": "SPR",
        "reported_count": 7,
        "players": [
            "Dipendra Singh Airee",
            "Binod Bhandari",
            "Aarif Sheikh",
            "Ishan Pandey",
            "Abinash Bohara",
            "Hemant Dhami",
            "Hikmat Mahara",
        ],
    },
    {
        "team": "Karnali Yaks",
        "short": "KRY",
        "reported_count": 7,
        "players": [
            "Sompal Kami",
            "Gulshan Kumar Jha",
            "Nandan Yadav",
            "Deepak Dumre",
            "Pawan Sarraf",
            "Unish Bikram Singh Thakuri",
            "Yuvraj Khatri",
        ],
    },
    {
        "team": "Chitwan Rhinos",
        "short": "CHR",
        "reported_count": 7,
        "players": [
            "Kushal Malla",
            "Dev Khanal",
            "Arjun Saud",
            "Kamal Singh Airee",
            "Ranjeet Kumar",
            "Deepak Bohara",
            "Rijan Dhakal",
        ],
    },
    {
        "team": "Pokhara Avengers",
        "short": "PKA",
        "reported_count": 6,
        "players": [
            "Kushal Bhurtel",
            "Arjun Kumal",
            "Dinesh Kharel",
            "Bipin Khatri",
            "Aakash Chand",
            "Kiran Thagunna",
        ],
    },
    {
        "team": "Biratnagar Kings",
        "short": "BRK",
        "reported_count": 6,
        "players": [
            "Sandeep Lamichhane",
            "Lokesh Bam",
            "Basir Ahamad",
            "Narayan Joshi",
            "Pratish GC",
            "Subash Bhandari",
        ],
    },
    {
        "team": "Kathmandu Gorkhas",
        "short": "KMG",
        "reported_count": 6,
        "note": "5 names listed in provided source (1 slot open).",
        "players": [
            "Karan KC",
            "Mohammad Aadil Alam",
            "Rashid Khan",
            "Shahab Alam",
            "Santosh Yadav",
        ],
    },
]

# Alias mapping between alternate team spellings used across modules
NPL_S3_TEAM_ALIASES: dict[str, str] = {
    "Kathmandu Gorkhas": "Kathmandu Gurkhas",
    "Sudurpashchim Royals": "Sudurpaschim Royals",
}

TOTAL_S3_LISTED_PLAYERS = sum(len(entry["players"]) for entry in NPL_S3_RETAINED_2026)


# Game setup: 8 NPL teams x 6 player slots = 48 selected player slots.
# NOTE: Game selection (NOT the official retention list). Janakpur Bolts officially
# retained only 5 players, so slot 6 is intentionally left open ("No sixth retained player").
NPL8_GAME_RETENTIONS_2026: list[dict[str, Any]] = [
    {
        "team": "Lumbini Lions",
        "short": "LML",
        "slots": 6,
        "players": [
            "Rohit Kumar Paudel",
            "Sher Malla",
            "Dilip Nath",
            "Sundeep Jora",
            "Dinesh Adhikari",
            "Abhisesh Gautam",
        ],
    },
    {
        "team": "Sudurpashchim Royals",
        "short": "SPR",
        "slots": 6,
        "players": [
            "Dipendra Singh Airee",
            "Binod Bhandari",
            "Aarif Sheikh",
            "Ishan Pandey",
            "Abinash Bohara",
            "Hemant Dhami",
        ],
    },
    {
        "team": "Karnali Yaks",
        "short": "KRY",
        "slots": 6,
        "players": [
            "Sompal Kami",
            "Gulshan Kumar Jha",
            "Nandan Yadav",
            "Deepak Dumre",
            "Pawan Sarraf",
            "Unish Bikram Singh Thakuri",
        ],
    },
    {
        "team": "Chitwan Rhinos",
        "short": "CHR",
        "slots": 6,
        "players": [
            "Kushal Malla",
            "Dev Khanal",
            "Arjun Saud",
            "Kamal Singh Airee",
            "Ranjeet Kumar",
            "Deepak Bohara",
        ],
    },
    {
        "team": "Pokhara Avengers",
        "short": "PKA",
        "slots": 6,
        "players": [
            "Kushal Bhurtel",
            "Arjun Kumal",
            "Dinesh Kharel",
            "Bipin Khatri",
            "Aakash Chand",
            "Kiran Thagunna",
        ],
    },
    {
        "team": "Biratnagar Kings",
        "short": "BRK",
        "slots": 6,
        "players": [
            "Sandeep Lamichhane",
            "Lokesh Bam",
            "Basir Ahamad",
            "Narayan Joshi",
            "Pratish GC",
            "Subash Bhandari",
        ],
    },
    {
        "team": "Kathmandu Gorkhas",
        "short": "KMG",
        "slots": 6,
        "players": [
            "Karan KC",
            "Mohammad Aadil Alam",
            "Rashid Khan",
            "Shahab Alam",
            "Santosh Yadav",
            "Bhim Sharki",
        ],
    },
    {
        "team": "Janakpur Bolts",
        "short": "JKB",
        "slots": 6,
        "open_slot_label": "No sixth retained player",
        "note": "Janakpur Bolts officially retained only 5 players.",
        "players": [
            "Anil Kumar Sah",
            "Lalit Narayan Rajbanshi",
            "Mayan Yadav",
            "Aadity Mahata",
            "Bikash Aagri",
        ],
    },
]

TOTAL_NPL8_SLOTS = 8 * 6  # 48 slots
TOTAL_NPL8_NAMED_PLAYERS = sum(len(t["players"]) for t in NPL8_GAME_RETENTIONS_2026)  # 47 named + 1 open


# NPL Season 3 (2026) — Officially Reported Marquee Players (All 8 Franchises)
# Note: Janakpur Bolts released previous marquee player Aasif Sheikh and appointed
# Lalit Narayan Rajbanshi as their new marquee player.
NPL_S3_MARQUEE_2026: list[dict[str, Any]] = [
    {"team": "Lumbini Lions", "short": "LML", "marquee_player": "Rohit Kumar Paudel", "role_note": "Captain and marquee player"},
    {"team": "Sudurpaschim Royals", "short": "SPR", "marquee_player": "Dipendra Singh Airee", "role_note": "Captain and marquee player"},
    {"team": "Biratnagar Kings", "short": "BRK", "marquee_player": "Sandeep Lamichhane", "role_note": "Captain and marquee player"},
    {"team": "Kathmandu Gorkhas", "short": "KMG", "marquee_player": "Karan KC", "role_note": "Captain and marquee player"},
    {"team": "Pokhara Avengers", "short": "PKA", "marquee_player": "Kushal Bhurtel", "role_note": "Captain and marquee player"},
    {"team": "Karnali Yaks", "short": "KRY", "marquee_player": "Sompal Kami", "role_note": "Captain and marquee player"},
    {"team": "Chitwan Rhinos", "short": "CHR", "marquee_player": "Kushal Malla", "role_note": "Captain and marquee player"},
    {"team": "Janakpur Bolts", "short": "JKB", "marquee_player": "Lalit Narayan Rajbanshi", "role_note": "New marquee player (Aasif Sheikh released)"},
]

NPL_AUCTION_BID_PER_TEAM = 9  # 9 auction players to bid per team (9 x 8 = 72)


# Complete 8-Team NPL Season 3 (2026) Retained List (7,7,6,6,6,7,7,5 = 51 named players)
# Marquee players are strictly Nepalese only. Anil Kumar Sah is the custom
# auction-system marquee designation for Janakpur Bolts (Aasif Sheikh released).
NPL8_S3_FULL_RETENTIONS_2026: list[dict[str, Any]] = [
    {
        "team": "Lumbini Lions",
        "short": "LML",
        "marquee": "Rohit Kumar Paudel",
        "players": [
            "Rohit Kumar Paudel",
            "Sher Malla",
            "Dilip Nath",
            "Sundeep Jora",
            "Dinesh Adhikari",
            "Abhisesh Gautam",
            "Tilak Bhandari",
        ],
    },
    {
        "team": "Sudurpaschim Royals",
        "short": "SPR",
        "marquee": "Dipendra Singh Airee",
        "players": [
            "Dipendra Singh Airee",
            "Binod Bhandari",
            "Aarif Sheikh",
            "Ishan Pandey",
            "Abinash Bohara",
            "Hemant Dhami",
            "Hikmat Mahara",
        ],
    },
    {
        "team": "Biratnagar Kings",
        "short": "BRK",
        "marquee": "Sandeep Lamichhane",
        "players": [
            "Sandeep Lamichhane",
            "Lokesh Bam",
            "Basir Ahamad",
            "Narayan Joshi",
            "Pratish GC",
            "Subash Bhandari",
        ],
    },
    {
        "team": "Kathmandu Gurkhas",
        "short": "KMG",
        "marquee": "Karan KC",
        "players": [
            "Karan KC",
            "Mohammad Aadil Alam",
            "Rashid Khan",
            "Shahab Alam",
            "Santosh Yadav",
            "Bhim Sharki",
        ],
    },
    {
        "team": "Pokhara Avengers",
        "short": "PKA",
        "marquee": "Kushal Bhurtel",
        "players": [
            "Kushal Bhurtel",
            "Arjun Kumal",
            "Dinesh Kharel",
            "Bipin Khatri",
            "Aakash Chand",
            "Kiran Thagunna",
        ],
    },
    {
        "team": "Karnali Yaks",
        "short": "KRY",
        "marquee": "Sompal Kami",
        "players": [
            "Sompal Kami",
            "Gulshan Kumar Jha",
            "Nandan Yadav",
            "Deepak Dumre",
            "Pawan Sarraf",
            "Unish Bikram Singh Thakuri",
            "Yuvraj Khatri",
        ],
    },
    {
        "team": "Chitwan Rhinos",
        "short": "CHR",
        "marquee": "Kushal Malla",
        "players": [
            "Kushal Malla",
            "Dev Khanal",
            "Arjun Saud",
            "Kamal Singh Airee",
            "Ranjeet Kumar",
            "Deepak Bohara",
            "Rijan Dhakal",
        ],
    },
    {
        "team": "Janakpur Bolts",
        "short": "JKB",
        "marquee": "Anil Kumar Sah",
        "marquee_note": "Custom auction-system designation (Aasif Sheikh released)",
        "players": [
            "Anil Kumar Sah",
            "Lalit Narayan Rajbanshi",
            "Mayan Yadav",
            "Aadity Mahata",
            "Bikash Aagri",
        ],
    },
]
