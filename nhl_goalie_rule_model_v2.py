"""
NHL Goalie 4-Start Betting Model

For each game with confirmed starting goalies:
1. Calculate sum of goals-against (capped at 4 per game) across last 4 starts
2. Compare the two goalies' totals
3. Apply betting rules based on the difference and moneyline odds

Rules:
- If diff >= 3: Bet the team with lower total ONLY if ML >= -159
- If diff <= 2: Bet the team with lower total ONLY if that team is a dog (ML > 0)
- If a goalie has fewer than 4 recorded starts -> no play
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional, Tuple
from pathlib import Path


# Constants
REQUIRED_STARTS = 4
FAVORITE_LIMIT = -159  # Maximum favorite odds to bet (e.g., -159 or better like -150, -120, +100)


def normalize_name(name: str) -> str:
    """Normalize goalie name for comparison (lowercase, stripped)."""
    return (name or "").strip().lower()


def parse_date(date_value) -> Optional[datetime.date]:
    """Parse various date formats into a date object."""
    if isinstance(date_value, datetime):
        return date_value.date()
    
    if pd.isna(date_value):
        return None
    
    date_str = str(date_value)
    formats = ["%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y"]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    
    # Last resort: try pandas
    try:
        return pd.to_datetime(date_value).date()
    except Exception:
        return None


def get_last_four_starts_sum(
    goalie_logs: pd.DataFrame,
    goalie_name: str,
    before_date: datetime.date
) -> Optional[float]:
    """
    Calculate sum of capped goals-against (max 4 per game) for last 4 starts.
    
    Returns None if goalie has fewer than 4 starts before the cutoff date.
    """
    normalized_name = normalize_name(goalie_name)
    
    # Filter to this goalie's starts only
    goalie_data = goalie_logs[
        (goalie_logs["started"].astype(bool)) &
        (goalie_logs["goalie_name"].astype(str).str.strip().str.lower() == normalized_name)
    ].copy()
    
    if goalie_data.empty:
        return None
    
    # Parse dates and filter to games before cutoff
    goalie_data["parsed_date"] = goalie_data["game_date"].apply(parse_date)
    goalie_data = goalie_data[
        goalie_data["parsed_date"].notna() &
        (goalie_data["parsed_date"] < before_date)
    ]
    
    if len(goalie_data) < REQUIRED_STARTS:
        return None
    
    # Sort by date descending and take last 4
    goalie_data = goalie_data.sort_values("parsed_date", ascending=False).head(REQUIRED_STARTS)
    
    # Cap goals-against at 4 and sum
    capped_goals = goalie_data["goals_against"].clip(upper=4)
    return float(capped_goals.sum())


def parse_moneyline(ml_value) -> float:
    """Convert moneyline to float, return NaN if invalid."""
    try:
        return float(ml_value)
    except (ValueError, TypeError):
        return np.nan


def determine_bet(
    away_sum: Optional[float],
    home_sum: Optional[float],
    away_ml: float,
    home_ml: float
) -> Tuple[str, bool, str]:
    """
    Determine betting recommendation based on goalie stats and moneylines.
    
    Returns:
        (pick_team, should_play, reason)
        pick_team: "Away", "Home", or ""
        should_play: True if bet should be placed, False otherwise
        reason: Explanation for the decision
    """
    # Check if we have enough data
    if away_sum is None or home_sum is None:
        return ("", False, "Insufficient last-4 starts for one or both goalies.")
    
    # Determine which goalie is better (lower sum = better)
    if away_sum < home_sum:
        pick_team = "Away"
        pick_ml = away_ml
        diff = home_sum - away_sum
    elif home_sum < away_sum:
        pick_team = "Home"
        pick_ml = home_ml
        diff = away_sum - home_sum
    else:
        return ("", False, "Sums equal; no edge by rule.")
    
    # Apply betting rules
    if diff >= 3:
        # Large difference: bet if price is reasonable
        if pd.notna(pick_ml) and pick_ml >= FAVORITE_LIMIT:
            return (pick_team, True, f"Diff {diff:.1f} ≥ 3; {pick_team} ML {pick_ml} within limit (≥ {FAVORITE_LIMIT}).")
        else:
            return (pick_team, False, f"Diff {diff:.1f} ≥ 3; price too steep (ML {pick_ml} < {FAVORITE_LIMIT}).")
    
    elif diff <= 2:
        # Small difference: only bet if underdog
        if pd.notna(pick_ml) and pick_ml > 0:
            return (pick_team, True, f"Diff {diff:.1f} ≤ 2; {pick_team} is a dog (ML {pick_ml}).")
        else:
            return (pick_team, False, f"Diff {diff:.1f} ≤ 2; {pick_team} not a dog (ML {pick_ml}).")
    
    else:
        # Shouldn't happen, but handle edge case
        return ("", False, f"No rule matched; diff={diff:.1f}.")


def process_games(
    starters_df: pd.DataFrame,
    goalie_logs_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Process all games and generate betting recommendations.
    
    Args:
        starters_df: DataFrame with game info and starting goalies
        goalie_logs_df: DataFrame with historical goalie performance
    
    Returns:
        DataFrame with recommendations for each game
    """
    results = []
    
    for _, game in starters_df.iterrows():
        game_date = parse_date(game.get("game_date"))
        if game_date is None:
            continue  # Skip games with invalid dates
        
        # Extract game info
        away_team = game.get("away_team")
        home_team = game.get("home_team")
        away_goalie = game.get("away_goalie")
        home_goalie = game.get("home_goalie")
        away_ml = parse_moneyline(game.get("away_ml"))
        home_ml = parse_moneyline(game.get("home_ml"))
        
        # Calculate goalie stats
        away_sum = get_last_four_starts_sum(goalie_logs_df, away_goalie, game_date)
        home_sum = get_last_four_starts_sum(goalie_logs_df, home_goalie, game_date)
        
        # Determine bet
        pick_team, should_play, reason = determine_bet(away_sum, home_sum, away_ml, home_ml)
        
        # Build result row
        diff = abs(home_sum - away_sum) if (away_sum is not None and home_sum is not None) else np.nan
        
        results.append({
            "game_date": game_date.isoformat(),
            "away_team": away_team,
            "home_team": home_team,
            "away_goalie": away_goalie,
            "home_goalie": home_goalie,
            "away_ml": away_ml,
            "home_ml": home_ml,
            "away_last4_ga_capped_sum": away_sum,
            "home_last4_ga_capped_sum": home_sum,
            "diff": diff,
            "recommended_side": pick_team,
            "recommended_team": home_team if pick_team == "Home" else (away_team if pick_team == "Away" else ""),
            "recommended_ml": home_ml if pick_team == "Home" else (away_ml if pick_team == "Away" else np.nan),
            "play": should_play,
            "reason": reason
        })
    
    return pd.DataFrame(results)


