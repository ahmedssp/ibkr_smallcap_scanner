import csv

import config as cfg

R = cfg.RANKING
W = R["weights"]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def score_row(r):
    last = num(r["last"]) or num(r["close"])
    change, gap = num(r["change_pct"]), num(r["gap_pct"])
    rvol, dollar = num(r["rvol"]), num(r["dollar_volume"])
    spread, pos = num(r["spread_pct"]), num(r["range_pos"])
    dist = num(r.get("pct_from_52w_high"))
    scanners = r["scanners"]
    flags, reasons = [], []

    # hard filters
    if last is None:
        reasons.append("no price")
    elif not (R["min_price"] <= last <= R["max_price"]):
        reasons.append(f"price outside {R['min_price']}-{R['max_price']}")
    if rvol is not None and rvol < R["min_rvol"]:
        reasons.append(f"RVOL below {R['min_rvol']}")
    if spread is not None and spread > R["spread_max"]:
        reasons.append(f"spread above {R['spread_max']}%")

    # 1) RVOL
    if rvol is not None:
        p_rvol = min(rvol / R["rvol_full"], 1) * W["rvol"]
    elif cfg.RVOL_SCANNER in scanners:
        p_rvol = W["rvol"] * 0.5
        flags.append("RVOL estimated from scanner")
    else:
        p_rvol = 0
        flags.append("no RVOL")

    # 2) momentum / gap
    moves = [abs(x) for x in (change, gap) if x is not None]
    p_move = min(max(moves) / R["move_full_pct"], 1) * W["move"] if moves else 0

    # 3) dollar volume
    p_dollar = min(dollar / R["dollar_full"], 1) * W["dollar"] if dollar else 0

    # 4) spread quality
    if spread is None:
        p_spread = 0
        flags.append("spread unknown")
    elif spread <= R["spread_preferred"]:
        p_spread = W["spread"]
    elif spread <= R["spread_max"]:
        p_spread = W["spread"] * R["spread_acceptable_fraction"]
    else:
        p_spread = 0

    # 5) breakout
    up = (change or 0) >= 0
    p_break = 0.0
    if cfg.BREAKOUT_SCANNER in scanners:
        p_break += W["breakout"] * R["breakout_scanner_fraction"]
    if pos is not None:
        near_high = pos >= R["near_close_position"]
        near_low = pos <= 1 - R["near_close_position"]
        if (up and near_high) or (not up and near_low):
            p_break += W["breakout"] * R["breakout_close_fraction"]
    if up and dist is not None and dist <= R["near_52w_high_pct"]:
        p_break += W["breakout"] * R["breakout_52w_fraction"]

    score = round(p_rvol + p_move + p_dollar + p_spread + p_break, 1)

    if reasons:
        cls = "Ineligible"
    elif score >= R["high_priority_score"] and spread is not None:
        cls = "High priority"
    elif score >= R["watchlist_score"]:
        cls = "Watchlist"
    else:
        cls = "Low priority"
    if score >= R["high_priority_score"] and spread is None and not reasons:
        flags.append("capped at Watchlist until spread is known")

    return score, cls, "UP" if up else "DOWN", "; ".join(reasons + flags)


rows = list(csv.DictReader(cfg.QUOTES_FILE.open(encoding="utf-8")))
ranked = []
for r in rows:
    score, cls, direction, notes = score_row(r)
    ranked.append({
        "symbol": r["symbol"], "direction": direction, "score": score,
        "class": cls, "signals": r["signals"], "scanners": r["scanners"],
        "last": r["last"] or r["close"], "change_pct": r["change_pct"],
        "gap_pct": r["gap_pct"], "rvol": r["rvol"],
        "pct_from_52w_high": r.get("pct_from_52w_high", ""),
        "dollar_volume_m": round(float(r["dollar_volume"]) / 1e6, 1)
        if num(r["dollar_volume"]) else "",
        "spread_pct": r["spread_pct"], "data_source": r["data_source"],
        "notes": notes,
    })

ranked.sort(key=lambda x: (x["class"] == "Ineligible", -x["score"]))
for i, x in enumerate(ranked, start=1):
    x["rank"] = i

fields = ["rank"] + [k for k in ranked[0] if k != "rank"]
with cfg.RANKED_FILE.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(ranked)

print(f"{'#':>3} {'SYMBOL':7}{'DIR':5}{'SCORE':>6}  {'CLASS':14}"
      f"{'CHG%':>7}{'GAP%':>7}{'RVOL':>6}{'52H%':>7}{'$VOL(M)':>9}  NOTES")
for x in ranked:
    print(f"{x['rank']:>3} {x['symbol']:7}{x['direction']:5}{x['score']:>6}  "
          f"{x['class']:14}{str(x['change_pct']):>7}{str(x['gap_pct']):>7}"
          f"{str(x['rvol']):>6}{str(x['pct_from_52w_high']):>7}"
          f"{str(x['dollar_volume_m']):>9}  {x['notes']}")
print(f"\nSaved {cfg.RANKED_FILE}")