"""
Merge starting goalies with last 4 starts statistics.

Combines data from starting_goalies.csv and all_goalies_last4.csv to create
a single output with matchup information including goalie stats and betting odds.
"""

import pandas as pd
from typing import Optional
from fetch_odds import fetch_game_odds, format_american_odds
from config import get_odds_api_key, get_odds_source


def normalize_name(name: str) -> str:
    """Normalize goalie name for matching (lowercase, strip whitespace)."""
    if pd.isna(name) or not name:
        return ""
    return str(name).strip().lower()


def parse_american_odds(odds_str: str) -> Optional[float]:
    """
    Parse American odds string to numeric value.
    
    Examples:
        "+150" -> 150.0
        "-150" -> -150.0
        "N/A" -> None
    """
    if pd.isna(odds_str) or not odds_str or odds_str == "N/A":
        return None
    
    try:
        # Remove any whitespace
        odds_str = str(odds_str).strip()
        # Remove + sign if present
        if odds_str.startswith('+'):
            return float(odds_str[1:])
        else:
            return float(odds_str)
    except (ValueError, AttributeError):
        return None


def calculate_betting_recommendation(
    away_last4: Optional[float],
    home_last4: Optional[float],
    away_ml: str,
    home_ml: str,
    away_team: str,
    home_team: str
) -> str:
    """
    Calculate betting recommendation based on goalie stats and odds.
    
    Logic:
    1. If difference >= 3 AND line for better goalie is -159 to -101: "Bet <team>"
    2. If difference is 0-2 AND line for better goalie is +100 or greater: "Bet <team>"
    3. If difference >= 3 AND line for better goalie is +100 or greater: "Bet <team> + Parlay Candidate"
    
    Args:
        away_last4: Away goalie's last 4 starts sum
        home_last4: Home goalie's last 4 starts sum
        away_ml: Away team moneyline odds (American format string)
        home_ml: Home team moneyline odds (American format string)
        away_team: Away team abbreviation
        home_team: Home team abbreviation
    
    Returns:
        Betting recommendation string
    """
    # Check if we have valid data
    if away_last4 is None or home_last4 is None:
        return ""
    
    # Determine which team has fewer goals allowed (better goalie)
    if away_last4 < home_last4:
        better_team = away_team
        better_last4 = away_last4
        better_ml_str = away_ml
        worse_last4 = home_last4
    elif home_last4 < away_last4:
        better_team = home_team
        better_last4 = home_last4
        better_ml_str = home_ml
        worse_last4 = away_last4
    else:
        # Equal goals allowed, no recommendation
        return ""
    
    # Calculate difference
    difference = abs(away_last4 - home_last4)
    
    # Parse moneyline odds
    better_ml = parse_american_odds(better_ml_str)
    
    if better_ml is None:
        # No odds available, can't make recommendation
        return ""
    
    # Apply betting logic
    if difference >= 3:
        # Difference is 3 or greater
        if -159 <= better_ml <= -101:
            return f"Bet {better_team}"
        elif better_ml >= 100:
            return f"Bet {better_team} + Parlay Candidate"
    elif 0 <= difference <= 2:
        # Difference is 0-2
        if better_ml >= 100:
            return f"Bet {better_team}"
    
    # No recommendation matches
    return ""


def find_goalie_stats(goalie_name: str, stats_df: pd.DataFrame) -> Optional[dict]:
    """
    Find goalie stats by matching name.
    
    Returns dict with sum_capped, total_starts, error, or None if not found.
    """
    if stats_df.empty or not goalie_name:
        return None
    
    goalie_name_norm = normalize_name(goalie_name)
    
    # Try exact match first
    for idx, row in stats_df.iterrows():
        stats_name_norm = normalize_name(row.get("goalie_name", ""))
        if goalie_name_norm == stats_name_norm:
            return {
                "sum_capped": row.get("sum_capped"),
                "total_starts": row.get("total_starts"),
                "error": row.get("error", "")
            }
    
    # Try partial match (in case of slight name variations)
    for idx, row in stats_df.iterrows():
        stats_name_norm = normalize_name(row.get("goalie_name", ""))
        # Check if goalie name is contained in stats name or vice versa
        if goalie_name_norm in stats_name_norm or stats_name_norm in goalie_name_norm:
            return {
                "sum_capped": row.get("sum_capped"),
                "total_starts": row.get("total_starts"),
                "error": row.get("error", "")
            }
    
    return None


