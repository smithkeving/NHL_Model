"""
Fetch NHL betting odds for games.

Supports multiple sources and formats odds data for integration with matchup data.
"""

import pandas as pd
from typing import Optional, Dict, List
from datetime import datetime
import time

# Try to import requests, but make it optional
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def normalize_team_name(team_abbr: str) -> str:
    """
    Normalize team abbreviation to common names used by odds APIs.
    
    Maps NHL team abbreviations to full names or common variations.
    """
    team_map = {
        'ANA': 'Anaheim Ducks',
        'ARI': 'Arizona Coyotes',
        'BOS': 'Boston Bruins',
        'BUF': 'Buffalo Sabres',
        'CGY': 'Calgary Flames',
        'CAR': 'Carolina Hurricanes',
        'CHI': 'Chicago Blackhawks',
        'COL': 'Colorado Avalanche',
        'CBJ': 'Columbus Blue Jackets',
        'DAL': 'Dallas Stars',
        'DET': 'Detroit Red Wings',
        'EDM': 'Edmonton Oilers',
        'FLA': 'Florida Panthers',
        'LAK': 'Los Angeles Kings',
        'MIN': 'Minnesota Wild',
        'MTL': 'Montreal Canadiens',
        'NSH': 'Nashville Predators',
        'NJD': 'New Jersey Devils',
        'NYI': 'New York Islanders',
        'NYR': 'New York Rangers',
        'OTT': 'Ottawa Senators',
        'PHI': 'Philadelphia Flyers',
        'PIT': 'Pittsburgh Penguins',
        'SJS': 'San Jose Sharks',
        'SEA': 'Seattle Kraken',
        'STL': 'St. Louis Blues',
        'TBL': 'Tampa Bay Lightning',
        'TOR': 'Toronto Maple Leafs',
        'UTA': 'Utah Hockey Club',
        'VAN': 'Vancouver Canucks',
        'VGK': 'Vegas Golden Knights',
        'WSH': 'Washington Capitals',
        'WPG': 'Winnipeg Jets'
    }
    return team_map.get(team_abbr, team_abbr)


# Global cache for odds data
_odds_cache = None
_cache_api_key = None


def fetch_all_odds_theoddsapi(api_key: Optional[str] = None) -> Optional[List[Dict]]:
    """
    Fetch all NHL games with odds from The Odds API (cached).
    
    Args:
        api_key: The Odds API key
    
    Returns:
        List of game dictionaries with odds, or None if error
    """
    global _odds_cache, _cache_api_key
    
    if not HAS_REQUESTS:
        print("Warning: requests library not installed. Install with: pip install requests")
        return None
    
    if not api_key:
        import os
        api_key = os.getenv('THE_ODDS_API_KEY')
    
    if not api_key:
        return None
    
    # Return cached data if available and same API key
    if _odds_cache is not None and _cache_api_key == api_key:
        return _odds_cache
    
    try:
        # The Odds API endpoint
        url = f"https://api.the-odds-api.com/v4/sports/icehockey_nhl/odds"
        params = {
            'apiKey': api_key,
            'regions': 'us',
            'markets': 'h2h,spreads,totals',
            'oddsFormat': 'american'
        }
        
        response = requests.get(url, params=params, timeout=10)
        if response.status_code != 200:
            print(f"The Odds API returned status {response.status_code}: {response.text}")
            return None
        
        try:
            games = response.json()
        except ValueError as e:
            print(f"Error parsing JSON from The Odds API: {e}")
            return None
        
        if not games:
            print("No games found in The Odds API response")
            return None
        
        # Cache the results
        _odds_cache = games
        _cache_api_key = api_key
        
        return games
    except Exception as e:
        print(f"Error fetching odds from The Odds API: {e}")
        return None


