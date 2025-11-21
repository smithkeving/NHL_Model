#!/usr/bin/env python3
"""
Test NHL API endpoints to see if they contain starting goalie information.
"""

from nhlpy import NHLClient
from datetime import date, datetime
import json

def test_nhl_api_for_starting_goalies():
    """Test NHL API endpoints for starting goalie data."""
    client = NHLClient()
    today = date.today()
    
    print(f"Testing NHL API for starting goalies on {today}")
    print("=" * 80)
    
    # Get today's games
    print("\n1. Fetching today's games...")
    try:
        scores = client.game_center.daily_scores(today.strftime('%Y-%m-%d'))
        games = scores.get('games', [])
        print(f"   Found {len(games)} games scheduled for today")
        
        if not games:
            print("   No games found for today")
            return
        
        # Test first game in detail
        first_game = games[0]
        game_id = first_game.get('id')
        away_team = first_game.get('awayTeam', {}).get('abbrev', 'UNK')
        home_team = first_game.get('homeTeam', {}).get('abbrev', 'UNK')
        game_state = first_game.get('gameState', 'UNK')
        
        print(f"\n2. Testing game: {away_team} @ {home_team} (Game ID: {game_id}, State: {game_state})")
        
        if not game_id:
            print("   No game ID found")
            return
        
        # Test boxscore endpoint
        print("\n3. Testing boxscore endpoint...")
        try:
            boxscore = client.game_center.boxscore(str(game_id))
            print(f"   Boxscore keys: {list(boxscore.keys())}")
            
            # Look for goalie-related keys
            goalie_keys = [k for k in boxscore.keys() if 'goalie' in k.lower() or 'goalkeeper' in k.lower()]
            if goalie_keys:
                print(f"   Found goalie-related keys: {goalie_keys}")
            
            # Check team data
            if 'awayTeam' in boxscore:
                away_team_data = boxscore['awayTeam']
                print(f"   Away team keys: {list(away_team_data.keys())}")
                if 'goalies' in away_team_data:
                    print(f"   Away goalies: {away_team_data['goalies']}")
            
            if 'homeTeam' in boxscore:
                home_team_data = boxscore['homeTeam']
                print(f"   Home team keys: {list(home_team_data.keys())}")
                if 'goalies' in home_team_data:
                    print(f"   Home goalies: {home_team_data['goalies']}")
            
            # Pretty print a sample of the boxscore structure
            print("\n   Sample boxscore structure:")
            print(json.dumps(boxscore, indent=2, default=str)[:2000] + "...")
            
        except Exception as e:
            print(f"   Error fetching boxscore: {e}")
        
        # Test landing/matchup endpoint
        print("\n4. Testing landing/matchup endpoint...")
        try:
            landing = client.game_center.match_up(str(game_id))
            print(f"   Landing keys: {list(landing.keys())}")
            
            # Look for goalie-related keys
            goalie_keys = [k for k in landing.keys() if 'goalie' in k.lower() or 'goalkeeper' in k.lower()]
            if goalie_keys:
                print(f"   Found goalie-related keys: {goalie_keys}")
            
            # Pretty print a sample of the landing structure
            print("\n   Sample landing structure:")
            print(json.dumps(landing, indent=2, default=str)[:2000] + "...")
            
        except Exception as e:
            print(f"   Error fetching landing: {e}")
        
        # Test right-rail endpoint
        print("\n5. Testing right-rail endpoint...")
        try:
            right_rail = client.game_center.season_series_matchup(str(game_id))
            print(f"   Right-rail keys: {list(right_rail.keys())}")
            
            # Look for goalie-related keys
            goalie_keys = [k for k in right_rail.keys() if 'goalie' in k.lower() or 'goalkeeper' in k.lower()]
            if goalie_keys:
                print(f"   Found goalie-related keys: {goalie_keys}")
            
            # Pretty print a sample
            print("\n   Sample right-rail structure:")
            print(json.dumps(right_rail, indent=2, default=str)[:2000] + "...")
            
        except Exception as e:
            print(f"   Error fetching right-rail: {e}")
        
        # Check all games for any goalie info
        print("\n6. Checking all games for goalie information...")
        for i, game in enumerate(games[:3]):  # Check first 3 games
            gid = game.get('id')
            away = game.get('awayTeam', {}).get('abbrev', 'UNK')
            home = game.get('homeTeam', {}).get('abbrev', 'UNK')
            state = game.get('gameState', 'UNK')
            
            print(f"\n   Game {i+1}: {away} @ {home} (State: {state})")
            
            if gid and state in ['LIVE', 'PRE', 'OFF']:
                try:
                    box = client.game_center.boxscore(str(gid))
                    # Quick check for goalie data
                    if 'awayTeam' in box and 'goalies' in box['awayTeam']:
                        print(f"      ✓ Found away goalies in boxscore")
                    if 'homeTeam' in box and 'goalies' in box['homeTeam']:
                        print(f"      ✓ Found home goalies in boxscore")
                except:
                    pass
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_nhl_api_for_starting_goalies()