def merge_matchups(
    starting_goalies_file: str = "starting_goalies.csv",
    goalie_stats_file: str = "all_goalies_last4.csv",
    output_file: str = "goalie_matchups.csv",
    odds_source: str = "manual",
    odds_api_key: Optional[str] = None,
    write_to_google_sheets: bool = False
) -> pd.DataFrame:
    """
    Merge starting goalies with last 4 starts statistics.
    
    Args:
        starting_goalies_file: Path to starting goalies CSV
        goalie_stats_file: Path to goalie stats CSV
        output_file: Path to save merged output
    
    Returns:
        DataFrame with merged matchup data
    """
    # Load data
    try:
        starting_df = pd.read_csv(starting_goalies_file)
        stats_df = pd.read_csv(goalie_stats_file)
    except FileNotFoundError as e:
        print(f"Error: Could not find file - {e}")
        # Return empty DataFrame but continue to try writing to Google Sheets
        matchups_df = pd.DataFrame()
        # Still try to write to Google Sheets (will write empty sheet)
        _write_to_google_sheets_if_enabled(matchups_df, output_file, write_to_google_sheets)
        return matchups_df
    
    if starting_df.empty:
        print("No starting goalies data found")
        matchups_df = pd.DataFrame()
        # Still try to write to Google Sheets (will write empty sheet)
        _write_to_google_sheets_if_enabled(matchups_df, output_file, write_to_google_sheets)
        return matchups_df
    
    # Fetch all odds once if using The Odds API
    all_odds_games = None
    if odds_source == "theoddsapi" and odds_api_key:
        from fetch_odds import fetch_all_odds_theoddsapi, lookup_odds_from_cache
        print("Fetching odds from The Odds API (single API call)...")
        all_odds_games = fetch_all_odds_theoddsapi(odds_api_key)
        if all_odds_games:
            print(f"Found {len(all_odds_games)} games with odds")
        else:
            print("Warning: Could not fetch odds from API")
    
    # Create merged output
    matchups = []
    
    for idx, game in starting_df.iterrows():
        away_goalie = game.get("away_goalie", "")
        home_goalie = game.get("home_goalie", "")
        
        # Get stats for away goalie
        away_stats = find_goalie_stats(away_goalie, stats_df)
        away_sum = away_stats.get("sum_capped") if away_stats else None
        away_starts = away_stats.get("total_starts") if away_stats else None
        away_error = away_stats.get("error", "") if away_stats else "Not found"
        
        # Calculate prorated value if < 4 starts
        away_last4_value = None
        away_note = ""
        if away_stats and away_starts is not None and away_starts < 4:
            if pd.notna(away_sum) and away_starts > 0:
                # Prorate: (goals per start) * 4
                goals_per_start = away_sum / away_starts
                away_last4_value = goals_per_start * 4
                away_note = f"Prorated from {away_starts} start{'s' if away_starts != 1 else ''} ({away_sum:.1f} total, {goals_per_start:.2f} per start)"
            else:
                away_last4_value = None
                away_note = away_error if away_error else "Insufficient data"
        elif pd.notna(away_sum):
            away_last4_value = away_sum
            # No note needed for normal case
        else:
            away_last4_value = None
            away_note = away_error if away_error else "Not found"
        
        # Get stats for home goalie
        home_stats = find_goalie_stats(home_goalie, stats_df)
        home_sum = home_stats.get("sum_capped") if home_stats else None
        home_starts = home_stats.get("total_starts") if home_stats else None
        home_error = home_stats.get("error", "") if home_stats else "Not found"
        
        # Calculate prorated value if < 4 starts
        home_last4_value = None
        home_note = ""
        if home_stats and home_starts is not None and home_starts < 4:
            if pd.notna(home_sum) and home_starts > 0:
                # Prorate: (goals per start) * 4
                goals_per_start = home_sum / home_starts
                home_last4_value = goals_per_start * 4
                home_note = f"Prorated from {home_starts} start{'s' if home_starts != 1 else ''} ({home_sum:.1f} total, {goals_per_start:.2f} per start)"
            else:
                home_last4_value = None
                home_note = home_error if home_error else "Insufficient data"
        elif pd.notna(home_sum):
            home_last4_value = home_sum
            # No note needed for normal case
        else:
            home_last4_value = None
            home_note = home_error if home_error else "Not found"
        
        # Combine notes if both have notes
        notes = []
        if away_note:
            notes.append(f"Away: {away_note}")
        if home_note:
            notes.append(f"Home: {home_note}")
        notes_str = "; ".join(notes) if notes else ""
        
        # Fetch betting odds
        away_team_abbr = game.get("away_team", "")
        home_team_abbr = game.get("home_team", "")
        game_date = game.get("game_date", "")
        
        # Use cached odds if available, otherwise fetch normally
        if odds_source == "theoddsapi" and all_odds_games:
            from fetch_odds import lookup_odds_from_cache
            odds = lookup_odds_from_cache(away_team_abbr, home_team_abbr, all_odds_games)
            if not odds:
                odds = {'away_ml': None, 'home_ml': None, 'total': None}
        else:
            odds = fetch_game_odds(away_team_abbr, home_team_abbr, game_date, odds_source, odds_api_key)
        
        # Format odds for display
        away_ml_formatted = format_american_odds(odds.get("away_ml"))
        home_ml_formatted = format_american_odds(odds.get("home_ml"))
        
        # Calculate betting recommendation
        betting_action = calculate_betting_recommendation(
            away_last4_value,
            home_last4_value,
            away_ml_formatted,
            home_ml_formatted,
            away_team_abbr,
            home_team_abbr
        )
        
        # Record recommendation if one exists
        if betting_action and betting_action.strip():
            try:
                from track_betting_recommendations import record_recommendation
                
                # Extract recommended team and odds from betting_action
                recommended_team = None
                odds_for_team = None
                if "Bet" in betting_action:
                    # Parse "Bet TEAM" or "Bet TEAM + Parlay Candidate"
                    parts = betting_action.replace("Bet", "").replace("+ Parlay Candidate", "").strip()
                    recommended_team = parts
                    
                    # Get odds for recommended team
                    if recommended_team == away_team_abbr:
                        odds_for_team = away_ml_formatted
                    elif recommended_team == home_team_abbr:
                        odds_for_team = home_ml_formatted
                
                if recommended_team and away_last4_value is not None and home_last4_value is not None:
                    difference = abs(away_last4_value - home_last4_value)
                    # Ensure game_date is a string
                    game_date_str = game_date if isinstance(game_date, str) else str(game_date)
                    record_recommendation(
                        game_date=game_date_str,
                        game_time=game.get("game_time", ""),
                        away_team=away_team_abbr,
                        home_team=home_team_abbr,
                        betting_action=betting_action,
                        away_last4=away_last4_value,
                        home_last4=home_last4_value,
                        away_ml=away_ml_formatted,
                        home_ml=home_ml_formatted,
                        better_team=recommended_team,
                        difference=difference,
                        odds_at_recommendation=odds_for_team or ""
                    )
            except ImportError:
                pass  # Tracking module not available
            except Exception as e:
                print(f"Warning: Could not record recommendation: {e}")
        
        matchup = {
            "game_time": game.get("game_time", ""),
            "game_date": game_date,
            "away_team": away_team_abbr,
            "away_goalie": away_goalie,
            "away_last4": away_last4_value,
            "away_ml": away_ml_formatted,
            "home_team": home_team_abbr,
            "home_goalie": home_goalie,
            "home_last4": home_last4_value,
            "home_ml": home_ml_formatted,
            "total": odds.get("total") if odds.get("total") and pd.notna(odds.get("total")) else "",
            "betting_action": betting_action,
            "notes": notes_str
        }
        
        matchups.append(matchup)
    
    # Create DataFrame
    matchups_df = pd.DataFrame(matchups)
    
    # Save to CSV
    if not matchups_df.empty:
        matchups_df.to_csv(output_file, index=False)
        print(f"Saved {len(matchups_df)} matchups to {output_file}")
    else:
        print("No matchups to save (empty DataFrame)")
        # Still create an empty CSV file for consistency
        matchups_df.to_csv(output_file, index=False)
    
    # Write to Google Sheets if configured or requested (even if empty)
    _write_to_google_sheets_if_enabled(matchups_df, output_file, write_to_google_sheets)
    
    return matchups_df


