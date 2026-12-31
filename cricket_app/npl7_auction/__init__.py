"""Custom 7-Team NPL 2026 Live Player Auction Management System."""

from .config import (
    MAX_RETAINED_PER_TEAM,
    MAX_SOLD_PER_TEAM,
    MAX_SQUAD_PER_TEAM,
    NPL7_FRANCHISES,
    NPL7_TEAM_NAMES,
    TEAM_COUNT,
    TOTAL_RETAINED_SLOTS,
    TOTAL_SOLD_SLOTS,
    TOTAL_SQUAD_SLOTS,
)
from .engine import Npl7AuctionEngine
from .routes import create_npl7_blueprint
from .s3_retentions import (
    NPL8_GAME_RETENTIONS_2026,
    NPL_S3_RETAINED_2026,
    TOTAL_NPL8_NAMED_PLAYERS,
    TOTAL_NPL8_SLOTS,
    TOTAL_S3_LISTED_PLAYERS,
)
from .schema import init_npl7_schema

__all__ = [
    "MAX_RETAINED_PER_TEAM",
    "MAX_SOLD_PER_TEAM",
    "MAX_SQUAD_PER_TEAM",
    "NPL7_FRANCHISES",
    "NPL7_TEAM_NAMES",
    "NPL8_GAME_RETENTIONS_2026",
    "NPL_S3_RETAINED_2026",
    "TEAM_COUNT",
    "TOTAL_NPL8_NAMED_PLAYERS",
    "TOTAL_NPL8_SLOTS",
    "TOTAL_RETAINED_SLOTS",
    "TOTAL_S3_LISTED_PLAYERS",
    "TOTAL_SOLD_SLOTS",
    "TOTAL_SQUAD_SLOTS",
    "Npl7AuctionEngine",
    "create_npl7_blueprint",
    "init_npl7_schema",
]
