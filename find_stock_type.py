import re
from pathlib import Path

text = Path("data/scanner_parameters.xml").read_text(encoding="utf-8")
hits = list(re.finditer(r"stockType|StockType", text))
print(f"{len(hits)} matches")

with open("data/stock_type.txt", "w", encoding="utf-8") as f:
    for m in hits[:10]:
        s = max(0, m.start() - 200)
        f.write(text[s:m.end() + 400].replace("\n", " ") + "\n-----\n")