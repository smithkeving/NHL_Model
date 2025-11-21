"""
NHL Goalie Last 4 Starts Calculator (CSV Data Source) - No Dependencies Version

Uses only Python standard library - no pandas or requests required.
Works with CSV files from MoneyPuck.com or other sources.
"""

import csv
from datetime import datetime, date
from typing import Optional, Dict, List
from collections import defaultdict


def normalize_name(name: str) -> str:
    """Normalize goalie name for comparison."""
    return (name or "").strip().lower()


def parse_date(date_str: str) -> Optional[date]:
    """Parse various date formats into a date object."""
    if not date_str:
        return None
    
    date_str = str(date_str).strip()
    formats = [
        "%Y-%m-%d",
        "%m/%d/%Y",
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%Y-%m-%d %H:%M:%S",
        "%m/%d/%Y %H:%M:%S"
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    
    return None


def load_goalie_logs(csv_path: str) -> List[Dict]:
    """
    Load goalie game logs from CSV file.
    
    Returns list of dictionaries with normalized field names.
    """
    games = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        # Try to detect delimiter
        sample = f.read(1024)
        f.seek(0)
        sniffer = csv.Sniffer()
        delimiter = sniffer.sniff(sample).delimiter
        
        reader = csv.DictReader(f, delimiter=delimiter)
        
        # Normalize column names (case-insensitive)
        fieldnames = [col.lower().strip() for col in reader.fieldnames]
        reader.fieldnames = fieldnames
        
        # Map common column name variations
        name_col = None
        date_col = None
        started_col = None
        ga_col = None
        decision_col = None
        
        for col in fieldnames:
            if col in ['goalie_name', 'goalie', 'player', 'name', 'player_name']:
                name_col = col
            elif col in ['game_date', 'date', 'gamedate', 'game_date_parsed']:
                date_col = col
            elif col in ['started', 'is_starter', 'starter']:
                started_col = col
            elif col in ['goals_against', 'goalsagainst', 'ga', 'goals_allowed']:
                ga_col = col
            elif col == 'decision':
                decision_col = col
        
        # Validate required columns
        if not name_col:
            raise ValueError(f"Could not find goalie name column. Found columns: {fieldnames}")
        if not date_col:
            raise ValueError(f"Could not find date column. Found columns: {fieldnames}")
        if not ga_col:
            raise ValueError(f"Could not find goals against column. Found columns: {fieldnames}")
        if not started_col and not decision_col:
            raise ValueError(f"Could not find started/decision column. Found columns: {fieldnames}")
        
        # Read and normalize data
        for row in reader:
            goalie_name = row.get(name_col, "").strip()
            if not goalie_name:
                continue
            
            game_date = parse_date(row.get(date_col, ""))
            if not game_date:
                continue
            
            # Determine if started
            started = False
            if started_col:
                started_val = row.get(started_col, "").strip().lower()
                started = started_val in ['true', '1', 'yes', 't']
            elif decision_col:
                decision = row.get(decision_col, "").strip().upper()
                started = decision in ['W', 'L', 'OTL', 'SOL']
            
            if not started:
                continue
            
            # Get goals against
            try:
                goals_against = float(row.get(ga_col, 0))
            except (ValueError, TypeError):
                continue
            
            games.append({
                'goalie_name': goalie_name,
                'game_date': game_date,
                'goals_against': goals_against,
                'opponent': row.get('opponent', row.get('opp', '')).strip(),
                'team': row.get('team', '').strip(),
                'decision': row.get('decision', '').strip()
            })
    
    return games


def calculate_last4_starts_sum(
    goalie_logs: List[Dict],
    goalie_name: str,
    before_date: Optional[date] = None
) -> Optional[Dict]:
    """
    Calculate sum of goals allowed (capped at 4) for goalie's last 4 starts.
    
    Returns dictionary with results or None if insufficient data.
    """
    if before_date is None:
        before_date = date.today()
    
    goalie_name_norm = normalize_name(goalie_name)
    
    # Filter to this goalie's games before cutoff date
    goalie_games = [
        g for g in goalie_logs
        if normalize_name(g['goalie_name']) == goalie_name_norm
        and g['game_date'] < before_date
    ]
    
    if len(goalie_games) < 4:
        return {
            "goalie_name": goalie_name,
            "sum_capped": None,
            "last4_games": [],
            "total_games": len(goalie_games),
            "error": f"Insufficient starts: found {len(goalie_games)}, need 4"
        }
    
    # Sort by date descending
    goalie_games.sort(key=lambda x: x['game_date'], reverse=True)
    
    # Get last 4
    last4 = goalie_games[:4]
    
    # Cap goals at 4 and sum
    sum_capped = sum(min(game['goals_against'], 4) for game in last4)
    
    # Format games for output
    games_list = []
    for game in last4:
        ga = game['goals_against']
        ga_capped = min(ga, 4)
        games_list.append({
            "date": game['game_date'].isoformat(),
            "goals_against": int(ga),
            "goals_against_capped": int(ga_capped),
            "opponent": game.get('opponent', 'N/A'),
            "decision": game.get('decision', '')
        })
    
    return {
        "goalie_name": goalie_name,
        "sum_capped": float(sum_capped),
        "last4_games": games_list,
        "total_games": len(goalie_games)
    }


def batch_calculate_last4(
    goalie_logs: List[Dict],
    goalie_names: List[str],
    before_date: Optional[date] = None
) -> List[Dict]:
    """Calculate last 4 starts sum for multiple goalies."""
    results = []
    for goalie_name in goalie_names:
        result = calculate_last4_starts_sum(goalie_logs, goalie_name, before_date)
        results.append(result)
    return results


def print_result(result: Dict):
    """Print formatted result for a goalie."""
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


def export_to_csv(results: List[Dict], output_path: str):
    """Export results to CSV."""
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['goalie_name', 'sum_capped', 'total_games', 'error']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for result in results:
            writer.writerow({
                'goalie_name': result['goalie_name'],
                'sum_capped': result.get('sum_capped', ''),
                'total_games': result['total_games'],
                'error': result.get('error', '')
            })


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Calculate goalie last 4 starts sum from CSV data (no dependencies)"
    )
    parser.add_argument("--csv", required=True, help="Path to goalie logs CSV file")
    parser.add_argument("--goalie", required=True, help="Goalie name")
    parser.add_argument("--before-date", help="Only include games before this date (YYYY-MM-DD)")
    parser.add_argument("--output", help="Output CSV path")
    parser.add_argument("--list-goalies", action="store_true", help="List all goalies in CSV")
    
    args = parser.parse_args()
    
    # Load data
    print(f"Loading goalie logs from {args.csv}...")
    try:
        goalie_logs = load_goalie_logs(args.csv)
        print(f"Loaded {len(goalie_logs)} game records")
        
        # Get unique goalies
        unique_goalies = sorted(set(g['goalie_name'] for g in goalie_logs))
        print(f"Unique goalies: {len(unique_goalies)}")
        
        if args.list_goalies:
            print("\nGoalies in dataset:")
            for i, g in enumerate(unique_goalies, 1):
                print(f"  {i}. {g}")
            exit(0)
        
    except Exception as e:
        print(f"Error loading CSV: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
    
    # Parse before_date
    before_date = None
    if args.before_date:
        before_date = datetime.strptime(args.before_date, "%Y-%m-%d").date()
    
    # Calculate
    result = calculate_last4_starts_sum(goalie_logs, args.goalie, before_date)
    
    if result:
        print_result(result)
        
        # Save to CSV if requested
        if args.output:
            export_to_csv([result], args.output)
            print(f"\nSaved to {args.output}")
    else:
        print("Failed to calculate last 4 starts sum")