def lookup_odds_from_cache(away_team: str, home_team: str, all_games: List[Dict]) -> Optional[Dict]:
    """
    Look up odds for a specific game from cached API data.
    
    Args:
        away_team: Away team abbreviation
        home_team: Home team abbreviation
        all_games: List of all games from API
    
    Returns:
        Dict with odds data or None if not found
    """
    # Find matching game
    away_name = normalize_team_name(away_team)
    home_name = normalize_team_name(home_team)
    
    # Create team name variations for matching
    team_variations = {
        'UTA': ['Utah', 'Utah Hockey Club', 'Arizona Coyotes'],
        'ARI': ['Arizona', 'Arizona Coyotes', 'Coyotes'],
        'LAK': ['Los Angeles', 'LA Kings', 'Kings'],
        'SJS': ['San Jose', 'Sharks'],
        'TBL': ['Tampa Bay', 'Lightning'],
        'NJD': ['New Jersey', 'Devils'],
        'NYI': ['New York Islanders', 'Islanders'],
        'NYR': ['New York Rangers', 'Rangers'],
    }
    
    away_variations = [away_name, away_team] + team_variations.get(away_team, [])
    home_variations = [home_name, home_team] + team_variations.get(home_team, [])
    
    for game in all_games:
        away_api = game.get('away_team', '').lower().replace('.', '').replace(' ', '')
        home_api = game.get('home_team', '').lower().replace('.', '').replace(' ', '')
        
        # Normalize variations (remove periods and spaces for better matching)
        away_vars_normalized = [var.lower().replace('.', '').replace(' ', '') for var in away_variations]
        home_vars_normalized = [var.lower().replace('.', '').replace(' ', '') for var in home_variations]
        
        # Try to match teams (check if any variation matches)
        # Also check swapped teams (in case API has them reversed)
        away_match = any(norm_var in away_api or away_api in norm_var for norm_var in away_vars_normalized)
        home_match = any(norm_var in home_api or home_api in norm_var for norm_var in home_vars_normalized)
        
        # Also check if teams are swapped
        away_match_swapped = any(norm_var in home_api or home_api in norm_var for norm_var in away_vars_normalized)
        home_match_swapped = any(norm_var in away_api or away_api in norm_var for norm_var in home_vars_normalized)
        
        # Match if teams are in correct order OR swapped
        teams_swapped = away_match_swapped and home_match_swapped
        if (away_match and home_match) or teams_swapped:
            # Extract odds from multiple bookmakers and average them
            bookmakers = game.get('bookmakers', [])
            if not bookmakers:
                continue
            
            # If teams are swapped, we need to swap the team name matching too
            # Use the API's actual team names for matching outcomes
            api_away_name = game.get('away_team', '').lower()
            api_home_name = game.get('home_team', '').lower()
            
            # Determine which team in API corresponds to our away/home
            if teams_swapped:
                # API has teams reversed, so API away = our home, API home = our away
                match_away_to_api = home_variations  # Our away team matches API's home
                match_home_to_api = away_variations  # Our home team matches API's away
            else:
                # Teams are in same order
                match_away_to_api = away_variations
                match_home_to_api = home_variations
            
            odds_data = {
                'away_ml': [],
                'home_ml': [],
                'total': [],
                'away_spread': [],
                'home_spread': []
            }
            
            for bookmaker in bookmakers:
                markets = bookmaker.get('markets', [])
                
                for market in markets:
                    market_key = market.get('key')
                    outcomes = market.get('outcomes', [])
                    
                    if market_key == 'h2h':  # Moneyline
                        for outcome in outcomes:
                            name = outcome.get('name', '').lower().replace('.', '').replace(' ', '')
                            price = outcome.get('price')
                            
                            # Normalize variations for matching
                            away_vars_norm = [var.lower().replace('.', '').replace(' ', '') for var in match_away_to_api]
                            home_vars_norm = [var.lower().replace('.', '').replace(' ', '') for var in match_home_to_api]
                            
                            # Match away team (using correct mapping based on swap)
                            if any(norm_var in name or name in norm_var for norm_var in away_vars_norm):
                                if price is not None:
                                    odds_data['away_ml'].append(price)
                            # Match home team
                            elif any(norm_var in name or name in norm_var for norm_var in home_vars_norm):
                                if price is not None:
                                    odds_data['home_ml'].append(price)
                    
                    elif market_key == 'totals':  # Over/Under
                        for outcome in outcomes:
                            point = outcome.get('point')
                            if point is not None:
                                odds_data['total'].append(point)
                    
                    elif market_key == 'spreads':  # Point spread
                        for outcome in outcomes:
                            name = outcome.get('name', '').lower()
                            point = outcome.get('point')
                            
                            if any(var.lower() in name or name in var.lower() for var in away_variations):
                                if point is not None:
                                    odds_data['away_spread'].append(point)
                            elif any(var.lower() in name or name in var.lower() for var in home_variations):
                                if point is not None:
                                    odds_data['home_spread'].append(point)
            
            # Average the odds (or use first if only one)
            result = {}
            for key, values in odds_data.items():
                if values:
                    if key == 'total':
                        # For totals, use the most common value or average
                        result[key] = sum(values) / len(values)
                    else:
                        # For odds, average them
                        result[key] = sum(values) / len(values)
                else:
                    result[key] = None
            
            return result
    
    return None