def _write_to_google_sheets_if_enabled(matchups_df: pd.DataFrame, output_file: str, write_to_google_sheets: bool):
    """Helper function to write to Google Sheets if enabled."""
    try:
        from config import get_config_value, load_config
        from google_sheets import update_google_sheet
        import os
        
        config = load_config()
        google_sheets_config = config.get("output", {}).get("google_sheets", {})
        google_enabled = google_sheets_config.get("enabled", False) or write_to_google_sheets
        
        # Check environment variables for Google Sheets config (for Cloud Run)
        spreadsheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID") or google_sheets_config.get("spreadsheet_id", "")
        worksheet_name = os.getenv("GOOGLE_SHEETS_WORKSHEET_NAME") or google_sheets_config.get("worksheet_name", "Matchups")
        
        if google_enabled:
            if spreadsheet_id:
                print(f"\nWriting to Google Sheets...")
                print(f"  Spreadsheet ID: {spreadsheet_id}")
                print(f"  Worksheet: {worksheet_name}")
                print(f"  Rows to write: {len(matchups_df)}")
                if update_google_sheet(matchups_df, spreadsheet_id, worksheet_name):
                    from google_sheets import get_spreadsheet_url
                    print(f"✓ Google Sheets updated: {get_spreadsheet_url(spreadsheet_id)}")
                else:
                    print("⚠ Failed to update Google Sheets (check credentials)")
            else:
                print("⚠ Google Sheets enabled but spreadsheet_id not configured")
                print("   Set GOOGLE_SHEETS_SPREADSHEET_ID environment variable or configure in config.json")
    except ImportError:
        pass  # Google Sheets not available
    except Exception as e:
        print(f"⚠ Error writing to Google Sheets: {e}")
        import traceback
        traceback.print_exc()


