"""
NHL Goalie Last 4 Starts Calculator

Fetches goalie game logs from NHL Stats API and calculates the sum of 
goals allowed (capped at 4 per game) across their last 4 starts.
"""

import requests
import pandas as pd
from datetime import datetime, date
from typing import Optional, Dict, List
import time


# NHL Stats API base URL
NHL_API_BASE = "https://statsapi.web.nhl.com/api/v1"


def get_goalie_id(goalie_name: str, season: Optional[str] = None) -> Optional[int]:
    """
    Search for a goalie by name and return their NHL player ID.
    
    Args:
        goalie_name: Name of the goalie (e.g., "Connor Hellebuyck")
        season: Optional season format "20232024" (defaults to current season)
    
    Returns:
        Player ID if found, None otherwise
    """
    if season is None:
        # Default to current season
        current_year = datetime.now().year
        if datetime.now().month >= 10:  # Season starts in October
            season = f"{current_year}{current_year + 1}"
        else:
            season = f"{current_year - 1}{current_year}"
    
    # Search for players
    url = f"{NHL_API_BASE}/teams?expand=team.roster&season={season}"
    
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        # Search through all teams' rosters
        goalie_name_lower = goalie_name.lower()
        for team in data.get("teams", []):
            roster = team.get("roster", {}).get("roster", [])
            for player in roster:
                if player.get("position", {}).get("code") == "G":  # Goalie
                    full_name = player.get("person", {}).get("fullName", "")
                    if goalie_name_lower in full_name.lower():
                        return player.get("person", {}).get("id")
        
        # If not found in current rosters, try searching all players
        # This is a fallback - may need to search historical data differently
        return None
        
    except Exception as e:
        print(f"Error searching for goalie: {e}")
        return None


