"""
Demo script showing the output format of the goalie last 4 starts calculator.
This uses sample data to demonstrate the functionality.
"""

from datetime import date, timedelta
import json

# Sample data structure (what the real script would return)
sample_results = [
    {
        "goalie_name": "Connor Hellebuyck",
        "sum_capped": 12.0,
        "total_games": 45,
        "last4_games": [
            {
                "date": "2024-01-18",
                "goals_against": 3,
                "goals_against_capped": 3,
                "opponent": "Edmonton Oilers",
                "decision": "L"
            },
            {
                "date": "2024-01-15",
                "goals_against": 2,
                "goals_against_capped": 2,
                "opponent": "Calgary Flames",
                "decision": "W"
            },
            {
                "date": "2024-01-12",
                "goals_against": 5,
                "goals_against_capped": 4,  # Capped at 4
                "opponent": "Toronto Maple Leafs",
                "decision": "L"
            },
            {
                "date": "2024-01-10",
                "goals_against": 3,
                "goals_against_capped": 3,
                "opponent": "Vancouver Canucks",
                "decision": "W"
            }
        ]
    },
    {
        "goalie_name": "Igor Shesterkin",
        "sum_capped": 10.0,
        "total_games": 42,
        "last4_games": [
            {
                "date": "2024-01-17",
                "goals_against": 2,
                "goals_against_capped": 2,
                "opponent": "New Jersey Devils",
                "decision": "W"
            },
            {
                "date": "2024-01-14",
                "goals_against": 1,
                "goals_against_capped": 1,
                "opponent": "Pittsburgh Penguins",
                "decision": "W"
            },
            {
                "date": "2024-01-11",
                "goals_against": 4,
                "goals_against_capped": 4,
                "opponent": "Boston Bruins",
                "decision": "L"
            },
            {
                "date": "2024-01-08",
                "goals_against": 3,
                "goals_against_capped": 3,
                "opponent": "Washington Capitals",
                "decision": "W"
            }
        ]
    }
]

def print_result(result):
    """Print formatted result for a goalie."""
    print(f"\n{'='*60}")
    print(f"Goalie: {result['goalie_name']}")
    print(f"{'='*60}")
    print(f"Total starts found: {result['total_games']}")
    print(f"\nLast 4 Starts Sum (capped at 4 per game): {result['sum_capped']}")
    print(f"\nLast 4 Games:")
    print(f"{'-'*60}")
    
    for i, game in enumerate(result['last4_games'], 1):
        ga = game['goals_against']
        ga_capped = game['goals_against_capped']
        opponent = game.get('opponent', 'N/A')
        decision = game.get('decision', '')
        date_str = game['date']
        
        # Show if capped
        cap_note = " (CAPPED)" if ga > 4 else ""
        
        print(f"  {i}. {date_str} vs {opponent:25} | "
              f"{ga} GA (capped: {ga_capped}){cap_note} | {decision}")
    
    print(f"{'-'*60}")

def print_comparison(results):
    """Print comparison between goalies."""
    if len(results) >= 2:
        goalie1 = results[0]
        goalie2 = results[1]
        
        diff = abs(goalie1['sum_capped'] - goalie2['sum_capped'])
        better_goalie = goalie1 if goalie1['sum_capped'] < goalie2['sum_capped'] else goalie2
        worse_goalie = goalie2 if better_goalie == goalie1 else goalie1
        
        print(f"\n{'='*60}")
        print("COMPARISON")
        print(f"{'='*60}")
        print(f"{goalie1['goalie_name']}: {goalie1['sum_capped']} (capped sum)")
        print(f"{goalie2['goalie_name']}: {goalie2['sum_capped']} (capped sum)")
        print(f"\nDifference: {diff:.1f}")
        print(f"Better goalie (lower sum): {better_goalie['goalie_name']}")
        print(f"{'='*60}")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("NHL GOALIE LAST 4 STARTS CALCULATOR - DEMO OUTPUT")
    print("="*60)
    
    # Print individual results
    for result in sample_results:
        print_result(result)
    
    # Print comparison
    print_comparison(sample_results)
    
    # Show JSON format
    print(f"\n{'='*60}")
    print("JSON OUTPUT FORMAT")
    print(f"{'='*60}")
    print(json.dumps(sample_results[0], indent=2))
    
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    print("This is the output format you'll get from the actual script.")
    print("The script calculates:")
    print("  - Sum of goals against in last 4 starts")
    print("  - Each game's goals capped at 4")
    print("  - Detailed breakdown of each game")
    print(f"{'='*60}\n")

