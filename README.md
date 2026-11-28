# IBKR Small-Cap Scanner
 
A Python tool that finds US small-cap stocks showing momentum, gaps, unusual volume or breakout activity, enriches them with live (or delayed) quotes and daily-bar statistics, and ranks them from 0 to 100.
 
> **This is an analysis and alerting tool, not a trading bot.** It contains no order code, and TWS should keep **Read-Only API** ticked. You decide whether to trade, and you place any order yourself in TWS.
> The score is a ranking aid. It is **not** a probability of profit and **not** an entry signal. Nothing here is financial advice.
 
---
 
## Contents
 
1. [What it does](#1-what-it-does)
2. [Architecture and files](#2-architecture-and-files)
3. [Scanner fundamentals](#3-scanner-fundamentals)
4. [The six scanner profiles](#4-the-six-scanner-profiles)
5. [Methodology](#5-methodology)
6. [Scoring and classes](#6-scoring-and-classes)
7. [Glossary: every column and symbol](#7-glossary-every-column-and-symbol)
8. [How to read the results](#8-how-to-read-the-results)
9. [Install on a new PC](#9-install-on-a-new-pc)
10. [Running it](#10-running-it)
11. [Configuration (`config.py`)](#11-configuration-configpy)
12. [Paper vs live account](#12-paper-vs-live-account)
13. [Troubleshooting](#13-troubleshooting)
14. [Known limitations](#14-known-limitations)
15. [Roadmap](#15-roadmap)
---
 
## 1. What it does
 
```
TWS (logged in, API enabled)
        │  official TWS API (ibapi)
        ▼
run_scanners.py     six API scans  ──►  data/scan_results.csv
        ▼
enrich_quotes.py    quotes + 1 year of daily bars  ──►  data/quotes.csv
        ▼
rank_candidates.py  filters + score 0-100  ──►  data/ranked.csv
```
 
1. **Discover**: six IBKR scanners find candidate stocks.
2. **Merge**: duplicates are combined, and each stock keeps the list of scanners that found it.
3. **Enrich**: for the top candidates the tool requests bid/ask/last and one year of daily bars, then calculates change %, gap %, relative volume, dollar volume and distance from the 52-week high.
4. **Rank**: hard filters remove unsuitable stocks, and the rest receive a score and a class.
---
 
## 2. Architecture and files
 
```
ibkr-smallcap-scanner/
├── config.py               all settings (universe, scanners, quotes, ranking)
├── run_scanners.py         step 1 - six IBKR scans
├── enrich_quotes.py        step 2 - quotes and daily-bar metrics
├── rank_candidates.py      step 3 - filters, score, class
├── run_all.bat             one-click run of steps 1-3 (asks paper or live)
├── get_scanner_params.py   utility - downloads IBKR's scanner XML
├── find_scanner_keys.py    utility - extracts scan codes and filter names from the XML
├── list_stk_types.py       utility - lists the Stock type values (inc:CORP, ...)
├── README.md
└── data/
    ├── scanner_parameters.xml   IBKR's list of valid scan codes and filters
    ├── scanner_keys.txt         summary extracted from the XML
    ├── scan_results.csv         output of step 1
    ├── quotes.csv               output of step 2
    └── ranked.csv               output of step 3 (the final list)
```
 
`config.py` is the only file you normally edit.
 
---
 
## 3. Scanner fundamentals
 
### 3.1 What an IBKR scanner is
An IBKR market scanner takes an **instrument** (stocks), a **location** (which markets), a **scan code** (how to rank) and optional **filters**, and returns up to **50 contracts**, ranked.
 
Things to know:
 
| Fact | Consequence |
|---|---|
| The API scanner returns **contracts only** (symbol, conId, exchange), not prices or volume | Quotes and statistics must be requested separately (`enrich_quotes.py`) |
| Up to **50 rows** per scan | A busy scan always shows 50. There can be more matches than you see |
| Up to **10 active API scans** at once | Six scanners fit comfortably |
| The scan refreshes roughly **once a minute** | It is a **discovery** tool, not an entry trigger |
| TWS and the API can expose different filters | `scanner_parameters.xml` is the source of truth for names and values |
| **IBKR defines the filter formulas**, not this project | Verify them against the TWS columns (see 14) |
 
### 3.2 Where the exact names come from
`get_scanner_params.py` calls `reqScannerParameters()` and saves IBKR's full XML (about 2 MB) to `data/scanner_parameters.xml`. Every scan code and filter tag used in `config.py` was taken from that file, not guessed:
 
| Item | Name in the API |
|---|---|
| Top % Gainers | `TOP_PERC_GAIN` |
| Top % Losers | `TOP_PERC_LOSE` |
| Hot Contracts by Volume | `HOT_BY_VOLUME` |
| Top Close-to-Open % Gainers | `HIGH_OPEN_GAP` |
| Top Close-to-Open % Losers | `LOW_OPEN_GAP` |
| Top Volume Rate | `TOP_VOLUME_RATE` |
| Price / Price ($) filters | `priceAbove`, `priceBelow` |
| Avg Volume (shares) | `avgVolumeAbove` |
| Avg Volume ($) | `avgUsdVolumeAbove` |
| Capitalization (in millions) | `marketCapAbove1e6`, `marketCapBelow1e6` |
| Change (%) | `changePercAbove`, `changePercBelow` |
| Gap (%) | `openGapPercAbove`, `openGapPercBelow` |
| Volume vs Average Volume | `volumeVsAvgAbove` |
| Stock type | `stkTypes` with values `inc:CORP`, `inc:ADR`, `inc:ETF`, `inc:ETN`, `inc:REIT`, `inc:CEF`, `inc:ETMF` and the `exc:` versions |
 
Names and values can change between TWS versions. If a scan errors after an update, re-run `get_scanner_params.py` and check the new XML.
 
### 3.3 The universe (base filters, identical in all six scans)
 
| Filter | Value | Why |
|---|---|---|
| Instrument | US stocks, location `STK.US.MAJOR` | Major US venues |
| Stock type | `inc:CORP` (common stocks only) | Removes ADRs, ETFs, ETNs, REITs, closed-end funds, rights and units |
| Market cap | $100M to $2B | Small caps, excluding the riskiest micro-caps |
| Price | $2 to $20 | Avoids sub-$2 stocks |
| Average volume | at least 500,000 shares | Activity |
| Average dollar volume | at least $5M | Liquidity in dollars, not only shares |
 
These numbers are **operating choices for this tool**, not an official definition of "small cap".
 
---
 
## 4. The six scanner profiles
 
| # | Name | Scan code | Extra filter | Looks for | Typical cause | Main weakness |
|---|---|---|---|---|---|---|
| 1 | `MOMENTUM_UP` | `TOP_PERC_GAIN` | Change % above +3 | Stocks rising now | Trend or news during the session | May be late, the move may be over |
| 2 | `MOMENTUM_DOWN` | `TOP_PERC_LOSE` | Change % below -3 | Stocks falling hard (possible shorts) | Bad news, selling | Falling stocks can bounce sharply |
| 3 | `HIGH_RVOL` | `HOT_BY_VOLUME` | Volume vs Avg Volume above 1.5 | Unusual activity | A catalyst, or large players entering | No direction: it can be selling |
| 4 | `GAP_UP` | `HIGH_OPEN_GAP` | Gap % above +3 | Stocks that opened well above yesterday's close | Overnight news or earnings | Many gaps fade |
| 5 | `GAP_DOWN` | `LOW_OPEN_GAP` | Gap % below -3 | Stocks that opened well below yesterday's close | Overnight bad news | Often empty on quiet days |
| 6 | `BREAKOUT` | `TOP_VOLUME_RATE` | Change % above +1 | Stocks whose trading rate is accelerating | Interest building | It finds activity, **not** a confirmed breakout |
 
### How they overlap
- **Gap and momentum overlap early in the day.** A stock that gaps up 5% and holds appears in both. Later, a gap that faded leaves the momentum list but stays in the gap list.
- **A stock found by several scanners is a stronger candidate.** The `signals` column counts them.
- **`HIGH_RVOL` has no direction.** Use the `direction` column.
- Use `HIGH_RVOL` at 1.5 while the market is closed and raise it to 2 during US hours (see `config.py`).
---
 
## 5. Methodology
 
### 5.1 Pipeline detail
1. **Scan** (`run_scanners.py`): sends the six scan requests, collects up to 50 rows each, merges by `conId`, sorts by number of scanners and then symbol, and saves `scan_results.csv`.
2. **Enrich** (`enrich_quotes.py`): takes the top `max_symbols` (default 20) stocks. For each one it requests market data (`reqMktData`) and one year of daily bars (`reqHistoricalData`). It then computes the metrics below and saves `quotes.csv`.
3. **Rank** (`rank_candidates.py`): applies hard filters, scores each stock, assigns a class and saves `ranked.csv`.
### 5.2 Formulas
 
All daily-bar metrics use **regular-session daily bars**; the last bar is the latest session.
 
| Metric | Formula |
|---|---|
| **Change %** | `(close - previous close) / previous close x 100` |
| **Gap %** | `(open - previous close) / previous close x 100` |
| **RVOL** (relative volume) | `today's volume / average volume of the previous 20 sessions` |
| **Dollar volume** | `close x volume` |
| **Spread %** | `(ask - bid) / ((ask + bid) / 2) x 100` |
| **52-week high** | highest daily high in the past year of bars |
| **52H% (distance from 52-week high)** | `(52-week high - close) / 52-week high x 100`. 0 means at the high |
| **Range position** | `(close - day low) / (day high - day low)`. 1 = closed at the high, 0 = at the low |
 
**Volume units:** daily-bar volume for US stocks arrives in lots of 100 shares on this setup, so `volume_multiplier = 100` converts it to shares. RVOL is a ratio, so it does not depend on this. Dollar volume does. Check it against TWS if you change data type or account.
 
### 5.3 Quote data types
`enrich_quotes.py` labels each quote with where it came from:
 
| `data_source` | Meaning | Usable for entries? |
|---|---|---|
| `live` | Real-time bid and ask | Yes |
| `delayed` | Delayed (about 15 minutes) | **No**, testing only |
| `none` | No bid/ask received | No |
 
---
 
## 6. Scoring and classes
 
### 6.1 Hard filters
A stock failing any of these is **Ineligible**, whatever its score:
 
| Filter | Default |
|---|---|
| Price | $2 to $20 (and a price must exist) |
| RVOL (if known) | at least 1.5 |
| Spread (if known) | at most 0.50% |
 
Unknown values are not penalised by the hard filters. A stock with no spread is not rejected for it, but it cannot reach High priority.
 
### 6.2 Score (0 to 100)
 
| Factor | Points | How it is earned |
|---|---|---|
| Relative volume | 30 | `min(RVOL / 4, 1) x 30` (4x average volume = full points) |
| Momentum / gap | 25 | `min(max(abs(change %), abs(gap %)) / 10, 1) x 25` (a 10% move = full) |
| Dollar volume | 20 | `min(dollar volume / $50M, 1) x 20` |
| Spread quality | 15 | up to 0.25% = 15, up to 0.50% = 7.5, above = 0, unknown = 0 |
| Breakout | 10 | 4 for the BREAKOUT scanner, +3 if the close is near the day's extreme (range position 0.8 or more for gainers, 0.2 or less for losers), +3 if a gainer is within 3% of its 52-week high |
 
If RVOL cannot be computed but the stock came from `HIGH_RVOL`, half the RVOL points (15) are given and the note says "RVOL estimated from scanner".
 
### 6.3 Classes
 
| Class | Rule |
|---|---|
| **High priority** | Score 80 or more, spread known, no hard-filter failure |
| **Watchlist** | Score 65 or more |
| **Low priority** | Below 65 |
| **Ineligible** | Any hard filter failed |
 
A score of 80 or more with an unknown spread is capped at Watchlist, and the notes column says why.
 
All numbers are editable in `config.py` (`RANKING`). They are a starting point to test, not proven values.
 
---
 
## 7. Glossary: every column and symbol
 
### 7.1 `scan_results.csv`
 
| Column | Meaning |
|---|---|
| `symbol` | Ticker |
| `exchange` | Primary exchange |
| `conId` | IBKR's unique contract number (used to request quotes) |
| `signals` | How many scanners found the stock (1 to 6) |
| `scanners (rank)` | Which scanners and the stock's rank in each, e.g. `MOMENTUM_UP#4, GAP_UP#12` |
 
### 7.2 `quotes.csv`
 
| Column | Meaning |
|---|---|
| `bid`, `ask`, `last` | Best bid, best ask, last trade price |
| `spread_pct` | Spread in percent of the mid price |
| `class` | Spread class: `Preferred` (0.25% or less), `Acceptable` (up to 0.50%), `Reject`, `No quote` |
| `data_source` | `live`, `delayed` or `none` |
| `prev_close`, `open`, `high`, `low`, `close` | From the latest daily bar and the one before |
| `volume` | Latest session volume in shares |
| `avg_volume` | Average volume of the previous 20 sessions, in shares |
| `rvol` | Relative volume (see 5.2) |
| `change_pct`, `gap_pct` | See 5.2 |
| `dollar_volume` | `close x volume` |
| `range_pos` | Where the close sits in the day's range, 0 to 1 |
| `high_52w`, `pct_from_52w_high` | 52-week high and distance below it, in percent |
 
### 7.3 `ranked.csv` (the final list) and the console table
 
| Column | Console label | Meaning |
|---|---|---|
| `rank` | `#` | Position after sorting (eligible stocks first, then by score) |
| `symbol` | SYMBOL | Ticker |
| `direction` | DIR | `UP` if change % is 0 or more, otherwise `DOWN` |
| `score` | SCORE | 0 to 100 |
| `class` | CLASS | High priority, Watchlist, Low priority or Ineligible |
| `signals` | SIG | Number of scanners that found it |
| `scanners` | | Which ones |
| `last` | | Last price (falls back to the latest close) |
| `change_pct` | CHG% | Day change |
| `gap_pct` | GAP% | Opening gap |
| `rvol` | RVOL | Relative volume |
| `pct_from_52w_high` | 52H% | Distance below the 52-week high |
| `dollar_volume_m` | $VOL(M) | Dollar volume in millions |
| `spread_pct` | | Spread in percent (blank if no quote) |
| `data_source` | | live, delayed or none |
| `notes` | NOTES | Why a stock is Ineligible, or what is missing or estimated |
 
### 7.4 Common `notes` messages
 
| Note | Meaning |
|---|---|
| `spread unknown` | No bid/ask yet, so spread points are 0 and High priority is not possible |
| `RVOL below 1.5` | Hard filter failed: not enough relative volume |
| `price outside 2-20` | Hard filter failed |
| `spread above 0.5%` | Hard filter failed |
| `RVOL estimated from scanner` | Daily bars missing, half points given because HIGH_RVOL found it |
| `capped at Watchlist until spread is known` | Score was 80 or more but there is no spread |
| `no price` | No last price or close |
 
### 7.5 Market-data tick types used
 
| Tick | Meaning |
|---|---|
| 1, 2, 4 | Live bid, ask, last |
| 66, 67, 68 | Delayed bid, ask, last |
| 72, 73, 75, 76 | Delayed high, low, close, open |
 
### 7.6 Other symbols
- `inc:CORP` etc.: Stock type values. CORP is common stock, ADR is a depositary receipt, ETF/ETN are funds and notes, REIT is a real estate trust, CEF is a closed-end fund, ETMF is an exchange-traded mutual fund.
- `Ex` in TWS: not used by this tool.
---
 
## 8. How to read the results
 
1. **Start with `class`.** High priority means a high score, a known spread and no failed filters. Watchlist means interesting but needs confirmation. Ineligible means a hard filter failed (see `notes`).
2. **Check `data_source`.** Only `live` spreads are meaningful.
3. **Look at `signals`.** Two or three scanners together is stronger than one.
4. **Compare `change_pct` with `gap_pct`:**
   - change **higher** than gap: the stock kept rising after the open.
   - change **lower** than gap, or **negative** after a positive gap: a **gap fade**, the gap is being given back.
5. **Check `rvol`:** 2 or more means twice the usual volume. Early in the session it understates the real ratio (see 14).
6. **Check `52H%`:** 3 or less means the stock is near its yearly high (a possible breakout). 50 or more means it is far below.
7. **Check `$VOL(M)`:** more dollar volume means easier entries and exits.
8. **Check the spread:** below 0.25% is preferred, above 0.50% is rejected.
9. **Direction:** `HIGH_RVOL` stocks can be falling. Use `DIR`.
10. **Decide yourself in TWS.** Look at the chart, news and your own rules.
**Illustrative example** (made-up numbers):
 
```
# SYMBOL DIR  SCORE CLASS          CHG%  GAP%  RVOL  52H%  $VOL(M)  NOTES
1 ABCD   UP    84.0 High priority  8.5   5.2   3.8   2.1   15.8
```
ABCD is up 8.5% after a 5.2% gap (the gap held and extended), trades 3.8 times its usual volume, is 2.1% below its 52-week high, has $15.8M traded and a known acceptable spread.
 
---
 
## 9. Install on a new PC
 
Tested on Windows 10/11 with TWS (not IB Gateway) and Python 3.12+. Adapt paths as needed.
 
### 9.1 Requirements
- An **IBKR account** (paper or live) and **Trader Workstation (TWS)** installed and logged in.
- **Python 3.10 or newer** from python.org, with **"Add python.exe to PATH"** ticked in the installer.
- IBKR market-data subscriptions for **live** quotes (see 12). Delayed data works for testing.
- Check: `python --version`
### 9.2 Enable the API in TWS
1. In TWS open **Global Configuration > API > Settings**.
2. Tick **Enable ActiveX and Socket Clients**.
3. Keep **Read-Only API** ticked (the tool never places orders).
4. Note the **Socket port** (usually 7497 for paper and 7496 for live, but use what the box shows).
5. Keep `127.0.0.1` allowed (localhost only).
6. Click **Apply** then **OK**.
Settings are stored per login, so repeat this when you switch between paper and live.
 
### 9.3 Install the IBKR Python API
1. Download the **TWS API for Windows** from <https://interactivebrokers.github.io/> and install it (for example to `C:\TWS API 1050.02`). Keep **Python** selected in the installer.
2. Open Command Prompt. On Python 3.12 or newer `setuptools` is no longer bundled, and IBKR's `setup.py` needs it:
```
python -m pip install setuptools wheel
cd "C:\TWS API 1050.02\source\pythonclient"
python setup.py install
```
3. Check it:
```
python -c "import ibapi; print(ibapi.__version__)"
```
   This project was built with **ibapi 10.50.2**.
4. If `setup.py install` fails, copy the `ibapi` folder from `...\source\pythonclient\` into the project folder, next to the scripts.
5. If you see a protobuf error, run `python -m pip install protobuf`.
 
> The `ibapi` package on PyPI is not necessarily IBKR's latest official version. Prefer IBKR's own download.
 
### 9.4 Set up the project
1. Create the folder, for example `D:\ibkr-smallcap-scanner`, and copy into it all the `.py` files, `run_all.bat` and this README. Create an empty `data` folder (it is also created automatically).
2. The core scripts need only the standard library and `ibapi`. For the planned dashboard and analysis install:
```
python -m pip install pandas numpy streamlit python-dotenv
```
3. If your folder is **not** `D:\ibkr-smallcap-scanner`, edit the `cd /d` line near the top of `run_all.bat`.
### 9.5 Verify the setup
```
cd /d D:\ibkr-smallcap-scanner
python config.py                 :: prints the settings, no TWS needed
python get_scanner_params.py     :: connects to TWS, saves data\scanner_parameters.xml
```
A line like "Saved data\scanner_parameters.xml (... characters)" confirms the connection works. Messages with codes 2104, 2106 and 2158 ("data farm connection is OK") are normal.
 
### 9.6 Check the filter values on the new machine (recommended)
Names and values can differ by TWS version, so re-check them:
```
python find_scanner_keys.py
python list_stk_types.py
```
`list_stk_types.py` should list `inc:CORP`. If it does not, update `UNIVERSE["stock_type"]` in `config.py`.
 
---
 
## 10. Running it
 
### One click
Double-click **`run_all.bat`**. It asks whether TWS is on paper (port 7497) or live (port 7496), checks the port, then runs the three steps and stops at the first failure. A full run takes about 2 to 3 minutes.
 
### Step by step
```
cd /d D:\ibkr-smallcap-scanner
python run_scanners.py
python enrich_quotes.py
python rank_candidates.py
```
Output: `data\ranked.csv`. Open it in Excel, or read the console table.
 
### Suggested daily routine (US trading session)

1. **Before the market opens:** Review news and identify possible premarket movers. This project is not a dedicated premarket scanner.
2. **9:30–10:00 AM New York time:** Let the opening volatility develop and observe potential gaps and unusual activity.
3. **10:00–11:00 AM New York time:** Suggested scanning window. Run `run_all.bat`, review the ranked candidates, and select a smaller watchlist.
4. **During the remaining session:** Monitor selected candidates in TWS and look for actual price-action setups before considering a trade.
5. **After the session:** Review scanner results, missed opportunities, false signals, and execution quality.

Times above are New York local time. Convert them to Egypt time using the applicable US daylight-saving offset. These are suggested operating windows, not mandatory trading hours. Scanner results refresh roughly once per minute, while a complete pipeline run takes about 2–3 minutes, so each output is a snapshot rather than a continuously updated feed.

Outside market hours, you can still use the project to test Python, inspect previous results, and validate the ranking logic. However, quotes may be empty and gap scanners may return no candidates. Half-day sessions (for example, the day after Thanksgiving) can also make RVOL look low against full-day averages.

### Before a live-data run
In `config.py` set `QUOTES_CFG["market_data_type"] = 1` (live) and consider `HIGH_RVOL` at 2 and `RANKING["min_rvol"]` at 2.0.
 
---
 
## 11. Configuration (`config.py`)
 
| Section | What you can change |
|---|---|
| Connection | `HOST`, `PORT` (read from the `IBKR_PORT` variable set by `run_all.bat`, default 7496), `CLIENT_IDS` |
| Files | `DATA_DIR` and the three CSV paths |
| Universe | `UNIVERSE`: price range, volumes, market cap range, stock type |
| Scanners | `SCANNERS`: threshold per scanner, switch one off with `"enabled": False` |
| Quotes | `QUOTES_CFG`: number of symbols, data type (1 live, 3 delayed), volume multiplier, history length, pauses |
| Ranking | `RANKING`: weights, "full points" levels, spread limits, hard filters, breakout split, class cutoffs |
 
`python config.py` prints the current settings as a check.
 
Limits to respect: 50 rows per scan, 10 concurrent scans, 100 market-data lines shared with TWS watchlists, and pacing limits on historical data (keep `max_symbols` modest, default 20).
 
---
 
## 12. Paper vs live account
 
| | Paper | Live |
|---|---|---|
| Typical port | 7497 | 7496 |
| Account ID | usually starts with `DU` | usually starts with `U` |
| Orders | none placed by this tool | none placed by this tool |
| Market data | uses the subscriptions of the linked live account | your own subscriptions |
 
- Always check which account TWS is logged into before running.
- **Live market data through the API** generally needs the required Level 1 market-data subscriptions for US stocks, and IBKR's other API data requirements for your account. The free quotes visible inside TWS are not the same as data available to the API. Confirm requirements and prices for your own account in IBKR Client Portal, because they depend on your account type and professional / non-professional classification.
- Error **10089** means a subscription needed for API data is missing.
- The tool is safe to run on a live account in the sense that it places no orders, and Read-Only API blocks them anyway.
---
 
## 13. Troubleshooting
 
| Problem | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: setuptools` during install | Python 3.12+ has no setuptools | `python -m pip install setuptools wheel`, then `python setup.py install` |
| `ModuleNotFoundError: ibapi` | Installed in a different Python | Check `python --version` and `where python`, reinstall, or copy the `ibapi` folder next to the scripts |
| Connection refused, error **502** | API not enabled, wrong port, TWS not running | Tick Enable ActiveX and Socket Clients, apply, check the port |
| Nothing happens for 30 seconds | TWS pop-up waiting to accept the connection | Click **Accept** in TWS |
| Error **10089** | Missing subscription for API data | Check market-data subscriptions, or use delayed data (`market_data_type = 3`) for testing |
| Error **162** with "no market data permissions" on a history request | No permission for historical data | Check permissions, then see which columns are empty |
| Error **165** "no items retrieved" | An empty scan (normal for `GAP_DOWN`) | Not an error |
| Error **162** "subscription cancelled" after a scan | Confirmation of the cancel call | Harmless (hidden by the scripts) |
| Codes **2104, 2106, 2158** | Data farm connected | Normal status messages |
| Unknown filter or invalid value error | Filter name changed in your TWS version | Re-run `get_scanner_params.py` and `find_scanner_keys.py`, update `config.py` |
| `KeyError: 'change_pct'` in `rank_candidates.py` | `quotes.csv` is from an old version | Run `enrich_quotes.py` first |
| Scan counts look wrong | Market closed, or a filter was changed | Compare against the same filters in TWS Advanced Market Scanner |
| Dollar volume 100 times too small | Volume reported in lots of 100 | Set `volume_multiplier = 100` |
| Almost everything Ineligible for RVOL | Half-day or very quiet session, or RVOL cutoff too strict | Check the calendar, lower `min_rvol`, or run later |
| Empty bid/ask | Market closed, or no live subscription | Run in market hours and check `data_source` |
| `notepad file.py` opens an empty file | You created it but did not paste the code | Paste the code and save |
| File saved as `name.py.txt` | Notepad added `.txt` | Rename it, or save with type "All files" |
 
---
 
## 14. Known limitations
 
- **RVOL is not time-adjusted.** It compares today's volume so far with a 20-session average of full days, so early in the session it **understates** the real ratio. A time-of-day-normalised version is on the roadmap.
- **The scanner's RVOL filter and this tool's RVOL are separate calculations.** The scanner's `volumeVsAvg` filter is IBKR's definition. The tool's RVOL uses daily bars. They should agree roughly, not exactly.
- **Change % can differ from TWS.** This tool uses regular-session daily bars, while TWS's last price and change can include extended-hours trading.
- **`BREAKOUT` does not confirm a breakout.** It finds stocks with rising trading rate. Confirming an actual breakout (for example a one-minute close outside the first five-minute range with volume above 1.5 times the previous bars) needs intraday data and is not built yet. The 52-week-high check in the score is a daily-bar approximation.
- **Scanner location can include more venues than your TWS templates**, for example NYSE Arca. The `stkTypes` filter removes most funds anyway.
- **Delayed data is not tradeable.** Spreads from delayed quotes should not be used for entries.
- **Caps:** 50 results per scan, so a busy scan can hide further matches.
- **Pacing:** historical-data requests are rate limited, so `max_symbols` is kept small.
- **Small caps are risky:** halts, wide spreads and sharp moves happen. The tool does not detect halts.
- **No fundamental, news or sector screening** and no screening for compliance or ethical criteria. Add your own checks.
- **Score weights are untested assumptions.** Validate them on paper before relying on them.
---
 
## 15. Roadmap
 
1. **Streamlit dashboard**: ranked table, filters, sorting, class colours, stale-data warning, detail panel, optional button to run the pipeline.
2. **Intraday breakout confirmation**: opening-range breakout with volume check using 1-minute bars.
3. **Time-adjusted RVOL**: compare with average volume at the same time of day.
4. **History**: save every run to SQLite to measure how often high-score stocks followed through, and tune the weights.
5. **Alerts**: highlight stocks that newly reach High priority.
6. **Paper-trading validation**: record slippage and spread, review false positives, then adjust thresholds. No automatic order execution until this is done.
---
 
### Manual TWS templates (optional)
The same six scanners can be saved inside TWS (**New Window > Scanners > Advanced Market Scanner**) as `SC_SMALLCAP_MOMENTUM_UP`, `..._MOMENTUM_DOWN`, `..._HIGH_RVOL`, `..._GAP_UP`, `..._GAP_DOWN` and `..._BREAKOUT`, for watching live alongside the Python output. They use the same filters as section 3.3 and the table in section 4. The Python tool does not need them.
 
