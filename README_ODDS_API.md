# The Odds API Integration

## Setup

1. Get your API key from https://the-odds-api.com/
2. Set it as an environment variable:
   ```bash
   export THE_ODDS_API_KEY=your_api_key_here
   ```

Or pass it directly when running the script:
```bash
python merge_goalie_matchups.py --odds-source theoddsapi --odds-api-key your_key
```

## Usage

### Basic usage with The Odds API:
```bash
python merge_goalie_matchups.py --odds-source theoddsapi --print
```

### Test the API connection:
```bash
python test_odds_api.py your_api_key
```

## API Rate Limits

The Odds API has rate limits based on your subscription:
- Free tier: 500 requests/month
- Paid tiers: Higher limits

The script will automatically handle API responses and show errors if there are issues.

## Data Retrieved

The integration fetches:
- **Moneyline odds** (away_ml, home_ml) - American format
- **Total/Over-Under** (total) - Goals line
- **Spreads** (away_spread, home_spread) - Point spreads

Odds are averaged across multiple bookmakers for more accurate representation.
