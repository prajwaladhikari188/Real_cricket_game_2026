# Real Cricket 2026 — NPL Trophy Edition (v3.0)

A realistic **Python 3.11+ / Flask 3.1 / SQLite** browser-based 3D cricket game built exclusively around the **8 Nepal Premier League (NPL) franchises**, featuring authentic NPL squads & captains, **Dual Nepali & Hindi Live Commentary**, a complete **32-Match NPL Trophy Tournament** (28 league matches + 4 playoffs leading to the Grand Final), realistic articulated 3D cricketers, **DRS Hawk-Eye**, and broadcast analytics.

## Key Features

- **8 Official NPL Franchises & Realistic Squads:**
  - *Biratnagar Kings* (`Sandeep Lamichhane`), *Chitwan Rhinos* (`Kushal Malla`), *Janakpur Bolts* (`Anil Sah`), *Karnali Yaks* (`Sompal Kami`), *Kathmandu Gurkhas* (`Karan KC`), *Lumbini Lions* (`Rohit Paudel`), *Pokhara Avengers* (`Kushal Bhurtel`), *Sudurpaschim Royals* (`Dipendra Singh Airee`).
  - Proper **Team Selection** with captain/coach details, home pitch report, and interactive **Playing XI batting-order customizer** (click any two players to swap).
- **Nepali & Hindi Commentary in the Same Code (`commentary.py`):**
  - Every ball, toss, wide, no-ball, wicket, DRS review, and innings break generates native **नेपाली (Nepali)**, **हिन्दी (Hindi)**, and **English** commentary.
  - Default **Dual (`🇳🇵 NE + 🇮🇳 HI`)** ticker shows both languages live, or switch anytime with `K` (and toggle optional browser voice TTS with `V`).
- **32-Match NPL Trophy Fixtures:**
  - **Matches 1–28:** Balanced 8-team single round-robin league (7 matches per team across the 8 NPL stadiums).
  - **Matches 29–32:** Official Page Playoff bracket — **Qualifier 1** (`#1 vs #2`), **Eliminator** (`#3 vs #4`), **Qualifier 2**, and **Match 32: Grand Final for the NPL Trophy**.
- **Realistic 3D Cricketers & Stadium:**
  - Articulated batters (helmet with visor/grille, batting leg pads, gloves, willow cricket bat with idle tap & shot follow-through), running bowlers holding the red leather ball until release, crouched gloved wicketkeepers, sprinting fielders, wide-hat umpires with official signals, and live player nameplates on the pitch.
- **Full Tactical Depth:** Pitch surfaces (`Balanced`, `Flat Deck`, `Green Seam`, `Dusty Turner`), Weather/Dew, `Lofted` toggle (`L`), 4 Field Presets (`F`) + corner field radar, DRS Hawk-Eye + UltraEdge (`R`), Wagon Wheel / Pitch Map / Manhattan / Worm (`A`), Orange/Purple Cap leaders, Mini Auction, and SQLite scorecards.

## Run

```bash
python real_cricket_2026.py
```

Initializes/migrates `real_cricket_2026.db`, starts Flask at `http://127.0.0.1:5026` (auto-picking next free port if busy), and automatically opens your browser.

## Run Tests

```bash
python -m unittest discover -s tests -v
```


## Upgraded Cricket Player Auction Studio (`/api/auction/v2/*`)

- **Leagues Supported:** Nepal Premier League (NPL — 8 franchises), IPL (10), PSL (6), BPL (7), BBL (8), SA20 (6), LPL (5), The Hundred (8), and Custom Tournament Auction — each with league-specific currencies, purses, squad sizes, overseas limits, bid increments, retention rules, and RTM cards.
- **Modes:** NPL Auction, International League Auction, Custom Tournament, Practice Sandbox, AI vs AI Auto Auction, and **Server-Authoritative Multiplayer Room** (room codes, per-franchise `seat_token` authorization, reconnect support, and real-time SSE updates via `/api/auction/v2/sessions/<id>/stream`).
- **Database Tables (`cricket_app/auction/schema.py`):** `auction_categories`, `auction_players` (60+ real Nepalese & International players), `auction_sessions`, `auction_franchises`, `auction_bids`, `auction_purchases` (unique `(session_id, player_id)` preventing duplicates), and `auction_transactions` (full financial ledger).
- **Post-Auction Integration:** Assign Captain, Vice-Captain, and Wicketkeeper, export CSV reports & SA20-style Top Sales leaderboards, and sync NPL auction squads directly into the live `teams` and `players` tables.
