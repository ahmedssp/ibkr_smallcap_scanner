"""
Central settings for the IBKR small-cap scanner.
Change values here; the scripts read them.
"""
import os
from pathlib import Path

# ---------------------------------------------------------------- connection
HOST = "127.0.0.1"
# run_all.bat sets IBKR_PORT (7497 = paper, 7496 = live). Default: live port.
PORT = int(os.environ.get("IBKR_PORT", "7496"))
CLIENT_IDS = {"scanners": 12, "quotes": 13}

# --------------------------------------------------------------------- files
DATA_DIR = Path("data")
SCAN_RESULTS = DATA_DIR / "scan_results.csv"
QUOTES_FILE = DATA_DIR / "quotes.csv"
RANKED_FILE = DATA_DIR / "ranked.csv"

# ------------------------------------------------------------------ universe
LOCATION = "STK.US.MAJOR"
ROWS_PER_SCAN = 50            # API maximum per scan
SCAN_TIMEOUT_SECONDS = 60

UNIVERSE = {
    "price_min": 2,
    "price_max": 10,
    "avg_volume_min": 500_000,            # shares
    "avg_usd_volume_min": 5_000_000,      # dollars
    "market_cap_min_m": 100,              # millions
    "market_cap_max_m": 2000,             # millions
    "stock_type": "inc:CORP",             # common stocks only (not ADR/ETF/ETN/REIT/CEF)
}


def base_filters():
    """Filters applied to every scanner, as (tag, value) pairs."""
    u = UNIVERSE
    return [
        ("priceAbove", str(u["price_min"])),
        ("priceBelow", str(u["price_max"])),
        ("avgVolumeAbove", str(u["avg_volume_min"])),
        ("avgUsdVolumeAbove", str(u["avg_usd_volume_min"])),
        ("marketCapAbove1e6", str(u["market_cap_min_m"])),
        ("marketCapBelow1e6", str(u["market_cap_max_m"])),
        ("stkTypes", u["stock_type"]),
    ]


# ------------------------------------------------------------------ scanners
# id -> settings. Set "enabled" to False to skip one.
# Extra "filters" are added on top of base_filters().
SCANNERS = {
    1001: {"name": "MOMENTUM_UP",   "code": "TOP_PERC_GAIN",   "enabled": True,
           "filters": [("changePercAbove", "3")]},
    1002: {"name": "MOMENTUM_DOWN", "code": "TOP_PERC_LOSE",   "enabled": True,
           "filters": [("changePercBelow", "-3")]},
    1003: {"name": "HIGH_RVOL",     "code": "HOT_BY_VOLUME",   "enabled": True,
           "filters": [("volumeVsAvgAbove", "2")]},   # use 2 during market hours
    1004: {"name": "GAP_UP",        "code": "HIGH_OPEN_GAP",   "enabled": True,
           "filters": [("openGapPercAbove", "3")]},
    1005: {"name": "GAP_DOWN",      "code": "LOW_OPEN_GAP",    "enabled": True,
           "filters": [("openGapPercBelow", "-3")]},
    1006: {"name": "BREAKOUT",      "code": "TOP_VOLUME_RATE", "enabled": True,
           "filters": [("changePercAbove", "1")]},
}

# scanner names the ranking looks for
BREAKOUT_SCANNER = "BREAKOUT"
RVOL_SCANNER = "HIGH_RVOL"

# -------------------------------------------------------------------- quotes
QUOTES_CFG = {
    "max_symbols": 20,           # top candidates to request (limit is 100 data lines)
    "market_data_type": 3,       # 1 = live, 3 = delayed. Use 1 once live data works
    "volume_multiplier": 100,    # daily-bar volume is in lots of 100 shares
    "hist_duration": "1 Y",      # needed for the 52-week high
    "hist_bar_size": "1 day",
    "avg_volume_days": 20,
    "request_pause": 0.25,       # seconds between requests (pacing)
    "hist_timeout": 45,
    "tick_wait": 5,
}

# ------------------------------------------------------------------- ranking
RANKING = {
    # points per factor (total 100)
    "weights": {"rvol": 30, "move": 25, "dollar": 20, "spread": 15, "breakout": 10},

    # what earns full points
    "rvol_full": 4.0,                 # 4x average volume
    "move_full_pct": 10.0,            # a 10% change or gap
    "dollar_full": 50_000_000,        # $50M traded

    # spread (percent)
    "spread_preferred": 0.25,
    "spread_max": 0.50,               # above this = hard reject
    "spread_acceptable_fraction": 0.5,   # share of spread points for 0.25-0.50%

    # hard filters
    "min_price": UNIVERSE["price_min"],
    "max_price": UNIVERSE["price_max"],
    "min_rvol": 1.5,                  # raise to 2.0 for live market hours

    # breakout points split (fractions of the breakout weight)
    "breakout_scanner_fraction": 0.4,
    "breakout_close_fraction": 0.3,   # close near the day's high/low
    "breakout_52w_fraction": 0.3,     # within near_52w_high_pct of the yearly high
    "near_close_position": 0.8,       # close in top 20% of the day's range
    "near_52w_high_pct": 3.0,

    # classes
    "high_priority_score": 80,
    "watchlist_score": 65,
}


if __name__ == "__main__":
    print(f"Host/port : {HOST}:{PORT}")
    print(f"Universe  : {UNIVERSE}")
    print("Scanners  :")
    for rid, s in SCANNERS.items():
        state = "on " if s["enabled"] else "off"
        print(f"  {rid} [{state}] {s['name']:14} {s['code']:16} {s['filters']}")
    print(f"Quotes    : {QUOTES_CFG}")
    print(f"Weights   : {RANKING['weights']} (sum {sum(RANKING['weights'].values())})")

    #    "market_data_type": 3,       # 1 = live, 3 = delayed. Use 1 once live data works
    #    "filters": [("volumeVsAvgAbove", "2")]},   # use 2 during market hours
