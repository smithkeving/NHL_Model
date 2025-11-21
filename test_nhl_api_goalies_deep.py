#!/usr/bin/env python3
"""
Deep dive into NHL API to find starting goalie information.
"""

from nhlpy import NHLClient
from datetime import date
import json

def deep_search_for_goalies(data, path="", max_depth=5):
    """Recursively search for goalie-related data."""
    if max_depth == 0:
        return []
    
    results = []
    if isinstance(data, dict):
        for key, value in data.items():
            current_path = f"{path}.{key}" if path else key
            if 'goalie' in key.lower() or 'goalkeeper' in key.lower():
                results.append((current_path, value))
            if isinstance(value, (dict, list)):
                results.extend(deep_search_for_goalies(value, current_path, max_depth - 1))
    elif isinstance(data, list):
        for i, item in enumerate(data):
            current_path = f"{path}[{i}]"
            if isinstance(item, (dict, list)):
                results.extend(deep_search_for_goalies(item, current_path, max_depth - 1))
    
    return results

def test_all_endpoints():
    """Test all NHL API endpoints for goalie data."""
    client = NHLClient()
    today = date.today()
    
    print(f"Deep testing NHL API for starting goalies on {today}")
    print("=" * 80)
    
    # Get today's games
    scores = client.game_center.daily_scores(today.strftime('%Y-%m-%d'))
    games = scores.get('games', [])
    
    if not games:
        print("No games found")
        return
    
    first_game = games[0]
    game_id = first_game.get('id')
    away_team = first_game.get('awayTeam', {}).get('abbrev', 'UNK')
    home_team = first_game.get('homeTeam', {}).get('abbrev', 'UNK')
    
    print(f"\nTesting game: {away_team} @ {home_team} (Game ID: {game_id})")
    
    # Test boxscore - full structure
    print("\n" + "="*80)
    print("BOXSCORE ENDPOINT - Full Structure Search")
    print("="*80)
    try:
        boxscore = client.game_center.boxscore(str(game_id))
        goalie_paths = deep_search_for_goalies(boxscore)
        if goalie_paths:
            print(f"\nFound {len(goalie_paths)} goalie-related paths:")
            for path, value in goalie_paths[:10]:  # Show first 10
                print(f"  {path}: {str(value)[:100]}")
        else:
            print("\nNo goalie-related keys found in boxscore")
            print("\nFull boxscore structure (first level):")
            for key in boxscore.keys():
                print(f"  {key}: {type(boxscore[key]).__name__}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test landing/matchup - full structure
    print("\n" + "="*80)
    print("LANDING/MATCHUP ENDPOINT - Full Structure Search")
    print("="*80)
    try:
        landing = client.game_center.match_up(str(game_id))
        goalie_paths = deep_search_for_goalies(landing)
        if goalie_paths:
            print(f"\nFound {len(goalie_paths)} goalie-related paths:")
            for path, value in goalie_paths[:10]:
                print(f"  {path}: {str(value)[:100]}")
        else:
            print("\nNo goalie-related keys found in landing")
            print("\nFull landing structure (first level):")
            for key in landing.keys():
                print(f"  {key}: {type(landing[key]).__name__}")
            
            # Check matchup specifically
            if 'matchup' in landing:
                print("\nMatchup structure:")
                matchup = landing['matchup']
                if isinstance(matchup, dict):
                    for key in matchup.keys():
                        print(f"  matchup.{key}: {type(matchup[key]).__name__}")
                        if isinstance(matchup[key], dict):
                            for subkey in matchup[key].keys():
                                print(f"    matchup.{key}.{subkey}: {type(matchup[key][subkey]).__name__}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test play-by-play (might have lineup info)
    print("\n" + "="*80)
    print("PLAY-BY-PLAY ENDPOINT - Checking for lineup/goalie info")
    print("="*80)
    try:
        pbp = client.game_center.play_by_play(str(game_id))
        goalie_paths = deep_search_for_goalies(pbp)
        if goalie_paths:
            print(f"\nFound {len(goalie_paths)} goalie-related paths:")
            for path, value in goalie_paths[:10]:
                print(f"  {path}: {str(value)[:100]}")
        else:
            print("\nNo goalie-related keys found in play-by-play")
            print("Play-by-play keys:", list(pbp.keys())[:20])
    except Exception as e:
        print(f"Error: {e}")
    
    # Check if there's a roster endpoint via schedule API
    print("\n" + "="*80)
    print("SCHEDULE API - Checking for roster/lineup endpoints")
    print("="*80)
    try:
        # Try to get schedule with roster expansion
        schedule = client.schedule.week(today.strftime('%Y-%m-%d'))
        print("Schedule keys:", list(schedule.keys())[:20])
        
        # Look for games with roster info
        if 'games' in schedule:
            for game in schedule['games'][:1]:
                print(f"\nGame in schedule: {game.get('id')}")
                print("Game keys:", list(game.keys())[:20])
    except Exception as e:
        print(f"Error: {e}")
    
    # Try stats API for goalie info
    print("\n" + "="*80)
    print("STATS API - Checking for goalie endpoints")
    print("="*80)
    try:
        # Check if there's a way to get game rosters
        print("Available stats methods:", [m for m in dir(client.stats) if not m.startswith('_')])
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_all_endpoints()