def print_matchups(matchups_df: pd.DataFrame):
    """Print formatted matchup table."""
    if matchups_df.empty:
        print("No matchups to display")
        return
    
    print("\n" + "=" * 100)
    print("GOALIE MATCHUPS")
    print("=" * 100)
    
    for idx, matchup in matchups_df.iterrows():
        game_time = matchup.get("game_time", "")
        game_date = matchup.get("game_date", "")
        
        away_team = matchup.get("away_team", "")
        away_goalie = matchup.get("away_goalie", "")
        away_last4 = matchup.get("away_last4", "")
        
        home_team = matchup.get("home_team", "")
        home_goalie = matchup.get("home_goalie", "")
        home_last4 = matchup.get("home_last4", "")
        
        # Format last4 display
        if pd.notna(away_last4) and isinstance(away_last4, (int, float)):
            away_display = f"{away_last4:.1f}"
        else:
            away_display = str(away_last4) if away_last4 else "N/A"
            
        if pd.notna(home_last4) and isinstance(home_last4, (int, float)):
            home_display = f"{home_last4:.1f}"
        else:
            home_display = str(home_last4) if home_last4 else "N/A"
        
        notes = matchup.get("notes", "")
        
        away_ml = matchup.get("away_ml", "N/A")
        home_ml = matchup.get("home_ml", "N/A")
        total = matchup.get("total", "")
        betting_action = matchup.get("betting_action", "")
        if pd.isna(total) or total == "" or total == "nan":
            total = None
        
        print(f"\n{game_time} ({game_date})")
        print(f"  {away_team:3} @ {home_team:3}")
        print(f"    Away: {away_goalie:25} | Last 4: {away_display:>15} | ML: {away_ml:>8}")
        print(f"    Home: {home_goalie:25} | Last 4: {home_display:>15} | ML: {home_ml:>8}")
        if total:
            print(f"    Total: {total}")
        if betting_action:
            print(f"    → {betting_action}")
        if notes:
            print(f"    Notes: {notes}")
    
    print("\n" + "=" * 100)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Merge starting goalies with last 4 starts statistics"
    )
    parser.add_argument(
        "--starting-goalies",
        default="starting_goalies.csv",
        help="Path to starting goalies CSV (default: starting_goalies.csv)"
    )
    parser.add_argument(
        "--stats",
        default="all_goalies_last4.csv",
        help="Path to goalie stats CSV (default: all_goalies_last4.csv)"
    )
    parser.add_argument(
        "--output",
        default="goalie_matchups.csv",
        help="Output CSV file (default: goalie_matchups.csv)"
    )
    parser.add_argument(
        "--print",
        action="store_true",
        help="Print formatted matchups to console"
    )
    parser.add_argument(
        "--odds-source",
        default="manual",
        choices=["manual", "theoddsapi", "scrape"],
        help="Source for betting odds (default: manual)"
    )
    parser.add_argument(
        "--odds-api-key",
        help="API key for The Odds API (or set THE_ODDS_API_KEY env var)"
    )
    parser.add_argument(
        "--google-sheets",
        action="store_true",
        help="Also write to Google Sheets (requires configuration in config.json)"
    )
    
    args = parser.parse_args()
    
    # Get API key and source with fallback order
    api_key = get_odds_api_key(args.odds_api_key)
    odds_source = get_odds_source(args.odds_source) if args.odds_source else get_odds_source()
    
    matchups_df = merge_matchups(
        args.starting_goalies,
        args.stats,
        args.output,
        odds_source,
        api_key,
        args.google_sheets
    )
    
    if args.print and not matchups_df.empty:
        print_matchups(matchups_df)

