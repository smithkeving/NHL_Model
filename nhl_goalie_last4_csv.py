"""
NHL Goalie Last 4 Starts Calculator (CSV Data Source)

Reads goalie game logs from CSV and calculates the sum of goals allowed 
(capped at 4 per game) across their last 4 starts.

Works with data from:
- MoneyPuck.com (https://moneypuck.com/data.htm)
- Other CSV sources with goalie game logs
"""

import pandas as pd
from datetime import datetime, date
from typing import Optional, Dict, List
from pathlib import Path


def load_goalie_logs(csv_path: str) -> pd.DataFrame:
    """
    Load goalie game logs from CSV file.
    
    Expected columns (case-insensitive):
    - goalie_name (or 'goalie', 'player', 'name')
    - game_date (or 'date', 'gameDate')
    - started (or 'decision' with W/L/OTL/SOL values, or boolean)
    - goals_against (or 'goalsAgainst', 'ga', 'goals_allowed')
    
    Args:
        csv_path: Path to CSV file
    
    Returns:
        DataFrame with normalized columns
    """
    df = pd.read_csv(csv_path)
    
    # Normalize column names (case-insensitive)
    df.columns = df.columns.str.lower().str.strip()
    
    # Map common column name variations
    column_mapping = {}
    
    # Goalie name column
    for col in ['goalie_name', 'goalie', 'player', 'name', 'player_name']:
        if col in df.columns:
            column_mapping[col] = 'goalie_name'
            break
    
    # Date column
    for col in ['game_date', 'date', 'gamedate', 'game_date_parsed']:
        if col in df.columns:
            column_mapping[col] = 'game_date'
            break
    
    # Started column
    for col in ['started', 'is_starter', 'starter']:
        if col in df.columns:
            column_mapping[col] = 'started'
            break
    
    # Goals against column
    for col in ['goals_against', 'goalsagainst', 'ga', 'goals_allowed']:
        if col in df.columns:
            column_mapping[col] = 'goals_against'
            break
    
    # Decision column (for MoneyPuck format)
    if 'decision' in df.columns and 'started' not in column_mapping.values():
        # Decision column indicates start: W, L, OTL, SOL = started
        df['started'] = df['decision'].isin(['W', 'L', 'OTL', 'SOL'])
        column_mapping['decision'] = 'started'
    
    # Apply column mapping
    df = df.rename(columns=column_mapping)
    
    # Validate required columns
    required = ['goalie_name', 'game_date', 'started', 'goals_against']
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"CSV missing required columns: {missing}. Found: {list(df.columns)}")
    
    # Parse dates
    df['game_date'] = pd.to_datetime(df['game_date']).dt.date
    
    # Ensure started is boolean
    if df['started'].dtype != 'bool':
        df['started'] = df['started'].astype(bool)
    
    # Ensure goals_against is numeric
    df['goals_against'] = pd.to_numeric(df['goals_against'], errors='coerce')
    
    return df[required + [col for col in df.columns if col not in required]]


def calculate_last4_starts_sum(
    goalie_logs: pd.DataFrame,
    goalie_name: str,
    before_date: Optional[date] = None
) -> Optional[Dict]:
    """
    Calculate sum of goals allowed (capped at 4) for goalie's last 4 starts.
    
    Args:
        goalie_logs: DataFrame with goalie game logs
        goalie_name: Name of the goalie (case-insensitive)
        before_date: Only include games before this date (defaults to today)
    
    Returns:
        Dictionary with:
        - sum_capped: Sum of goals (capped at 4 per game)
        - last4_games: List of the 4 games with details
        - total_games: Number of starts found
        Returns None if insufficient data
    """
    if before_date is None:
        before_date = date.today()
    
    # Normalize goalie name for matching
    goalie_name_norm = goalie_name.strip().lower()
    
    # Filter to this goalie's starts
    goalie_data = goalie_logs[
        (goalie_logs['goalie_name'].astype(str).str.strip().str.lower() == goalie_name_norm) &
        (goalie_logs['started'] == True)
    ].copy()
    
    if goalie_data.empty:
        return {
            "goalie_name": goalie_name,
            "sum_capped": None,
            "last4_games": [],
            "total_games": 0,
            "error": f"No starts found for goalie: {goalie_name}"
        }
    
    # Filter to games before cutoff date
    goalie_data = goalie_data[goalie_data['game_date'] < before_date]
    
    if len(goalie_data) < 4:
        return {
            "goalie_name": goalie_name,
            "sum_capped": None,
            "last4_games": [],
            "total_games": len(goalie_data),
            "error": f"Insufficient starts: found {len(goalie_data)}, need 4"
        }
    
    # Sort by date descending and get last 4
    goalie_data = goalie_data.sort_values('game_date', ascending=False).head(4)
    
    # Cap goals at 4 and sum
    goalie_data['goals_against_capped'] = goalie_data['goals_against'].clip(upper=4)
    sum_capped = float(goalie_data['goals_against_capped'].sum())
    
    # Format games for output
    games_list = []
    for _, game in goalie_data.iterrows():
        game_dict = {
            "date": game['game_date'].isoformat(),
            "goals_against": int(game['goals_against']),
            "goals_against_capped": int(game['goals_against_capped'])
        }
        # Add optional columns if present
        for col in ['opponent', 'team', 'decision', 'result']:
            if col in goalie_data.columns:
                game_dict[col] = game[col]
        games_list.append(game_dict)
    
    return {
        "goalie_name": goalie_name,
        "sum_capped": sum_capped,
        "last4_games": games_list,
        "total_games": len(goalie_data)
    }


