"""
Track betting recommendations and outcomes over time.

Stores recommendations, allows updating outcomes, and calculates accuracy metrics.
"""

import pandas as pd
from datetime import datetime, date
from typing import Optional, Dict, List
import json
import os


TRACKING_FILE = "betting_recommendations_tracking.csv"
TRACKING_DB = "betting_recommendations.db"  # SQLite option


def load_tracking_data() -> pd.DataFrame:
    """
    Load existing tracking data from CSV.
    
    Returns:
        DataFrame with tracking data
    """
    if os.path.exists(TRACKING_FILE):
        try:
            df = pd.read_csv(TRACKING_FILE)
            # Convert date strings to date objects
            if 'game_date' in df.columns:
                df['game_date'] = pd.to_datetime(df['game_date']).dt.date
            return df
        except Exception as e:
            print(f"Error loading tracking data: {e}")
            return pd.DataFrame()
    return pd.DataFrame()


def save_tracking_data(df: pd.DataFrame, write_to_sheets: bool = True) -> None:
    """
    Save tracking data to CSV and optionally to Google Sheets.
    
    Args:
        df: DataFrame with tracking data
        write_to_sheets: Whether to also write to Google Sheets
    """
    if not df.empty:
        df.to_csv(TRACKING_FILE, index=False)
        print(f"Saved {len(df)} recommendations to {TRACKING_FILE}")
        
        # Also write to Google Sheets if configured
        if write_to_sheets:
            try:
                from config import load_config
                from google_sheets import update_google_sheet
                
                config = load_config()
                google_sheets_config = config.get("output", {}).get("google_sheets", {})
                
                if google_sheets_config.get("enabled", False):
                    spreadsheet_id = google_sheets_config.get("spreadsheet_id", "")
                    tracking_worksheet = google_sheets_config.get("tracking_worksheet", "NHL_Graded")
                    
                    if spreadsheet_id:
                        print(f"Writing tracking data to Google Sheets ({tracking_worksheet})...")
                        # Prepare DataFrame for Google Sheets (convert dates, handle NaN)
                        df_for_sheets = df.copy()
                        if 'game_date' in df_for_sheets.columns:
                            df_for_sheets['game_date'] = df_for_sheets['game_date'].apply(
                                lambda x: x.strftime('%Y-%m-%d') if pd.notna(x) and hasattr(x, 'strftime') else str(x) if pd.notna(x) else ''
                            )
                        # Replace NaN with empty strings
                        df_for_sheets = df_for_sheets.fillna('')
                        
                        # Use append mode for tracking data to maintain historical records
                        from google_sheets import append_to_google_sheet
                        if append_to_google_sheet(df_for_sheets, spreadsheet_id, tracking_worksheet):
                            from google_sheets import get_spreadsheet_url
                            print(f"✓ Tracking data updated in Google Sheets")
                        else:
                            print("⚠ Failed to update Google Sheets tracking data")
            except ImportError:
                pass  # Google Sheets not available
            except Exception as e:
                print(f"⚠ Error writing tracking to Google Sheets: {e}")


