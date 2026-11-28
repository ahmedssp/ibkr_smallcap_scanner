import csv
import time
from collections import defaultdict
from threading import Thread

from ibapi.client import EClient
from ibapi.scanner import ScannerSubscription
from ibapi.tag_value import TagValue
from ibapi.wrapper import EWrapper

import config as cfg

ACTIVE = {rid: s for rid, s in cfg.SCANNERS.items() if s["enabled"]}


class Scanner(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.finished = set()
        self.counts = defaultdict(int)
        self.stocks = {}

    def nextValidId(self, orderId):
        print(f"Connected on port {cfg.PORT}. Starting {len(ACTIVE)} scans...")
        for rid, s in ACTIVE.items():
            sub = ScannerSubscription()
            sub.instrument = "STK"
            sub.locationCode = cfg.LOCATION
            sub.scanCode = s["code"]
            sub.numberOfRows = cfg.ROWS_PER_SCAN
            filters = [TagValue(k, v) for k, v in cfg.base_filters() + s["filters"]]
            self.reqScannerSubscription(rid, sub, [], filters)

    def scannerData(self, reqId, rank, contractDetails, distance,
                    benchmark, projection, legsStr):
        c = contractDetails.contract
        name = ACTIVE[reqId]["name"]
        row = self.stocks.setdefault(
            c.conId,
            {"symbol": c.symbol, "exchange": c.primaryExchange, "scanners": {}},
        )
        row["scanners"][name] = rank + 1
        self.counts[name] += 1

    def scannerDataEnd(self, reqId):
        self.finished.add(reqId)
        self.cancelScannerSubscription(reqId)
        print(f"Finished {ACTIVE[reqId]['name']}")

    def error(self, reqId, errorCode, errorString, *rest):
        if 2100 <= errorCode < 2200 or errorCode in (162, 165):
            return
        print(f"IBKR error {errorCode} (req {reqId}): {errorString}")
        if reqId in ACTIVE:
            self.finished.add(reqId)


app = Scanner()
app.connect(cfg.HOST, cfg.PORT, cfg.CLIENT_IDS["scanners"])
Thread(target=app.run, daemon=True).start()

deadline = time.time() + cfg.SCAN_TIMEOUT_SECONDS
while len(app.finished) < len(ACTIVE) and time.time() < deadline:
    time.sleep(1)
app.disconnect()

rows = sorted(
    app.stocks.items(),
    key=lambda kv: (-len(kv[1]["scanners"]), kv[1]["symbol"]),
)
cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
with cfg.SCAN_RESULTS.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["symbol", "exchange", "conId", "signals", "scanners (rank)"])
    for con_id, r in rows:
        sc = ", ".join(f"{k}#{v}" for k, v in r["scanners"].items())
        w.writerow([r["symbol"], r["exchange"], con_id, len(r["scanners"]), sc])

print("\nResults per scanner:")
for s in ACTIVE.values():
    print(f"  {s['name']}: {app.counts[s['name']]}")
print(f"\n{len(rows)} unique stocks saved to {cfg.SCAN_RESULTS}")