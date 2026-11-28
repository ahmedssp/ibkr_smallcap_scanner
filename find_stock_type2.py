import re
from pathlib import Path

text = Path("data/scanner_parameters.xml").read_text(encoding="utf-8")

patterns = {
    "stk type (any case)":  r"stk.?type",
    "stock type (any case)": r"stock.?type",
    "security type":        r"sec.?type",
    "instrument type":      r"instrument.?type",
    "CORP as a value":      r"(?<![A-Za-z])CORP(?![A-Za-z])",
    "ADR as a value":       r"(?<![A-Za-z])ADR(?![A-Za-z])",
}

out = Path("data/stock_type2.txt")
with out.open("w", encoding="utf-8") as f:
    for label, pat in patterns.items():
        hits = list(re.finditer(pat, text, re.IGNORECASE if "any case" in label else 0))
        f.write(f"\n===== {label}: {len(hits)} matches =====\n")
        for m in hits[:3]:
            s = max(0, m.start() - 150)
            f.write(text[s:m.end() + 250].replace("\n", " ") + "\n---\n")

print("Saved", out)