def record_recommendation(
    game_date: str,
    game_time: str,
    away_team: str,
    home_team: str,
    betting_action: str,
    away_last4: float,
    home_last4: float,
    away_ml: str,
    home_ml: str,
    better_team: str,
    difference: float,
    odds_at_recommendation: str
) -> None:
    """
    Record a new betting recommendation.
    
    Args:
        game_date: Game date (YYYY-MM-DD)
        game_time: Game time
        away_team: Away team abbreviation
        home_team: Home team abbreviation
        betting_action: Betting recommendation string
        away_last4: Away goalie last 4 starts
        home_last4: Home goalie last 4 starts
        away_ml: Away moneyline odds
        home_ml: Home moneyline odds
        better_team: Team recommended to bet
        difference: Difference in goals allowed
        odds_at_recommendation: Odds for the recommended team
    """
    if not betting_action or betting_action.strip() == "":
        return  # Don't record empty recommendations
    
    df = load_tracking_data()
    
    # Check if this recommendation already exists (only if we have data)
    if not df.empty and 'game_date' in df.columns:
        existing = df[
            (df['game_date'] == game_date) &
            (df['away_team'] == away_team) &
            (df['home_team'] == home_team) &
            (df['betting_action'] == betting_action)
        ]
        
        if not existing.empty:
            # Already recorded
            return
    
    # Create new record
    new_record = {
        'game_date': game_date,
        'game_time': game_time,
        'away_team': away_team,
        'home_team': home_team,
        'betting_action': betting_action,
        'recommended_team': better_team,
        'away_last4': away_last4,
        'home_last4': home_last4,
        'difference': difference,
        'away_ml': away_ml,
        'home_ml': home_ml,
        'odds_at_recommendation': odds_at_recommendation,
        'outcome': '',  # To be filled in later
        'result': '',  # 'Win', 'Loss', or 'Push'
        'profit_loss': None,  # To be calculated
        'recorded_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    # Append to DataFrame
    new_df = pd.DataFrame([new_record])
    if df.empty:
        df = new_df
    else:
        df = pd.concat([df, new_df], ignore_index=True)
    
    save_tracking_data(df)
    print(f"Recorded recommendation: {betting_action} for {away_team} @ {home_team}")


def update_outcome(
    game_date: str,
    away_team: str,
    home_team: str,
    recommended_team: str,
    outcome: str,
    winning_team: str,
    score_away: Optional[int] = None,
    score_home: Optional[int] = None
) -> bool:
    """
    Update the outcome of a betting recommendation.
    
    Args:
        game_date: Game date (YYYY-MM-DD)
        away_team: Away team abbreviation
        home_team: Home team abbreviation
        recommended_team: Team that was recommended
        outcome: 'Win', 'Loss', or 'Push'
        winning_team: Team that won the game
        score_away: Away team score (optional)
        score_home: Home team score (optional)
    
    Returns:
        True if updated successfully, False otherwise
    """
    df = load_tracking_data()
    
    if df.empty:
        print("No recommendations found to update")
        return False
    
    # Convert game_date string to date object for comparison
    if isinstance(game_date, str):
        try:
            game_date_obj = datetime.strptime(game_date, '%Y-%m-%d').date()
        except ValueError:
            # Try parsing as date object if already converted
            game_date_obj = pd.to_datetime(game_date).date()
    else:
        game_date_obj = game_date
    
    # Ensure df['game_date'] is date type for comparison
    if df['game_date'].dtype == 'object':
        df['game_date'] = pd.to_datetime(df['game_date']).dt.date
    
    # Find matching record
    mask = (
        (df['game_date'] == game_date_obj) &
        (df['away_team'] == away_team) &
        (df['home_team'] == home_team) &
        (df['recommended_team'] == recommended_team)
    )
    
    matching = df[mask]
    
    if matching.empty:
        print(f"No matching recommendation found for {away_team} @ {home_team} on {game_date}")
        return False
    
    # Update outcome (ensure columns are object type for string values)
    if 'outcome' in df.columns and df['outcome'].dtype != 'object':
        df['outcome'] = df['outcome'].astype('object')
    if 'result' in df.columns and df['result'].dtype != 'object':
        df['result'] = df['result'].astype('object')
    if 'winning_team' in df.columns and df['winning_team'].dtype != 'object':
        df['winning_team'] = df['winning_team'].astype('object')
    
    df.loc[mask, 'outcome'] = outcome
    df.loc[mask, 'result'] = outcome
    df.loc[mask, 'winning_team'] = winning_team
    
    if score_away is not None:
        df.loc[mask, 'score_away'] = score_away
    if score_home is not None:
        df.loc[mask, 'score_home'] = score_home
    
    # Calculate profit/loss
    for idx in df[mask].index:
        odds_str = df.loc[idx, 'odds_at_recommendation']
        if pd.notna(odds_str) and odds_str:
            profit_loss = calculate_profit_loss(odds_str, outcome)
            df.loc[idx, 'profit_loss'] = profit_loss
    
    save_tracking_data(df, write_to_sheets=True)
    print(f"Updated outcome for {away_team} @ {home_team}: {outcome}")
    return True


def calculate_profit_loss(odds_str: str, result: str) -> float:
    """
    Calculate profit/loss for a bet.
    
    Args:
        odds_str: American odds string (e.g., "+150", "-120")
        result: 'Win', 'Loss', or 'Push'
    
    Returns:
        Profit/loss amount (positive for win, negative for loss, 0 for push)
    """
    if result == 'Push':
        return 0.0
    
    try:
        odds = float(odds_str.replace('+', ''))
        
        if result == 'Win':
            if odds > 0:
                # Positive odds: profit = (odds / 100) * bet_amount
                # Assuming $100 bet
                return (odds / 100) * 100
            else:
                # Negative odds: profit = (100 / abs(odds)) * bet_amount
                return (100 / abs(odds)) * 100
        else:  # Loss
            return -100.0  # Assuming $100 bet
    except (ValueError, AttributeError):
        return 0.0


def get_accuracy_metrics() -> Dict:
    """
    Calculate accuracy metrics from tracked recommendations.
    
    Returns:
        Dictionary with accuracy statistics
    """
    df = load_tracking_data()
    
    if df.empty:
        return {
            'total_recommendations': 0,
            'resolved': 0,
            'wins': 0,
            'losses': 0,
            'pushes': 0,
            'win_rate': 0.0,
            'total_profit_loss': 0.0,
            'roi': 0.0
        }
    
    # Filter to resolved recommendations
    resolved = df[df['result'].isin(['Win', 'Loss', 'Push'])]
    
    total = len(df)
    resolved_count = len(resolved)
    wins = len(resolved[resolved['result'] == 'Win'])
    losses = len(resolved[resolved['result'] == 'Loss'])
    pushes = len(resolved[resolved['result'] == 'Push'])
    
    win_rate = (wins / resolved_count * 100) if resolved_count > 0 else 0.0
    
    # Calculate total profit/loss
    total_pl = resolved['profit_loss'].sum() if 'profit_loss' in resolved.columns else 0.0
    
    # Calculate ROI (assuming $100 per bet)
    total_bet = resolved_count * 100
    roi = (total_pl / total_bet * 100) if total_bet > 0 else 0.0
    
    return {
        'total_recommendations': total,
        'resolved': resolved_count,
        'pending': total - resolved_count,
        'wins': wins,
        'losses': losses,
        'pushes': pushes,
        'win_rate': win_rate,
        'total_profit_loss': total_pl,
        'roi': roi
    }


def print_accuracy_report() -> None:
    """Print a formatted accuracy report."""
    metrics = get_accuracy_metrics()
    
    print("\n" + "=" * 60)
    print("BETTING RECOMMENDATIONS ACCURACY REPORT")
    print("=" * 60)
    print(f"Total Recommendations: {metrics['total_recommendations']}")
    print(f"Resolved: {metrics['resolved']}")
    print(f"Pending: {metrics['pending']}")
    print()
    print("Results:")
    print(f"  Wins: {metrics['wins']}")
    print(f"  Losses: {metrics['losses']}")
    print(f"  Pushes: {metrics['pushes']}")
    print()
    print(f"Win Rate: {metrics['win_rate']:.1f}%")
    print(f"Total P/L: ${metrics['total_profit_loss']:.2f}")
    print(f"ROI: {metrics['roi']:.2f}%")
    print("=" * 60)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Track betting recommendations and outcomes")
    parser.add_argument("--update", action="store_true", help="Update outcome for a recommendation")
    parser.add_argument("--game-date", help="Game date (YYYY-MM-DD)")
    parser.add_argument("--away", help="Away team")
    parser.add_argument("--home", help="Home team")
    parser.add_argument("--recommended", help="Recommended team")
    parser.add_argument("--outcome", choices=['Win', 'Loss', 'Push'], help="Outcome")
    parser.add_argument("--winner", help="Winning team")
    parser.add_argument("--score-away", type=int, help="Away team score")
    parser.add_argument("--score-home", type=int, help="Home team score")
    parser.add_argument("--report", action="store_true", help="Show accuracy report")
    parser.add_argument("--list", action="store_true", help="List all recommendations")
    
    args = parser.parse_args()
    
    if args.report:
        print_accuracy_report()
    elif args.list:
        df = load_tracking_data()
        if df.empty:
            print("No recommendations tracked yet")
        else:
            print("\nAll Recommendations:")
            print(df.to_string(index=False))
    elif args.update:
        if not all([args.game_date, args.away, args.home, args.recommended, args.outcome, args.winner]):
            print("Error: --update requires --game-date, --away, --home, --recommended, --outcome, --winner")
        else:
            update_outcome(
                args.game_date,
                args.away,
                args.home,
                args.recommended,
                args.outcome,
                args.winner,
                args.score_away,
                args.score_home
            )
    else:
        parser.print_help()

