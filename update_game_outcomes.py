"""
Helper script to update game outcomes for betting recommendations.

This script helps you update outcomes after games are played.
"""

import pandas as pd
from track_betting_recommendations import load_tracking_data, update_outcome, print_accuracy_report, save_tracking_data
from datetime import datetime, timedelta, date
from typing import Optional, Dict, List


def list_pending_recommendations() -> None:
    """List all recommendations that haven't been resolved yet."""
    df = load_tracking_data()
    
    if df.empty:
        print("No recommendations found")
        return
    
    # Filter to unresolved
    pending = df[~df['result'].isin(['Win', 'Loss', 'Push'])]
    
    if pending.empty:
        print("All recommendations have been resolved!")
        return
    
    print(f"\nPending Recommendations ({len(pending)}):")
    print("=" * 100)
    
    for idx, row in pending.iterrows():
        game_date = row.get('game_date', '')
        game_time = row.get('game_time', '')
        away = row.get('away_team', '')
        home = row.get('home_team', '')
        action = row.get('betting_action', '')
        recommended = row.get('recommended_team', '')
        
        print(f"\n{game_date} {game_time} - {away} @ {home}")
        print(f"  Recommendation: {action}")
        print(f"  To update: python update_game_outcomes.py --update \\")
        print(f"    --game-date {game_date} \\")
        print(f"    --away {away} \\")
        print(f"    --home {home} \\")
        print(f"    --recommended {recommended} \\")
        print(f"    --outcome Win --winner {recommended}")
        print(f"    # OR --outcome Loss --winner <other_team>")


def interactive_update() -> None:
    """Interactive mode to update outcomes."""
    df = load_tracking_data()
    
    if df.empty:
        print("No recommendations found")
        return
    
    # Filter to unresolved
    pending = df[~df['result'].isin(['Win', 'Loss', 'Push'])]
    
    if pending.empty:
        print("All recommendations have been resolved!")
        return
    
    print(f"\nFound {len(pending)} pending recommendations:")
    print()
    
    for i, (idx, row) in enumerate(pending.iterrows(), 1):
        game_date = row.get('game_date', '')
        game_time = row.get('game_time', '')
        away = row.get('away_team', '')
        home = row.get('home_team', '')
        action = row.get('betting_action', '')
        recommended = row.get('recommended_team', '')
        
        print(f"{i}. {game_date} {game_time} - {away} @ {home}")
        print(f"   Recommendation: {action}")
        print()
    
    # For now, just show the commands
    print("\nTo update outcomes, use:")
    print("  python update_game_outcomes.py --update --game-date YYYY-MM-DD --away TEAM --home TEAM --recommended TEAM --outcome Win/Loss --winner TEAM")


def fetch_game_results_from_nhl(game_date: date) -> List[Dict]:
    """
    Fetch game results from NHL API for a given date.
    
    Args:
        game_date: Date to fetch games for
        
    Returns:
        List of game dictionaries with team abbreviations and scores
    """
    try:
        from nhlpy import NHLClient
        client = NHLClient()
        data = client.game_center.daily_scores(game_date)
        games = data.get('games', [])
        
        results = []
        for game in games:
            game_state = game.get('gameState', '')
            # Only include finished games
            if game_state == 'OFF':
                away_team = game.get('awayTeam', {}).get('abbrev', '')
                home_team = game.get('homeTeam', {}).get('abbrev', '')
                away_score = game.get('awayTeam', {}).get('score', 0)
                home_score = game.get('homeTeam', {}).get('score', 0)
                
                if away_team and home_team:
                    results.append({
                        'away_team': away_team,
                        'home_team': home_team,
                        'away_score': away_score,
                        'home_score': home_score,
                        'game_date': game_date
                    })
        
        return results
    except ImportError:
        print("Error: nhlpy package not installed. Install with: pip install nhl-api-py")
        return []
    except Exception as e:
        print(f"Error fetching game results from NHL API: {e}")
        return []


