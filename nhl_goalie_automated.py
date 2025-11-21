"""
Automated NHL Goalie Last 4 Starts Calculator

Uses nhl-api-py package to automatically fetch goalie game logs and calculates
the sum of goals allowed (capped at 4 per game) across their last 4 starts.
"""

import pandas as pd
from datetime import datetime, date
from typing import Optional, Dict, List
import time
from nhlpy import NHLClient


def get_current_season() -> str:
    """Get current NHL season in format YYYY0YYYY."""
    current_year = datetime.now().year
    if datetime.now().month >= 10:  # Season starts in October
        return f"{current_year}{current_year + 1}"
    else:
        return f"{current_year - 1}{current_year}"


def remove_middle_initial(name: str) -> str:
    """
    Remove middle initials from a name, keeping only first and last name.
    
    Examples:
        "John M Smith" -> "John Smith"
        "Connor Hellebuyck" -> "Connor Hellebuyck" (no middle initial)
        "Igor I Shesterkin" -> "Igor Shesterkin"
    """
    if not name:
        return name
    
    parts = name.strip().split()
    if len(parts) <= 2:
        return " ".join(parts)
    
    # Remove single-letter middle initials (but keep multi-part last names)
    filtered_parts = [parts[0]]  # Always keep first name
    for part in parts[1:-1]:  # Check middle parts
        if len(part) > 1:  # Keep if it's more than one character
            filtered_parts.append(part)
    filtered_parts.append(parts[-1])  # Always keep last name
    
    return " ".join(filtered_parts)


def get_all_goalies(client: NHLClient, season: Optional[str] = None) -> List[Dict]:
    """
    Get all goalies from all teams.
    
    Returns list of dictionaries with goalie info: {id, name, team}
    """
    if season is None:
        season = get_current_season()
    
    all_goalies = []
    
    try:
        teams = client.teams.teams()
        
        for team in teams.values() if isinstance(teams, dict) else teams:
            try:
                roster = client.teams.team_roster(team.get("abbr", ""), season=season)
                if roster:
                    goalies = roster.get("goalies", [])
                    for player in goalies:
                        # Name is stored as firstName/lastName dicts
                        first_name = player.get("firstName", {}).get("default", "") if isinstance(player.get("firstName"), dict) else player.get("firstName", "")
                        last_name = player.get("lastName", {}).get("default", "") if isinstance(player.get("lastName"), dict) else player.get("lastName", "")
                        full_name = remove_middle_initial(f"{first_name} {last_name}".strip())
                        
                        all_goalies.append({
                            "id": player.get("id"),
                            "name": full_name,
                            "team": team.get("abbr", ""),
                            "team_name": team.get("name", "")
                        })
            except Exception:
                continue
        
        return all_goalies
    except Exception as e:
        print(f"Error getting all goalies: {e}")
        return []


def search_goalie_id(client: NHLClient, goalie_name: str, season: Optional[str] = None) -> Optional[int]:
    """
    Search for a goalie by name and return their NHL player ID.
    """
    if season is None:
        season = get_current_season()
    
    goalie_name_lower = goalie_name.lower().strip()
    
    try:
        # Get all teams and search their rosters
        teams = client.teams.teams()
        
        for team in teams.values() if isinstance(teams, dict) else teams:
            try:
                roster = client.teams.team_roster(team.get("abbr", ""), season=season)
                if roster:
                    goalies = roster.get("goalies", [])
                    for player in goalies:
                        # Name is stored as firstName/lastName dicts
                        first_name = player.get("firstName", {}).get("default", "") if isinstance(player.get("firstName"), dict) else player.get("firstName", "")
                        last_name = player.get("lastName", {}).get("default", "") if isinstance(player.get("lastName"), dict) else player.get("lastName", "")
                        full_name = remove_middle_initial(f"{first_name} {last_name}".strip())
                        
                        if goalie_name_lower in full_name.lower():
                            player_id = player.get("id")
                            print(f"Found {full_name} (ID: {player_id})")
                            return player_id
            except Exception:
                continue
        
        print(f"Could not find goalie: {goalie_name}")
        print(f"  Tip: Try using --player-id if you know the NHL player ID")
        return None
    except Exception as e:
        print(f"Error searching for goalie: {e}")
        return None


