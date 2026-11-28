# IBKR Small-Cap Scanner

A Windows workflow for finding small-cap US stocks through Interactive Brokers TWS and ranking the strongest candidates with market and historical quote data.

## Requirements

- Interactive Brokers TWS or IB Gateway
- The TWS API enabled
- Python 3.10+
- `ibapi` Python package

## Setup

```powershell
python -m pip install ibapi
```

Open TWS, enable the API on the appropriate port, and configure the scanner settings in `config.py`.

## Run

Double-click `run_all.bat` or run it from PowerShell:

```powershell
.\run_all.bat
```

Choose paper trading (7497) or live (7496). Live use requires the API account permissions and is intended for read-only API operation.

## Output

Generated files are written to `Data/` and are excluded from Git:

- `scan_results.csv`
- `quotes.csv`
- `ranked.csv`