def get_goalie_game_log(player_id: int, season: Optional[str] = None) -> pd.DataFrame:
    """
    Fetch goalie game log from NHL Stats API.
    
    Args:
        player_id: NHL player ID
        season: Optional season format "20232024" (defaults to current season)
    
    Returns:
        DataFrame with columns: game_date, started, goals_against, team, opponent
    """
    if season is None:
        current_year = datetime.now().year
        if datetime.now().month >= 10:
            season = f"{current_year}{current_year + 1}"
        else:
            season = f"{current_year - 1}{current_year}"
    
    url = f"{NHL_API_BASE}/people/{player_id}/stats"
    params = {
        "stats": "gameLog",
        "season": season
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        games = []
        stats = data.get("stats", [])
        
        for stat_group in stats:
            if stat_group.get("type", {}).get("displayName") == "gameLog":
                splits = stat_group.get("splits", [])
                
                for game in splits:
                    game_data = game.get("stat", {})
                    game_info = game.get("game", {})
                    
                    # Determine if goalie started (has decision: W, L, OTL, or SOL)
                    decision = game_data.get("decision", "")
                    started = decision in ["W", "L", "OTL", "SOL"]
                    
                    if started:
                        games.append({
                            "game_date": game_info.get("gameDate", ""),
                            "started": True,
                            "goals_against": game_data.get("goalsAgainst", 0),
                            "team": game.get("team", {}).get("name", ""),
                            "opponent": game_info.get("teams", {}).get("away", {}).get("team", {}).get("name", "")
                            if game_info.get("teams", {}).get("home", {}).get("team", {}).get("id") == game.get("team", {}).get("id")
                            else game_info.get("teams", {}).get("home", {}).get("team", {}).get("name", ""),
                            "decision": decision
                        })
        
        df = pd.DataFrame(games)
        if not df.empty:
            df["game_date"] = pd.to_datetime(df["game_date"]).dt.date
            df = df.sort_values("game_date", ascending=False)
        
        return df
        
    except Exception as e:
        print(f"Error fetching game log: {e}")
        return pd.DataFrame()


def calculate_last4_starts_sum(
    goalie_name: str,
    before_date: Optional[date] = None,
    season: Optional[str] = None,
    player_id: Optional[int] = None
) -> Optional[Dict]:
    """
    Calculate sum of goals allowed (capped at 4) for goalie's last 4 starts.
    
    Args:
        goalie_name: Name of the goalie
        before_date: Only include games before this date (defaults to today)
        season: Optional season format "20232024"
        player_id: Optional player ID (will search if not provided)
    
    Returns:
        Dictionary with:
        - sum_capped: Sum of goals (capped at 4 per game)
        - last4_games: List of the 4 games with details
        - total_games: Number of starts found
        - player_id: The player ID used
        Returns None if insufficient data
    """
    if before_date is None:
        before_date = date.today()
    
    # Get player ID if not provided
    if player_id is None:
        player_id = get_goalie_id(goalie_name, season)
        if player_id is None:
            print(f"Could not find goalie: {goalie_name}")
            return None
    
    # Fetch game log
    game_log = get_goalie_game_log(player_id, season)
    
    if game_log.empty:
        print(f"No game log data found for {goalie_name}")
        return None
    
    # Filter to games before cutoff date
    game_log = game_log[game_log["game_date"] < before_date]
    
    if len(game_log) < 4:
        return {
            "sum_capped": None,
            "last4_games": [],
            "total_games": len(game_log),
            "player_id": player_id,
            "goalie_name": goalie_name,
            "error": f"Insufficient starts: found {len(game_log)}, need 4"
        }
    
    # Get last 4 starts
    last4 = game_log.head(4).copy()
    
    # Cap goals at 4 and sum
    last4["goals_against_capped"] = last4["goals_against"].clip(upper=4)
    sum_capped = float(last4["goals_against_capped"].sum())
    
    # Format games for output
    games_list = []
    for _, game in last4.iterrows():
        games_list.append({
            "date": game["game_date"].isoformat(),
            "goals_against": int(game["goals_against"]),
            "goals_against_capped": int(game["goals_against_capped"]),
            "opponent": game["opponent"],
            "decision": game["decision"]
        })
    
    return {
        "sum_capped": sum_capped,
        "last4_games": games_list,
        "total_games": len(game_log),
        "player_id": player_id,
        "goalie_name": goalie_name
    }


def batch_calculate_last4(
    goalie_names: List[str],
    before_date: Optional[date] = None,
    season: Optional[str] = None
) -> pd.DataFrame:
    """
    Calculate last 4 starts sum for multiple goalies.
    
    Args:
        goalie_names: List of goalie names
        before_date: Only include games before this date
        season: Optional season format
    
    Returns:
        DataFrame with results for each goalie
    """
    results = []
    
    for goalie_name in goalie_names:
        result = calculate_last4_starts_sum(goalie_name, before_date, season)
        
        if result:
            results.append({
                "goalie_name": result["goalie_name"],
                "player_id": result["player_id"],
                "sum_capped": result["sum_capped"],
                "total_starts": result["total_games"],
                "last4_games": result["last4_games"]
            })
        else:
            results.append({
                "goalie_name": goalie_name,
                "player_id": None,
                "sum_capped": None,
                "total_starts": 0,
                "last4_games": []
            })
        
        # Be nice to the API
        time.sleep(0.5)
    
    return pd.DataFrame(results)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Calculate goalie last 4 starts sum")
    parser.add_argument("--goalie", required=True, help="Goalie name (e.g., 'Connor Hellebuyck')")
    parser.add_argument("--before-date", help="Only include games before this date (YYYY-MM-DD)")
    parser.add_argument("--season", help="Season format: 20232024")
    parser.add_argument("--player-id", type=int, help="NHL player ID (skips name search)")
    parser.add_argument("--output", help="Output CSV path")
    
    args = parser.parse_args()
    
    before_date = None
    if args.before_date:
        before_date = datetime.strptime(args.before_date, "%Y-%m-%d").date()
    
    result = calculate_last4_starts_sum(
        args.goalie,
        before_date,
        args.season,
        args.player_id
    )
    
    if result:
        print(f"\nGoalie: {result['goalie_name']}")
        print(f"Player ID: {result['player_id']}")
        print(f"Total starts found: {result['total_games']}")
        
        if result.get('error'):
            print(f"Error: {result['error']}")
        else:
            print(f"\nLast 4 Starts Sum (capped at 4 per game): {result['sum_capped']}")
            print("\nLast 4 Games:")
            for i, game in enumerate(result['last4_games'], 1):
                print(f"  {i}. {game['date']} vs {game['opponent']}: "
                      f"{game['goals_against']} GA (capped: {game['goals_against_capped']}) "
                      f"- {game['decision']}")
            
            # Save to CSV if requested
            if args.output:
                df = pd.DataFrame([{
                    "goalie_name": result['goalie_name'],
                    "player_id": result['player_id'],
                    "sum_capped": result['sum_capped'],
                    "total_starts": result['total_games']
                }])
                df.to_csv(args.output, index=False)
                print(f"\nSaved to {args.output}")
    else:
        print("Failed to calculate last 4 starts sum")

