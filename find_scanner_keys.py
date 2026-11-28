import re
import xml.etree.ElementTree as ET
from pathlib import Path

SRC = Path("data/scanner_parameters.xml")
OUT = Path("data/scanner_keys.txt")

PATTERN = re.compile(
    r"HOT_BY_VOLUME|TOP_PERC_GAIN|TOP_PERC_LOSE|TOP_OPEN_PERC|"
    r"VOLUME_RATE|TRADE_RATE|"
    r"marketCap|stockType|avgVolume|avgUsd|avgUSD|"
    r"priceAbove|priceBelow|changePerc|gap|openGap|"
    r"volumeVs|relVol|rvol",
    re.IGNORECASE,
)

tree = ET.parse(SRC)
seen = set()
lines = []

for el in tree.iter():
    fields = {}
    for child in el:
        text = (child.text or "").strip()
        if text and len(text) < 120:
            fields[child.tag] = text
    if not fields:
        continue
    if any(PATTERN.search(v) for v in fields.values()):
        line = f"<{el.tag}> " + " | ".join(f"{k}={v}" for k, v in fields.items())
        if line not in seen:
            seen.add(line)
            lines.append(line)

OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {len(lines)} lines to {OUT}")