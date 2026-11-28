import re
from pathlib import Path

text = Path("data/scanner_parameters.xml").read_text(encoding="utf-8")
codes = re.findall(
    r"<code>((?:inc|exc):[^<]+)</code>\s*<displayName>([^<]*)</displayName>",
    text,
)
seen = set()
for code, name in codes:
    if code not in seen:
        seen.add(code)
        print(f"{code:20} {name}")