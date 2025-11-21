# Betting Recommendations Tracking System

This system automatically tracks your betting recommendations and allows you to record outcomes to measure accuracy over time.

## How It Works

### Automatic Recording
When you run `merge_goalie_matchups.py`, any betting recommendations are automatically saved to `betting_recommendations_tracking.csv`.

**What gets recorded:**
- Game date and time
- Teams playing
- Betting recommendation (e.g., "Bet PIT")
- Recommended team
- Goalie stats (Last 4 starts for both goalies)
- Difference in goals allowed
- Moneyline odds at time of recommendation
- Date/time the recommendation was recorded

### Manual Outcome Updates
After games are played, update the outcomes using `update_game_outcomes.py`.

## Usage

### 1. View Pending Recommendations

See all recommendations that haven't been resolved yet:

```bash
python update_game_outcomes.py --list-pending
```

This shows you all games with recommendations that need outcomes updated.

### 2. Update an Outcome

After a game is played, update the result:

```bash
python update_game_outcomes.py --update \
  --game-date 2025-11-14 \
  --away PIT \
  --home NSH \
  --recommended PIT \
  --outcome Win \
  --winner PIT \
  --score-away 3 \
  --score-home 2
```

**Parameters:**
- `--game-date`: Game date (YYYY-MM-DD)
- `--away`: Away team abbreviation
- `--home`: Home team abbreviation
- `--recommended`: Team that was recommended
- `--outcome`: `Win`, `Loss`, or `Push`
- `--winner`: Team that won the game
- `--score-away`: Away team final score (optional)
- `--score-home`: Home team final score (optional)

### 3. View Accuracy Report

Get statistics on your betting performance:

```bash
python update_game_outcomes.py --report
```

**Shows:**
- Total recommendations
- Resolved vs pending
- Wins, losses, pushes
- Win rate percentage
- Total profit/loss
- ROI (Return on Investment)

## Example Workflow

**Day 1 - Generate Recommendations:**
```bash
python merge_goalie_matchups.py --odds-source theoddsapi --print
```
→ Recommendations automatically saved to tracking file

**Day 2 - After Games Played:**
```bash
# List what needs updating
python update_game_outcomes.py --list-pending

# Update outcomes
python update_game_outcomes.py --update \
  --game-date 2025-11-14 --away PIT --home NSH \
  --recommended PIT --outcome Win --winner PIT

# Check your stats
python update_game_outcomes.py --report
```

## Data Storage

**File:** `betting_recommendations_tracking.csv`

**Columns:**
- `game_date`: Date of the game
- `game_time`: Time of the game
- `away_team`, `home_team`: Team abbreviations
- `betting_action`: Full recommendation text
- `recommended_team`: Team to bet on
- `away_last4`, `home_last4`: Goalie stats
- `difference`: Difference in goals allowed
- `away_ml`, `home_ml`: Moneyline odds
- `odds_at_recommendation`: Odds for recommended team
- `outcome`: Win/Loss/Push (filled in later)
- `result`: Same as outcome
- `profit_loss`: Calculated P/L (assuming $100 bets)
- `recorded_date`: When recommendation was recorded

## Profit/Loss Calculation

The system calculates P/L assuming $100 bets:
- **Win with +150 odds**: Profit = $150
- **Win with -120 odds**: Profit = $83.33
- **Loss**: Loss = -$100
- **Push**: $0

## Integration with Daily Workflow

The tracking happens automatically when you run your daily workflow. No additional steps needed - just update outcomes after games are played!

## Future Enhancements

Potential additions:
- Automatic outcome fetching from NHL API
- Google Sheets integration for tracking
- Historical analysis and trends
- Filtering by date ranges
- Export reports

