import csv
import statistics
import time
from threading import Thread

from ibapi.client import EClient
from ibapi.contract import Contract
from ibapi.wrapper import EWrapper

import config as cfg

Q = cfg.QUOTES_CFG
R = cfg.RANKING
REAL = {1: "bid", 2: "ask", 4: "last"}
DELAYED = {66: "bid", 67: "ask", 68: "last"}


class Quotes(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.data = {}
        self.bars = {}
        self.hist_done = set()

    def tickPrice(self, reqId, tickType, price, attrib):
        d = self.data.get(reqId)
        if d is None or price is None or price <= 0:
            return
        if tickType in REAL:
            d["live"][REAL[tickType]] = price
        elif tickType in DELAYED:
            d["delayed"][DELAYED[tickType]] = price

    def historicalData(self, reqId, bar):
        self.bars.setdefault(reqId, []).append(bar)

    def historicalDataEnd(self, reqId, start, end):
        self.hist_done.add(reqId)

    def error(self, reqId, errorCode, errorString, *rest):
        if 2100 <= errorCode < 2200:
            return
        print(f"IBKR error {errorCode} (req {reqId}): {errorString}")
        if reqId >= 3000:
            self.hist_done.add(reqId)


def classify(spread):
    if spread is None:
        return "No quote"
    if spread <= R["spread_preferred"]:
        return "Preferred"
    if spread <= R["spread_max"]:
        return "Acceptable"
    return "Reject"


def metrics(bars):
    empty = dict(prev_close="", open="", high="", low="", close="", volume="",
                 avg_volume="", rvol="", change_pct="", gap_pct="",
                 dollar_volume="", range_pos="",
                 high_52w="", pct_from_52w_high="")
    if len(bars) < 6:
        return empty
    n = Q["avg_volume_days"]
    mult = Q["volume_multiplier"]
    last, prev = bars[-1], bars[-2]
    prior_vols = [float(b.volume) for b in bars[-(n + 1):-1] if float(b.volume) > 0]
    if not prior_vols or prev.close <= 0:
        return empty
    avg_vol = statistics.mean(prior_vols)
    vol = float(last.volume)
    rng = last.high - last.low
    high_52w = max(b.high for b in bars)
    return dict(
        prev_close=prev.close, open=last.open, high=last.high, low=last.low,
        close=last.close,
        volume=vol * mult,
        avg_volume=round(avg_vol * mult),
        rvol=round(vol / avg_vol, 2),
        change_pct=round((last.close - prev.close) / prev.close * 100, 2),
        gap_pct=round((last.open - prev.close) / prev.close * 100, 2),
        dollar_volume=round(last.close * vol * mult),
        range_pos=round((last.close - last.low) / rng, 2) if rng > 0 else "",
        high_52w=high_52w,
        pct_from_52w_high=round((high_52w - last.close) / high_52w * 100, 2),
    )


rows = list(csv.DictReader(cfg.SCAN_RESULTS.open(encoding="utf-8")))[:Q["max_symbols"]]

app = Quotes()
app.connect(cfg.HOST, cfg.PORT, cfg.CLIENT_IDS["quotes"])
Thread(target=app.run, daemon=True).start()
time.sleep(2)
app.reqMarketDataType(Q["market_data_type"])

for idx, r in enumerate(rows):
    c = Contract()
    c.conId = int(r["conId"])
    c.symbol = r["symbol"]
    c.secType = "STK"
    c.exchange = "SMART"
    c.currency = "USD"
    app.data[2000 + idx] = {"live": {}, "delayed": {}}
    app.reqMktData(2000 + idx, c, "", False, False, [])
    app.reqHistoricalData(3000 + idx, c, "", Q["hist_duration"], Q["hist_bar_size"],
                          "TRADES", 1, 1, False, [])
    time.sleep(Q["request_pause"])

deadline = time.time() + Q["hist_timeout"]
while len(app.hist_done) < len(rows) and time.time() < deadline:
    time.sleep(0.5)
time.sleep(Q["tick_wait"])

for rid in app.data:
    app.cancelMktData(rid)
app.disconnect()

out_rows = []
for idx, r in enumerate(rows):
    d = app.data[2000 + idx]
    if "bid" in d["live"] and "ask" in d["live"]:
        q, source = d["live"], "live"
    elif "bid" in d["delayed"] and "ask" in d["delayed"]:
        q, source = d["delayed"], "delayed"
    else:
        q, source = d["live"] or d["delayed"], "none"

    bid, ask, last = q.get("bid"), q.get("ask"), q.get("last")
    spread = None
    if bid and ask and ask >= bid:
        spread = (ask - bid) / ((ask + bid) / 2) * 100

    m = metrics(app.bars.get(3000 + idx, []))
    out_rows.append({
        "symbol": r["symbol"], "conId": r["conId"], "signals": r["signals"],
        "scanners": r["scanners (rank)"],
        "bid": bid, "ask": ask, "last": last,
        "spread_pct": round(spread, 3) if spread is not None else "",
        "class": classify(spread), "data_source": source,
        **m,
    })

with cfg.QUOTES_FILE.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
    w.writeheader()
    w.writerows(out_rows)

print(f"{'SYMBOL':7}{'SIG':>4}{'BID':>8}{'ASK':>8}{'SPR%':>7}  "
      f"{'CHG%':>7}{'GAP%':>7}{'RVOL':>6}{'FROM52H%':>9}{'VOLUME':>13}")
for r in out_rows:
    print(f"{r['symbol']:7}{r['signals']:>4}{str(r['bid']):>8}{str(r['ask']):>8}"
          f"{str(r['spread_pct']):>7}  {str(r['change_pct']):>7}"
          f"{str(r['gap_pct']):>7}{str(r['rvol']):>6}"
          f"{str(r['pct_from_52w_high']):>9}{str(r['volume']):>13}")
print(f"\nSaved {cfg.QUOTES_FILE}")