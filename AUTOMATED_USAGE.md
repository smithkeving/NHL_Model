# Automated Goalie Last 4 Starts Calculator - Usage Guide

## Overview

The `nhl_goalie_automated.py` script automatically:
1. Fetches goalie game logs from NHL Stats API
2. Calculates the sum of goals allowed (capped at 4 per game) in last 4 starts
3. Optionally saves game logs to CSV for later use

## Requirements

```bash
# Activate virtual environment
cd /Users/kevin.smith/Downloads
source venv/bin/activate

# Packages are already installed:
# - pandas
# - requests
```

## Basic Usage

### Single Goalie

```bash
source venv/bin/activate
python3 nhl_goalie_automated.py --goalie "Connor Hellebuyck"
```

### With Date Filter

```bash
python3 nhl_goalie_automated.py \
    --goalie "Connor Hellebuyck" \
    --before-date 2024-01-20
```

### Save Game Log to CSV

```bash
python3 nhl_goalie_automated.py \
    --goalie "Connor Hellebuyck" \
    --save-log hellebuyck_log.csv
```

### Save Results to CSV

```bash
python3 nhl_goalie_automated.py \
    --goalie "Connor Hellebuyck" \
    --output results.csv
```

### Using Player ID (if name search fails)

```bash
python3 nhl_goalie_automated.py \
    --goalie "Connor Hellebuyck" \
    --player-id 8475215
```

## Batch Processing

### Process Multiple Goalies

Create a file `goalies.txt` with one goalie name per line:
```
Connor Hellebuyck
Igor Shesterkin
Andrei Vasilevskiy
```

Then run:
```bash
python3 nhl_goalie_automated.py \
    --batch goalies.txt \
    --output batch_results.csv
```

## Output Format

The script outputs:
- Goalie name
- Total starts found
- Last 4 starts sum (capped at 4 per game)
- Detailed breakdown of each of the last 4 games
- Any errors or warnings

Example output:
```
============================================================
Goalie: Connor Hellebuyck
============================================================
Total starts found: 45

Last 4 Starts Sum (capped at 4 per game): 12.0

Last 4 Games:
------------------------------------------------------------
  1. 2024-01-18 vs Edmonton Oilers           | 3 GA (capped: 3) | L
  2. 2024-01-15 vs Calgary Flames            | 2 GA (capped: 2) | W
  3. 2024-01-12 vs Toronto Maple Leafs       | 5 GA (capped: 4) (CAPPED) | L
  4. 2024-01-10 vs Vancouver Canucks         | 3 GA (capped: 3) | W
------------------------------------------------------------
```

## Python API Usage

You can also use it programmatically:

```python
from nhl_goalie_automated import get_goalie_last4_automated
from datetime import date

# Get last 4 starts sum
result = get_goalie_last4_automated(
    "Connor Hellebuyck",
    before_date=date(2024, 1, 20),
    save_csv="goalie_log.csv"
)

if result:
    print(f"Sum capped: {result['sum_capped']}")
    print(f"Total games: {result['total_games']}")
    for game in result['last4_games']:
        print(f"{game['date']}: {game['goals_against']} GA")
```

## Troubleshooting

### Network Errors

If you see "Network error: Could not connect to NHL API":
- Check your internet connection
- The NHL API might be temporarily unavailable
- Try again in a few minutes

### "Could not find goalie"

- Try using the full name (e.g., "Connor Hellebuyck" not "Hellebuyck")
- Check spelling
- Use `--player-id` if you know the NHL player ID
- The goalie might not be active in the current season

### "Insufficient starts"

- The goalie hasn't started 4 games yet
- Date filter might be too restrictive
- Try removing `--before-date` or adjusting the date

## Integration with Betting Model

Once you have the last 4 starts sums, you can integrate with your betting model:

```python
from nhl_goalie_automated import get_goalie_last4_automated

# Get sums for both goalies in a game
away_goalie_sum = get_goalie_last4_automated("Away Goalie Name")
home_goalie_sum = get_goalie_last4_automated("Home Goalie Name")

if away_goalie_sum and home_goalie_sum:
    diff = abs(away_goalie_sum['sum_capped'] - home_goalie_sum['sum_capped'])
    better_goalie = "Away" if away_goalie_sum['sum_capped'] < home_goalie_sum['sum_capped'] else "Home"
    
    # Apply your betting rules...
```

## Notes

- The script requires internet connectivity to fetch data from NHL API
- API calls are rate-limited, so batch processing includes delays
- Game logs can be saved for offline analysis
- The script automatically handles the current season

