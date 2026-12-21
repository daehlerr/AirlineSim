#!/bin/sh
# AirlineSim starter for Linux (build 56, to-do 155). Run it from a terminal: sh startAirlineSim.sh
# (or double-click it, if your file manager runs scripts). It starts the game and opens it in your browser.
# Keep the terminal open while you play; press Ctrl+C in it to stop the game. Save your game first.
# It uses PyPy (pypy3) when installed, which plays about a third faster, else python3.
cd "$(dirname "$0")" || exit 1
for py in pypy3 python3; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>/dev/null; then
    exec "$py" run.py "$@"
  fi
done
echo "AirlineSim needs Python 3.8 or newer. On Ubuntu or Debian install it with:"
echo "    sudo apt update && sudo apt install python3"
echo "(and, for faster play, optionally: sudo apt install pypy3). Then run this again."
