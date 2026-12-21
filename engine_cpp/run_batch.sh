#!/bin/bash
# run_batch.sh [GAMES] [AT_A_TIME] [DAYS]: builds the C++ engine and plays a batch of games in both engines.
# Defaults: 32 games, 8 at a time, 1200 days each. The Python game is the AirlineSimPy folder beside this one.
cd "$(dirname "$0")" || exit 1
command -v g++ >/dev/null && command -v make >/dev/null || { echo "First run:  sudo apt install g++ make"; exit 1; }
make play || exit 1
python3 tests/batch.py ../AirlineSimPy --games "${1:-32}" --jobs "${2:-8}" --days "${3:-1200}"
