#!/bin/bash
# Helper script to run the goalie calculator with the virtual environment

cd "$(dirname "$0")"
source venv/bin/activate
python3 nhl_goalie_automated.py "$@"

