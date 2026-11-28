from pathlib import Path
from threading import Thread
import time

from ibapi.client import EClient
from ibapi.wrapper import EWrapper

HOST = "127.0.0.1"
PORT = 7496        # the port shown in TWS settings
CLIENT_ID = 11


class ScannerParams(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.done = False

    def nextValidId(self, orderId):
        print("Connected to TWS. Requesting scanner parameters...")
        self.reqScannerParameters()

    def scannerParameters(self, xml):
        out = Path("data/scanner_parameters.xml")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(xml, encoding="utf-8")
        print(f"Saved {out} ({len(xml):,} characters)")
        self.done = True

    def error(self, *args):
        print("IBKR message:", args)


app = ScannerParams()
app.connect(HOST, PORT, CLIENT_ID)
Thread(target=app.run, daemon=True).start()

for _ in range(30):
    if app.done:
        break
    time.sleep(1)

app.disconnect()