def batch_calculate_last4(
    goalie_logs: pd.DataFrame,
    goalie_names: List[str],
    before_date: Optional[date] = None
) -> pd.DataFrame:
    """
    Calculate last 4 starts sum for multiple goalies.
    
    Args:
        goalie_logs: DataFrame with goalie game logs
        goalie_names: List of goalie names
        before_date: Only include games before this date
    
    Returns:
        DataFrame with results for each goalie
    """
    results = []
    
    for goalie_name in goalie_names:
        result = calculate_last4_starts_sum(goalie_logs, goalie_name, before_date)
        results.append(result)
    
    return pd.DataFrame(results)


def export_summary(
    results_df: pd.DataFrame,
    output_path: str,
    include_game_details: bool = False
) -> None:
    """
    Export results to CSV.
    
    Args:
        results_df: DataFrame from batch_calculate_last4
        output_path: Path to save CSV
        include_game_details: If True, expand last4_games into separate columns
    """
    if include_game_details:
        # Expand game details
        expanded_rows = []
        for _, row in results_df.iterrows():
            base_row = {
                "goalie_name": row["goalie_name"],
                "sum_capped": row["sum_capped"],
                "total_games": row["total_games"]
            }
            
            if row["last4_games"]:
                for i, game in enumerate(row["last4_games"], 1):
                    base_row[f"game{i}_date"] = game.get("date", "")
                    base_row[f"game{i}_goals_against"] = game.get("goals_against", "")
                    base_row[f"game{i}_goals_against_capped"] = game.get("goals_against_capped", "")
                    if "opponent" in game:
                        base_row[f"game{i}_opponent"] = game["opponent"]
            else:
                base_row["error"] = row.get("error", "")
            
            expanded_rows.append(base_row)
        
        export_df = pd.DataFrame(expanded_rows)
    else:
        # Simple format
        export_df = results_df[["goalie_name", "sum_capped", "total_games"]].copy()
        if "error" in results_df.columns:
            export_df["error"] = results_df["error"]
    
    export_df.to_csv(output_path, index=False)
    print(f"Exported {len(export_df)} results to {output_path}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Calculate goalie last 4 starts sum from CSV data"
    )
    parser.add_argument("--csv", required=True, help="Path to goalie logs CSV file")
    parser.add_argument("--goalie", required=True, help="Goalie name")
    parser.add_argument("--before-date", help="Only include games before this date (YYYY-MM-DD)")
    parser.add_argument("--output", help="Output CSV path")
    parser.add_argument("--expand", action="store_true", help="Include game details in output")
    
    args = parser.parse_args()
    
    # Load data
    print(f"Loading goalie logs from {args.csv}...")
    try:
        goalie_logs = load_goalie_logs(args.csv)
        print(f"Loaded {len(goalie_logs)} game records")
        print(f"Unique goalies: {goalie_logs['goalie_name'].nunique()}")
    except Exception as e:
        print(f"Error loading CSV: {e}")
        exit(1)
    
    # Parse before_date
    before_date = None
    if args.before_date:
        before_date = datetime.strptime(args.before_date, "%Y-%m-%d").date()
    
    # Calculate
    result = calculate_last4_starts_sum(goalie_logs, args.goalie, before_date)
    
    if result:
        print(f"\nGoalie: {result['goalie_name']}")
        print(f"Total starts found: {result['total_games']}")
        
        if result.get('error'):
            print(f"Error: {result['error']}")
        else:
            print(f"\nLast 4 Starts Sum (capped at 4 per game): {result['sum_capped']}")
            print("\nLast 4 Games:")
            for i, game in enumerate(result['last4_games'], 1):
                opponent = game.get('opponent', 'N/A')
                print(f"  {i}. {game['date']} vs {opponent}: "
                      f"{game['goals_against']} GA (capped: {game['goals_against_capped']})")
            
            # Save to CSV if requested
            if args.output:
                results_df = pd.DataFrame([result])
                export_summary(results_df, args.output, args.expand)
    else:
        print("Failed to calculate last 4 starts sum")

