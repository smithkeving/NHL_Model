"""
Quick test script for The Odds API integration.
"""

from fetch_odds import fetch_game_odds, format_american_odds
from datetime import datetime
import os
import sys

if __name__ == "__main__":
    # Get API key from environment or command line
    api_key = os.getenv('THE_ODDS_API_KEY')
    
    if len(sys.argv) > 1:
        api_key = sys.argv[1]
    
    if not api_key:
        print("Error: No API key provided.")
        print("Usage: python test_odds_api.py [API_KEY]")
        print("Or set environment variable: export THE_ODDS_API_KEY=your_key")
        sys.exit(1)
    
    # Test with today's games
    test_games = [
        ("PIT", "NSH"),
        ("VAN", "CAR"),
        ("PHI", "STL"),
        ("NYI", "UTA")
    ]
    
    print("Testing The Odds API integration...")
    print("=" * 60)
    
    for away, home in test_games:
        print(f"\nFetching odds for {away} @ {home}...")
        odds = fetch_game_odds(away, home, datetime.now().strftime('%Y-%m-%d'), 
                              "theoddsapi", api_key)
        
        if odds:
            print(f"  Away ML: {format_american_odds(odds.get('away_ml'))}")
            print(f"  Home ML: {format_american_odds(odds.get('home_ml'))}")
            if odds.get('total'):
                print(f"  Total: {odds.get('total'):.1f}")
            if odds.get('away_spread'):
                print(f"  Away Spread: {odds.get('away_spread'):.1f}")
        else:
            print("  No odds found for this game")

