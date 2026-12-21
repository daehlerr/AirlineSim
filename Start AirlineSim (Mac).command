#!/bin/sh
# AirlineSim starter for a Mac (build 56, to-do 155). Double-click it. The first time, macOS may refuse to open a file
# from the internet: right-click it (or Control-click), choose Open, then Open again. It starts the game and opens it in
# your browser. Keep the Terminal window open while you play; press Ctrl+C in it (or close it) to stop the game.
cd "$(dirname "$0")" || exit 1
for py in pypy3 python3; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>/dev/null; then
    exec "$py" run.py "$@"
  fi
done
echo "AirlineSim needs Python 3.8 or newer. Install it from https://www.python.org/downloads/macos/"
echo "(the macOS 64-bit universal2 installer), then double-click this file again."
open "https://www.python.org/downloads/macos/"