def fetch_odds_theoddsapi(away_team: str, home_team: str, api_key: Optional[str] = None) -> Optional[Dict]:
    """
    Fetch odds from The Odds API using cached data (legacy function for compatibility).
    
    This function now uses the cached approach - call fetch_all_odds_theoddsapi() first
    to populate the cache, then use lookup_odds_from_cache() for individual games.
    
    Args:
        away_team: Away team abbreviation
        home_team: Home team abbreviation
        api_key: The Odds API key
    
    Returns:
        Dict with odds data or None if unavailable
    """
    all_games = fetch_all_odds_theoddsapi(api_key)
    if not all_games:
        return None
    
    return lookup_odds_from_cache(away_team, home_team, all_games)


def fetch_odds_scrape(away_team: str, home_team: str) -> Optional[Dict]:
    """
    Scrape odds from a betting website (placeholder - implement based on site structure).
    
    This is a template that can be extended to scrape from specific sites.
    """
    # This would require Selenium or BeautifulSoup to scrape odds
    # Implementation depends on which site you want to scrape
    return None


def fetch_odds_manual(away_team: str, home_team: str, odds_file: str = "manual_odds.csv") -> Optional[Dict]:
    """
    Load odds from a manual CSV file.
    
    CSV format should be:
    game_date,away_team,home_team,away_ml,home_ml,away_spread,home_spread,total
    
    Args:
        away_team: Away team abbreviation
        home_team: Home team abbreviation
        odds_file: Path to CSV file with manual odds
    
    Returns:
        Dict with odds data or None if not found
    """
    try:
        df = pd.read_csv(odds_file)
        today = datetime.now().strftime('%Y-%m-%d')
        
        # Find matching game
        match = df[
            (df['away_team'] == away_team) & 
            (df['home_team'] == home_team) &
            (df['game_date'] == today)
        ]
        
        if not match.empty:
            row = match.iloc[0]
            return {
                'away_ml': row.get('away_ml'),
                'home_ml': row.get('home_ml'),
                'away_spread': row.get('away_spread'),
                'home_spread': row.get('home_spread'),
                'total': row.get('total')
            }
        
        return None
    except FileNotFoundError:
        return None
    except Exception as e:
        print(f"Error reading manual odds: {e}")
        return None


def format_american_odds(odds: Optional[float]) -> str:
    """
    Format American odds for display.
    
    Args:
        odds: American odds value (e.g., -150, +125)
    
    Returns:
        Formatted string
    """
    if odds is None or pd.isna(odds):
        return "N/A"
    
    if odds > 0:
        return f"+{int(odds)}"
    else:
        return str(int(odds))


def fetch_game_odds(
    away_team: str,
    home_team: str,
    game_date: str,
    source: Optional[str] = None,
    api_key: Optional[str] = None
) -> Dict:
    """
    Fetch odds for a specific game using the specified source.
    
    Args:
        away_team: Away team abbreviation
        home_team: Home team abbreviation
        game_date: Game date (YYYY-MM-DD)
        source: Source to use ('manual', 'theoddsapi', 'scrape'). If None, uses config/default.
        api_key: API key if using The Odds API. If None, tries to get from config/env.
    
    Returns:
        Dict with odds data (away_ml, home_ml, away_spread, home_spread, total)
    """
    # Import here to avoid circular imports
    if source is None:
        try:
            from config import get_odds_source
            source = get_odds_source()
        except ImportError:
            source = "manual"
    
    odds_data = {}
    
    if source == "theoddsapi":
        odds_data = fetch_odds_theoddsapi(away_team, home_team, api_key)
    elif source == "scrape":
        odds_data = fetch_odds_scrape(away_team, home_team)
    elif source == "manual":
        odds_data = fetch_odds_manual(away_team, home_team)
    
    # Return with defaults if None
    if not odds_data:
        return {
            'away_ml': None,
            'home_ml': None,
            'away_spread': None,
            'home_spread': None,
            'total': None
        }
    
    return odds_data


if __name__ == "__main__":
    # Test the odds fetching
    import argparse
    
    parser = argparse.ArgumentParser(description="Fetch NHL betting odds")
    parser.add_argument("--away", required=True, help="Away team abbreviation")
    parser.add_argument("--home", required=True, help="Home team abbreviation")
    parser.add_argument("--source", default="manual", choices=["manual", "theoddsapi", "scrape"],
                       help="Odds source")
    parser.add_argument("--api-key", help="API key for The Odds API")
    
    args = parser.parse_args()
    
    odds = fetch_game_odds(args.away, args.home, datetime.now().strftime('%Y-%m-%d'), 
                          args.source, args.api_key)
    
    print(f"\nOdds for {args.away} @ {args.home}:")
    print(f"  Away ML: {format_american_odds(odds.get('away_ml'))}")
    print(f"  Home ML: {format_american_odds(odds.get('home_ml'))}")
    if odds.get('total'):
        print(f"  Total: {odds.get('total')}")