def fetch_goalie_game_log(client: NHLClient, player_id: int, season: Optional[str] = None) -> pd.DataFrame:
    """
    Fetch goalie game log using nhlpy.
    
    Returns DataFrame with columns: game_date, started, goals_against, team, opponent, decision
    """
    if season is None:
        season = get_current_season()
    
    games = []
    goalie_name = ""
    
    try:
        # Get player game log using stats module
        # game_type: 2 = regular season, 3 = playoffs
        game_log = client.stats.player_game_log(player_id, season_id=season, game_type=2)
        
        if not game_log:
            return pd.DataFrame()
        
        # Extract goalie name from first game if available
        if isinstance(game_log, list) and len(game_log) > 0:
            goalie_name = remove_middle_initial(game_log[0].get("playerName", ""))
        elif isinstance(game_log, dict):
            goalie_name = remove_middle_initial(game_log.get("playerName", ""))
            game_log = game_log.get("games", [])
        
        for game in game_log:
            # Check if goalie started
            # Decision can be: W (Win), L (Loss), OTL (Overtime Loss), SOL (Shootout Loss), O (Overtime Loss - alternate format)
            decision = str(game.get("decision", "")).strip()
            goals_against = game.get("goalsAgainst", 0)
            shots_against = game.get("shotsAgainst", 0)
            
            # Goalie started if:
            # 1. Has a valid decision (W, L, OTL, SOL, or O)
            # 2. OR has significant playing time (shots against >= 15, indicating a start rather than relief)
            #    Relief appearances typically have < 10 shots, starts usually have 20+
            has_decision = decision in ["W", "L", "OTL", "SOL", "O"]
            has_significant_play = shots_against >= 15
            started = has_decision or has_significant_play
            
            if started:
                # Extract opponent name (can be dict or string)
                opponent = game.get("opponentCommonName", "")
                if isinstance(opponent, dict):
                    opponent = opponent.get("default", "")
                if not opponent:
                    opponent = game.get("opponentAbbrev", "Unknown")
                
                games.append({
                    "goalie_name": goalie_name or remove_middle_initial(game.get("playerName", "")),
                    "game_date": game.get("gameDate", ""),
                    "started": True,
                    "goals_against": game.get("goalsAgainst", 0),
                    "team": game.get("teamAbbrev", ""),
                    "opponent": opponent,
                    "decision": decision
                })
        
        df = pd.DataFrame(games)
        if not df.empty:
            df["game_date"] = pd.to_datetime(df["game_date"]).dt.date
            df = df.sort_values("game_date", ascending=False)
        
        return df
        
    except Exception as e:
        print(f"Error fetching game log for player {player_id}: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


def calculate_last4_starts_sum(
    goalie_logs: pd.DataFrame,
    goalie_name: str,
    before_date: Optional[date] = None
) -> Optional[Dict]:
    """
    Calculate sum of goals allowed (capped at 4) for goalie's last 4 starts.
    """
    if before_date is None:
        before_date = date.today()
    
    if goalie_logs.empty:
        return {
            "goalie_name": goalie_name,
            "sum_capped": None,
            "last4_games": [],
            "total_games": 0,
            "error": "No game log data available"
        }
    
    # Filter to games before cutoff date
    goalie_data = goalie_logs[goalie_logs["game_date"] < before_date].copy()
    
    # Calculate sum even if < 4 starts (for proration purposes)
    if len(goalie_data) == 0:
        return {
            "goalie_name": goalie_name,
            "sum_capped": None,
            "last4_games": [],
            "total_games": 0,
            "error": "No game log data available"
        }
    
    # Get available starts (up to 4)
    available_starts = goalie_data.head(min(4, len(goalie_data))).copy()
    
    # Cap goals at 4 and sum
    available_starts["goals_against_capped"] = available_starts["goals_against"].clip(upper=4)
    sum_capped = float(available_starts["goals_against_capped"].sum())
    
    # Set error if insufficient starts
    error_msg = None
    if len(goalie_data) < 4:
        error_msg = f"Insufficient starts: found {len(goalie_data)}, need 4"
    
    # Use available_starts for games list (renamed from last4 for clarity)
    last4 = available_starts
    
    # Format games for output
    games_list = []
    for _, game in last4.iterrows():
        games_list.append({
            "date": game["game_date"].isoformat(),
            "goals_against": int(game["goals_against"]),
            "goals_against_capped": int(game["goals_against_capped"]),
            "opponent": game.get("opponent", "N/A"),
            "decision": game.get("decision", "")
        })
    
    return {
        "goalie_name": goalie_name,
        "sum_capped": sum_capped,
        "last4_games": games_list,
        "total_games": len(goalie_data),
        "error": error_msg if error_msg else ""
    }


def get_goalie_last4_automated(
    goalie_name: str,
    before_date: Optional[date] = None,
    season: Optional[str] = None,
    player_id: Optional[int] = None,
    save_csv: Optional[str] = None
) -> Optional[Dict]:
    """
    Complete automated workflow: fetch data and calculate last 4 starts sum.
    
    Args:
        goalie_name: Name of the goalie
        before_date: Only include games before this date
        season: Season format "20232024" (defaults to current)
        player_id: Optional player ID (skips search if provided)
        save_csv: Optional path to save game log CSV
    
    Returns:
        Dictionary with results
    """
    print(f"\nFetching data for: {goalie_name}")
    
    # Initialize NHL client
    try:
        client = NHLClient()
    except Exception as e:
        print(f"Error initializing NHL client: {e}")
        return None
    
    # Get player ID if not provided
    if player_id is None:
        player_id = search_goalie_id(client, goalie_name, season)
        if player_id is None:
            return None
    
    # Fetch game log
    print(f"Fetching game log from NHL API...")
    game_log = fetch_goalie_game_log(client, player_id, season)
    
    if game_log.empty:
        print(f"No game log data found")
        return None
    
    print(f"Found {len(game_log)} starts")
    
    # Save CSV if requested
    if save_csv:
        game_log.to_csv(save_csv, index=False)
        print(f"Saved game log to {save_csv}")
    
    # Calculate last 4 starts sum
    result = calculate_last4_starts_sum(game_log, goalie_name, before_date)
    
    return result


def get_all_goalies_last4(
    before_date: Optional[date] = None,
    season: Optional[str] = None,
    output_file: str = "all_goalies_last4.csv"
) -> pd.DataFrame:
    """
    Get last 4 starts sum for ALL goalies in the NHL.
    
    Args:
        before_date: Only include games before this date
        season: Season format
        output_file: Path to save results CSV
    
    Returns:
        DataFrame with results for all goalies
    """
    print("Fetching all goalies from NHL...")
    
    # Initialize client
    try:
        client = NHLClient()
    except Exception as e:
        print(f"Error initializing NHL client: {e}")
        return pd.DataFrame()
    
    # Get all goalies
    all_goalies = get_all_goalies(client, season)
    print(f"Found {len(all_goalies)} goalies across all teams\n")
    
    results = []
    
    for i, goalie_info in enumerate(all_goalies, 1):
        goalie_name = goalie_info["name"]
        player_id = goalie_info["id"]
        team = goalie_info["team"]
        
        print(f"[{i}/{len(all_goalies)}] Processing {goalie_name} ({team})...", end="", flush=True)
        
        # Fetch game log
        game_log = fetch_goalie_game_log(client, player_id, season)
        
        if game_log.empty:
            print(f" - No data")
            results.append({
                "goalie_name": goalie_name,
                "team": team,
                "player_id": player_id,
                "sum_capped": None,
                "total_starts": 0,
                "error": "No game log data"
            })
        else:
            # Calculate last 4 starts sum
            result = calculate_last4_starts_sum(game_log, goalie_name, before_date)
            
            if result:
                if result.get('error'):
                    print(f" - {result['error']}")
                else:
                    print(f" - Sum: {result['sum_capped']} ({result['total_games']} starts)")
                
                results.append({
                    "goalie_name": result["goalie_name"],
                    "team": team,
                    "player_id": player_id,
                    "sum_capped": result["sum_capped"],
                    "total_starts": result["total_games"],
                    "error": result.get("error", "")
                })
            else:
                print(f" - Failed")
                results.append({
                    "goalie_name": goalie_name,
                    "team": team,
                    "player_id": player_id,
                    "sum_capped": None,
                    "total_starts": 0,
                    "error": "Calculation failed"
                })
        
        # Be nice to the API
        if i < len(all_goalies):
            time.sleep(0.3)
    
    # Create DataFrame and sort
    results_df = pd.DataFrame(results)
    
    # Sort by sum_capped (best goalies first, excluding None values)
    results_df = results_df.sort_values(
        by="sum_capped",
        ascending=True,
        na_position='last'
    )
    
    # Save to CSV
    results_df.to_csv(output_file, index=False)
    print(f"\n{'='*60}")
    print(f"Results saved to: {output_file}")
    print(f"Processed {len(results)} goalies")
    print(f"{'='*60}\n")
    
    return results_df


def batch_get_goalie_last4(
    goalie_names: List[str],
    before_date: Optional[date] = None,
    season: Optional[str] = None,
    save_dir: Optional[str] = None
) -> pd.DataFrame:
    """
    Batch process multiple goalies automatically.
    
    Args:
        goalie_names: List of goalie names
        before_date: Only include games before this date
        season: Season format
        save_dir: Optional directory to save individual game logs
    
    Returns:
        DataFrame with results for all goalies
    """
    results = []
    
    # Initialize client once
    try:
        client = NHLClient()
    except Exception as e:
        print(f"Error initializing NHL client: {e}")
        return pd.DataFrame()
    
    for i, goalie_name in enumerate(goalie_names, 1):
        print(f"\n[{i}/{len(goalie_names)}] Processing {goalie_name}...")
        
        save_csv = None
        if save_dir:
            import os
            os.makedirs(save_dir, exist_ok=True)
            safe_name = goalie_name.replace(" ", "_").lower()
            save_csv = os.path.join(save_dir, f"{safe_name}_game_log.csv")
        
        result = get_goalie_last4_automated(
            goalie_name,
            before_date,
            season,
            save_csv=save_csv
        )
        
        if result:
            results.append({
                "goalie_name": result["goalie_name"],
                "sum_capped": result["sum_capped"],
                "total_starts": result["total_games"],
                "error": result.get("error", "")
            })
        else:
            results.append({
                "goalie_name": goalie_name,
                "sum_capped": None,
                "total_starts": 0,
                "error": "Failed to fetch data"
            })
        
        # Be nice to the API
        if i < len(goalie_names):
            time.sleep(0.5)
    
    return pd.DataFrame(results)


def print_result(result: Dict):
    """Print formatted result."""
    print(f"\n{'='*60}")
    print(f"Goalie: {result['goalie_name']}")
    print(f"{'='*60}")
    print(f"Total starts found: {result['total_games']}")
    
    if result.get('error'):
        print(f"Error: {result['error']}")
    else:
        print(f"\nLast 4 Starts Sum (capped at 4 per game): {result['sum_capped']}")
        print(f"\nLast 4 Games:")
        print(f"{'-'*60}")
        
        for i, game in enumerate(result['last4_games'], 1):
            ga = game['goals_against']
            ga_capped = game['goals_against_capped']
            opponent = game.get('opponent', 'N/A')
            decision = game.get('decision', '')
            date_str = game['date']
            
            cap_note = " (CAPPED)" if ga > 4 else ""
            
            print(f"  {i}. {date_str} vs {opponent:25} | "
                  f"{ga} GA (capped: {ga_capped}){cap_note} | {decision}")
        
        print(f"{'-'*60}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Automated NHL Goalie Last 4 Starts Calculator (using nhl-api-py)"
    )
    parser.add_argument("--goalie", help="Goalie name (e.g., 'Connor Hellebuyck')")
    parser.add_argument("--all-goalies", action="store_true", help="Process all goalies in the NHL")
    parser.add_argument("--before-date", help="Only include games before this date (YYYY-MM-DD)")
    parser.add_argument("--season", help="Season format: 20232024 (defaults to current)")
    parser.add_argument("--player-id", type=int, help="NHL player ID (skips name search)")
    parser.add_argument("--save-log", help="Save game log to CSV file")
    parser.add_argument("--output", default="all_goalies_last4.csv", help="Save results to CSV (default: all_goalies_last4.csv)")
    parser.add_argument("--batch", help="Process multiple goalies from file (one name per line)")
    
    args = parser.parse_args()
    
    before_date = None
    if args.before_date:
        before_date = datetime.strptime(args.before_date, "%Y-%m-%d").date()
    
    # All goalies mode
    if args.all_goalies:
        results_df = get_all_goalies_last4(before_date, args.season, args.output)
        
        # Print summary
        valid_results = results_df[results_df["sum_capped"].notna()]
        if len(valid_results) > 0:
            print("\nTop 10 Goalies (Lowest Sum):")
            print("-" * 60)
            for idx, row in valid_results.head(10).iterrows():
                print(f"{row['goalie_name']:30} ({row['team']:3}) - Sum: {row['sum_capped']:5.1f} ({row['total_starts']} starts)")
            print("-" * 60)
    # Batch mode
    elif args.batch:
        with open(args.batch, 'r') as f:
            goalie_names = [line.strip() for line in f if line.strip()]
        
        results_df = batch_get_goalie_last4(goalie_names, before_date, args.season)
        
        print(f"\n{'='*60}")
        print("BATCH RESULTS")
        print(f"{'='*60}")
        print(results_df.to_string(index=False))
        
        if args.output:
            results_df.to_csv(args.output, index=False)
            print(f"\nSaved results to {args.output}")
    elif args.goalie:
        # Single goalie mode
        result = get_goalie_last4_automated(
            args.goalie,
            before_date,
            args.season,
            args.player_id,
            args.save_log
        )
        
        if result:
            print_result(result)
            
            if args.output:
                df = pd.DataFrame([{
                    "goalie_name": result['goalie_name'],
                    "sum_capped": result['sum_capped'],
                    "total_starts": result['total_games'],
                    "error": result.get('error', '')
                }])
                df.to_csv(args.output, index=False)
                print(f"\nSaved to {args.output}")
        else:
            print("Failed to get goalie data")
    else:
        parser.print_help()
        print("\nError: Must specify either --goalie, --all-goalies, or --batch")
