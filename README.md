# NHL Goalie Analysis Tools

This directory contains tools for analyzing NHL goalie performance and calculating betting recommendations.

## Main Scripts

### `nhl_goalie_automated.py` ⭐ (Recommended)
**Automated goalie last 4 starts calculator using NHL API**

Automatically fetches goalie game logs from the NHL API and calculates the sum of goals allowed (capped at 4 per game) across their last 4 starts.

**Usage:**
```bash
# Activate virtual environment first
source venv/bin/activate

# Basic usage
python3 nhl_goalie_automated.py --goalie "Connor Hellebuyck"

# Save results
python3 nhl_goalie_automated.py --goalie "Connor Hellebuyck" --output results.csv --save-log game_log.csv
```

### `nhl_goalie_rule_model.py`
**Original betting rule model**

Applies betting rules based on goalie performance:
- If diff >= 3: Bet the team with lower total ONLY if ML >= -159
- If diff <= 2: Bet the team with lower total ONLY if that team is a dog (ML > 0)

### `nhl_goalie_last4_csv.py`
**CSV-based goalie calculator (requires pandas)**

Works with CSV files from MoneyPuck.com or other sources.

## Setup

1. **Create virtual environment:**
```bash
cd ~/Documents/code/NHL
python3 -m venv venv
source venv/bin/activate
```

2. **Install dependencies:**
```bash
pip install pandas requests nhl-api-py
```

## Quick Start

```bash
cd ~/Documents/code/NHL
source venv/bin/activate
python3 nhl_goalie_automated.py --goalie "Connor Hellebuyck"
```

## Documentation

- `AUTOMATED_USAGE.md` - Detailed usage guide for automated script
- `GOALIE_DATA_SOURCES.md` - Information about data sources

## Files

- `nhl_goalie_automated.py` - Main automated script (uses nhl-api-py)
- `nhl_goalie_last4_csv.py` - CSV-based calculator
- `nhl_goalie_last4_csv_simple.py` - CSV calculator (no dependencies)
- `nhl_goalie_rule_model.py` - Original betting model
- `nhl_goalie_rule_model_v2.py` - Improved version of betting model
- `demo_goalie_output.py` - Demo script showing output format
- `run_goalie_calc.sh` - Helper script to run calculations

