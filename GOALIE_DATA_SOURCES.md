# NHL Goalie Last 4 Starts - Data Sources & Usage

## Overview

This package provides tools to calculate the sum of goals allowed (capped at 4 per game) across a goalie's last 4 starts. Two approaches are available:

1. **API-based** (`nhl_goalie_last4_starts.py`) - Fetches data from NHL Stats API
2. **CSV-based** (`nhl_goalie_last4_csv.py`) - Works with CSV files from data providers

---

## Data Sources

### 1. MoneyPuck.com (Recommended for CSV)

**URL:** https://moneypuck.com/data.htm

**What they provide:**
- Comprehensive goalie game logs from 2008-2009 season onward
- CSV format with columns: `goalie`, `date`, `goalsAgainst`, `decision`, etc.
- Free to download
- Updated regularly

**How to get data:**
1. Visit https://moneypuck.com/data.htm
2. Download "Goalie Game Logs" CSV for the season you need
3. Use `nhl_goalie_last4_csv.py` to process it

**CSV Format Example:**
```csv
goalie,date,goalsAgainst,decision,team,opponent
Connor Hellebuyck,2024-01-15,2,W,Winnipeg Jets,Calgary Flames
Connor Hellebuyck,2024-01-18,3,L,Winnipeg Jets,Edmonton Oilers
```

### 2. NHL Stats API (Official)

**URL:** https://statsapi.web.nhl.com/api/v1

**What they provide:**
- Official NHL statistics
- Real-time data
- Requires API calls (rate limiting applies)

**Pros:**
- Official source
- Always up-to-date
- No manual downloads

**Cons:**
- More complex to use
- Requires player ID lookup
- Rate limiting

**Use:** `nhl_goalie_last4_starts.py`

### 3. Hockey-Reference.com

**URL:** https://www.hockey-reference.com

**What they provide:**
- Historical goalie statistics
- Can export data tables
- Good for historical analysis

**Note:** May require web scraping or manual export

---

## Usage Examples

### CSV-Based Approach (Recommended)

```bash
# Basic usage
python nhl_goalie_last4_csv.py \
    --csv goalie_logs.csv \
    --goalie "Connor Hellebuyck" \
    --output results.csv

# With date filter
python nhl_goalie_last4_csv.py \
    --csv goalie_logs.csv \
    --goalie "Connor Hellebuyck" \
    --before-date 2024-01-20 \
    --output results.csv \
    --expand
```

**Python Code:**
```python
from nhl_goalie_last4_csv import load_goalie_logs, calculate_last4_starts_sum

# Load data
logs = load_goalie_logs("goalie_logs.csv")

# Calculate for one goalie
result = calculate_last4_starts_sum(logs, "Connor Hellebuyck")
print(f"Sum (capped): {result['sum_capped']}")

# Batch process multiple goalies
from nhl_goalie_last4_csv import batch_calculate_last4
results = batch_calculate_last4(logs, ["Connor Hellebuyck", "Igor Shesterkin"])
print(results)
```

### API-Based Approach

```bash
# Basic usage
python nhl_goalie_last4_starts.py \
    --goalie "Connor Hellebuyck" \
    --output results.csv

# With specific date and season
python nhl_goalie_last4_starts.py \
    --goalie "Connor Hellebuyck" \
    --before-date 2024-01-20 \
    --season 20232024
```

**Python Code:**
```python
from nhl_goalie_last4_starts import calculate_last4_starts_sum

result = calculate_last4_starts_sum("Connor Hellebuyck")
print(f"Sum (capped): {result['sum_capped']}")
```

---

## Output Format

Both scripts return a dictionary with:

```python
{
    "goalie_name": "Connor Hellebuyck",
    "sum_capped": 12.0,  # Sum of goals (capped at 4 per game)
    "total_games": 45,   # Total starts found
    "last4_games": [
        {
            "date": "2024-01-18",
            "goals_against": 3,
            "goals_against_capped": 3,
            "opponent": "Edmonton Oilers"
        },
        # ... 3 more games
    ]
}
```

---

## Requirements

```bash
pip install pandas requests
```

---

## Which Approach to Use?

**Use CSV-based (`nhl_goalie_last4_csv.py`) if:**
- ✅ You want reliable, consistent data
- ✅ You're processing many goalies at once
- ✅ You need historical data
- ✅ You want to avoid API rate limits

**Use API-based (`nhl_goalie_last4_starts.py`) if:**
- ✅ You need real-time, up-to-the-minute data
- ✅ You're only checking a few goalies
- ✅ You don't want to manage CSV files

---

## Data Format Requirements

### CSV Format (for `nhl_goalie_last4_csv.py`)

The script automatically handles common column name variations:

**Required columns (case-insensitive):**
- Goalie name: `goalie_name`, `goalie`, `player`, `name`
- Date: `game_date`, `date`, `gamedate`
- Started: `started`, `is_starter`, OR `decision` (with W/L/OTL/SOL values)
- Goals against: `goals_against`, `goalsagainst`, `ga`, `goals_allowed`

**Example:**
```csv
goalie_name,game_date,started,goals_against
Connor Hellebuyck,2024-01-15,True,2
Connor Hellebuyck,2024-01-18,True,3
```

---

## Troubleshooting

### "Could not find goalie" (API approach)
- Goalie name might not match exactly
- Try using player ID with `--player-id` flag
- Check if goalie is active in the season

### "Insufficient starts" error
- Goalie hasn't started 4 games yet
- Date filter might be too restrictive
- Check your data source has recent games

### CSV loading errors
- Check column names match expected format
- Ensure dates are in a standard format (YYYY-MM-DD)
- Verify `started` column is boolean or decision-based

---

## Next Steps

1. Download goalie logs from MoneyPuck.com
2. Use `nhl_goalie_last4_csv.py` to calculate sums
3. Integrate results into your betting model