def auto_update_outcomes(target_date: Optional[date] = None) -> None:
    """
    Automatically update outcomes for pending recommendations by fetching
    game results from the NHL API.
    
    Args:
        target_date: Date to update (defaults to yesterday if not provided)
    """
    if target_date is None:
        target_date = date.today() - timedelta(days=1)
    
    print(f"\nFetching game results for {target_date}...")
    game_results = fetch_game_results_from_nhl(target_date)
    
    if not game_results:
        print(f"No finished games found for {target_date}")
        return
    
    print(f"Found {len(game_results)} finished games")
    
    # Load pending recommendations
    df = load_tracking_data()
    
    if df.empty:
        print("No recommendations found")
        return
    
    # Filter to unresolved recommendations for the target date
    # Ensure game_date is a date object for comparison
    if df['game_date'].dtype == 'object':
        df['game_date'] = pd.to_datetime(df['game_date']).dt.date
    elif not isinstance(df['game_date'].iloc[0] if len(df) > 0 else None, date):
        df['game_date'] = pd.to_datetime(df['game_date']).dt.date
    
    pending = df[
        (df['game_date'] == target_date) &
        (~df['result'].isin(['Win', 'Loss', 'Push']))
    ]
    
    if pending.empty:
        print(f"No pending recommendations found for {target_date}")
        return
    
    print(f"\nFound {len(pending)} pending recommendations for {target_date}")
    
    updated_count = 0
    not_found_count = 0
    
    for idx, row in pending.iterrows():
        away_team = row.get('away_team', '')
        home_team = row.get('home_team', '')
        recommended_team = row.get('recommended_team', '')
        game_date_str = str(row.get('game_date', ''))
        
        # Find matching game result
        matching_game = None
        for game in game_results:
            if (game['away_team'] == away_team and game['home_team'] == home_team):
                matching_game = game
                break
        
        if not matching_game:
            print(f"  ⚠ No result found for {away_team} @ {home_team}")
            not_found_count += 1
            continue
        
        # Determine winner
        away_score = matching_game['away_score']
        home_score = matching_game['home_score']
        
        if away_score > home_score:
            winning_team = away_team
        elif home_score > away_score:
            winning_team = home_team
        else:
            # Tie (shouldn't happen in NHL, but handle it)
            print(f"  ⚠ Tie game: {away_team} {away_score} - {home_team} {home_score}")
            continue
        
        # Determine outcome for recommended team
        if recommended_team == winning_team:
            outcome = 'Win'
        else:
            outcome = 'Loss'
        
        # Update outcome
        print(f"  ✓ {away_team} @ {home_team}: {away_score}-{home_score} ({winning_team} wins)")
        print(f"    Recommendation: {recommended_team} → {outcome}")
        
        success = update_outcome(
            game_date_str,
            away_team,
            home_team,
            recommended_team,
            outcome,
            winning_team,
            away_score,
            home_score
        )
        
        if success:
            updated_count += 1
        else:
            print(f"    ⚠ Failed to update")
    
    print(f"\n✓ Updated {updated_count} recommendations")
    if not_found_count > 0:
        print(f"⚠ {not_found_count} games not found in NHL results")
    
    if updated_count > 0:
        print("\nUpdated accuracy report:")
        print_accuracy_report()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Update betting recommendation outcomes")
    parser.add_argument("--update", action="store_true", help="Update an outcome")
    parser.add_argument("--game-date", help="Game date (YYYY-MM-DD)")
    parser.add_argument("--away", help="Away team abbreviation")
    parser.add_argument("--home", help="Home team abbreviation")
    parser.add_argument("--recommended", help="Recommended team abbreviation")
    parser.add_argument("--outcome", choices=['Win', 'Loss', 'Push'], help="Outcome: Win, Loss, or Push")
    parser.add_argument("--winner", help="Winning team abbreviation")
    parser.add_argument("--score-away", type=int, help="Away team final score")
    parser.add_argument("--score-home", type=int, help="Home team final score")
    parser.add_argument("--list-pending", action="store_true", help="List all pending recommendations")
    parser.add_argument("--report", action="store_true", help="Show accuracy report")
    parser.add_argument("--interactive", action="store_true", help="Interactive update mode")
    parser.add_argument("--auto-update", action="store_true", help="Automatically update outcomes from NHL API")
    parser.add_argument("--date", help="Date to update (YYYY-MM-DD, defaults to yesterday)")
    
    args = parser.parse_args()
    
    if args.report:
        print_accuracy_report()
    elif args.list_pending:
        list_pending_recommendations()
    elif args.interactive:
        interactive_update()
    elif args.auto_update:
        target_date = None
        if args.date:
            try:
                target_date = datetime.strptime(args.date, '%Y-%m-%d').date()
            except ValueError:
                print(f"Error: Invalid date format '{args.date}'. Use YYYY-MM-DD")
                exit(1)
        auto_update_outcomes(target_date)
    elif args.update:
        if not all([args.game_date, args.away, args.home, args.recommended, args.outcome, args.winner]):
            print("Error: All parameters required for --update")
            print("Required: --game-date, --away, --home, --recommended, --outcome, --winner")
            print("\nExample:")
            print("  python update_game_outcomes.py --update \\")
            print("    --game-date 2025-11-14 \\")
            print("    --away PIT --home NSH --recommended PIT \\")
            print("    --outcome Win --winner PIT")
        else:
            success = update_outcome(
                args.game_date,
                args.away,
                args.home,
                args.recommended,
                args.outcome,
                args.winner,
                args.score_away,
                args.score_home
            )
            if success:
                print_accuracy_report()
    else:
        parser.print_help()
        print("\nQuick commands:")
        print("  --list-pending  : Show all unresolved recommendations")
        print("  --report        : Show accuracy statistics")
        print("  --interactive   : Interactive update mode")
        print("  --auto-update   : Automatically update outcomes from NHL API (yesterday's games)")
        print("  --auto-update --date YYYY-MM-DD : Update outcomes for specific date")

