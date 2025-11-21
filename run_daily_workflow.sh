#!/bin/bash
# Daily NHL Goalie Analysis Workflow
# This script runs all the necessary steps to generate today's matchup data
# and update outcomes from previous day's games

set -e  # Exit on error

cd "$(dirname "$0")"
source venv/bin/activate

echo "=========================================="
echo "NHL Daily Goalie Analysis Workflow"
echo "=========================================="
echo ""

# Step 0: Update outcomes from yesterday's games (if any)
echo "Step 0: Updating outcomes from previous day's games..."
python update_game_outcomes.py --auto-update || echo "  (No games to update or update failed - continuing...)"
echo ""

# Step 1: Fetch all goalie statistics
echo "Step 1: Fetching goalie statistics..."
python nhl_goalie_automated.py --all-goalies --output all_goalies_last4.csv
echo ""

# Step 2: Scrape today's starting goalies
echo "Step 2: Scraping today's starting goalies..."
python scrape_starting_goalies.py
echo ""

# Step 3: Merge data with betting odds
echo "Step 3: Merging goalie stats with betting odds..."
python merge_goalie_matchups.py --odds-source theoddsapi --output goalie_matchups.csv --print
echo ""

echo "=========================================="
echo "Workflow complete!"
echo "Output saved to: goalie_matchups.csv"
echo "Google Sheets updated: NHL_Current tab (matchups) and NHL_Graded tab (tracking)"
echo "=========================================="