def validate_dataframes(starters_df: pd.DataFrame, goalie_logs_df: pd.DataFrame) -> None:
    """Validate that required columns exist in the dataframes."""
    required_starters = {"game_date", "away_team", "home_team", "away_goalie", "home_goalie", "away_ml", "home_ml"}
    required_logs = {"goalie_name", "game_date", "started", "goals_against"}
    
    starters_cols = set(col.lower() for col in starters_df.columns)
    logs_cols = set(col.lower() for col in goalie_logs_df.columns)
    
    missing_starters = required_starters - starters_cols
    missing_logs = required_logs - logs_cols
    
    if missing_starters:
        raise ValueError(f"Starters CSV missing required columns: {missing_starters}")
    if missing_logs:
        raise ValueError(f"Goalie logs CSV missing required columns: {missing_logs}")


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize all column names to lowercase."""
    return df.rename(columns={col: col.lower() for col in df.columns})


def run(
    starters_csv: str,
    goalie_logs_csv: str,
    output_csv: Optional[str] = None
) -> pd.DataFrame:
    """
    Main function to run the betting model.
    
    Args:
        starters_csv: Path to CSV with game starters and odds
        goalie_logs_csv: Path to CSV with historical goalie data
        output_csv: Optional path to save results
    
    Returns:
        DataFrame with betting recommendations
    """
    # Load data
    starters_df = pd.read_csv(starters_csv)
    goalie_logs_df = pd.read_csv(goalie_logs_csv)
    
    # Normalize column names
    starters_df = normalize_column_names(starters_df)
    goalie_logs_df = normalize_column_names(goalie_logs_df)
    
    # Validate
    validate_dataframes(starters_df, goalie_logs_df)
    
    # Process games
    results = process_games(starters_df, goalie_logs_df)
    
    # Save if requested
    if output_csv:
        results.to_csv(output_csv, index=False)
    
    return results


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="NHL Goalie 4-Start Rule Model")
    parser.add_argument("--starters", required=True, help="Path to starters CSV")
    parser.add_argument("--logs", required=True, help="Path to goalie logs CSV")
    parser.add_argument("--out", required=False, help="Optional output CSV path")
    
    args = parser.parse_args()
    results_df = run(args.starters, args.logs, args.out)
    print(results_df.to_string(index=False))

